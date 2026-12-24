"""Optional references from the *same* current Pinnacle response. No transport.

Only public market values are copied. Never choose or repair a main line here.
Per-side change clocks are metadata and are not an observation time.
"""
from __future__ import annotations

from math import isfinite
from .observation_movement import utc

# key, period, ordered outcomes (team 1 is home, AH is home perspective)
MARKETS = {
    'Full Time Result': ('ft', 'fulltime', ('1', 'x', '2')),
    'Asian Handicap': ('ah', 'fulltime', ('1', '2')),
    'Over Under Full Time': ('ou', 'fulltime', ('over', 'under')),
    'Both Teams To Score': ('btts', 'fulltime', ('yes', 'no')),
    'Over Under Team 1': ('home', 'fulltime', ('over', 'under')),
    'Over Under Team 2': ('away', 'fulltime', ('over', 'under')),
    'Over Under First Half': ('ht', 'p1', ('over', 'under')),
    'Asian Handicap First Half': ('ha', 'p1', ('1', '2')),
    'Corners - Over Under Full Time': ('corners', 'fulltime', ('over', 'under')),
    'Bookings - Over Under Full Time': ('cards', 'fulltime', ('over', 'under')),
}


def catalog_index(catalog):
    index = {}
    for item in catalog:
        if not isinstance(item, dict) or item.get('sportId') != 10 or item.get('playerProp'):
            continue
        spec = MARKETS.get(item.get('marketName'))
        if not spec or spec[1] != item.get('period'):
            continue
        key, _, labels = spec
        line = item.get('handicap')
        if type(line) not in (int, float) or not isfinite(line) or line * 4 % 1:
            continue
        if line < 0 and key not in ('ah', 'ha'):
            continue
        names = {str(o['outcomeId']): o['outcomeName'].strip().lower()
                 for o in item.get('outcomes', []) if isinstance(o, dict)
                 and 'outcomeId' in o and isinstance(o.get('outcomeName'), str)}
        if set(names.values()) == set(labels) and len(names) == len(labels):
            code = str(item['marketId'])
            index[code] = (key, line, labels, names) if code not in index else None
    return index


def _clock(value, observed):
    t = utc(value)
    return int(t.timestamp() * 1000) if t and t <= observed else None


def _extract(fixture, catalog, observed):
    book = (fixture.get('bookmakerOdds') or {}).get('pinnacle') or {}
    kickoff = utc(fixture.get('startTime'))
    if (fixture.get('statusId') != 0 or fixture.get('hasOdds') is not True
            or not kickoff or not observed or observed >= kickoff
            or book.get('bookmakerIsActive') is not True or book.get('suspended') is not False):
        return {}
    result, seen = {}, set()
    for code, market in (book.get('markets') or {}).items():
        spec = catalog.get(str(code))
        if not spec or not isinstance(market, dict) or market.get('marketActive') is not True:
            continue
        key, line, labels, names = spec
        outcomes = market.get('outcomes')
        if not isinstance(outcomes, dict) or set(outcomes) != set(names):
            continue
        players = {names[k]: (v.get('players') or {}).get('0') for k, v in outcomes.items()
                   if isinstance(v, dict) and isinstance(v.get('players'), dict)}
        valid = [players.get(label) for label in labels]
        if not all(isinstance(p, dict) and p.get('active') is True and
                   type(p.get('price')) in (float, int) and isfinite(p['price']) and
                   p['price'] > 1 for p in valid):
            continue
        group = result.setdefault(key, {})
        if (key, line) in seen:
            group.pop(line, None)  # a duplicate never resolves to the first price
            continue
        seen.add((key, line))
        group[line] = dict(id=str(code), line=line, prices=[p['price'] for p in valid],
                           main=all(p.get('mainLine') is True for p in valid),
                           book_ms=[_clock(p.get('bookmakerChangedAt'), observed) for p in valid],
                           feed_ms=[_clock(p.get('changedAt'), observed) for p in valid])
    return {key: [lines[i] for i in sorted(lines)] for key, lines in result.items() if lines}


def references(fixture, catalog, observed):
    try:
        return _extract(fixture, catalog, observed)
    except (TypeError, AttributeError, KeyError, ValueError, OverflowError):
        # A malformed optional field must not break the collector's primary contract.
        return {}
