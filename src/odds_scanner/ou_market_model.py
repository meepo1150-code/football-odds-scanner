"""Pre-registered OU-P2. Coefficients fit offline once on the design period.
The de-vig price is the base *stake share*, not the probability of any win.
No result file can be accessed by inference.
"""
from .ou_market_frozen import MODEL


def vector(a, b):
    """Fixed scale, winsorized exposures. Do not compare prices across lines."""
    same_line = a['line'] == b['line']
    same_side = a['side'] == b['side'] != 0
    quarter = int(b['line']*4) % 4
    x = [1., (b['share']-.5)*40, (b['line']-2.75)*2, abs(b['ah'])-.5,
         (b['draw']-.25)*20, (b['fav']-.50)*5, b['side'], (b['margin']-.035)*60,
         (b['draw']-a['draw'])*100,
         (b['share']-a['share'])*50 if same_line else 0,
         (b['line']-a['line'])*4,
         (b['fav']-a['fav'])*40 if same_side else 0,
         (abs(b['ah'])-abs(a['ah']))*4 if same_side else 0,
         int(quarter == 0), int(quarter == 1), int(quarter == 3)]
    return [max(-2.,min(2.,v)) for v in x]


def projection(a, b, ou, model=MODEL):
    """Reprice both sides using effective exposure and probability of partial refunds."""
    if not model or model.get('cutoff') != '2026-11-01':
        return {}
    coeff = model['weights']
    line = b['line']
    prior = model['lines'].get(format(line, 'g'))
    if not prior or prior[0] < 150 or not 0 <= b['margin'] <= .045:
        return {}
    delta = sum(x*w for x,w in zip(vector(a,b),coeff,strict=True))
    p = min(1.,max(0.,b['share']+delta))
    _, refund, half_win, half_loss = prior
    exposure = 1 - refund
    result = {}
    for side, share, half, opposite, odds in (
            ('O',p,half_win,half_loss,ou['over_price']),
            ('U',1-p,half_loss,half_win,ou['under_price'])):
        won = exposure * share
        # Missing probability mass or an impossible five-state distribution blocks inference.
        if won < .5*half or exposure-won < .5*opposite:
            return {}
        wr = won + half/2
        profit = (odds-.02)*won - exposure
        if 1.80 <= odds <= 2.20:
            result[side] = {'wr':round(100*wr,3),'ev':round(100*profit,3),
                            'pass': wr >= .52 and profit >= .01}
    return result
