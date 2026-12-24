"""Reproduce the OU-P2 design fit. Print only. Never executed by Pages or a scan."""
from collections import defaultdict
from pathlib import Path
import json
from odds_scanner.ou_market_rules import features, valid, decisions, identity, utc
from odds_scanner.ou_market_model import vector
from odds_scanner.ou_market_report import _rows, SNAPSHOTS, scorebook, exact_score, result


def solve(matrix, target):
    # Normal equations + fixed ridge are strictly positive definite.
    a = [row[:] + [b] for row,b in zip(matrix,target,strict=True)]
    for i, row in enumerate(a):
        pivot = row[i]
        assert pivot > 0
        row[:] = [x/pivot for x in row]
        for j, other in enumerate(a):
            if j != i:
                other[:] = [v-other[i]*w for v,w in zip(other,row,strict=True)]
    return [round(row[-1],12) for row in a]


def train(root=Path('.')):
    rows = [r for r in _rows(root/SNAPSHOTS) if valid(r) and r['football_day']<'2026-11-01']
    prior, identities, y, x, groups = {}, defaultdict(set), [], [], defaultdict(list)
    scores = scorebook(root)
    for r in sorted(rows,key=lambda v:utc(v['observed_at'])):
        prior.setdefault(r['fixture_id'],r)
        identities[r['fixture_id']].add(identity(r))
    for r,_,_,_ in decisions(rows):
        fid = r['fixture_id']
        ft = exact_score(r, scores)
        if not ft or len(identities[fid]) != 1:
            continue
        a,b = features(prior[fid]),features(r)
        kind = result(ft,r['ou'],'O')[0]
        won, resolved = {'FULL_WIN':(1,1),'HALF_WIN':(.5,.5),'PUSH':(0,0),
                         'HALF_LOSS':(0,.5),'FULL_LOSS':(0,1)}[kind]
        groups[format(b['line'],'g')].append((1-resolved,kind=='HALF_WIN',kind=='HALF_LOSS'))
        y.append(won-resolved*b['share'])
        x.append((vector(a,b),resolved))
    size = len(x[0][0])
    matrix = [[sum(v[i]*v[j]*weight for v,weight in x) + 500*(i==j)
               for i in range(size)] for j in range(size)]
    target = [sum(v[i]*res for (v,_),res in zip(x,y,strict=True)) for i in range(size)]
    return dict(cutoff='2026-11-01', n=len(x), weights=solve(matrix,target),
                lines={k:[len(v),*[round(sum(col)/len(v),10) for col in zip(*v)]]
                       for k,v in sorted(groups.items())})


if __name__ == '__main__':
    print('# Offline design fit only. See scripts/fit_ou_market.py')
    print('MODEL = '+json.dumps(train(),indent=4))
