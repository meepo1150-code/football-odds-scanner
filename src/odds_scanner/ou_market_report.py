"""Build a small market explorer per football day from verified Pages inputs."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path

from .ou_market_capture import references, catalog_index
from .ou_market_record import attach, key as record_key
from .ou_market_metrics import research, summarize, result, period, PARTS
from .ou_market_rules import (valid, decisions, receipt, identity, VERSION, RULES,
                              START, END, PRIMARY, utc, in_scope)
from .research_v2_pattern_stats import _rows, SNAPSHOTS, OUTCOMES, AUDIT, MISSING_LEDGER
from .v2_mainline_observer import CATALOG_PATH

BASE = Path('data/normalized')


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(',', ':'))+'\n',
                    encoding='utf-8')


def retained(root, by_key):
    """No new calls. Exact same source ID + observation + kickoff + main quote."""
    path = root / BASE / 'research_v2_provider_responses.jsonl'
    if not path.exists() or not (root / CATALOG_PATH).exists():
        return {}
    cat = catalog_index(json.loads((root / CATALOG_PATH).read_text()))
    found = {}
    with path.open(encoding='utf-8') as f:
        for line in f:
            if not line.strip():
                continue
            obj = json.loads(line)
            if obj.get('endpoint') != '/odds-by-tournaments' or not isinstance(obj.get('payload'), list):
                continue
            at = utc(obj.get('observed_at'))
            for item in obj['payload']:
                key = (item.get('fixtureId'), at)
                r = by_key.get(key)
                if not r or utc(item.get('startTime')) != utc(r['kickoff']) or r.get('market_refs'):
                    continue
                extra = references(item, cat, at)
                o = r['ou']
                if any(x['line'] == o['line'] and x['prices'] == [o['over_price'], o['under_price']]
                       and x['main'] for x in extra.get('ou', [])):
                    found[key] = extra if key not in found or found[key] == extra else {}
    return found


def scorebook(root):
    """Results are only used after selection. Do not infer missing or conflicting FT."""
    quarantine = root / BASE / 'oddspapi_finished_results.conflicts.jsonl'
    if not quarantine.is_file():
        return {}
    blocked = {str(json.loads(line)['fixture_id']) for line in quarantine.read_text().splitlines() if line.strip()}
    ledger = root / MISSING_LEDGER
    if ledger.exists():
        blocked.update(str(x['fixture_id']) for x in json.loads(ledger.read_text())['fixtures'])
    scores = {}
    for row in _rows(root / OUTCOMES):
        fid = row['fixture_id']
        if (row.get('result_join') != 'EXACT_FIXTURE_ID_ONLY'
                or fid != row.get('result_source_fixture_id') or fid in scores):
            blocked.add(fid)
        scores[fid] = row
    return {k: r for k, r in scores.items() if k not in blocked}


def exact_score(r, scores):
    ft = scores.get(r['fixture_id'])
    if (not ft or utc(ft['kickoff']) != utc(r['kickoff'])
            or any(ft.get(k) != r[k] for k in ('home', 'away'))):
        return None
    goals = [ft.get('ft_home_goals'), ft.get('ft_away_goals')]
    return goals if all(type(x) is int and x >= 0 for x in goals) else None


def display_row(r, score, extra):
    o, a, m = r['ou'], r['ah'], r['one_x_two']
    return dict(at=r['observed_at'], target=r.get('scheduled_target_at'),
                lead=round((utc(r['kickoff'])-utc(r['observed_at'])).total_seconds()/60, 1),
                ou=[o['line'], o['over_price'], o['under_price']],
                ah=[a['home_line'], a['home_price'], a['away_price']],
                x=[m['home'],m['draw'],m['away']],
                settled=[result(score, o, side) for side in 'OU'] if score else None,
                extra=extra or None)


def fixture_info(r):
    return {k: r.get(k) for k in ('fixture_id', 'kickoff', 'home', 'away', 'league', 'country',
                                  'home_club_id', 'away_club_id', 'flashscore_id')}


def ticket(r, rule, side, score):
    return dict(day=r['football_day'], id=r['fixture_id'], league=(r.get('country'),r['league']),
                at=utc(r['observed_at']).isoformat(), rule=rule, side=side,
                result=result(score, r['ou'], side) if score else None)


def build(root=Path('.'), target=None):
    target = target or root / 'site/markets'
    rows = [r for r in _rows(root/SNAPSHOTS) if valid(r)]
    observed = attach(root)
    for r in rows:
        ref = observed.get(record_key(r), {})
        r['market_refs'] = ref.get('market_refs')
        r['ou_paper'] = ref.get('ou_paper')
    # Freeze the entry from the price stream alone, BEFORE scores or later diagnostics.
    entries = {r['fixture_id']: (r, sides, why, est) for r, sides, why, est in decisions(rows)}
    scores = scorebook(root)
    groups, days, rejected, slots = (defaultdict(list) for _ in range(4))
    tickets, by_day = [], defaultdict(list)
    seen, conflicts = {}, set()
    for r in rows:
        fid = r['fixture_id']
        key = fid, utc(r['observed_at'])
        if key in seen:
            if seen[key] != r:
                conflicts.add(fid)
            continue
        seen[key] = r
        groups[fid].append(r)
    old = retained(root, seen)
    counts = Counter()
    ledger = []
    for fid, group in groups.items():
        group.sort(key=lambda r: utc(r['observed_at']))
        last = group[-1]
        day = last['football_day']
        conflict = len({identity(r) for r in group}) != 1 or fid in conflicts
        counts['conflict'] += int(conflict)
        score = exact_score(last, scores) if not conflict else None
        scans = []
        for r in group:
            extra = r.get('market_refs') or old.get((fid, utc(r['observed_at'])))
            counts['reference_rows'] += int(bool(extra))
            scans.append(display_row(r, score, extra))
        game = dict(**fixture_info(last), ft=score, scans=scans,
                    conflict=conflict, why='conflict' if conflict else 'window')
        days[day].append(game)
        counts['settled'] += int(bool(score))
        if fid not in entries:
            continue
        entry, sides, why, est = entries[fid]
        part = period(entry['football_day'])
        stamped = entry.get('ou_paper') == receipt(entry, sides, why, est)
        # Never reconstruct an unrecorded future tip retrospectively.
        if part in ('monitor', 'forward') and not stamped:
            counts['unrecorded'] += 1
            game['why'] = 'missing'
            continue
        if not conflict:
            game.update(why=why, decision=entry['observed_at'], signals=sides, estimates=est)
        for key, side in sides.items():
            t = ticket(entry, key, side, score)
            tickets.append(t)
            if key == PRIMARY:
                by_day[entry['football_day']].append(t)
                if conflict:
                    game['withheld'] = True
                quote = 'over_price' if side == 'O' else 'under_price'
                line, price = entry['ou']['line'], entry['ou'][quote]
                # A later same-line scan is not a closing price or execution proof.
                proxy = None
                if (not conflict and utc(last['observed_at']) > utc(entry['observed_at'])
                        and last['ou']['line'] == line):
                    proxy = round(100*(price/last['ou'][quote]-1), 3)
                ledger.append(dict(**fixture_info(entry),day=t['day'],at=t['at'],ft=score,
                                   side=side,line=line,price=price,result=t['result'],
                                   proxy=proxy,stage=part,locked=stamped,estimate=est[side]))

    for r in _rows(root / AUDIT):
        if (r.get('bookmaker') != 'pinnacle' or r.get('eligibility_status') != 'NOT_MATCH'
                or not r.get('football_day') or not in_scope(r)):
            continue
        rejected[r['football_day']].append(dict(**fixture_info(r), at=r.get('observed_at'),
                    why=r.get('eligibility_reason'),
                    extra=observed.get((r.get('fixture_id'),utc(r.get('observed_at')),
                                        utc(r.get('kickoff'))),{}).get('market_refs')))
    for slot in _rows(root / BASE / 'research_v2_slot_ledger.jsonl'):
        if slot.get('football_day') and slot.get('provider','oddspapi') == 'oddspapi':
            slots[slot['football_day']].append({k:slot.get(k) for k in (
                'actual_observed_at','scheduled_target_at','state','strict_snapshots',
                'football_day_fixtures','reason','coverage_complete')})
    registry = root / 'reports/pattern_registry.json'
    reg = json.loads(registry.read_text()) if registry.exists() else {}
    registry_count = len(reg['patterns']) if isinstance(reg.get('patterns'),list) else None
    built = datetime.now(timezone.utc).isoformat()
    index = dict(version=VERSION, start=START, end=END, primary=PRIMARY, built=built,
                 production_allowed=False, registry=registry_count, rules=RULES, counts=counts,
                 fixtures=len(groups), observations=len(seen), research=research(tickets), days=[])
    ledger.sort(key=lambda t:(t['at'],t['fixture_id']))
    index['ledger'] = ledger
    index['diagnostics'] = {}
    for stage in (*PARTS, 'late'):
        parts = {'validation','replay'} if stage == 'late' else {stage}
        chosen = [t for t in tickets if t['rule'] == PRIMARY and period(t['day']) in parts]
        moves = [t['proxy'] for t in ledger if t['stage'] in parts and t['proxy'] is not None]
        stats = summarize(chosen)
        stats['over'] = sum(t['side']=='O' and t['result'] is not None for t in chosen)
        stats['repriced'] = len(moves)
        stats['proxy'] = round(sum(moves)/len(moves),3) if moves else None
        stats['stress'] = (round(100*(stats['pnl']-.02*(stats['split'][0]+stats['split'][1]/2))/stats['n'],2)
                           if stats['n'] else None)
        index['diagnostics'][stage] = stats
    for day in sorted(set(days)|set(slots)|set(rejected), reverse=True):
        try:
            if datetime.strptime(day, '%Y-%m-%d').date().isoformat() != day:
                continue
        except ValueError:
            continue
        games = sorted(days[day], key=lambda g: (utc(g['kickoff']),g['fixture_id']))
        latest = sorted({(s['scheduled_target_at'],s['actual_observed_at']):s for s in slots[day]}.values(), key=lambda s:s.get('actual_observed_at') or s.get('scheduled_target_at') or '')
        info = dict(day=day, period=period(day), matches=len(games),
                    observations=sum(len(g['scans']) for g in games),
                    rejected=len({g['fixture_id'] for g in rejected[day]}),
                    ft=sum(bool(g['ft']) for g in games), paper=summarize(by_day[day],False))
        index['days'].append(info)
        write(target / (day+'.json'), dict(**info, built=built, fixtures=games,
                                            excluded=rejected[day], slots=latest))
    write(target/'index.json',index)
    return index


if __name__ == '__main__':
    report = build()
    print({k:report[k] for k in ('version','fixtures','observations','counts')})
