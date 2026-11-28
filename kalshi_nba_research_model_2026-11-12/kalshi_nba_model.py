"""Reproducible exploratory NBA score model, pre-Nov 11 2026 slate.

Input: 160 final scores through Nov 10, 2026, manually transcribed from
https://basketball.topical.live/games/ (source's season scoreboard).

Model: regularized Bayesian linear team offense + defense + home-court effects,
recency-weighted data, correlated heavy-tailed scores, prequential validation.

No archived Kalshi quotes; cannot backtest net gambling profitability.
Not a validated production forecasting model or betting recommendation.
"""
from pathlib import Path
import re, csv, json
from datetime import datetime, timedelta
import numpy as np
from scipy.stats import norm, t as student_t

ROOT = Path(__file__).parent
RNG = np.random.default_rng(20261112)
SOURCE = 'https://basketball.topical.live/games/'
RAW = ROOT / 'season_scores_raw.txt'
DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
SCORE_RE = re.compile(r'^(.+?) (\d+), (.+?) (\d+)$')

def load_games():
    games=[]; date=None
    for ln in RAW.read_text().splitlines():
        if DATE_RE.fullmatch(ln):
            date=datetime.fromisoformat(ln)
            continue
        m=SCORE_RE.fullmatch(ln)
        if not m:
            raise ValueError('Invalid row: '+ln)
        away,sa,home,sh=m.groups()
        games.append(dict(date=date, away=away, away_pts=int(sa),home=home,home_pts=int(sh)))
    games.sort(key=lambda g:g['date'])
    assert len(games)==160,len(games)
    return games

G=load_games()
TEAM_NAMES=sorted({g['away'] for g in G}|{g['home'] for g in G})
assert len(TEAM_NAMES)==30,TEAM_NAMES
T={name:i for i,name in enumerate(TEAM_NAMES)}
K=2+2*len(TEAM_NAMES) # intercept, + home court, offense, defense

# Each score is modeled with offense team and defense of opponent.
# x_home=+1 means approximately +1.5 ppg for home; away=-1.
# Prior SDs favor modest team effects: league average offense/defense ~ 0.
prior_mu=np.zeros(K); prior_mu[0]=113.0; prior_mu[1]=1.5
prior_sd=np.concatenate([[6.0,2.0], np.full(2*len(TEAM_NAMES),8.0)])
noise_sd=13.0
halflife_days=20.0


def score_x(team, opponent, at_home):
    x=np.zeros(K)
    x[0]=1.0
    x[1]=1.0 if at_home else -1.0
    x[2+T[team]]=1.0
    x[2+len(TEAM_NAMES)+T[opponent]]=1.0
    return x


def fit(games, asof):
    X=[]; y=[]; w=[]
    for g in games:
        age=(asof-g['date']).days
        weight=np.exp(-np.log(2)*age/halflife_days)
        X.append(score_x(g['away'],g['home'],False)); y.append(g['away_pts']); w.append(weight)
        X.append(score_x(g['home'],g['away'],True)); y.append(g['home_pts']); w.append(weight)
    X=np.array(X); y=np.array(y); w=np.array(w)
    prec=np.diag(1/prior_sd**2) + (X.T*w)@X/noise_sd**2
    right=prior_mu/prior_sd**2 + X.T@(w*y)/noise_sd**2
    cov=np.linalg.inv(prec)
    mean=cov@right
    return mean,cov


def pred_score(params,away,home):
    return np.array([score_x(away,home,False)@params, score_x(home,away,True)@params])

# Prequential validation strictly before each test date, no future-score leakage.
# Use fixed scoring noise and correlation; never tuned to same-day results.
def prequential():
    days=sorted({g['date'] for g in G})
    errors=[]; naive_errors=[]; outcomes=[]; win_probs=[]; naive_win_probs=[]; below=[]; below_p=[]; naive_below_p=[]; residual_pairs=[]
    rows=[]
    for dt in days:
        train=[g for g in G if g['date']<dt]
        test=[g for g in G if g['date']==dt]
        if len(train)<55:continue
        mu,cov=fit(train,dt)
        for g in test:
            paway,phome=pred_score(mu,g['away'],g['home'])
            obs=np.array([g['away_pts'],g['home_pts']])
            err=obs-np.array([paway,phome]); errors.extend(err.tolist()); residual_pairs.append(err)
            nai=np.array([111.5,114.5])
            naive_errors.extend((obs-nai).tolist())
            # Win rates use an approximate margin-normal distribution, sigma for score forecasts.
            stdmargin=noise_sd*np.sqrt(2*(1-.20))
            win_probs.append(float(norm.cdf((phome-paway)/stdmargin)))
            naive_win_probs.append(float(norm.cdf((nai[1]-nai[0])/stdmargin)))
            outcomes.append(int(g['home_pts']>g['away_pts']))
            for v,pred,n in [(g['away_pts'],paway,nai[0]),(g['home_pts'],phome,nai[1])]:
                below.append(v<=126)
                below_p.append(float(norm.cdf((126.5-pred)/noise_sd)))
                naive_below_p.append(float(norm.cdf((126.5-n)/noise_sd)))
            rows.append(dict(date=dt.strftime('%Y-%m-%d'),away=g['away'],home=g['home'],observed_away=g['away_pts'],observed_home=g['home_pts'],forecast_away=round(paway,2),forecast_home=round(phome,2),pred_home_win=round(win_probs[-1],4)))
    err=np.array(errors); nen=np.array(naive_errors)
    oe=np.array(outcomes); pp=np.array(win_probs); npred=np.array(naive_win_probs)
    bb=np.array(below,dtype=float); bp=np.array(below_p); nbp=np.array(naive_below_p)
    rp=np.array(residual_pairs)
    rho=float(np.corrcoef(rp.T)[0,1]); rho=np.clip(rho,-0.25,0.40)
    report={
        'rolling_test_games':int(len(outcomes)),
        'rolling_test_team_scores':int(len(errors)),
        'model_score_MAE':round(float(np.mean(np.abs(err))),2),
        'naive_score_MAE':round(float(np.mean(np.abs(nen))),2),
        'model_score_RMSE':round(float(np.sqrt(np.mean(err**2))),2),
        'naive_score_RMSE':round(float(np.sqrt(np.mean(nen**2))),2),
        'model_winner_brier':round(float(np.mean((pp-oe)**2)),4),
        'naive_winner_brier':round(float(np.mean((npred-oe)**2)),4),
        'model_126point_brier':round(float(np.mean((bp-bb)**2)),4),
        'naive_126point_brier':round(float(np.mean((nbp-bb)**2)),4),
        'team_score_residual_corr':round(float(rho),3),
        'historical_true_under126_rate':round(float(np.mean(bb)),3),
    }
    with (ROOT/'walkforward_predictions.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0].keys());writer.writeheader();writer.writerows(rows)
    return report,float(rho)

TARGETS=[('Lakers','Bucks'),('Spurs','Bulls'),('Warriors','Rockets'),('Nuggets','Grizzlies')]

def simulate(mu,cov, rho, n=240000, seed=20261112, shift=None, residual_sd=13., return_batch=False):
    gen=np.random.default_rng(seed)
    draws=gen.multivariate_normal(mu,cov,size=n,method='cholesky')
    events={}; point_means={}
    all_scores={}
    for i,(away,home) in enumerate(TARGETS):
        x1=score_x(away,home,False); x2=score_x(home,away,True)
        m1=draws@x1; m2=draws@x2
        if shift is not None:
            m1+=shift.get(away,0);m2+=shift.get(home,0)
        z=gen.standard_normal((n,2))
        z[:,1]=rho*z[:,0]+np.sqrt(1-rho*rho)*z[:,1]
        # Multivariate Student t(8), normalized to stated per-team standard deviation.
        scale=np.sqrt(6/gen.chisquare(8,size=n))
        scores=np.stack([m1,m2],axis=1)+residual_sd*z*scale[:,None]
        all_scores[(away,home)]=scores
        point_means[f'{away} vs {home}']=dict(away=round(float(np.mean(scores[:,0])),1),home=round(float(np.mean(scores[:,1])),1))
    la=all_scores[('Lakers','Bucks')]
    sa=all_scores[('Spurs','Bulls')]
    hou=all_scores[('Warriors','Rockets')]
    den=all_scores[('Nuggets','Grizzlies')]
    # E.g Lakers at Bucks: LAL away, MIL home, so difference is away-home.
    # NBA game winner should be settled after OT; simulated no separate OT mechanics.
    events['Lakers win']=la[:,0]>la[:,1]
    events['Lakers do not win by 25+']=(la[:,0]-la[:,1])<24.5
    events['Lakers win by 1 to 24']=events['Lakers win'] & events['Lakers do not win by 25+']
    events['Spurs win']=sa[:,0]>sa[:,1]
    events['Rockets score 126 or fewer']=hou[:,1]<126.5
    events['DEN-MEM combined 244 or fewer']=(den[:,0]+den[:,1])<244.5
    combo=events['Lakers win by 1 to 24'] & events['Spurs win'] & events['Rockets score 126 or fewer'] & events['DEN-MEM combined 244 or fewer']
    result={'probabilities':{k:round(float(v.mean()),4) for k,v in events.items()},
            'joint_probability':round(float(combo.mean()),4),
            'joint_mc_successes':int(combo.sum()),
            'n_simulations':n,
            'score_means':point_means,
            'rho':round(float(rho),3),
            'residual_sd':residual_sd}
    return (result,combo) if return_batch else result


def score_history():
    names=['Lakers','Bucks','Spurs','Bulls','Rockets','Warriors','Nuggets','Grizzlies']
    out={}
    for name in names:
        games=[g for g in G if g['home']==name or g['away']==name]
        pts=[]; allowed=[]; wins=[]
        for g in games:
            at_home=g['home']==name
            p=g['home_pts'] if at_home else g['away_pts']
            a=g['away_pts'] if at_home else g['home_pts']
            pts.append(p);allowed.append(a);wins.append(p>a)
        out[name]={'games':len(pts),'ppg':round(np.mean(pts),1),'points_allowed':round(np.mean(allowed),1),'wins':int(np.sum(wins))}
    return out


def main():
    backtest,rho=prequential()
    # If residual correlation is unstable, regularize toward mild shared-game pace effect
    rho_use=.6*rho+.4*.18
    asof=datetime.fromisoformat('2026-11-11')
    mu,cov=fit(G,asof)
    base=simulate(mu,cov,rho_use,n=220000)
    # Sensitivity - defenses/offenses and high score variance should be examined.
    # Adverse scenario: less likely Lakers/Spurs; stronger Rockets and higher DEN/MEM totals.
    # Favourable scenario: reverse point shifts. These are not prediction intervals.
    a=simulate(mu,cov,rho_use,n=90000,seed=330,shift={'Lakers':-4,'Bucks':+3,'Spurs':-4,'Bulls':+3,'Rockets':+5,'Nuggets':+4,'Grizzlies':+4},residual_sd=15.)
    f=simulate(mu,cov,rho_use,n=90000,seed=440,shift={'Lakers':+3,'Bucks':-2,'Spurs':+3,'Bulls':-2,'Rockets':-3,'Nuggets':-3,'Grizzlies':-3},residual_sd=12.)
    stake=2000.; payout=4335.57
    breakeven=stake/payout
    ev=base['joint_probability']*payout-stake
    report={'source':SOURCE,'data_cutoff':'2026-11-10','games_used':len(G),'teams':len(TEAM_NAMES),
            'method':'Recency-weighted Gaussian score model with regularized team offense, opponent defense, home court, posterior coefficient uncertainty, correlated Student-t(8) score noise',
            'priors':{'league_ppg':113.,'home_team_boost_per_score':1.5,'offense_defense_prior_sd':8.,'recency_half_life_days':halflife_days,'scoring_noise_sd':noise_sd},
            'backtest':backtest,'team_stats':score_history(),'main':base,
            'adverse_scenario_joint':a['joint_probability'],'favorable_scenario_joint':f['joint_probability'],
            'payout_illustration':{'stake':stake,'payout':payout,'break_even_probability':round(breakeven,4),'base_expected_profit':round(ev,2),'caveat':'Displayed quote, not confirmed fill; fees not separately established'}}
    (ROOT/'model_report.json').write_text(json.dumps(report,indent=2))
    with (ROOT/'season_scores.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,['date','away','away_pts','home','home_pts']);w.writeheader()
        for g in G:w.writerow({**g,'date':g['date'].strftime('%Y-%m-%d')})
    print(json.dumps(report,indent=2))
if __name__=='__main__':main()
