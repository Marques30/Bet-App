"""CLI for the integrated research engine. Run from this folder."""
import argparse, json
from pathlib import Path
from sports_engine import ROOT, load_fixtures,forecast,combo,backtest


def main():
    p=argparse.ArgumentParser(description='Multi-sport research-only modeling engine')
    s=p.add_subparsers(dest='cmd',required=True)
    screen=s.add_parser('screen');screen.add_argument('--date-jst',default='2026-11-18');screen.add_argument('--sport',choices=['NBA','NHL','NFL','ALL'],default='ALL');screen.add_argument('--n',type=int,default=15000)
    single=s.add_parser('forecast');single.add_argument('--fixture-id',required=True);single.add_argument('--market',choices=['home_win','away_win','game_under','game_over','home_under','away_under'],default='home_win');single.add_argument('--line',type=float,default=None)
    c=s.add_parser('combo');c.add_argument('path',type=Path);c.add_argument('--n',type=int,default=50000)
    a=s.add_parser('audit');a.add_argument('--sport',required=True,choices=['NBA','NHL','NFL'])
    args=p.parse_args(); fixtures=load_fixtures()
    if args.cmd=='screen':
        rows=[]
        for f in fixtures:
            if f.jst[:10]!=args.date_jst or (args.sport!='ALL' and f.sport!=args.sport):continue
            rows.append(forecast(f,[{'name':'home_win','type':'home_win'},
                                    {'name':'away_win','type':'away_win'}],n=args.n))
        output={'asof_jst':args.date_jst,'fixture_count':len(rows),'forecasts':rows,
                'caveats':['NBA data freezes Nov 15 ET','NHL/NFL missing historical game feeds',
                           'NO market quotes or fees','no verified positive expected value']}
    elif args.cmd=='forecast':
        fixture=next(f for f in fixtures if f.id==args.fixture_id)
        output=forecast(fixture,[{'name':args.market,'type':args.market,'line':args.line}])
    elif args.cmd=='combo':output=combo(json.loads(args.path.read_text()),fixtures,n=args.n)
    else:output=backtest(args.sport)
    print(json.dumps(output,indent=2,ensure_ascii=False))

if __name__=='__main__':main()
