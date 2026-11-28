"""Add independently checked NBA final scores; preserve auditable provenance.

This tool does NOT download, validate against, or imply official-source verification.
The human operator must check every row using the supplied authoritative URL.
"""
from __future__ import annotations
import argparse,csv,json,os,shutil,tempfile
from datetime import date,datetime,timezone
from pathlib import Path
from urllib.parse import urlparse

ROOT=Path(__file__).resolve().parent
DEST=ROOT/'data/nba_results.csv'
LOG=ROOT/'data/import_audit.jsonl'
COLUMNS=['date','away','away_pts','home','home_pts']


def read_table(path:Path):
    with path.open(newline='') as f:
        reader=csv.DictReader(f)
        if not reader.fieldnames or any(k not in reader.fieldnames for k in COLUMNS):
            raise ValueError('Missing columns: '+', '.join(COLUMNS))
        out=[]
        for row in reader:
            d=date.fromisoformat(row['date'])
            a,h=row['away'].strip(),row['home'].strip()
            ap,hp=int(row['away_pts']),int(row['home_pts'])
            if a==h or not a or not h or not (40<=ap<=200 and 40<=hp<=200):
                raise ValueError('Bad teams or implausible scores: '+str(row))
            if ap==hp:raise ValueError('NBA final cannot be a tie')
            out.append(dict(date=d.isoformat(),away=a,away_pts=ap,home=h,home_pts=hp))
        if len({(r['date'],r['away'],r['home']) for r in out})!=len(out):
            raise ValueError('Duplicate fixture in CSV')
    return out


def import_file(source:Path, source_url:str, verified_by:str, asof_date:date, confirm_final:bool, dry_run:bool=False):
    if not confirm_final:raise ValueError('Must explicitly affirm all imported scores have been checked as FINAL.')
    u=urlparse(source_url)
    if u.scheme!='https' or not u.netloc:raise ValueError('An https source URL is required')
    if not verified_by.strip():raise ValueError('Identify how rows were manually reviewed (verified_by)')
    known=read_table(DEST); incoming=read_table(source)
    if not incoming:raise ValueError('Nothing to import')
    team_names={x['away'] for x in known}|{x['home'] for x in known}
    existing={(x['date'],x['away'],x['home']):x for x in known}
    newest=max(x['date'] for x in known)
    for row in incoming:
        d=date.fromisoformat(row['date'])
        if d>=asof_date:
            raise ValueError('Results must predate the forecast as-of date: '+str(d))
        if d.isoformat()<newest:
            raise ValueError('Only append completed game dates after current history; do not edit legacy scores')
        if {row['away'],row['home']}-team_names:raise ValueError('Unknown team name: '+str(row))
        key=(row['date'],row['away'],row['home'])
        if key in existing:
            if row!=existing[key]:raise ValueError('Existing score conflicts with imported data: '+str(key))
            raise ValueError('Already recorded final: '+str(key))
    # Block overlapping teams on one date (one regular-season NBA game/team/day).
    by_day={}
    for row in known+incoming:
        day=by_day.setdefault(row['date'],set())
        if row['away'] in day or row['home'] in day:
            raise ValueError('Team appears in two games on same date: '+str(row))
        day.update((row['away'],row['home']))
    result={'added':len(incoming),'previous':len(known),'total':len(known)+len(incoming),
            'newest_game_date':max(r['date'] for r in incoming),'source_url':source_url,
            'manually_verified_by':verified_by,'warning':'No automatic external-source verification or completeness check.'}
    if dry_run:return result
    DEST.parent.mkdir(parents=True,exist_ok=True)
    bak=DEST.with_suffix('.csv.bak')
    shutil.copy2(DEST,bak)
    records=sorted(known+incoming,key=lambda x:(x['date'],x['away'],x['home']))
    with tempfile.NamedTemporaryFile('w',newline='',dir=DEST.parent,delete=False) as f:
        writer=csv.DictWriter(f,fieldnames=COLUMNS);writer.writeheader();writer.writerows(records)
        tmp=Path(f.name)
    os.replace(tmp,DEST)
    audit={'timestamp_utc':datetime.now(timezone.utc).isoformat(),**result}
    with LOG.open('a') as f:f.write(json.dumps(audit)+'\n')
    return result


def main():
    p=argparse.ArgumentParser(description='Import manually verified complete NBA final-score rows')
    p.add_argument('--file',type=Path,required=True)
    p.add_argument('--source-url',required=True)
    p.add_argument('--verified-by',required=True)
    p.add_argument('--asof-date-et',type=date.fromisoformat,required=True)
    p.add_argument('--confirm-final',action='store_true')
    p.add_argument('--dry-run',action='store_true')
    a=p.parse_args()
    print(json.dumps(import_file(a.file,a.source_url,a.verified_by,a.asof_date_et,a.confirm_final,a.dry_run),indent=2))
if __name__=='__main__':main()
