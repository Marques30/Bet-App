"""Append-only paper forecast tracker. No orders, payouts, or wagering actions."""
from __future__ import annotations
import argparse,hashlib,json
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parent
LOG=ROOT/'data/paper_predictions.jsonl'


def parse_time(s):
    d=datetime.fromisoformat(s)
    if d.utcoffset() is None:raise ValueError('Timezone required')
    return d


def record(output:dict, now:datetime|None=None, log:Path=LOG):
    now=now or datetime.now(timezone.utc)
    if now.utcoffset() is None:raise ValueError('now requires timezone')
    if output.get('status')!='PAPER_ONLY_ABSTAIN':
        raise ValueError('Tracker records paper-only predictions, never a live betting action')
    if any(parse_time(leg['tipoff_et'])<=now for leg in output.get('source_ticket',{}).get('legs',[])):
        raise ValueError('Reject backdated predictions for already started games')
    if not output.get('source_ticket') or not output['source_ticket'].get('legs'):
        raise ValueError('Need input ticket to prove fixture and tipoff times')
    out={'recorded_utc':now.isoformat(), 'kind':'LOCKED_PAPER_PREDICTION',
         'version':output.get('version'),'source_ticket':output['source_ticket'],
         'model':output.get('joint_model_mixture_simulation'),'gates':output.get('gates',[])}
    out['sha256']=hashlib.sha256(json.dumps(out,sort_keys=True).encode()).hexdigest()
    log.parent.mkdir(parents=True,exist_ok=True)
    with log.open('a') as f:f.write(json.dumps(out,sort_keys=True)+'\n')
    return out['sha256']


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--ticket',required=True,type=Path)
    p.add_argument('--player-snapshot',type=Path)
    p.add_argument('--simulations',default=12000,type=int)
    a=p.parse_args()
    from v4_engine import research_ticket
    ticket=json.loads(a.ticket.read_text())
    snapshot=json.loads(a.player_snapshot.read_text()) if a.player_snapshot else None
    output=research_ticket(ticket,snapshot,n=a.simulations)
    output['source_ticket']=ticket
    print(json.dumps({'paper_record_sha256':record(output),'status':output['status']},indent=2))
if __name__=='__main__':main()
