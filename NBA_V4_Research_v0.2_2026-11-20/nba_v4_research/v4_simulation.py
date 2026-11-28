"""Coherent all-leg Monte Carlo mixture of fixed V2/V3 score models.

Same game shares one score pair. Global model selection and parameter draws
are shared across fixtures, preserving some cross-game model uncertainty.
These are exploratory probabilities, not validated betting estimates.
"""
from __future__ import annotations
import numpy as np


def simulate(models, legs:list[dict], n:int=18000, seed:int=20261120, shifts:dict|None=None):
    if not 100<=n<=200000:
        raise ValueError('n must be between 100 and 200000')
    # Imports reside in v4_engine; delay to prevent circular import.
    import v4_engine as eng
    rng=np.random.default_rng(seed)
    ids=rng.integers(0,2,size=n)
    sel2=np.flatnonzero(ids==0);sel3=np.flatnonzero(ids==1)
    beta2,cov2=models['v2']; fit3=models['v3']
    draws2=rng.multivariate_normal(beta2,cov2,size=len(sel2),method='cholesky')
    draws3=rng.multivariate_normal(fit3['coef'],fit3['cov'],size=len(sel3),method='cholesky')
    # Fixture identities include tipoff: games on separate dates cannot be merged.
    keys=list(dict.fromkeys((leg['away'],leg['home'],leg.get('tipoff_et','')) for leg in legs))
    results={}
    for away,home,tipoff in keys:
        s=np.zeros((n,2),dtype=float)
        X2=np.stack([eng.v2.score_x(away,home,False),eng.v2.score_x(home,away,True)])
        last=fit3['last']
        # Rest is unused by chosen V3 config, included for correctness if that changes.
        from datetime import datetime
        gameday=datetime.fromisoformat(tipoff).date() if tipoff else fit3['asof']
        a=away in last and (gameday-last[away]).days==1
        h=home in last and (gameday-last[home]).days==1
        make=fit3['make_x']
        X3=np.stack([make(away,home,False,a,h),make(home,away,True,h,a)])
        if len(sel2):s[sel2]=draws2@X2.T
        if len(sel3):s[sel3]=draws3@X3.T
        z=rng.standard_normal((n,2))
        rho=np.where(ids==0,eng.V2_RHO,eng.V3_RHO)
        z[:,1]=rho*z[:,0]+np.sqrt(1-rho*rho)*z[:,1]
        scale=np.sqrt(6/rng.chisquare(8,size=n))
        sd=np.where(ids==0,13.0,eng.V3_SD)
        s+=z*scale[:,None]*sd[:,None]
        if shifts:
            change=shifts.get((away,home,tipoff))
            if change:
                s[:,0]=s[:,0]*change['pace_multiplier'][away]+change['points_delta'][away]
                s[:,1]=s[:,1]*change['pace_multiplier'][home]+change['points_delta'][home]
        final=np.maximum(np.rint(s),0).astype(int)
        # League games have a winner; approximate unresolved simulated ties with
        # one overtime period (a conservative heuristic, NOT fitted to OT data).
        ties=final[:,0]==final[:,1]
        if ties.any():
            k=int(ties.sum())
            overtime=rng.integers(5,13,size=(k,2))
            final[ties]+=overtime
            still_tied=final[:,0]==final[:,1]
            if still_tied.any():
                final[np.flatnonzero(still_tied), rng.integers(0,2,size=int(still_tied.sum()))] += 1
        results[(away,home,tipoff)]=final
    outcomes=[]
    for leg in legs:
        scores=results[(leg['away'],leg['home'],leg.get('tipoff_et',''))]
        a,h=scores[:,0],scores[:,1]; typ=leg['type'];line=leg.get('line')
        if typ=='away_win':hit=a>h
        elif typ=='home_win':hit=h>a
        elif typ=='total_over':hit=a+h>line
        elif typ=='total_under':hit=a+h<line
        elif typ=='away_points_over':hit=a>line
        elif typ=='away_points_under':hit=a<line
        elif typ=='home_points_over':hit=h>line
        elif typ=='home_points_under':hit=h<line
        else:raise ValueError('Unsupported market '+str(typ))
        outcomes.append(hit)
    joint=np.logical_and.reduce(outcomes)
    def summarize(a):
        p=float(a.mean()); se=float(np.sqrt(p*(1-p)/n))
        return {'p':round(p,5),'mc_se':round(se,5),
                'mc_95_interval_only':[round(max(0,p-1.96*se),5),round(min(1,p+1.96*se),5)]}
    return {'n':n,'seed':seed,'per_leg':[summarize(a) for a in outcomes],
            'joint':summarize(joint),'unique_games':len(keys),
            'limitations':['Exploratory mixture probabilities, NOT calibrated expected returns',
                          'MC interval excludes model/data and feature uncertainty',
                          'Simulated ties use a simple, uncalibrated overtime approximation',
                          'Unverified feature scenarios cannot establish a causal effect']}
