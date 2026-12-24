"""No network or system clock. Exercise both replay and forward lock semantics."""
import copy
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from odds_scanner.ou_market_capture import catalog_index, references
from odds_scanner.ou_market_metrics import blocks, result, summarize, research
from odds_scanner.ou_market_report import build, OUTCOMES, SNAPSHOTS, BASE
from odds_scanner.ou_market_rules import decisions, PRIMARY, utc, valid
from odds_scanner.ou_market_record import record, OUTPUT, STATUS, CATALOG_PATH, RAW_PATH, AUDIT
from odds_scanner.real_ou_statistics import aggregate_real_ou, real_ou_outcome
from test_v2_mainline_observer import _catalog, _fixture


def example(fid='x'):
    # Two quoted rounds of a real observed structure, moved into a synthetic future day.
    common = dict(fixture_id=fid, home='H', away='A', league='L', country='Italy',
                  bookmaker='pinnacle', source_semantics='CURRENT_ODDSPAPI_MAINLINE_TRUE_OBSERVED',
                  mainline_verified=True, football_day='2026-12-27', kickoff='2026-12-27T14:00:00Z')
    first = dict(common, observed_at='2026-12-27T08:00:46Z',
                 one_x_two=dict(home=1.476, draw=4.51, away=7.55),
                 ah=dict(home_line=-1.25, away_line=1.25, home_price=2.16, away_price=1.8),
                 ou=dict(line=2.75, over_price=2.03, under_price=1.877))
    next_quote = dict(common, observed_at='2026-12-27T11:01:08Z',
                      one_x_two=dict(home=1.476, draw=4.49, away=7.63),
                      ah=dict(home_line=-1., away_line=1., home_price=1.826, away_price=2.12),
                      ou=dict(line=2.75, over_price=2.09, under_price=1.833))
    return [first, next_quote]


def test_optional_capture_never_repairs_or_mutates_a_quote():
    f = _fixture(ou_main=False)
    b = f['bookmakerOdds']['pinnacle'] = f['bookmakerOdds'].pop('bet365')
    cat = catalog_index(_catalog())
    before = copy.deepcopy(f)
    at = utc('2026-09-10T07:00:00Z')
    extra = references(f,cat,at)
    assert f == before
    assert extra['ou'][0]['prices'] == [1.96,1.90]
    assert not extra['ou'][0]['main']
    assert extra['ou'][0]['feed_ms'] == [None,None]  # later clock
    assert extra['ft'][0]['prices'] == [2.2,3.4,3.5]
    assert references(f,cat,utc(f['startTime'])) == {}
    cat['999'] = cat['301']
    b['markets']['999'] = b['markets']['301']
    assert 'ou' not in references(f,cat,at)
    del b['markets']['999']
    b['markets']['301']['outcomes']['302']['players']['0']['active'] = False
    assert 'ou' not in references(f,cat,at)
    b['suspended'] = True
    assert references(f,cat,at) == {}


@pytest.mark.parametrize('bad',[
    {'observed_at':'2026-12-27T14:00:00Z'}, {'observed_at':'2026-12-27T13:00:00'},
    {'provider':'other'}, {'mainline_verified':False}, {'historical_provenance':{'source':'recovered'}},
    {'source_semantics':'HISTORICAL'}, {'ou':{'line':2.74,'over_price':2.,'under_price':2.}},
    {'ou':{'line':2.75,'over_price':2.,'under_price':None}},
    {'one_x_two':{'home':1.5,'draw':True,'away':6.}}])
def test_only_direct_verified_pre_match(bad):
    first, entry = example()
    assert not valid({**entry,**bad})
    assert not list(decisions([first,{**entry,**bad}]))


def test_first_eligible_is_immutable_no_future_or_scores():
    a, b = example()
    out = list(decisions([a,b]))
    assert out[0][1][PRIMARY] == 'O'
    assert list(decisions([b,a,b])) == out
    later = dict(b,observed_at='2026-12-27T13:00:00Z',ou=a['ou'],ft_home_goals=5)
    assert list(decisions([later,a,b])) == out
    assert not list(decisions([a,b,dict(b,ou=a['ou'])]))
    assert not list(decisions([a,dict(b,home='different')]))
    assert not list(decisions([a,dict(b,observed_at='2026-12-27T13:30:01Z')]))
    assert len(list(decisions([a,dict(b,observed_at='2026-12-27T13:30:00Z')]))) == 1


def setup_batch(root, data):
    (root/BASE).mkdir(parents=True,exist_ok=True)
    (root/STATUS).parent.mkdir(exist_ok=True)
    (root/STATUS).write_text(json.dumps(dict(classification='PINNACLE_RESEARCH_V2',bookmaker='pinnacle',
        football_day='2026-12-27',collection_started_at='2026-12-27T11:00:00Z',
        generated_at='2026-12-27T11:02:00Z')))
    (root/CATALOG_PATH).write_text(json.dumps(_catalog()))
    (root/SNAPSHOTS).write_text(''.join(json.dumps(r)+'\n' for r in data))


def test_daily_cap_and_no_retroactive_receipt(tmp_path):
    data = [row for i in range(7) for row in example(str(i))]
    setup_batch(tmp_path, data)
    before=(tmp_path/SNAPSHOTS).read_bytes()
    now=utc('2026-12-27T11:03:00Z')
    assert record(tmp_path,now)==7
    receipts=[json.loads(line)['ou_paper'] for line in (tmp_path/OUTPUT).read_text().splitlines()]
    assert sum(bool(r.get('side')) for r in receipts)==5
    assert receipts[-1]['reason']=='limit'
    assert record(tmp_path,now)==0
    assert record(tmp_path,utc('2026-12-27T14:05:00Z'))==0
    assert (tmp_path/SNAPSHOTS).read_bytes()==before


def test_rejected_primary_preserves_only_exact_available_markets(tmp_path):
    setup_batch(tmp_path,[])
    _,entry=example()
    f=_fixture()
    f.update(fixtureId=entry['fixture_id'],startTime=entry['kickoff'])
    book=f['bookmakerOdds']['pinnacle']=f['bookmakerOdds'].pop('bet365')
    del book['markets']['101']
    book['secret']='not persisted'
    (tmp_path/RAW_PATH).write_text(json.dumps(dict(provider='oddspapi',endpoint='/odds-by-tournaments',
        payload=[f],observed_at=entry['observed_at'])))
    (tmp_path/AUDIT).write_text(json.dumps(dict(entry,eligibility_status='NOT_MATCH')))
    assert record(tmp_path,utc('2026-12-27T11:03:00Z'))==1
    raw=(tmp_path/OUTPUT).read_text()
    assert 'secret' not in raw
    assert set(json.loads(raw)['market_refs'])=={'ou','ah'}
    assert 'ou_paper' not in raw


def test_forward_requires_matching_prematch_receipt_and_exact_ft(tmp_path):
    data=example()
    folder=tmp_path/BASE
    folder.mkdir(parents=True)
    conflict=folder/'oddspapi_finished_results.conflicts.jsonl'
    conflict.write_text('')
    ft=dict(data[-1],result_source_fixture_id='x',result_join='EXACT_FIXTURE_ID_ONLY',
            ft_home_goals=2,ft_away_goals=1)
    (tmp_path/OUTCOMES).write_text(json.dumps(ft))
    def rebuild():
        (tmp_path/SNAPSHOTS).write_text(''.join(json.dumps(r)+'\n' for r in data))
        return build(tmp_path)
    assert rebuild()['ledger']==[]
    setup_batch(tmp_path,data)
    assert record(tmp_path,utc('2026-12-27T11:03:00Z'))==1
    index = rebuild()
    assert index['ledger'][0]['result']==('HALF_WIN',.545)
    assert index['ledger'][0]['locked']
    assert index['production_allowed'] is False
    assert index['diagnostics']['late']['n']==0
    assert index['diagnostics']['forward']['n']==1
    conflict.write_text('{"fixture_id":"x"}')
    assert rebuild()['diagnostics']['forward']['missing']==1
    conflict.write_text('')
    (tmp_path/OUTCOMES).write_text(json.dumps(dict(ft,home='other')))
    assert rebuild()['ledger'][0]['result'] is None
    row=json.loads((tmp_path/OUTPUT).read_text())
    row['ou_paper']['price']=9
    (tmp_path/OUTPUT).write_text(json.dumps(row))
    assert not rebuild()['ledger']


def test_asian_quarter_lines_and_push_not_subtracted_from_under():
    _,r=example()
    assert result([2,1],r['ou'],'U')==('HALF_LOSS',-.5)
    other=dict(r,ou=dict(r['ou'],line=3))
    items=[{'fixture_id':str(i), 'ft_home_goals':h,'ft_away_goals':0,
            **real_ou_outcome(other,h,0)} for i,h in enumerate([4,3,2])]
    out=aggregate_real_ou(items)
    for key in ('real_ou_combo_by_ah_line_and_ou_line','real_ou_paired_by_line_over_price_bucket'):
        row=out[key][0]
        assert row['under_win_pct']==row['over_win_pct']==row['push_pct']==33.33
        assert row['under_roi_pct']==-5.57


def test_blocks_and_missing_bets():
    data=[dict(at='a',day='d',league='l',id=str(i),rule='model',result=r)
          for i,r in enumerate([('FULL_WIN',.9),('PUSH',0),None,('HALF_LOSS',-.5)])]
    s=summarize(data)
    assert s['n']==3 and s['missing']==1 and s['roi']==13.33 and s['wr']==33.33
    assert s['ci'] is None
    blocks_by_day={k:(1 if k%2 else -1,1) for k in range(8)}
    assert blocks(blocks_by_day)==blocks(blocks_by_day)
    assert not any(r['screen'] for r in research([]).values())


def test_new_ui_script_and_under_filter():
    node=shutil.which('node')
    if not node:
        pytest.skip('Node unavailable')
    subprocess.run([node,'--check','apps/dashboard/markets.js'],check=True)
    script=Path('apps/dashboard/index.html').read_text().split('<script>',1)[1].split('</script>',1)[0].rsplit('load();',1)[0]
    check="""
const assert=require('assert');
scopeReceipt={excluded_fixture_reasons:{},untrusted_observations:[]};
const s={fixture_id:'x',provider:'oddspapi',bookmaker:'pinnacle',favorite_side:'H',source_semantics:'CURRENT_ODDSPAPI_MAINLINE_TRUE_OBSERVED',observed_at:'2026-10-13T08:00:00Z',kickoff:'2026-10-13T12:00:00Z',ah:{selected_side_line:-.75,selected_side_price:1.95},ou:{line:3,over_price:2.01,under_price:1.85}};
const pair={n:225,over_price_bucket:'2.00-2.09',ou_line:'3',over_win_pct:32.44,under_win_pct:46.67,push_pct:20.89};
const stats={real_ou_paired_by_line_over_price_bucket:[pair],real_ou_combo_by_ah_line_and_ou_line:[{...pair,ah_line:'-0.75',market_side:'HOME_FAVORITE'}]};
totalSide='U';
assert(wrFilterMatches([s],stats,['S2','S3'],46,47,20,'LATEST'));
assert(!wrFilterMatches([s],stats,['S2','S3'],65,100,20,'ANY'));
const next={...s,observed_at:'2026-10-13T09:00:00Z',ou:{...s.ou,under_price:1.9}};
assert.deepEqual(ouTransitionKinds(s,next),['UNDER_PRICE_CHANGE']);
"""
    subprocess.run([node,'-e',script+check],check=True)
