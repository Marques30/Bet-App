"""NBA v3: leakage-aware research model, not a validated betting signal.

Uses prior-to-game final scores only. Date-level grouping prevents same-date result leakage.
Tuning: <= 2026-11-10 ET. Later 37 games: chronological audit period.
Not for automated gambling. No injuries unless entered manually as pregame metadata.
"""
from __future__ import annotations
import csv, json, hashlib
from dataclasses import dataclass
from pathlib import Path
from datetime import date
import numpy as np
from scipy.stats import t as student_t

ROOT=Path(__file__).resolve().parent
DATA=ROOT/'games_2026_27_through_nov15.csv'
CUTOFF=date.fromisoformat('2026-11-10')
TEAM_LINES=(105.5,115.5,125.5,135.5)
TOTAL_LINES=(215.5,235.5,255.5)
NU=8
MIN_TRAIN=55

@dataclass(frozen=True)
class Game:
    date:date
    away:str
    away_pts:int
    home:str
    home_pts:int

@dataclass(frozen=True)
class Config:
    name:str
    half_life:float
    team_prior_sd:float
    use_rest:bool

CONFIGS=(
    Config('original_like',20,8,False),
    Config('steady',45,7,False),
    Config('steady_with_rest',45,7,True),
    Config('fast_with_rest',18,10,True),
    Config('conservative_rest',70,5,True),
)

def load_games(path=DATA):
    with Path(path).open() as f:
        g=[Game(date.fromisoformat(r['date']),r['away'],int(r['away_pts']),r['home'],int(r['home_pts'])) for r in csv.DictReader(f)]
    g.sort(key=lambda x:(x.date,x.away,x.home))
    assert len(g)>=197, 'at least 197 original historical games required'
    assert len({(x.date,x.away,x.home) for x in g})==len(g), 'duplicate game'
    assert max(x.date for x in g)>=date(2026,11,15), 'original source history missing'
    assert len({x.away for x in g}|{x.home for x in g})==30
    return g

def rest_lookup(games):
    """Return last completed game for each team. Never use same-day game scores."""
    last={}
    for dt in sorted({g.date for g in games}):
        for g in [x for x in games if x.date==dt]:
            assert g.away!=g.home
        for g in [x for x in games if x.date==dt]:
            last[g.away]=dt;last[g.home]=dt
    return last

def game_design(games,teams,conf):
    index={t:i for i,t in enumerate(teams)}
    n=2+len(teams)*2+(2 if conf.use_rest else 0)
    dates=sorted({g.date for g in games})
    last={}; xs=[];y=[];ds=[]
    def row(team,opp,at_home,team_b2b,opp_b2b):
        x=np.zeros(n)
        x[0]=1;x[1]=1 if at_home else -1
        x[2+index[team]]=1;x[2+len(teams)+index[opp]]=1
        if conf.use_rest:x[-2]=float(team_b2b);x[-1]=float(opp_b2b)
        return x
    for d in dates:
        today=[g for g in games if g.date==d]
        for g in today:
            a=(g.away in last and (d-last[g.away]).days==1)
            h=(g.home in last and (d-last[g.home]).days==1)
            xs.extend([row(g.away,g.home,False,a,h),row(g.home,g.away,True,h,a)])
            y.extend([g.away_pts,g.home_pts]);ds.extend([d,d])
        for g in today:
            last[g.away]=d;last[g.home]=d
    return np.asarray(xs),np.asarray(y,dtype=float),ds,last,row

def fit(games,teams,conf,asof):
    assert games and max(g.date for g in games)<asof, 'future-result leakage'
    X,y,ds,last,make_x=game_design(games,teams,conf)
    n=X.shape[1]
    prior=np.zeros(n)
    prior[0]=float(np.clip(np.mean(y),107,121)) # computed on earlier games only
    prior[1]=1.25
    sds=np.concatenate([[7.0,2.5],np.full(2*len(teams),conf.team_prior_sd),np.full(n-(2+2*len(teams)),2.5)])
    weights=np.array([np.exp(-np.log(2)*(asof-d).days/conf.half_life) for d in ds])
    prec=np.diag(1/(sds*sds)) + (X.T*weights)@X/(13.0**2)
    rhs=prior/(sds*sds) + X.T@(weights*y)/(13.0**2)
    cov=np.linalg.inv(prec)
    coef=cov@rhs
    return dict(coef=coef,cov=cov,make_x=make_x,last=last,conf=conf,teams=teams,asof=asof)

def score_projection(model,away,home,gamedate):
    assert away in model['teams'] and home in model['teams'] and away!=home
    last=model['last']
    a_b2b=away in last and (gamedate-last[away]).days==1
    h_b2b=home in last and (gamedate-last[home]).days==1
    maker=model['make_x']
    X=np.stack([maker(away,home,False,a_b2b,h_b2b), maker(home,away,True,h_b2b,a_b2b)])
    mu=X@model['coef']
    latent=X@model['cov']@X.T
    return mu,latent,{'away_b2b':bool(a_b2b),'home_b2b':bool(h_b2b)}

def t_cdf(threshold,mean,variance):
    """Moment-matched Student-t CDF with scale corrected for t variance."""
    scale=np.sqrt(max(float(variance),1e-8)*(NU-2)/NU)
    return float(np.clip(student_t.cdf((float(threshold)-float(mean))/scale,df=NU),.000001,.999999))

def event_probs(mu,latent,sd=13.0,rho=0.12):
    R=np.array([[1,rho],[rho,1]],float)*sd*sd
    V=latent+R
    wd=np.array([-1.,1.]); sm=np.array([1.,1.])
    difmean=wd@mu; diffvar=wd@V@wd
    totalmean=sm@mu; totalvar=sm@V@sm
    p_home=1-t_cdf(0.5,difmean,diffvar)  # home win by integer >=1
    return {
        'home_win':float(p_home),
        'away_win':float(1-p_home),
        'team_away_under_126_5':t_cdf(126.5,mu[0],V[0,0]),
        'team_home_under_126_5':t_cdf(126.5,mu[1],V[1,1]),
        'game_total_under_244_5':t_cdf(244.5,totalmean,totalvar),
        'team_grid':{str(v):[t_cdf(v,mu[j],V[j,j]) for j in (0,1)] for v in TEAM_LINES},
        'total_grid':{str(v):t_cdf(v,totalmean,totalvar) for v in TOTAL_LINES},
        'mean_away':float(mu[0]),'mean_home':float(mu[1]),
        'sd_away':float(np.sqrt(V[0,0])),'sd_home':float(np.sqrt(V[1,1])),
        'mean_total':float(totalmean),
        'p_away_wins_by_1_to_28':max(0.,t_cdf(28.5,-difmean,diffvar)-t_cdf(.5,-difmean,diffvar)),
    }

def naive_projection(train):
    # Rolling league average, shrunk toward 113 points (not team-specific)
    n=len(train)
    ma=(sum(g.away_pts for g in train)+40*112.5)/(n+40)
    mh=(sum(g.home_pts for g in train)+40*115.0)/(n+40)
    return np.array([ma,mh],float),np.zeros((2,2),float)

def score_record(g,p,q,stage):
    y_w=float(g.home_pts>g.away_pts)
    ys=np.array([float(g.away_pts),float(g.home_pts)])
    events=[('home_win',y_w,p['home_win'],q['home_win'])]
    for t in TEAM_LINES:
        for j in range(2):
            events.append(('team',float(ys[j]<t),p['team_grid'][str(t)][j],q['team_grid'][str(t)][j]))
    for t in TOTAL_LINES:
        events.append(('total',float(ys.sum()<t),p['total_grid'][str(t)],q['total_grid'][str(t)]))
    out=[]
    for typ,y,pm,pb in events:
        out.append(dict(stage=stage,date=g.date.isoformat(),away=g.away,home=g.home,
                market=typ,outcome=int(y),p_model=float(pm),p_baseline=float(pb)))
    return out

def tune_metric(rows):
    by={typ:[r for r in rows if r['market']==typ] for typ in ('home_win','team','total')}
    return float(sum(np.mean([(r['p_model']-r['outcome'])**2 for r in by[typ]])*w for typ,w in [('home_win',.4),('team',.3),('total',.3)]))

def rolling(games,teams,conf,test_games,sd=13.,rho=0.12,stage='development'):
    records=[];point=[];basepoint=[];scoreerrors=[]; dates=sorted({g.date for g in test_games})
    for dt in dates:
        train=[g for g in games if g.date<dt]
        if len(train)<MIN_TRAIN:continue
        today=[g for g in test_games if g.date==dt]
        model=fit(train,teams,conf,dt)
        bm,blat=naive_projection(train)
        for g in today:
            mu,latent,rest=score_projection(model,g.away,g.home,g.date)
            p=event_probs(mu,latent,sd=sd,rho=rho)
            q=event_probs(bm,blat,sd=sd,rho=rho)
            records+=score_record(g,p,q,stage)
            point.extend([abs(g.away_pts-mu[0]),abs(g.home_pts-mu[1])])
            basepoint.extend([abs(g.away_pts-bm[0]),abs(g.home_pts-bm[1])])
            scoreerrors.append([g.away_pts-mu[0],g.home_pts-mu[1]])
    return records,np.asarray(point),np.asarray(basepoint),np.asarray(scoreerrors)

def metric(rows):
    pm=np.array([r['p_model'] for r in rows]);pb=np.array([r['p_baseline'] for r in rows]);y=np.array([r['outcome'] for r in rows])
    eps=1e-6
    def ll(p):
        p=np.clip(p,eps,1-eps)
        return float(-np.mean(y*np.log(p)+(1-y)*np.log1p(-p)))
    return dict(n=len(y),brier_model=round(float(np.mean((pm-y)**2)),4),
                brier_baseline=round(float(np.mean((pb-y)**2)),4),
                delta_baseline_minus_model=round(float(np.mean((pb-y)**2)-np.mean((pm-y)**2)),4),
                log_loss_model=round(ll(pm),4),log_loss_baseline=round(ll(pb),4),
                observed_rate=round(float(np.mean(y)),3),mean_model_probability=round(float(np.mean(pm)),3))

def summary(records,errors,baseline_errors):
    out={'n_games':len({(r['date'],r['away'],r['home']) for r in records}),
         'n_game_dates':len({r['date'] for r in records}),
         'mae_model_points':round(float(np.mean(errors)),3),
         'mae_baseline_points':round(float(np.mean(baseline_errors)),3),
         'by_market':{typ:metric([r for r in records if r['market']==typ]) for typ in ('home_win','team','total')}}
    return out

def block_bootstrap_delta(records,typ,seed=20261117,rep=3000):
    # Blocks = game dates. With only 5 holdout dates this is highly uncertain.
    rows=[r for r in records if r['market']==typ]
    dd=sorted({r['date'] for r in rows}); rng=np.random.default_rng(seed)
    blocks=[]
    for d in dd:
        b=[r for r in rows if r['date']==d]
        blocks.append(np.array([(r['p_baseline']-r['outcome'])**2-(r['p_model']-r['outcome'])**2 for r in b]))
    vals=[]
    for _ in range(rep):
        picks=rng.integers(0,len(dd),size=len(dd))
        vals.append(float(np.mean(np.concatenate([blocks[i] for i in picks]))))
    return [round(float(x),4) for x in np.percentile(vals,[2.5,97.5])]

def elo_outcomes(games,holdout):
    ratings={t:1500. for g in games for t in (g.away,g.home)}
    outcomes=[]
    test_ids={(g.date,g.away,g.home) for g in holdout}
    for d in sorted({g.date for g in games}):
        day=[g for g in games if g.date==d]
        changed={}
        for g in day:
            ph=1/(1+10**((ratings[g.away]-(ratings[g.home]+65))/400))
            y=int(g.home_pts>g.away_pts)
            if (g.date,g.away,g.home) in test_ids:outcomes.append((ph,y))
            diff=22*(y-ph)
            changed[g.home]=changed.get(g.home,0)+diff
            changed[g.away]=changed.get(g.away,0)-diff
        for t,delta in changed.items():ratings[t]+=delta
    p=np.array([x[0] for x in outcomes]); y=np.array([x[1] for x in outcomes])
    return dict(n=len(y),brier=round(float(np.mean((p-y)**2)),4),log_loss=round(float(np.mean(-y*np.log(p)-(1-y)*np.log1p(-p))),4))

def run():
    games=load_games(); teams=sorted({g.away for g in games}|{g.home for g in games})
    dev=[g for g in games if g.date<=CUTOFF]
    holdout=[g for g in games if g.date>CUTOFF]
    assert (len(dev),len(holdout))==(160,37)
    cv={}; models={}
    for cfg in CONFIGS:
        rows,err,base,raw=rolling(dev,teams,cfg,dev)
        cv[cfg.name]={'objective':round(tune_metric(rows),5),'games':len(raw),
                      'point_mae':round(float(np.mean(err)),3)}
        models[cfg.name]=(rows,err,base,raw)
    selected=min(CONFIGS,key=lambda c:cv[c.name]['objective'])
    dev_rows,dev_err,dev_base,dev_residuals=models[selected.name]
    # Estimate score variance and correlation using only dev period pre-game residuals.
    samplevar=float(np.mean(dev_residuals**2))
    sigma=float(np.sqrt(.75*samplevar+.25*169.))
    corr=float(np.corrcoef(dev_residuals.T)[0,1])
    rho=float(np.clip(.7*corr+.3*.12,-.2,.4))
    # score holdout: frozen selected hyperparameters and residual parameters;
    # update strengths only with games completed BEFORE each date.
    test_rows,test_err,test_base,_=rolling(games,teams,selected,holdout,sd=sigma,rho=rho,stage='holdout')
    full_recs,full_err,full_base,_=rolling(games,teams,selected,games,sd=sigma,rho=rho,stage='all_pregame')
    # Prospective contract snapshotted before game, no prices supplied here.
    grouped={typ:block_bootstrap_delta(test_rows,typ) for typ in ('home_win','team','total')}
    report={
        'version':'3.0.0-research', 'status':'NOT VALIDATED FOR REAL-MONEY PROFITABILITY',
        'asof_data_through':'2026-11-15 ET','data_n_games':len(games),
        'development_games':len(dev),'chronological_audit_games':len(holdout),
        'development_cutoff':str(CUTOFF),'model_candidates_cv':cv,
        'selected_candidate':selected.__dict__,
        'development_only_residual_sd':round(sigma,3),
        'development_only_within_game_residual_corr':round(rho,3),
        'holdout_results':summary(test_rows,test_err,test_base),
        'holdout_elo_benchmark':elo_outcomes(games,holdout),
        'holdout_date_block_bootstrap_95pct_brier_gain_intervals':grouped,
        'development_caveat':'Hyperparameters compared on this season before holdout. Later game results may already have been seen in broader conversation. This is not a pristine preregistered prospective trial.',
        'missing_inputs':['Archived executable Kalshi prices and fees','Verified pre-tipoff injuries and confirmed lineups','2025-26 and earlier scores for independent-season evaluation','Possessions-based pace features','True prospective holdout beyond current date'],
    }
    # Write game-level event forecast data (one row per event; no line prices)
    with (ROOT/'audit_probabilities.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(test_rows[0]));w.writeheader();w.writerows(test_rows)
    with (ROOT/'report_v3.json').open('w') as f:json.dump(report,f,indent=2)
    # Save trained parameters on all 197 games separately from validation artifacts.
    model=fit(games,teams,selected,date(2026,11,17))
    np.savez(ROOT/'trained_2026_11_15.npz',coef=model['coef'],cov=model['cov'],teams=np.array(teams),
             sigma=np.array(sigma),rho=np.array(rho),half_life=np.array(selected.half_life),
             team_prior_sd=np.array(selected.team_prior_sd),use_rest=np.array(selected.use_rest))
    print(json.dumps(report,indent=2))
    return report

if __name__=='__main__':run()
