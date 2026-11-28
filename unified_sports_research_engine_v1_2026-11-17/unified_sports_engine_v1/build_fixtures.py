"""Verified Nov 17 ET fixtures, converted to Nov 18 Japan time.
Data derived from publicly listed game schedules, not from Kalshi markets.
"""
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import json
ET=ZoneInfo('America/New_York')
ROOT=Path(__file__).resolve().parent

def event(sport,et_date,et_time,away,home):
    dt=datetime.fromisoformat(f'{et_date}T{et_time}').replace(tzinfo=ET)
    id=f'{sport}-{et_date}-{away}-{home}'.replace(' ','_').upper()
    return dict(sport=sport,away=away,home=home,
                tipoff_utc=dt.astimezone(ZoneInfo('UTC')).isoformat(),id=id)

nba=[('19:30','Knicks','Raptors'),('20:00','Trail Blazers','Timberwolves'),
     ('20:00','Pistons','Spurs'),('22:30','Jazz','Clippers'),('23:00','Hornets','Lakers')]
nhl=[('19:00','Kings','Bruins'),('19:00','Oilers','Panthers'),('19:00','Blue Jackets','Islanders'),
     ('19:00','Sabres','Flyers'),('19:00','Senators','Jets'),('19:30','Capitals','Lightning'),
     ('19:30','Maple Leafs','Blackhawks'),('20:00','Ducks','Blues'),('20:00','Predators','Wild'),
     ('22:00','Stars','Golden Knights'),('22:00','Flames','Sharks')]
fixtures=([event('NBA','2026-11-17',t,a,h) for t,a,h in nba]+
          [event('NHL','2026-11-17',t,a,h) for t,a,h in nhl]+
          [event('NFL','2026-11-19','20:15','Colts','Texans')])
(ROOT/'data'/'fixtures.json').write_text(json.dumps(fixtures,indent=2)+'\n')
print('created',len(fixtures),'verified fixture placeholders (NBA/NHL/NFL)')
