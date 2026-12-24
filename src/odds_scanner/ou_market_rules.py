"""Price-only O/U research. No result files, clock look-ahead, execution or promotion."""
from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from datetime import date
from itertools import groupby
from operator import itemgetter

from .observation_movement import contract, utc
from .research_population import in_scope
from .research_v2_integrity import trusted_snapshot

from .ou_market_model import projection

VERSION = 'OU-P2'
START = '2026-12-26'
END = '2027-03-31'
MAX_DAILY = 5
PRIMARY = 'model'
DIRECT = 'CURRENT_ODDSPAPI_MAINLINE_TRUE_OBSERVED'
RULES = {
    'over': 'สูงทุกคู่ที่ราคาเข้าเกณฑ์',
    'under': 'ต่ำทุกคู่ที่ราคาเข้าเกณฑ์',
    'short': 'ฝั่งค่าน้ำต่ำกว่า',
    'quarter': 'ฝั่งได้ครึ่งเมื่อยิงใกล้ไลน์',
    'price': 'ตามน้ำ O/U ที่ไลน์เดิม',
    'fade': 'สวนการขยับของน้ำ O/U',
    'line': 'ตามการเปลี่ยนไลน์ O/U',
    'draw': 'ราคาเสมอขยับที่ AH เดิม',
    'spread': 'ทีมเต็งขยับทั้ง AH และ 1X2',
    'lowcost': 'ฝั่งได้ครึ่งและค่าน้ำต่ำกว่า',
    'confirm': 'O/U กับราคาเสมอยืนยันทิศทางเดียวกัน',
    PRIMARY: 'แบบจำลอง O/U คัดด้วย WR และผลตอบแทน',
}


def is_direct(r):
    return (r.get('source_semantics') == DIRECT and r.get('bookmaker') == 'pinnacle'
            and r.get('mainline_verified') is True and r.get('provider') in (None, 'oddspapi')
            and r.get('period', 'FT') == 'FT' and not r.get('historical_provenance')
            and trusted_snapshot(r) and in_scope(r))


def valid(r):
    if not is_direct(r) or not all(r.get(k) for k in ('fixture_id', 'home', 'away', 'league')):
        return False
    observed, kickoff = utc(r.get('observed_at')), utc(r.get('kickoff'))
    if not observed or not kickoff or observed >= kickoff:
        return False
    try:
        if date.fromisoformat(r['football_day']).isoformat() != r['football_day']:
            return False
        a, o, x = r['ah'], r['ou'], r['one_x_two']
        lines = (o['line'], a['home_line'], a['away_line'])
        prices = (x['home'], x['draw'], x['away'], o['over_price'], o['under_price'],
                  a['home_price'], a['away_price'])
        return (all(type(v) in (float, int) and math.isfinite(v) and v > 1 for v in prices)
                and all(type(v) in (float, int) and math.isfinite(v) and v * 4 % 1 == 0 for v in lines)
                and lines[0] > 0 and lines[1] == -lines[2])
    except (KeyError, TypeError, ValueError):
        return False


def identity(r):
    return (r['fixture_id'], utc(r['kickoff']), r['football_day'], r['home'], r['away'],
            r.get('tournament_id'), contract(r))


def features(r):
    x, o, a = r['one_x_two'], r['ou'], r['ah']
    h, d, v = [1 / x[k] for k in ('home', 'draw', 'away')]
    over, under = 1 / o['over_price'], 1 / o['under_price']
    return {'draw': d/(h+d+v), 'fav': max(h,v)/(h+d+v), 'side': (h > v)-(h < v),
            'ah': a['home_line'], 'line': o['line'], 'share': over/(over+under),
            'margin': over+under-1}


def direction(value, threshold):
    return 1 if value >= threshold else -1 if value <= -threshold else 0


def evaluate(first, entry):
    """Entry is already the FIRST quote 30–240 minutes out. No price fallback."""
    a, b = features(first), features(entry)
    o = entry['ou']
    cheaper = direction(o['under_price']-o['over_price'], 1e-8)
    quarter = {1: -1, 3: 1}.get(int(b['line']*4) % 4, 0)
    sides = dict(over=1, under=-1, short=cheaper, quarter=quarter,
                 lowcost=quarter if cheaper == quarter else 0)
    if utc(first['observed_at']) < utc(entry['observed_at']):
        line = direction(b['line']-a['line'], .25)
        price = 0 if line else direction(b['share']-a['share'], .0075)
        draw = direction(a['draw']-b['draw'], .002)
        stable = a['side'] == b['side'] != 0
        fixed = a['ah'] == b['ah']
        strength = direction((a['ah']-b['ah'])*b['side'], .25)
        sides.update(price=price, fade=-price, line=line,
                     draw=draw if stable and fixed else 0,
                     spread=strength if stable and strength == direction(b['fav']-a['fav'], .01) else 0)
        if (stable and fixed and 0 <= b['margin'] <= .045
                and draw and (line or price) == draw):
            sides['confirm'] = draw
    selected = {}
    for key, sign in sides.items():
        if not sign:
            continue
        value = o['over_price' if sign > 0 else 'under_price']
        if 1.80 <= value <= 2.20:
            selected[key] = 'O' if sign > 0 else 'U'
    estimates = projection(a, b, o)
    reason = 'support' if not estimates else 'threshold'
    for side, prediction in estimates.items():
        if prediction['pass']:
            selected[PRIMARY] = side
            reason = 'selected'
    return selected, reason, estimates


def decisions(rows):
    """Sequential rules. No later snapshot can qualify or rerank an earlier game."""
    first, locked, invalid = {}, set(), set()
    taken = Counter()
    stream = sorted((r for r in rows if valid(r)), key=lambda r: (utc(r['observed_at']), str(r['fixture_id'])))
    for _, batch in groupby(stream, lambda r: utc(r['observed_at'])):
        eligible = []
        for fid, group in groupby(batch, itemgetter('fixture_id')):
            block = list(group)
            r = block[0]
            if fid in locked or fid in invalid:
                continue
            a = first.setdefault(fid, r)
            if any(identity(x) != identity(a) or any(x[k] != r[k] for k in ('ah', 'ou', 'one_x_two')) for x in block):
                invalid.add(fid)
                continue
            minutes = (utc(r['kickoff'])-utc(r['observed_at'])).total_seconds()/60
            if not 30 <= minutes <= 240:
                continue
            locked.add(fid)
            sides, reason, estimates = evaluate(a, r)
            rank = estimates[sides[PRIMARY]]['ev'] if PRIMARY in sides else -math.inf
            eligible.append((-rank, str(fid), r, sides, reason, estimates))
        for _, _, r, sides, reason, estimates in sorted(eligible):
            day = r['football_day']
            if PRIMARY in sides:
                if taken[day] >= MAX_DAILY:
                    del sides[PRIMARY]
                    reason = 'limit'
                else:
                    taken[day] += 1
            yield r, sides, reason, estimates


def receipt(r, sides, reason, estimates):
    side = sides.get(PRIMARY)
    price = r['ou']['over_price' if side == 'O' else 'under_price'] if side else None
    return dict(version=VERSION, at=r['observed_at'], line=r['ou']['line'],
                side=side, price=price, reason=reason, estimates=estimates, signals=sides, research_only=True)


def record_decisions(path, new, report):
    """Write a contemporaneous immutable paper receipt into the existing snapshot.
    Existing rows are read only. Missing receipts cannot become forward bets on rebuild.
    """
    days = {r['football_day'] for r in new if START <= r['football_day'] <= END}
    if not days:
        return
    try:
        old = []
        if path.exists():
            with path.open(encoding='utf8') as f:
                for line in f:
                    if line.strip():
                        r = json.loads(line)
                        if r.get('football_day') in days:
                            old.append(r)
        incoming = {id(r) for r in new}
        picks = [(r, receipt(r, sides, why, est)) for r, sides, why, est in decisions(old+new)
                 if id(r) in incoming and r['football_day'] in days]
        for r, record in picks:
            r['ou_paper'] = record
        report['ou_paper_recorded'] = len(picks)
    except (ValueError, OSError, TypeError, KeyError, AttributeError) as exc:
        report['ou_paper_unavailable'] = type(exc).__name__
