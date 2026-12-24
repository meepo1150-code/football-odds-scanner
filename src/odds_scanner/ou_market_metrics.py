"""Offline diagnostics only. Keep every selected ticket, including unresolved FT."""
from __future__ import annotations

from collections import Counter, defaultdict
import random

from .asian_settlement import settle_asian_total
from .ou_market_rules import START, END, RULES

STATES = ('FULL_WIN', 'HALF_WIN', 'PUSH', 'HALF_LOSS', 'FULL_LOSS')
PARTS = ('design', 'validation', 'replay', 'forward', 'monitor')


def period(day):
    if day < '2026-11-01':
        return 'design'
    if day < '2026-12-01':
        return 'validation'
    if day < START:
        return 'replay'
    return 'forward' if day <= END else 'monitor'


def result(score, ou, side):
    odds = ou['over_price' if side == 'O' else 'under_price']
    item = settle_asian_total(*score, ou['line'], odds, side)
    return item.settlement.value, round(item.profit_units, 6)


def blocks(days, seed=20261224):
    """Resample entire football days. One-sided random-sign null by day."""
    totals = list(days.values())
    if len(totals) < 5:
        return None, None
    rng = random.Random(seed)
    observed = sum(p for p, n in totals)
    reps, extreme, sample = 1999, 0, []
    for _ in range(reps):
        profit, count = 0, 0
        for p, n in totals:
            a, b = rng.choice(totals)
            profit += a
            count += b
        sample.append(100*profit/count)
        signed = sum(p if rng.getrandbits(1) else -p for p, _ in totals)
        extreme += signed >= observed - 1e-9
    sample.sort()
    return [round(sample[49], 2), round(sample[1949], 2)], (extreme+1)/(reps+1)


def summarize(entries, full=True):
    states = Counter()
    days, leagues = defaultdict(lambda: [0., 0]), defaultdict(float)
    pnl = high = dd = 0.
    run = longest = 0
    for t in sorted(entries, key=lambda x: (x['at'], x['id'])):
        if not t['result']:
            continue
        label, profit = t['result']
        states[label] += 1
        days[t['day']][0] += profit
        days[t['day']][1] += 1
        leagues[t['league']] += profit
        pnl += profit
        high = max(high, pnl)
        dd = max(dd, high-pnl)
        run = run+1 if profit < 0 else 0
        longest = max(longest, run)
    n = sum(states.values())
    w = states['FULL_WIN'] + states['HALF_WIN']
    record = dict(n=n, missing=len(entries)-n, split=[states[x] for x in STATES],
                  wr=round(100*w/n, 2) if n else None,
                  roi=round(100*pnl/n, 2) if n else None,
                  pnl=round(pnl, 4), dd=round(dd, 3), losses=longest,
                  days=len(days), leagues=len(leagues),
                  positive=sum(p > 1e-8 for p in leagues.values()))
    if full:
        record['ci'], record['p'] = blocks(days)
    return record


def research(tickets):
    """Same family for all splits. BH includes sparse/missing rules as p=1."""
    report = {}
    for key in RULES:
        group = [t for t in tickets if t['rule'] == key]
        report[key] = {part: summarize([t for t in group if period(t['day']) == part])
                       for part in PARTS}
    valid = {k: v['validation'] for k, v in report.items()}
    ordered = sorted(valid, key=lambda k: valid[k]['p'] or 1)
    q = 1.
    for i in range(len(ordered), 0, -1):
        stats = valid[ordered[i-1]]
        q = min(q, (stats['p'] or 1)*len(ordered)/i)
        stats['q'] = round(q, 6)
    for values in report.values():
        train, val = values['design'], values['validation']
        # Only a necessary screen. Even a pass cannot populate the production registry.
        values['screen'] = (train['n'] >= 150 and val['n'] >= 80 and val['q'] <= .1
                            and train['roi'] > 0 and val['roi'] > 0 and val['leagues'] >= 3
                            and val['positive']/val['leagues'] >= .6 and
                            val['ci'] is not None and val['ci'][0] > 0)
    return report
