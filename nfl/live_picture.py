"""The playoff picture if every score on the board right now were final (Eric, Dec 27 2026).

For Eric to look at during a game window. Posts nothing, writes nothing public, makes no paid calls.

    python nfl/live_picture.py                       # ESPN's scoreboard + nfl/raw/games.csv; the window that is on now
    python nfl/live_picture.py --scores board.json   # a saved ESPN scoreboard, where ESPN can't be reached
    python nfl/live_picture.py --set TB@ATL=23-9     # one score by hand (away score first)
    python nfl/live_picture.py --window 13:00        # today's 1 PM window, even once the 4:05 games are on

"Before" is the table when the window's first game kicked off. "If it holds" counts every started game of the window
at its present score (a level score counts as a tie). Seeds follow the NFL tiebreakers in nfl/sim.py. Odds are the
house season simulation, run on each table. CLINCHED and OUT are printed only when nfl/clinch.py finds no finish of
the season that breaks them.
"""
import argparse, datetime as dt, json, pathlib, sys, tempfile, urllib.request
from zoneinfo import ZoneInfo
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import sim as S  # noqa: E402

ET = ZoneInfo("America/New_York")
ESPN = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard"
ABBR = {"LAR": "LA", "WSH": "WAS"}   # ESPN -> nflverse
SAME_WINDOW = dt.timedelta(minutes=90)   # 4:05 and 4:25 kickoffs are one window


def board(js):
    """[{away, home, as, hs, state, detail, kick}] from an ESPN scoreboard."""
    out = []
    for e in js["events"]:
        c = e["competitions"][0]; t = {x["homeAway"]: x for x in c["competitors"]}
        ab = lambda k: ABBR.get(t[k]["team"]["abbreviation"], t[k]["team"]["abbreviation"])
        out.append({"away": ab("away"), "home": ab("home"), "as": int(t["away"].get("score") or 0), "hs": int(t["home"].get("score") or 0),
                    "state": e["status"]["type"]["state"], "detail": e["status"]["type"]["shortDetail"],
                    "kick": dt.datetime.fromisoformat(e["date"].replace("Z", "+00:00")).astimezone(ET)})
    return out


def window_of(games, start=None):
    """The games of the latest window that has started: those that kicked off within 90 minutes of its first kickoff.
    start: ignore games that kicked off more than 45 minutes after this time, so a late run still reads its own window."""
    started = sorted((g for g in games if g["state"] != "pre" and (start is None or g["kick"] <= start + dt.timedelta(minutes=45))),
                     key=lambda g: g["kick"])
    groups = []
    for g in started:
        if groups and g["kick"] - groups[-1][0]["kick"] <= SAME_WINDOW: groups[-1].append(g)
        else: groups.append([g])
    return groups[-1] if groups else []


def with_scores(allg, season, games):
    """A copy of the schedule with these games at these scores. Every game must match exactly one row."""
    out = allg.copy()
    for g in games:
        m = (out.season == season) & (out.game_type == "REG") & (out.away_team == g["away"]) & (out.home_team == g["home"])
        if m.sum() != 1: raise SystemExit(f"{g['away']} at {g['home']}: {m.sum()} rows in the schedule file")
        out.loc[m, ["away_score", "home_score", "result", "total"]] = [g["as"], g["hs"], g["hs"] - g["as"], g["hs"] + g["as"]]
    return out


def without_scores(allg, season, games):
    out = allg.copy()
    for g in games:
        m = (out.season == season) & (out.game_type == "REG") & (out.away_team == g["away"]) & (out.home_team == g["home"])
        out.loc[m, ["away_score", "home_score", "result", "total"]] = float("nan")
    return out


def table(allg, season):
    """{team: {rec, rank (1-16 in its conference), div (leads its division)}}"""
    d = allg[(allg.season == season) & (allg.game_type == "REG") & allg.home_score.notna() & allg.away_score.notna()]
    st = S.Standings.from_games(d.home_team.map(S.IX), d.away_team.map(S.IX), d.home_score, d.away_score)
    out = {}
    for c in (0, 1):
        for k, i in enumerate(S.conference_order(st, c)[1], 1):
            w, l, t = int(st.wins[i]), int(st.W[:, i].sum()), int(st.ties[i])
            out[S.TEAMS[i]] = {"rec": f"{w}-{l}" + (f"-{t}" if t else ""), "rank": k, "div": k <= 4, "conf": c}
    return out


def settled(path, odds, season):
    """{team: 'division' | 'berth' | 'out'} for what the clinch search confirms. Only teams the simulation has at 0 or 1
    are searched, since any simulated finish the other way already disproves the claim."""
    import clinch as C
    s = C.Season(path, season); o = C.Oracle(s); out = {}
    for t, v in odds.items():
        i = S.IX[t]
        if v["division"] == 1 and o.holds(i, "division", "clinch", {}): out[t] = "division"
        elif v["playoffs"] == 1 and o.holds(i, "berth", "clinch", {}): out[t] = "berth"
        elif v["playoffs"] == 0 and o.holds(i, "berth", "elim", {}): out[t] = "out"
    return out


def flipped(g):
    """The same game with the other team winning; a level score becomes a home win, then an away win."""
    if g["as"] == g["hs"]:
        return [dict(g, hs=g["hs"] + 3), dict(g, **{"as": g["as"] + 3})]
    return [dict(g, **{"as": g["hs"], "hs": g["as"]})]


def day_of(games, day):
    """Every game of one ET date that has started: the end-of-night picture."""
    return sorted((g for g in games if g["state"] != "pre" and g["kick"].date() == day), key=lambda g: g["kick"])


def compute(allg, season, games, sims=5000, seed=7, start=None, day=None):
    win = day_of(games, day) if day else window_of(games, start)
    if not win: raise SystemExit("no game of this week has started")
    first = win[0]["kick"]
    earlier = [g for g in games if g["state"] == "post" and g["kick"] < first]
    before = without_scores(with_scores(allg, season, earlier), season, [g for g in games if g["kick"] >= first])
    now = with_scores(before, season, win)
    T0, T1 = table(before, season), table(now, season)
    res = {}
    with tempfile.TemporaryDirectory() as d:
        for k, x in (("before", before), ("now", now)):
            p = pathlib.Path(d) / f"{k}.csv"; x.to_csv(p, index=False)
            odds = S.run(str(p), season, S=sims, seed=seed, avail=None)["teams"]
            res[k] = (odds, settled(p, odds, season))
    flips = []
    for g in win:
        for f in flipped(g):
            F = table(with_scores(now, season, [f]), season)
            flips.append({"winner": f["home"] if f["hs"] > f["as"] else f["away"], "loser": f["away"] if f["hs"] > f["as"] else f["home"],
                          "moves": [(t, T1[t]["rank"], F[t]["rank"]) for t in S.TEAMS if min(T1[t]["rank"], F[t]["rank"]) <= 7 and T1[t]["rank"] != F[t]["rank"]]})
    teams = {t: {**T1[t], "rec0": T0[t]["rec"], "rank0": T0[t]["rank"], "settled": res["now"][1].get(t), "settled0": res["before"][1].get(t),
                 **{k: res["now"][0][t][k] for k in ("playoffs", "division", "seed1")},
                 **{k + "0": res["before"][0][t][k] for k in ("playoffs", "division", "seed1")}} for t in S.TEAMS}
    later = [g for g in games if g["kick"] > first and g not in win] if all(g["state"] == "post" for g in win) else []
    nxt = []   # once the window is final: what each winner of the week's later games would do to the seeds
    for g in later:
        for w in ("away", "home"):
            F = table(with_scores(now, season, [dict(g, **{"as": 24 if w == "away" else 17, "hs": 24 if w == "home" else 17})]), season)
            nxt.append({"winner": g[w], "loser": g["home" if w == "away" else "away"], "kick": g["kick"],
                        "moves": [(t, T1[t]["rank"], F[t]["rank"]) for t in S.TEAMS if min(T1[t]["rank"], F[t]["rank"]) <= 7 and T1[t]["rank"] != F[t]["rank"]]})
    wk = allg[(allg.season == season) & (allg.away_team == win[0]["away"]) & (allg.home_team == win[0]["home"]) & (allg.game_type == "REG")].week
    return {"at": dt.datetime.now(ET).isoformat(timespec="minutes"), "week": int(wk.iloc[0]), "games": win, "teams": teams, "flips": flips, "next": nxt, "sims": sims}


def _pct(p, sure):
    """Never prints 0% or 100% unless it is settled."""
    if sure: return "100%" if p == 1 else "0%"
    return "<1%" if p < .005 else ">99%" if p >= .995 else f"{p:.0%}"


def text(r):
    out = [f"IF EVERY SCORE HOLDS, {dt.datetime.now(ET):%a %b %-d, %-I:%M %p} ET", ""]
    out += [f"  {g['away']} {g['as']}, {g['home']} {g['hs']}  ({g['detail']})" for g in r["games"]]
    for c, name in enumerate(("AFC", "NFC")):
        out += ["", f"{name}  seed (before)  team  record  playoffs (before)  division (before)  No. 1 (before)"]
        for t, v in sorted(((t, v) for t, v in r["teams"].items() if v["conf"] == c), key=lambda kv: kv[1]["rank"]):
            if v["rank"] == 8: out.append("  ---- out of the field")
            s = v["settled"]; s0 = v["settled0"]
            tag = {"division": "CLINCHED DIVISION", "berth": "CLINCHED BERTH", "out": "OUT"}.get(s, "")
            if tag and s != s0: tag += " (new)"
            out.append(f"  {v['rank']:>2} ({v['rank0']:>2})  {t:<3}  {v['rec']:<7} {_pct(v['playoffs'], s):>5} ({_pct(v['playoffs0'], s0)})"
                       f"  {_pct(v['division'], s in ('division', 'out')):>5} ({_pct(v['division0'], s0 in ('division', 'out'))})"
                       f"  {_pct(v['seed1'], s == 'out'):>5} ({_pct(v['seed10'], s0 == 'out')})  {tag}")
    out += ["", "IF ONE RESULT FLIPS (seeds against the picture above)"]
    for f in r["flips"]:
        mv = ", ".join(f"{t} {a if a <= 7 else 'out'} to {b if b <= 7 else 'out'}" for t, a, b in sorted(f["moves"], key=lambda m: m[2]))
        out.append(f"  {f['winner']} beats {f['loser']}: {mv or 'no seed changes'}")
    out += ["", f"Odds: {r['sims']:,} simulated finishes of each table. Live scores count as finals in the ratings too."]
    return "\n".join(out)


def by_hand(games, sets):
    for s in sets:
        m, sc = s.split("="); a, h = m.split("@"); x, y = map(int, sc.split("-"))
        hit = [g for g in games if (g["away"], g["home"]) == (a, h)]
        if not hit: raise SystemExit(f"--set {s}: no such game this week")
        hit[0].update({"as": x, "hs": y, "state": "in", "detail": "set by hand"})


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--games", default=str(ROOT / "raw/games.csv")); ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--scores"); ap.add_argument("--set", action="append", default=[]); ap.add_argument("--sims", type=int, default=5000)
    ap.add_argument("--window", help="HH:MM ET, the window's kickoff today (default: the latest one that has started)")
    ap.add_argument("--day", help="YYYY-MM-DD: every game of that date together, against the table before its first kickoff")
    ap.add_argument("--out", help="also save the result as JSON (visual/phone/nfl_live_picture.py draws it)")
    ap.add_argument("--json", action="store_true", help="print the result as one JSON line at the end")
    a = ap.parse_args(argv)
    start = dt.datetime.combine(dt.datetime.now(ET).date(), dt.time.fromisoformat(a.window), ET) if a.window else None
    if a.scores: js = json.loads(pathlib.Path(a.scores).read_text())
    else:
        with urllib.request.urlopen(ESPN, timeout=30) as r: js = json.load(r)
    games = board(js); by_hand(games, a.set)
    r = compute(pd.read_csv(a.games, low_memory=False), a.season, games, a.sims, start=start, day=dt.date.fromisoformat(a.day) if a.day else None)
    print(text(r))
    if a.json: print("JSON " + json.dumps(r, default=str))
    if a.out: pathlib.Path(a.out).write_text(json.dumps(r, indent=1, default=str))


if __name__ == "__main__":
    main()
