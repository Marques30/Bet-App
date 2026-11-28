"""Append verified final-score rows from a local CSV file, with data-integrity checks.

Historical data provenance remains user-supplied unless independently verified.
Never import games on or after their intended forecast date.
"""
from __future__ import annotations
import argparse, csv, shutil
from datetime import date
from pathlib import Path
from sports_engine import ROOT,load_games

TARGETS={
 'NBA':ROOT/'legacy_nba_v3'/'games_2026_27_through_nov15.csv',
 'NHL':ROOT/'data'/'nhl_history.csv',
 'NFL':ROOT/'data'/'nfl_history.csv',
}

def merge(sport:str,source:Path,cutoff:date):
    if sport not in TARGETS:raise ValueError('Unsupported sport')
    original=TARGETS[sport]
    old=load_games(original,sport)
    new=load_games(source,sport)
    if not new:raise ValueError('source has no games')
    if any(g.date>=cutoff for g in new):
        raise ValueError('RESULTS AFTER FORECAST CUTOFF ARE FORBIDDEN')
    ids={(g.date,g.away,g.home):g for g in old}
    for g in new:
        key=(g.date,g.away,g.home)
        if key in ids and ids[key]!=g:raise ValueError('Conflicting score for game '+str(key))
        ids[key]=g
    games=sorted(ids.values(),key=lambda g:(g.date,g.away,g.home))
    if original.exists():shutil.copy2(original,original.with_suffix('.csv.backup'))
    with original.open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f);w.writerow(['date','away','away_pts','home','home_pts'])
        for g in games:w.writerow([g.date,g.away,g.away_pts,g.home,g.home_pts])
    return {'sport':sport,'before':len(old),'after':len(games),'added':len(games)-len(old),
            'WARNING':'Imported games were not independently checked; verify against official results'}

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--sport',choices=list(TARGETS),required=True)
    p.add_argument('--source',type=Path,required=True)
    p.add_argument('--forecast-date-et',type=date.fromisoformat,required=True)
    a=p.parse_args()
    print(merge(a.sport,a.source,a.forecast_date_et))
