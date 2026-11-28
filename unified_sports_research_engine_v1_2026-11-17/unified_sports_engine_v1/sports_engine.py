"""Multi-sport predictive research, v1.0.

Explicitly abstains when a sport lacks independently validated game histories.
Does NOT connect to Kalshi, place trades, or call this a profitable model.
All market prices are user supplied snapshots with separate source timestamps.
"""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, date, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
from typing import Optional
import csv, json, math, hashlib
import numpy as np
from scipy.stats import norm

ROOT=Path(__file__).resolve().parent
JST=ZoneInfo('Asia/Tokyo')
ET=ZoneInfo('America/New_York')
SPORTS={'NBA','NHL','NFL'}

@dataclass(frozen=True)
class Fixture:
    sport:str
    away:str
    home:str
    tipoff_utc:str
    id:str

    @property
    def tip(self):
        return datetime.fromisoformat(self.tipoff_utc.replace('Z','+00:00'))
    @property
    def date_et(self):
        return self.tip.astimezone(ET).date()
    @property
    def jst(self):
        return self.tip.astimezone(JST).strftime('%Y-%m-%d %H:%M JST')

    @classmethod
    def from_obj(cls, row):
        x=cls(**row)
        assert x.sport in SPORTS
        assert x.away and x.home and x.away!=x.home
        assert x.tip.tzinfo is not None
        return x

@dataclass(frozen=True)
class Game:
    date:date
    away:str
    home:str
    away_pts:int
    home_pts:int


def load_games(path:Path, sport:str)->list[Game]:
    if not path.exists():return []
    with path.open(newline='',encoding='utf-8') as f:
        rows=list(csv.DictReader(f))
    games=[]
    for r in rows:
        g=Game(date.fromisoformat(r['date']),r['away'],r['home'],int(r['away_pts']),int(r['home_pts']))
        if g.away==g.home or min(g.away_pts,g.home_pts)<0:raise ValueError('bad score or same team')
        games.append(g)
    games.sort(key=lambda g:(g.date,g.away,g.home))
    if len({(g.date,g.away,g.home) for g in games})!=len(games):raise ValueError('duplicate games')
    return games


def stable_seed(key:str,seed:int=20261117)->int:
    return int.from_bytes(hashlib.sha256((str(seed)+key).encode()).digest()[:8], 'little')


def load_fixtures(path:Path=None)->list[Fixture]:
    path=path or ROOT/'data'/'fixtures.json'
    return [Fixture.from_obj(o) for o in json.loads(path.read_text())]

class ScoreModel:
    """Sport-native score model. Predictions are provisional even if fitted."""
    def __init__(self,sport:str,history:list[Game],asof:date):
        self.sport=sport
        self.history=[g for g in history if g.date<asof]
        self.asof=asof
        self.n=len(self.history)
        self.teams=sorted({t for g in self.history for t in (g.away,g.home)})
        self.kdate=len({g.date for g in self.history})
        self.min_games={'NHL':100,'NFL':100}[sport]
        self.min_dates={'NHL':20,'NFL':30}[sport]
        self.ready=self.n>=self.min_games and self.kdate>=self.min_dates and len(self.teams)>=16
        self.sd={'NFL':13.5,'NHL':1.8}[sport]
        if self.ready:self._fit()

    def _fit(self):
        # Independent offense, defense. Date weighting and regularization.
        # For NHL, log goal rates; for NFL, additive point rates.
        h=self.history; allscores=np.array([s for g in h for s in (g.away_pts,g.home_pts)])
        mu=max(0.05,float(np.mean(allscores)))
        self.mu=mu
        team={t:[] for t in self.teams}; against={t:[] for t in self.teams}
        league_home=np.mean([g.home_pts for g in h]); league_away=np.mean([g.away_pts for g in h])
        self.home_factor=float(league_home/max(.05,league_away)) if self.sport=='NHL' else float(league_home-league_away)
        decay=40 if self.sport=='NHL' else 65
        for g in h:
            age=(self.asof-g.date).days; wt=2**(-age/decay)
            for t,x,y in ((g.away,g.away_pts,g.home_pts),(g.home,g.home_pts,g.away_pts)):
                team[t].append((x,wt));against[t].append((y,wt))
        shrink={'NHL':12.0,'NFL':10.0}[self.sport]
        def smoothed(vals):
            return (sum(a*w for a,w in vals)+shrink*mu)/(sum(w for _,w in vals)+shrink)
        self.attack={t:smoothed(team[t]) for t in self.teams}
        self.concede={t:smoothed(against[t]) for t in self.teams}
        # Out-of-sample variance requires larger validation data. These are intentionally
        # conservative priors, not fitted/calibrated predictive variances.

    def means(self, away:str,home:str)->tuple[float,float]:
        if not self.ready:raise ValueError('model not trained')
        if away not in self.attack or home not in self.attack:raise ValueError('unknown team')
        if self.sport=='NHL':
            a=max(.12,self.attack[away]*self.concede[home]/self.mu /math.sqrt(max(.4,self.home_factor)))
            b=max(.12,self.attack[home]*self.concede[away]/self.mu *math.sqrt(max(.4,self.home_factor)))
        else:
            a=max(0.,self.attack[away]+self.concede[home]-self.mu-self.home_factor/2)
            b=max(0.,self.attack[home]+self.concede[away]-self.mu+self.home_factor/2)
        return a,b

    def sample(self,away:str,home:str,n:int,seed:int)->np.ndarray:
        a,b=self.means(away,home)
        rng=np.random.default_rng(seed)
        if self.sport=='NHL':
            # shared shot-quality pace factor induces within-game correlation.
            pace=rng.gamma(shape=16,scale=1/16,size=n)
            raw=np.stack([rng.poisson(a*pace),rng.poisson(b*pace)],axis=1).astype(float)
            # NHL game-winner markets include OT/SO; assign tied regulation results.
            tied=raw[:,0]==raw[:,1]
            n_tied=int(tied.sum())
            if n_tied:
                prob_home=b/(a+b)
                home_wins=rng.random(n_tied)<prob_home
                raw[tied,1]+=home_wins.astype(float)
                raw[tied,0]+=(~home_wins).astype(float)
            return raw
        # NFL regular season can tie; market settlement rules must be verified.
        z=rng.standard_t(df=8,size=(n,2))*self.sd*math.sqrt(6/8)
        z[:,1]=0.08*z[:,0]+math.sqrt(1-0.08**2)*z[:,1]
        return np.maximum(np.rint(np.array([a,b])+z),0)

class NBAAdapter:
    def __init__(self,asof:date):
        from legacy_nba_v3 import model_v3 as m
        self.m=m
        self.asof=asof
        all_games=m.load_games()
        games=[g for g in all_games if g.date<asof]
        if not games:raise ValueError('NBA missing earlier games')
        self.cutoff=max(g.date for g in games)
        if (asof-self.cutoff).days>4:
            raise ValueError('NBA model stale: last data '+self.cutoff.isoformat()+'; import newer final games')
        self.report=json.loads((ROOT/'legacy_nba_v3'/'report_v3.json').read_text())
        c=m.Config(**self.report['selected_candidate'])
        self.teams=sorted({t for g in games for t in (g.away,g.home)})
        self.fitted=m.fit(games,self.teams,c,asof)
        self.sd=float(self.report['development_only_residual_sd'])
        self.rho=float(self.report['development_only_within_game_residual_corr'])
    def means(self,away,home):
        mu,_,_=self.m.score_projection(self.fitted,away,home,self.asof)
        return tuple(mu)
    def sample(self,away,home,n,seed):
        mu,latent,_=self.m.score_projection(self.fitted,away,home,self.asof)
        rng=np.random.default_rng(seed)
        # Combined epistemic uncertainty and game noise, with correlated teams.
        covariance=latent+self.sd**2*np.array([[1.,self.rho],[self.rho,1.]])
        z=rng.multivariate_normal(mu,covariance,size=n)
        drawscale=np.sqrt((self.m.NU-2)/rng.chisquare(self.m.NU,size=n))
        return np.maximum(0,np.rint(mu+(z-mu)*drawscale[:,None]))


def model_for(fixture:Fixture):
    if fixture.sport=='NBA':
        try:return NBAAdapter(fixture.date_et),None
        except Exception as exc:return None,'NBA_DATA_ISSUE: '+str(exc)
    games=load_games(ROOT/'data'/f'{fixture.sport.lower()}_history.csv',fixture.sport)
    m=ScoreModel(fixture.sport,games,fixture.date_et)
    if not m.ready:return None,f'INSUFFICIENT_{fixture.sport}_HISTORY: {m.n} games / {m.kdate} dates; requires {m.min_games} games, {m.min_dates} dates and >=16 teams'
    return m,None


def check_leg(score:np.ndarray,typ:str,line:Optional[float]=None):
    a,b=score[:,0],score[:,1]
    total=a+b
    if typ=='away_win':return a>b
    if typ=='home_win':return b>a
    if line is None or not np.isfinite(line):raise ValueError('line required and finite')
    if typ=='game_under':return total<line
    if typ=='game_over':return total>line
    if typ=='away_under':return a<line
    if typ=='home_under':return b<line
    if typ=='away_over':return a>line
    if typ=='home_over':return b>line
    if typ=='home_win_margin_at_most':return (b>a)&(b-a<=line)
    if typ=='away_win_margin_at_most':return (a>b)&(a-b<=line)
    raise ValueError('unsupported market type')


def forecast(fix:Fixture,markets:list[dict],n:int=20000,seed:int=20261117)->dict:
    model,error=model_for(fix)
    ans={'fixture_id':fix.id,'sport':fix.sport,'matchup':f'{fix.away} @ {fix.home}',
         'tipoff_jst':fix.jst,'status':'RESEARCH_ONLY' if model else 'ABSTAIN',
         'model':'NBA_V3_LEGACY' if fix.sport=='NBA' else f'{fix.sport}_SPORT_SPECIFIC_PROVISIONAL',
         'market_forecasts':{}}
    if error:ans['reason']=error;return ans
    scores=model.sample(fix.away,fix.home,n,stable_seed(fix.id,seed))
    ans['mean_scores']=[round(float(x),2) for x in model.means(fix.away,fix.home)]
    if fix.sport=='NBA':ans['historical_data_through_et']=model.cutoff.isoformat()
    if fix.sport=='NFL':ans['settlement_warning']='Ties can affect moneyline resolution; check specific contract.'
    if fix.sport=='NHL':ans['settlement_warning']='OT/SO split approximated; starter goalie and regulation-vs-game market rules must be checked.'
    for market in markets:
        key=market['name']; p=float(check_leg(scores,market['type'],market.get('line')).mean())
        ans['market_forecasts'][key]={'frequency':round(p,4),'model_uncertainty':'NOT_PROSPECTIVELY_CALIBRATED','payout_ev_status':'NO_VERIFIED_LIVE_QUOTE'}
    return ans


def combo(ticket:dict, fixtures:list[Fixture],n:int=50000,seed:int=20261117)->dict:
    byid={f.id:f for f in fixtures}; indicators=[];individual={}; abstained=[]
    for leg in ticket['legs']:
        if leg['fixture_id'] not in byid:raise ValueError('unknown fixture')
    for fid in sorted({leg['fixture_id'] for leg in ticket['legs']}):
        fixture=byid[fid];model,error=model_for(fixture)
        if error:abstained.append({'fixture_id':fid,'reason':error});continue
        scores=model.sample(fixture.away,fixture.home,n,stable_seed(fid,seed))
        for leg in [leg for leg in ticket['legs'] if leg['fixture_id']==fid]:
            yes=check_leg(scores,leg['type'],leg.get('line'))
            individual[leg['name']]=round(float(yes.mean()),4)
            indicators.append(yes)
    if abstained:
        return {'status':'ABSTAIN_INCOMPLETE_CROSS_SPORT_MODELS','missing':abstained,
                'modeled_individuals':individual,'joint_probability':None,
                'positive_edge_established':False}
    if not indicators:raise ValueError('empty ticket')
    joint=np.logical_and.reduce(indicators)
    p=float(joint.mean())
    out={'status':'RESEARCH_ONLY_UNVALIDATED','joint_simulated_frequency':round(p,4),
         'individual_simulated_frequencies':individual,'scenario_count':n,
         'assumptions':'same-game results shared; different-game simulations independent',
         'positive_edge_established':False}
    cost=ticket.get('cost_dollars');payout=ticket.get('payout_dollars');fees=ticket.get('fees_dollars')
    if cost is not None and payout is not None and fees is not None:
        if cost<=0 or payout<=0 or fees<0:raise ValueError('invalid quote')
        out['break_even_probability']=round((cost+fees)/payout,4)
        out['hypothetical_model_ev_dollars']=round(p*payout-cost-fees,2)
        out['quote_status']='UNVERIFIED_SNAPSHOT'
    else:out['quote_status']='UNKNOWN_QUOTE_OR_FEES_NO_VALUE_CLAIM'
    return out


def backtest(sport:str,holdout:int=80,n:int=3500)->dict:
    """Walk-forward diagnostic with chronological dates. NOT a profitability backtest."""
    if sport=='NBA':
        report=json.loads((ROOT/'legacy_nba_v3'/'report_v3.json').read_text())
        return {'status':'REUSED_V3_RETROSPECTIVE_AUDIT_NOT_INDEPENDENT','cutoff':'2026-11-15',
                'holdout_summary':report['holdout_results'],'warning':'Only 37 games / 5 dates; not proof of profitability'}
    games=load_games(ROOT/'data'/f'{sport.lower()}_history.csv',sport)
    dates=sorted({g.date for g in games})
    if len(games)<180 or len(dates)<35:
        return {'status':'ABSTAIN_INSUFFICIENT_DATA','sport':sport,'games':len(games),'dates':len(dates)}
    holdout_dates=set(dates[-min(30,len(dates)//4):]); scores=[]
    for dt in sorted(holdout_dates):
        train=[g for g in games if g.date<dt]
        model=ScoreModel(sport,train,dt)
        if not model.ready:continue
        for g in [g for g in games if g.date==dt]:
            if g.away not in model.teams or g.home not in model.teams:continue
            s=model.sample(g.away,g.home,n,stable_seed(f'{sport}:{dt}:{g.away}:{g.home}'))
            ph=float((s[:,1]>s[:,0]).mean());y=int(g.home_pts>g.away_pts)
            scores.append({'date':dt.isoformat(),'p':ph,'result':y})
    if len(scores)<30:return {'status':'ABSTAIN_TOO_FEW_WALKFORWARD_GAMES','n':len(scores)}
    brier=float(np.mean([(r['p']-r['result'])**2 for r in scores]))
    base=float(np.mean([(0.5-r['result'])**2 for r in scores]))
    return {'status':'RETROSPECTIVE_RESEARCH_ONLY','sport':sport,'n':len(scores),
           'brier_model':round(brier,4),'brier_coinflip_baseline':round(base,4),
           'warning':'Need market-price comparisons, goalie/injury/weather inputs, and prospective confirmation'}
