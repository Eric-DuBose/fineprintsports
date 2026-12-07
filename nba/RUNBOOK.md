# NBA desk — runbook

Not live yet: nothing here posts or runs on a schedule. Draft-and-approve until Eric says otherwise.

## Standings summary (`nba/standings.py`)
Standard NBA standings, no points system. Two conference panels: seed, W-L, PCT, GB, last 10, streak,
NET (points per game minus points allowed) and ±xW (record minus Pythagorean expected wins, exponent 14).
Solid rule under seed 6 (playoff position), dashed rule under seed 10 (play-in position), shaded 11–15.
A season meter and stage label scale the framing with the calendar (Eric's rule: positioning, not verdicts, early on).

```
python3 nba/standings.py --csv nba/data/standings_<D-1>.csv --through <D-1>   # snapshot
python3 nba/standings.py --live                                               # ESPN JSON; untested from the cloud sandbox
```
Writes `out/nba_standings_<D>.png` (2400x3000) and a JSON of the computed table.

Snapshot CSV columns: `team,name,conf,w,l,home,away,div_rec,conf_rec,ppg,opp_ppg,streak,l10`, in the
source's conference order (ESPN/NBA.com list exact ties already broken by NBA tiebreakers; the script keeps that order).

Checks before sharing: league W == L (the script asserts it), W-L matches a second source
(Basketball-Reference), and the streaks agree with the last night's scores.
