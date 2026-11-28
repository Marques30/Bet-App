"""NBA V4 research prototype.

Frozen 50:50 mixture of archived V2 and V3 score distributions.
DOES NOT fit player impacts or prove positive EV. Not a real-money signal.
Includes gating for player reports, staleness, and executable prices.
"""
from __future__ import annotations
import csv
import json
import math
import sys
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'legacy_v2'))
sys.path.insert(0, str(ROOT / 'legacy_v3'))
import kalshi_nba_model_margin_26_5 as v2
import model_v3 as v3

DATA = ROOT / 'data/nba_results.csv'
CONFIG_V3 = v3.Config('steady', 45, 7, False)
V2_RHO = 0.198
V3_SD = 12.364
V3_RHO = 0.18
MODELS = ('V2_20_day', 'V3_45_day', 'V4_50_50')


def all_games():
    """Load a growing result history without modifying V3's frozen legacy parser.

    Format is date,away,away_pts,home,home_pts. External-source verification is
    NOT performed: inspect data provenance before importing new scores.
    """
    with DATA.open(newline='') as handle:
        games = [v3.Game(date.fromisoformat(r['date']), r['away'], int(r['away_pts']),
                         r['home'], int(r['home_pts'])) for r in csv.DictReader(handle)]
    games.sort(key=lambda g:(g.date,g.away,g.home))
    if len({(g.date,g.away,g.home) for g in games}) != len(games):
        raise ValueError('Duplicate games in history')
    if any(g.away==g.home or min(g.away_pts,g.home_pts)<0 for g in games):
        raise ValueError('Invalid game in history')
    if len({g.away for g in games}|{g.home for g in games})!=30:
        raise ValueError('Expected all 30 NBA teams before modeling')
    return games


def trained_models(games, asof: date):
    past = [g for g in games if g.date < asof]
    if len(past) < 55:
        raise ValueError('Insufficient prior games (minimum 55).')
    # Exactly the same historical cut for both versions to isolate model changes.
    v2games = [dict(date=datetime.combine(g.date, datetime.min.time()),
                    away=g.away, away_pts=g.away_pts, home=g.home, home_pts=g.home_pts)
               for g in past]
    return {
        'v2': v2.fit(v2games, datetime.combine(asof, datetime.min.time())),
        'v3': v3.fit(past, sorted({g.away for g in games} | {g.home for g in games}), CONFIG_V3, asof),
        'train_n': len(past),
        'last_game_date': max(g.date for g in past),
    }


def distributions(models, away, home, asof):
    # Each distribution has a projected score pair and predictive 2x2 covariance.
    coef2, cov2 = models['v2']
    X = np.vstack([v2.score_x(away, home, False), v2.score_x(home, away, True)])
    mu2 = X @ coef2
    V2 = X @ cov2 @ X.T + (13.0**2) * np.array([[1.0,V2_RHO],[V2_RHO,1.0]])
    mu3, latent3, _ = v3.score_projection(models['v3'], away, home, asof)
    V3 = latent3 + (V3_SD**2)*np.array([[1.0,V3_RHO],[V3_RHO,1.0]])
    return {'V2_20_day': (mu2,V2), 'V3_45_day': (mu3,V3)}


def model_leg_probability(mu, V, leg):
    typ = leg['type']
    if typ in ('home_win','away_win'):
        d = np.array([-1.,1.])
        p_home = 1.0 - v3.t_cdf(0.5, d@mu, d@V@d)
        return float(p_home if typ=='home_win' else 1.0-p_home)
    if typ in ('total_over','total_under'):
        d = np.array([1.,1.]); p_under=v3.t_cdf(leg['line'],d@mu,d@V@d)
        return float(1-p_under if typ=='total_over' else p_under)
    if typ in ('away_points_over','away_points_under','home_points_over','home_points_under'):
        i=0 if typ.startswith('away') else 1
        p_under=v3.t_cdf(leg['line'],mu[i],V[i,i])
        return float(1-p_under if typ.endswith('over') else p_under)
    raise ValueError('Unsupported leg type: '+str(typ))


def leg_result(models, asof, leg):
    away,home=leg['away'],leg['home']
    ds=distributions(models,away,home,asof)
    details={}
    for name,(mu,V) in ds.items():
        details[name]={
            'p':model_leg_probability(mu,V,leg),
            'predicted_away':round(float(mu[0]),1),
            'predicted_home':round(float(mu[1]),1),
            'predicted_total':round(float(sum(mu)),1),
        }
    p2,p3=details['V2_20_day']['p'],details['V3_45_day']['p']
    details['V4_50_50']={'p':(p2+p3)/2.0,
                         'model_disagreement_pp':round(100*abs(p2-p3),2),
                         'p_range_not_confidence_interval':[min(p2,p3),max(p2,p3)]}
    return details


def evaluate_pregame_gates(ticket: dict, models: dict, player_snapshot: dict|None = None) -> list[str]:
    """Return every reason this forecast cannot be treated as actionable.

    This research engine never authorizes a wager, even if all fields are filled.
    """
    from v4_features import aware, validate_snapshot
    flags=[]
    asof=date.fromisoformat(ticket['asof_date_et'])
    gap=(asof-models['last_game_date']).days
    if gap>4:
        flags.append(f'STALE_RESULTS: last final score {gap} days earlier')
    if gap<1:
        flags.append('INVALID_SAME_DAY_OR_FUTURE_TRAINING_CUTOFF')
    if not ticket.get('legs'):
        flags.append('EMPTY_TICKET')
    try:
        forecast_at=aware(ticket['forecast_at_et'])
        if forecast_at.date()!=asof:
            flags.append('FORECAST_DATE_MISMATCH')
    except (KeyError,ValueError,TypeError):
        flags.append('MISSING_VALID_FORECAST_TIME')
        forecast_at=None
    for leg in ticket.get('legs',[]):
        if not leg.get('tipoff_et'):
            flags.append(f'MISSING_TIPOFF_TIME: {leg.get("label","unknown")}')
            continue
        try:
            tipoff=aware(leg['tipoff_et'])
            if forecast_at is not None and tipoff<=forecast_at:
                flags.append(f'FORECAST_IS_AFTER_TIPOFF: {leg.get("label","unknown")}')
            if tipoff.date()>asof:
                flags.append(f'FUTURE_DAY_RECHECK_REQUIRED: {leg.get("label","unknown")}')
        except (TypeError,ValueError):
            flags.append(f'INVALID_TIPOFF_TIME: {leg.get("label","unknown")}')
        if leg.get('type') not in ('home_win','away_win','total_over','total_under',
                                   'away_points_over','away_points_under','home_points_over','home_points_under'):
            flags.append('UNSUPPORTED_MARKET_TYPE')
        if leg.get('type') not in ('home_win','away_win'):
            try:
                if float(leg['line'])<0:raise ValueError()
            except (KeyError,TypeError,ValueError):
                flags.append('INVALID_OR_MISSING_THRESHOLD')
    flags.extend(validate_snapshot(player_snapshot,ticket))
    quote=ticket.get('quote')
    if not quote:
        flags.append('MISSING_EXECUTABLE_QUOTE')
    else:
        try:
            cost,payout,fees=(float(quote[k]) for k in ('cost','payout','fees'))
            if cost<=0 or payout<=0 or fees<0:
                raise ValueError()
        except (KeyError,TypeError,ValueError):
            flags.append('INVALID_PRICE_FEE_OR_PAYOUT')
        if not quote.get('executable') or not quote.get('venue') or not quote.get('quote_id'):
            flags.append('UNVERIFIED_EXECUTABLE_QUOTE')
        try:
            when=aware(quote['quoted_at_et'])
            if forecast_at and when>forecast_at:
                flags.append('FUTURE_MARKET_QUOTE')
            if forecast_at and (forecast_at-when).total_seconds()>300:
                flags.append('STALE_MARKET_QUOTE')
        except (KeyError,ValueError,TypeError):
            flags.append('MISSING_VALID_QUOTE_TIMESTAMP')
    flags.append('NO_PROSPECTIVE_CALIBRATION_OR_MARKET_EDGE_PROOF')
    return list(dict.fromkeys(flags))


def research_ticket(ticket:dict, player_snapshot:dict|None=None, n:int=18000, seed:int=20261120):
    """Generate paper-only forecasts, coherent joint simulation, optional scenarios."""
    from v4_simulation import simulate
    from v4_features import validate_snapshot, scenario_shifts
    asof=date.fromisoformat(ticket['asof_date_et'])
    games=all_games();m=trained_models(games,asof)
    out={'version':'V4 research 0.2','asof_date_et':str(asof),
         'training_games':m['train_n'],'last_trained_game':str(m['last_game_date']),
         'status':'PAPER_ONLY_ABSTAIN','player_effects_estimated':False,
         'score_scenario_is_experimental':True,
         'legs':[],'gates':evaluate_pregame_gates(ticket,m,player_snapshot)}
    for leg in ticket['legs']:
        out['legs'].append({'label':leg.get('label',f"{leg['away']} @ {leg['home']}: {leg['type']}"),
                            'forecasts':leg_result(m,asof,leg)})
    quote=ticket.get('quote')
    if quote:
        try:
            c,r,f=(float(quote[k]) for k in ('cost','payout','fees'))
            if r>0:
                out['price_math']={'gross_breakeven_probability':round((c+f)/r,6),
                                   'note':'Illustrative arithmetic only; price not verified, no edge established.'}
        except (ValueError,TypeError,KeyError):pass
    try:
        sim=simulate(m,ticket['legs'],n=n,seed=seed)
        out['joint_model_mixture_simulation']=sim
        for row,p in zip(out['legs'],sim['per_leg']):
            row['coherent_mixture_p']=p['p']
    except (KeyError,ValueError,TypeError) as exc:
        out['gates'].append('JOINT_SIMULATION_FAILED')
        out['simulation_error']=str(exc)
    # Feature scenarios require EVERY team, metric and timestamp to pass checks.
    feature_flags=validate_snapshot(player_snapshot,ticket)
    if not feature_flags:
        keys={(leg['away'],leg['home'],leg.get('tipoff_et','')) for leg in ticket['legs']}
        shifts={k:scenario_shifts(player_snapshot,k[0],k[1]) for k in keys}
        out['sourced_scenario_inputs']={f'{a}@{h} {tm}':v for (a,h,tm),v in shifts.items()}
        out['unvalidated_feature_scenario']=simulate(m,ticket['legs'],n=n,seed=seed,shifts=shifts)
    else:
        out['unvalidated_feature_scenario']='DISABLED: missing or invalid point-in-time sourced feature inputs'
    return out


def actual_outcome(g, leg):
    total=g.away_pts+g.home_pts
    typ=leg['type']; val={'total_over':total,'total_under':total,
      'away_points_over':g.away_pts,'away_points_under':g.away_pts,
      'home_points_over':g.home_pts,'home_points_under':g.home_pts}
    if typ=='home_win':return int(g.home_pts>g.away_pts)
    if typ=='away_win':return int(g.away_pts>g.home_pts)
    if typ.endswith('over'):return int(val[typ]>leg['line'])
    if typ.endswith('under'):return int(val[typ]<leg['line'])
    raise ValueError('unknown market')


def heldout_benchmark(after:date=date(2026,11,10), through:date=date(2026,11,15)):
    games=all_games()
    # Historical holdout was ALREADY INSPECTED. Exploratory audit only.
    holdout=[g for g in games if after<g.date<=through]
    markets=[('home_win',None),('total_over',229.5),('total_under',240.5),
             ('away_points_under',126.5)]
    data={label:{name:[] for name in MODELS} for label,_ in markets}
    for day in sorted({g.date for g in holdout}):
        m=trained_models(games,day)
        for g in [g for g in holdout if g.date==day]:
            for typ,line in markets:
                leg={'away':g.away,'home':g.home,'type':typ}
                if line is not None:leg['line']=line
                probs=leg_result(m,day,leg)
                obs=actual_outcome(g,leg)
                for name in MODELS:data[typ][name].append((probs[name]['p'],obs))
    report={}
    for label,permodel in data.items():
        report[label]={}
        for name,records in permodel.items():
            pp=np.array([p for p,y in records]); y=np.array([y for p,y in records]);
            pc=np.clip(pp,1e-6,1-1e-6)
            log_loss=float(np.mean(-(y*np.log(pc)+(1-y)*np.log1p(-pc))))
            bins=[]
            for lo,hi in ((0,.2),(.2,.4),(.4,.6),(.6,.8),(.8,1.00001)):
                mask=(pp>=lo)&(pp<hi)
                if mask.any():
                    bins.append({'range':[lo,round(min(1.,hi),2)],'n':int(mask.sum()),
                                 'forecast_mean':round(float(pp[mask].mean()),3),
                                 'observed_mean':round(float(y[mask].mean()),3)})
            report[label][name]={'games':len(y),'brier':round(float(np.mean((pp-y)**2)),4),
                                  'log_loss':round(log_loss,4),
                                  'mean_predicted':round(float(pp.mean()),4),
                                  'observed_rate':round(float(y.mean()),4),
                                  'calibration_bins':bins}
    return {'holdout_games':len(holdout),'holdout_dates':len({g.date for g in holdout}),
            'status':'RETROSPECTIVE_ALREADY_SEEN_NOT_PROSPECTIVE',
            'test_start_exclusive':str(after),'test_end_inclusive':str(through),
            'warning':'Retrospective, previously inspected game outcomes; few dates, correlated labels and noisy calibration. Not a real-money signal.',
            'definitions':'All models trained on identical scores strictly earlier than each tested game date. Fixed 50/50 weights not fitted on holdout.',
            'markets':report}


def main():
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--ticket',type=Path)
    p.add_argument('--player-snapshot',type=Path)
    p.add_argument('--benchmark',action='store_true')
    p.add_argument('--recent-audit',action='store_true')
    p.add_argument('--simulations',type=int,default=18000)
    p.add_argument('--seed',type=int,default=20261120)
    args=p.parse_args()
    result=(heldout_benchmark() if args.benchmark else
            heldout_benchmark(date(2026,11,15),date(2026,11,18)) if args.recent_audit else research_ticket(
        json.loads(args.ticket.read_text()) if args.ticket else json.loads((ROOT/'examples/nov17_ticket.json').read_text()),
        json.loads(args.player_snapshot.read_text()) if args.player_snapshot else None,
        n=args.simulations, seed=args.seed))
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
