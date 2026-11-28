"""Optional, sourced NBA pace and player-impact scenarios.

These are scenario arithmetic, NOT fitted effects or validated injury forecasts.
Never infer player values or lineups. Every metric must predate the forecast.
"""
from __future__ import annotations
from datetime import datetime
from urllib.parse import urlparse
from typing import Mapping

STATUSES = {'available', 'probable', 'questionable', 'doubtful', 'out'}


def aware(raw):
    dt = datetime.fromisoformat(raw)
    if dt.utcoffset() is None:
        raise ValueError('timestamp must contain timezone offset')
    return dt


def valid_url(raw):
    return isinstance(raw, str) and urlparse(raw).scheme in ('http', 'https') and bool(urlparse(raw).netloc)


def validate_snapshot(snapshot: dict | None, ticket: dict) -> list[str]:
    """Reject hindsight, stale reports, missing metrics, and uncertain players."""
    flags=[]
    if not snapshot:
        return ['NO_PLAYER_OR_PACE_SNAPSHOT']
    try:
        forecast_at=aware(ticket['forecast_at_et'])
        if aware(snapshot['captured_at_et'])>forecast_at:
            flags.append('SNAPSHOT_IS_FROM_FUTURE')
    except (KeyError, ValueError, TypeError):
        return ['MISSING_OR_INVALID_FORECAST_AND_SNAPSHOT_TIMESTAMPS']
    names={leg['away'] for leg in ticket['legs']}|{leg['home'] for leg in ticket['legs']}
    teams=snapshot.get('teams',{})
    for name in sorted(names):
        team=teams.get(name)
        if not isinstance(team,dict):
            flags.append(f'MISSING_TEAM_SNAPSHOT: {name}');continue
        if not team.get('availability_reviewed') or not valid_url(team.get('source_url')):
            flags.append(f'UNVERIFIED_AVAILABILITY: {name}')
        try:
            check=aware(team['checked_at_et'])
            if check>forecast_at:flags.append(f'POST_FORECAST_TEAM_INFO: {name}')
        except (KeyError,ValueError,TypeError):
            flags.append(f'INVALID_TEAM_REPORT_TIME: {name}');check=None
        try:
            pace=float(team['team_pace'])
            sample=int(team['pace_sample_games'])
            if not (85<=pace<=115 and sample>=5 and valid_url(team.get('pace_source_url'))):
                raise ValueError()
        except (KeyError,TypeError,ValueError):
            flags.append(f'MISSING_VERIFIED_PACE: {name}')
        for field,prefix in (('pace_checked_at_et','PACE_METRICS'),):
            try:
                if aware(team[field])>forecast_at:
                    flags.append(f'POST_FORECAST_{prefix}: {name}')
            except (KeyError,ValueError,TypeError):
                flags.append(f'MISSING_DATED_{prefix}: {name}')
        players=team.get('players')
        if not isinstance(players,list):
            flags.append(f'MISSING_PLAYER_REVIEW_DETAILS: {name}')
            continue
        if len(players)>20:
            flags.append(f'EXCESSIVE_PLAYER_LIST: {name}')
        seen=set()
        for player in players:
            pname=str(player.get('name','')).strip()
            if not pname or pname in seen:
                flags.append(f'INVALID_OR_DUPLICATE_PLAYER: {name}')
            seen.add(pname)
            status=player.get('status')
            if status not in STATUSES:
                flags.append(f'UNVERIFIED_PLAYER_STATUS: {name}/{pname}')
            if status in ('questionable','doubtful'):
                flags.append(f'UNCERTAIN_PLAYER_STATUS: {name}/{pname}')
            required=('baseline_minutes','expected_minutes','on_off_off_pts_per100','on_off_def_pts_allowed_per100','on_off_sample_minutes')
            try:
                if any(k not in player for k in required) or not valid_url(player.get('metrics_source_url')):
                    raise ValueError()
                base,ex=float(player['baseline_minutes']),float(player['expected_minutes'])
                o,d=float(player['on_off_off_pts_per100']),float(player['on_off_def_pts_allowed_per100'])
                minutes=int(player['on_off_sample_minutes'])
                if not (0<=base<=48 and 0<=ex<=48 and abs(o)<=20 and abs(d)<=20 and minutes>=800):
                    raise ValueError()
                if aware(player['metrics_checked_at_et'])>forecast_at:
                    flags.append(f'POST_FORECAST_PLAYER_METRICS: {name}/{pname}')
                if status=='out' and ex!=0:
                    flags.append(f'OUT_PLAYER_WITH_NONZERO_MINUTES: {name}/{pname}')
            except (KeyError,TypeError,ValueError):
                flags.append(f'MISSING_RELIABLE_PLAYER_METRICS: {name}/{pname}')
    for leg in ticket['legs']:
        try:
            tipoff=aware(leg['tipoff_et'])
            if forecast_at>=tipoff:
                flags.append('FORECAST_NOT_BEFORE_TIPOFF')
            for name in (leg['away'],leg['home']):
                team=teams.get(name)
                if not isinstance(team,dict): continue
                try:
                    checked=aware(team['checked_at_et'])
                    if checked>tipoff:flags.append(f'POST_TIPOFF_TEAM_INFO: {name}')
                    if (tipoff-checked).total_seconds()>12*3600:
                        flags.append(f'STALE_LINEUP_REVIEW: {name}')
                except (KeyError,TypeError,ValueError):pass
        except (KeyError,TypeError,ValueError):
            flags.append('INVALID_TIPOFF_TIMESTAMP')
    return list(dict.fromkeys(flags))


def scenario_shifts(snapshot:dict, away:str, home:str) -> dict:
    """Create *illustrative* scoring shifts from independently sourced inputs.

    Off rating delta = player on-minus-off team pts per 100 possessions.
    Def rating delta = player on-minus-off opponent pts allowed per 100.
    Baseline minutes represent expected contribution implicit in historical mean.
    This formula is not a causal model; on/off metrics contain confounding.
    """
    ta,tb=snapshot['teams'][away],snapshot['teams'][home]
    pace=(float(ta['team_pace'])+float(tb['team_pace']))/2
    delta={away:0.,home:0.}
    raw_pace_shift={away:pace/float(ta['team_pace']),home:pace/float(tb['team_pace'])}
    offensive={away:0.,home:0.}; conceded={away:0.,home:0.}
    for name,opp,team in [(away,home,ta),(home,away,tb)]:
        for p in team['players']:
            fraction=(float(p['expected_minutes'])-float(p['baseline_minutes']))/48.
            offensive[name]+=fraction*pace/100*float(p['on_off_off_pts_per100'])
            conceded[opp]+=fraction*pace/100*float(p['on_off_def_pts_allowed_per100'])
    # Bounded exploratory impacts avoid absurd outsized extrapolation; no calibration claim.
    for name in (away,home):
        delta[name]=max(-8.,min(8.,offensive[name]+conceded[name]))
    return {'projected_possessions':round(pace,2),'pace_multiplier':raw_pace_shift,
            'points_delta':delta,'capped_at_plus_or_minus_eight':True,
            'warning':'Unvalidated sourced on/off scenario, not a causal or trained player-impact estimate.'}
