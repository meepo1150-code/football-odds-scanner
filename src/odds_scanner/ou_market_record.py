"""Optional post-scan export. Does not change the scanner, primary JSONL or quota."""
from __future__ import annotations

from datetime import datetime, timezone, timedelta
from pathlib import Path
import json

from .master_schedule_plan import RAW_PATH, items
from .observation_movement import utc
from .ou_market_capture import references, catalog_index
from .ou_market_rules import decisions, receipt, START, in_scope
from .research_v2_pattern_stats import SNAPSHOTS, AUDIT
from .v2_mainline_observer import CATALOG_PATH

OUTPUT = Path('data/normalized/ou_market_observations.jsonl')
STATUS = Path('reports/europe_pinnacle_research_v2_status.json')


def records(path):
    if path.exists():
        with path.open(encoding='utf-8') as handle:
            for line in handle:
                if line.strip():
                    yield json.loads(line)


def key(row):
    return row['fixture_id'], utc(row['observed_at']), utc(row['kickoff'])


def attach(root):
    """Attach by ID + exact response time + kickoff. Fail closed on collisions."""
    lookup = {}
    for item in records(root/OUTPUT):
        at, ko = key(item)[1:]
        logged = utc(item.get('logged_at'))
        if not (at and ko and logged and at <= logged < ko):
            continue
        k = key(item)
        lookup[k] = item if k not in lookup or lookup[k] == item else {}
    return lookup


def record(root=Path('.'), now=None):
    status = json.loads((root/STATUS).read_text())
    began = utc(status.get('collection_started_at'))
    end = utc(status.get('generated_at'))
    clock = now or datetime.now(timezone.utc)
    if (status.get('classification') != 'PINNACLE_RESEARCH_V2' or status.get('bookmaker') != 'pinnacle'
            or not began or not end or not clock-timedelta(minutes=25) <= began <= end <= clock):
        return 0
    day = status['football_day']
    today = [r for r in records(root/SNAPSHOTS) if r.get('football_day') == day]
    batch = {}
    for row in today + [a for a in records(root/AUDIT) if a.get('football_day') == day
                        and a.get('eligibility_status') == 'NOT_MATCH']:
        at, ko = utc(row.get('observed_at')), utc(row.get('kickoff'))
        if (row.get('bookmaker') == 'pinnacle' and at and ko and began <= at <= end
                and clock < ko and in_scope(row)):
            batch[key(row)] = dict(fixture_id=row['fixture_id'], observed_at=row['observed_at'],
                                   kickoff=row['kickoff'], research_only=True)
    if not batch:
        return 0
    if day >= START:
        for r, sides, reason, estimates in decisions(today):
            if key(r) in batch:
                batch[key(r)]['ou_paper'] = receipt(r, sides, reason, estimates)

    cat = catalog_index(json.loads((root / CATALOG_PATH).read_text()))
    for response in records(root/RAW_PATH):
        at = utc(response.get('observed_at'))
        if (response.get('provider') != 'oddspapi' or response.get('endpoint') != '/odds-by-tournaments'
                or not at or not began <= at <= end):
            continue
        for item in items(response.get('payload')):
            k = (item.get('fixtureId'), at, utc(item.get('startTime')))
            if k in batch:
                refs = references(item, cat, at)
                previous = batch[k].get('market_refs',refs)
                batch[k]['market_refs'] = refs if previous == refs else {}
    path = root/OUTPUT
    existing = {key(row) for row in records(path)}
    stamp = now or datetime.now(timezone.utc)
    new = [dict(row, logged_at=stamp.isoformat()) for k,row in batch.items() if k not in existing
           and stamp < k[2] and (row.get('ou_paper') or row.get('market_refs'))]
    if new:
        # Each runner works on its own checkout; the existing publication step
        # merges exact JSONL lines with current main after the scan.
        encoded = ''.join(json.dumps(r,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n'
                          for r in new)
        pending = path.with_suffix('.pending')
        pending.write_text((path.read_text() if path.exists() else '')+encoded, encoding='utf8')
        pending.replace(path)
    return len(new)


if __name__ == '__main__':
    print('Post-scan reference records:',record())
