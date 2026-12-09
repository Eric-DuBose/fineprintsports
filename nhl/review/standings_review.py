"""Model 9 review: 3-2-1 standings (build.py, history.py). Writes /tmp/nhl-review/standings.md.

1. history.py replay, run with its output folder redirected to /tmp (the tracked data/history files are not touched).
2. Accounting identities on every daily standings snapshot.
3. Every 2026-27 final in data/history/games.csv reconciled with NHL play-by-play (goals, decision).
4. build.compute ordering and playoff flags vs the NHL API's own divisionSequence / wildcardSequence, for every
   standings snapshot saved by nhl/game/live.py (nhl/game/data/target/*_standings.json).
5. Conservation: total 3-2-1 points = 3 x games; official points = 2 x games + games past regulation.
"""
import common as C  # first: sets OMP_NUM_THREADS before numpy/sklearn load
import copy, csv, glob, io, json, contextlib, pathlib, sys
from collections import Counter
import common as C
import build, history

out = ["# 3-2-1 standings review", ""]

# 1. history replay into /tmp
history.OUT = C.OUT / "history"
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    try:
        history.main(); code = 0
    except SystemExit as e:
        code = e.code
out += ["## history.py replay (output redirected to /tmp)", "", "```", buf.getvalue().strip(), "```", f"exit code {code}", ""]

# 2. identities
bad = []
snaps = sorted(glob.glob(str(C.ROOT / "data/standings_*.csv")))
for p in snaps:
    for t in build.load_csv(p):
        checks = {"w = rw + ot_w + so_w": t["w"] == t["rw"] + t["ot_w"] + t["so_w"],
                  "otl = ot_l + so_l": t["otl"] == t["ot_l"] + t["so_l"],
                  "pts = 2w + otl": t["pts"] == 2 * t["w"] + t["otl"],
                  "gp = w + l + otl": t["gp"] == t["w"] + t["l"] + t["otl"]}
        bad += [f"{pathlib.Path(p).name} {t['team']}: {k}" for k, ok in checks.items() if not ok]
out += ["## Accounting identities", "", f"{len(snaps)} snapshots x 32 teams checked; violations: {len(bad)}", ""] + [f"- {b}" for b in bad[:20]] + [""]

# 5. conservation on each snapshot
cons = []
for p in snaps:
    rows = build.load_csv(p)
    gp = sum(t["gp"] for t in rows) // 2
    extra = sum(t["otl"] for t in rows)            # one loser point per game past regulation
    p321 = sum(3 * t["rw"] + 2 * (t["ot_w"] + t["so_w"]) + t["ot_l"] + t["so_l"] for t in rows)
    cons.append((pathlib.Path(p).name, gp, p321 == 3 * gp, sum(t["pts"] for t in rows) == 2 * gp + extra))
out += ["## Conservation", "", f"3-2-1 total equals 3 x games on {sum(c[2] for c in cons)} of {len(cons)} snapshots; "
        f"official total equals 2 x games + overtime games on {sum(c[3] for c in cons)} of {len(cons)}.", ""]

# 3. games.csv vs play-by-play
r = C.results()
r = r[r.season == C.CUR]
ID = {1: "NJD", 2: "NYI", 3: "NYR", 4: "PHI", 5: "PIT", 6: "BOS", 7: "BUF", 8: "MTL", 9: "OTT", 10: "TOR", 12: "CAR", 13: "FLA",
      14: "TBL", 15: "WSH", 16: "CHI", 17: "DET", 18: "NSH", 19: "STL", 20: "CGY", 21: "COL", 22: "EDM", 23: "VAN", 24: "ANA",
      25: "DAL", 26: "LAK", 28: "SJS", 29: "CBJ", 30: "MIN", 52: "WPG", 68: "UTA", 54: "VGK", 55: "SEA"}
hist = list(csv.DictReader(open(C.ROOT / "data/history/games.csv")))
pbp = {}
for gid, g in r.sort_index().iterrows():
    pbp.setdefault((ID[g.away_id], ID[g.home_id]), []).append((gid, g))
used = Counter(); mism = []; matched = 0
for h in hist:
    k = (h["away"], h["home"]); i = used[k]; used[k] += 1
    if k not in pbp or i >= len(pbp[k]):
        mism.append(f"{h['date']} {k}: no play-by-play game"); continue
    gid, g = pbp[k][i]
    fa = g.ag + (1 if g.decision == "SO" and g.sa > g.sh else 0); fh = g.hg + (1 if g.decision == "SO" and g.sh > g.sa else 0)
    ok = (fa, fh, g.decision) == (int(h["away_goals"]), int(h["home_goals"]), h["decision"])
    matched += ok
    if not ok: mism.append(f"{h['date']} {k} {gid}: official {h['away_goals']}-{h['home_goals']} {h['decision']}, pbp {fa}-{fh} {g.decision}")
out += ["## Finals: Hockey-Reference log vs NHL play-by-play (2026-27)", "",
        f"{len(hist)} games in data/history/games.csv, {len(r)} in play-by-play; {matched} match on score and decision.", ""] + [f"- {m}" for m in mism[:20]] + [""]

# 4. ordering vs the NHL API
def from_api(s):
    rows = []
    for t in s:
        rw, row, w = t["regulationWins"], t["regulationPlusOtWins"], t["wins"]
        rows.append(dict(team=t["teamAbbrev"]["default"], name=t["placeName"]["default"], division=t["divisionName"],
                         gp=t["gamesPlayed"], w=w, l=t["losses"], otl=t["otLosses"], pts=t["points"], rw=rw,
                         ot_w=row - rw, so_w=t["shootoutWins"], ot_l=t["otLosses"] - t["shootoutLosses"], so_l=t["shootoutLosses"],
                         _div=t["divisionSequence"], _wc=t["wildcardSequence"], _conf=t["conferenceAbbrev"]))
    return rows
seen = {}
for f in sorted(glob.glob(str(C.GAME / "data/target/*_standings.json"))):
    s = json.load(open(f))["standings"]
    seen[(s[0]["date"], sum(t["gamesPlayed"] for t in s))] = s
div_ok = div_n = po_ok = po_n = 0; diffs = []; field_ok = []
for (date, gp), s in sorted(seen.items()):
    rows = from_api(s)
    divs = build.compute(copy.deepcopy(rows))
    for d, ts in divs.items():
        for t in ts:
            div_n += 1; div_ok += t["rank"] == t["_div"]
            if t["rank"] != t["_div"]: diffs.append(f"{date} (GP total {gp}) {t['team']}: ours {t['rank']}, NHL {t['_div']}")
            api_in = t["_div"] <= 3 or 1 <= t["_wc"] <= 2
            po_n += 1; po_ok += bool(t["in_off"]) == api_in
    # compare API records to our CSV on matching dates
    for p in snaps:
        snap = build.load_csv(p)
        if sum(t["gp"] for t in snap) == gp:
            by = {t["team"]: t for t in snap}
            ok = all(all(by[t["team"]][k] == t[k] for k in ("gp", "w", "l", "otl", "pts", "rw", "ot_w", "so_w", "ot_l", "so_l")) for t in rows)
            field_ok.append(f"{pathlib.Path(p).name} vs NHL API {date}: {'all fields match' if ok else 'MISMATCH'}")
out += ["## Ordering vs the NHL's own standings", "",
        f"{len(seen)} NHL API snapshots (Dec 7 and Dec 8, saved during the night by live.py). Division rank: {div_ok} of {div_n} team-rows "
        f"match the NHL's divisionSequence; playoff position: {po_ok} of {po_n} match.", ""] + [f"- {d}" for d in diffs[:20]] + [""] + [f"- {x}" for x in field_ok] + [""]

# ties the code cannot break (equal points, games played and regulation wins in a division, from the replay)
daily = list(csv.DictReader(open(C.OUT / "history/daily_standings.csv")))
by_day = {}
for t in daily: by_day.setdefault((t["date"], t["division"]), []).append(t)
ties = row_differs = straddle = wrong_order = 0; tie_rows = []; wrong_rows = []
for (d, dv), ts in by_day.items():
    groups = {}
    for t in ts: groups.setdefault((t["pts"], t["gp"], t["rw"]), []).append(t)
    for k, g in groups.items():
        if len(g) < 2 or k[1] == "0": continue
        ties += 1
        rows_ = {int(t["rw"]) + int(t["ot_w"]) for t in g}
        ranks = sorted(int(t["div_rank"]) for t in g)
        row_differs += len(rows_) > 1
        if len(rows_) > 1:
            ordered = sorted(g, key=lambda t: int(t["div_rank"]))
            rr = [int(t["rw"]) + int(t["ot_w"]) for t in ordered]
            wrong_order += rr != sorted(rr, reverse=True)
            if rr != sorted(rr, reverse=True):
                wrong_rows.append(f"{d} {dv}: " + ", ".join(f"{t['team']} (rank {t['div_rank']}, ROW {int(t['rw']) + int(t['ot_w'])})" for t in ordered))
        straddle += ranks[0] <= 3 < ranks[-1]
        tie_rows.append(f"{d} {dv}: {len(g)} teams at {k[0]} pts, {k[1]} GP, {k[2]} RW; ROW {sorted(rows_)}; ranks {ranks}")
out += ["## Ties beyond the modeled tiebreakers (season replay)", "",
        f"Division-days with two or more teams (with games played) equal on points, games played and regulation wins: {ties}. "
        f"In {row_differs} of them the teams differ on ROW, the NHL's next tiebreaker, so the NHL order is fixed but build.py keeps file order; build.py had the lower-ROW team ahead in {wrong_order} of those. "
        f"{straddle} straddle the third-place (automatic playoff spot) line. Equal points and regulation wins imply equal 3-2-1 points, so the same ties exist in the 3-2-1 table.", ""]
out += ["Days where build.py put the lower-ROW team ahead (the published division rank was wrong):", ""] + [f"- {x}" for x in wrong_rows] + [""]
C.write("standings.md", "\n".join(out))
