"""Single-game NFL preview cards: the Game of the Week, Thursday, Sunday and
Monday night, and every Saturday and holiday game (Eric, Dec 25 2026). Run by
.github/workflows/nfl-game-cards.yml. Design and wording: visual/phone/nfl_game_cards.py.

    python nfl/game_cards.py due                  # prints the game id to build now, or nothing
    python nfl/game_cards.py build <game_id>      # graphics/nfl/games/<game_id>_preview.json and its four cards
    python nfl/game_cards.py news <game_id>       # seconds until its inactives are out
    python nfl/game_cards.py wait <game_id>       # seconds until its posting time
    python nfl/game_cards.py preview [game_id]    # draws it into out/nfl-game-cards, never posts

Where the numbers come from, so nothing here disagrees with another post:
  the model's pick and score               Wednesday's posted preview (graphics/nfl/weekly/nfl_schedule_*.json); a pick never changes
  the pick's win chance                    the model run again now; the post says so when it moved 3 points or more
  Eric's pick                              nfl/data/eric_picks_2026.csv
  playoff chances                          the same season simulation, run again on the results so far
  league ranks and game log                nfl/game_preview.py, the full-page preview's own numbers
  market line and total                    nflverse; injuries: regulars ruled out, league report and ESPN today
"""
import datetime as dt, json, pathlib, sys, zoneinfo

ROOT = pathlib.Path(__file__).resolve().parents[1]
for p in (ROOT / "social", ROOT / "nfl", ROOT): sys.path.insert(0, str(p))
import pandas as pd   # noqa: E402

GAMES, WEEKLY, OUT = ROOT / "nfl/raw/games.csv", ROOT / "graphics/nfl/weekly", ROOT / "graphics/nfl/games"
ET = zoneinfo.ZoneInfo("America/New_York")
LIVE_FROM = "2026-12-25"   # first gameday that may post; None = nothing posts. Eric said go Dec 24 (Bills at Broncos first)
LEAD, LAST = 80, 30      # post 80 minutes before kickoff, never inside the last 30 (Eric, Jan 1 2027: under two hours, on the latest news)
NEWS = 88                # teams name their inactives 90 minutes out; the numbers are made after that
BUILD = 50               # a run may start this many minutes before the posting time, and waits for NEWS, so a late GitHub clock can't miss it
MOVED, BROKEN = .03, .25 # a win chance this far from Wednesday's is said out loud; this far and the inputs are more likely wrong than the news


def kickoff(r): return dt.datetime.fromisoformat(f"{r.gameday} {r.gametime}").replace(tzinfo=ET)


def post_at(r):
    return kickoff(r) - dt.timedelta(minutes=LEAD)


def posted_week(week):
    """Wednesday's preview for this week, as posted."""
    for f in sorted(WEEKLY.glob("nfl_schedule_*.json"), reverse=True):
        d = json.loads(f.read_text())
        if (d.get("facts") or {}).get("week") == week and d.get("cards"): return d
    return None


def holiday(day):
    """The name of the holiday on this date, or None: Thanksgiving and the Friday after, Christmas Eve and Day, New Year's Eve and Day."""
    d = pd.Timestamp(day)
    thursday = d - pd.Timedelta(days=1) if d.weekday() == 4 else d
    if d.month == 11 and d.weekday() in (3, 4) and 22 <= thursday.day <= 28: return "Thanksgiving"
    return {(12, 24): "Christmas Eve", (12, 25): "Christmas", (12, 31): "New Year's Eve", (1, 1): "New Year's Day"}.get((d.month, d.day))


def featured(g, week):
    """[(game_id, why)] in kickoff order: the Game of the Week, the last game on Thursday, Sunday and Monday nights,
    and every Saturday and holiday game (Eric, Dec 25)."""
    w = g[g.week == week].sort_values(["gameday", "gametime"]); P = posted_week(week); out = {}
    if P: out[P["cards"]["gotw"]["game_id"]] = "Game of the Week"
    for day, name in ((3, "Thursday night"), (6, "Sunday night"), (0, "Monday night")):
        x = w[(pd.to_datetime(w.gameday).dt.weekday == day) & (w.gametime >= "19:00")]
        if len(x): out.setdefault(x.iloc[-1].game_id, name)
    for r in w.itertuples():
        name = holiday(r.gameday) or ("Saturday" if pd.Timestamp(r.gameday).weekday() == 5 else None)
        if name: out.setdefault(r.game_id, name)
    return [(i, out[i]) for i in w.game_id if i in out]


def mark(gid): return ROOT / f"graphics/posted/nfl-{gid}_preview.json"
def is_posted(gid): d = json.loads(mark(gid).read_text()) if mark(gid).exists() else {}; return bool(d.get("x") and d.get("bluesky"))


def due(now, games=GAMES):
    import weekly as W
    g = W.load(games); t = g[(g.gameday == now.date().isoformat()) & ~g.done]
    if LIVE_FROM is None or now.date().isoformat() < LIVE_FROM or not len(t): return None
    if posted_week(int(t.week.iloc[0])) is None: sys.exit("HELD: no posted Wednesday preview for this week, so there is no pick to print")
    ok = [i for i, _ in featured(g, int(t.week.iloc[0]))]
    for r in t.sort_values("gametime").itertuples():
        if r.game_id in ok and not is_posted(r.game_id) and post_at(r) - dt.timedelta(minutes=BUILD) <= now <= kickoff(r) - dt.timedelta(minutes=LAST): return r.game_id
    return None


# ---------------------------------------------------------------- the numbers
POS = {"DE": "D-line", "DT": "D-line", "NT": "D-line", "T": "tackle", "OT": "tackle", "G": "guard", "C": "center", "LB": "linebacker",
       "OLB": "linebacker", "ILB": "linebacker", "CB": "cornerback", "S": "safety", "FS": "safety", "SS": "safety", "DB": "defensive back", "WR": "receiver",
       "TE": "tight end", "RB": "running back", "FB": "fullback", "QB": "quarterback", "K": "kicker", "P": "punter", "OL": "O-line", "DL": "D-line", "LS": "long snapper"}


def regulars(week, folder=ROOT / "nfl/raw/avail", season=2026):
    """{gsis_id: snap share} for players in on at least half the snaps over the last four games they played. Matched on player ids:
    the two files spell names differently (Greg and Gregory Rousseau)."""
    s = pd.read_csv(folder / f"snap_counts_{season}.csv"); s = s[(s.week < week) & (s.game_type == "REG")].sort_values("week")
    s["pct"] = s[["offense_pct", "defense_pct"]].max(axis=1); s = s[s.pct > 0]
    r = pd.read_csv(folder / f"roster_weekly_{season}.csv", low_memory=False, usecols=["gsis_id", "pfr_id"]).dropna().drop_duplicates("pfr_id").set_index("pfr_id").gsis_id
    m = s.groupby("pfr_player_id").pct.apply(lambda x: x.tail(4).mean())
    return {r[i]: v for i, v in m.items() if v >= .5 and i in r.index}


def injuries(teams, week, folder=ROOT / "nfl/raw/avail", season=2026):
    """{team: up to two regulars who may not play, [(name, position, status)]}, from the final report only. None when the feed has no
    final report for either team yet: practice notes mix in rest days, so they never stand in for it."""
    x = pd.read_csv(folder / f"injuries_{season}.csv", low_memory=False); x = x[(x.week == week) & x.team.isin(teams)]
    if not x.report_status.notna().any(): return None
    R = regulars(week, folder, season); order = ("Out", "Doubtful", "Questionable"); out = {t: [] for t in teams}
    for r in x[x.report_status.isin(order) & x.gsis_id.isin(R)].itertuples():
        out[r.team].append((order.index(r.report_status), -R[r.gsis_id], r.full_name, POS.get(r.position, r.position), r.report_status.lower()))
    return {t: [o[2:] for o in sorted(v)[:2]] for t, v in out.items()}


def out_now(teams, final, week, folder=ROOT / "nfl/raw/avail"):
    """Game day: the regulars who are out on ESPN's injury page or were on the final report. "Questionable" is settled by the time we post, so
    a player the page doesn't have as out is left off. The final report alone when the page can't be read."""
    import qb_starters as Q
    from visual.phone import nfl_game_cards as V
    if final is None: return None
    try: now = Q.report()
    except Exception as e: print(f"::warning::ESPN's injury page can't be read ({type(e).__name__}); only players already ruled out are listed"); now = []  # noqa: BLE001
    R = regulars(week, folder); ro = pd.read_csv(folder / "roster_weekly_2026.csv", low_memory=False, usecols=["gsis_id", "team", "week", "full_name"]).sort_values("week").drop_duplicates("gsis_id", keep="last")
    share = {(t, Q.key(n)): R[i] for i, t, n in zip(ro.gsis_id, ro.team, ro.full_name) if i in R}; out = {}
    for t in teams:
        x = {Q.key(n): (n, p, "out") for n, p, s in final[t] if s == "out"}
        for tm, n, p, s in now:
            if tm.endswith(V.N[t]) and s.lower() == "out" and (t, Q.key(n)) in share: x.setdefault(Q.key(n), (n, POS.get(p, p), "out"))
        out[t] = sorted(x.values(), key=lambda v: -share.get((t, Q.key(v[0])), 0))[:2]
    return out


def new_qbs(g, r):
    """{team: (starter, usual starter, points)} when the model docks a team for its quarterback."""
    import sim as SIM
    S = g[g.done & (g.week < r.week)]; usual = SIM.usual_qb(S)
    names = {q: n for a, b in (("home_qb_id", "home_qb_name"), ("away_qb_id", "away_qb_name")) for q, n in zip(S[a], S[b])}
    x = pd.read_csv(ROOT / "nfl/raw/avail/injuries_2026.csv", low_memory=False); x = set(x[(x.week == r.week) & (x.report_status == "Out")].gsis_id)   # listed to start, but ruled out
    return {t: (None if q in x or str(q).startswith("out:") else n, names.get(usual[t][0]), SIM.QB_PTS) for t, q, n in ((r.away_team, r.away_qb_id, r.away_qb_name), (r.home_team, r.home_qb_id, r.home_qb_name)) if SIM.qb_change(usual, t, q)}


def collect(gid, games=GAMES, cache=ROOT / "out/nfl-team-data", check=True):
    import game_preview as GP, weekly as W
    g = W.load(games); r = next(g[g.game_id == gid].itertuples()); a, h, wk = r.away_team, r.home_team, int(r.week)
    late = g[~g.done & (g.gameday < r.gameday)]
    if len(late) and check: sys.exit(f"HELD: no final score yet for {', '.join(late.game_id)}, so the chances would be out of date")
    P = posted_week(wk); c = next((x for x in P["cards"]["games"] if x["game_id"] == gid), None) if P else None
    if not c: sys.exit(f"HELD: {gid} is not in Wednesday's posted preview")
    R = W.sim_for(str(games)); sg = next(x for x in R["games"] if x["game_id"] == gid)
    p = sg["p_home"] if c["pick"] == h else 1 - sg["p_home"]
    if abs(p - c["p"]) > BROKEN and check: sys.exit(f"HELD: Wednesday's pick was {c['pick']} {c['p']:.0%}; the model now says {p:.0%}. Check the quarterbacks and the scores")
    chance = {t: {k: [R["teams"][t][k], *sg["swing"][t][k]] for k in ("playoffs", "division", "seed1", "sb")} for t in (a, h)}
    TD = GP.team_data(cache); RK = TD["ranks"]
    for t in (a, h):
        n = int(((g.home_team == t) | (g.away_team == t))[g.done].sum())
        if len(TD["logs"][t]) != n: sys.exit(f"HELD: {t} has played {n} games but the ranks cover {len(TD['logs'][t])}")
    ball = {o: [(lab, int(RK[f"{x}"][o]), int(RK[f"{y}"][d])) for lab, x, y in (("EPA per play", "o_epa", "d_epa"), ("Passing", "o_pass_epa", "d_pass_epa"),
                ("Running", "o_rush_epa", "d_rush_epa"), ("Third downs", "o_third", "d_third"), ("Red zone", "rz_off", "rz_def"))] for o, d in ((a, h), (h, a))}
    e = W.eric_for_week(wk).get(gid); k = kickoff(r); num = lambda v: float(v) if pd.notna(v) else None
    return {"game_id": gid, "week": wk, "away": a, "home": h, "why": dict(featured(g, wk)).get(gid, "Preview"), "when": "tonight" if k.hour >= 17 else "today",
            "kick": f"{k:%a, %b} {k.day} · {k.hour % 12 or 12}:{k:%M %p} ET", "clock": f"{k.hour % 12 or 12}:{k:%M %p} ET", "stadium": r.stadium if isinstance(r.stadium, str) else "",
            "rec": {t: W.wl(W.records(g)[t]) for t in (a, h)}, "pick": {"team": c["pick"], "pts": c["score"], "p": p, "was": c["p"]},   # the pick stays as posted, its win chance is today's
            "eric": {"team": e[0], "pts": [e[1], e[3]]} if e else None, "market": {"line": num(r.spread_line), "total": num(r.total_line)}, "chance": chance,
            "log": {t: [{"week": x["week"], "opp": x["opp"], "home": x["home"], "m": x["pf"] - x["pa"]} for x in TD["logs"][t]] for t in (a, h)},
            "ball": ball, "st": {t: int(RK["st"][t]) for t in (a, h)}, "injuries": out_now((a, h), injuries((a, h), wk), wk), "new_qb": new_qbs(g, r)}


# ---------------------------------------------------------------- caption and files
def caption(D):
    from run import TAG
    from visual.phone import nfl_game_cards as V
    N = V.N; a, h, P = D["away"], D["home"], D["pick"]; _, _lead, rest = V.stake_line(D)
    first = f"Our model has the {N[P['team']]} by {P['pts'][0] - P['pts'][1]}, {P['pts'][0]}-{P['pts'][1]}."
    if V.moved(D): first = f"Our model picked the {N[P['team']]} on Wednesday, {P['pts'][0]}-{P['pts'][1]}. Their chance to win is now {V.W.pc(P['p'])}, {'up' if P['p'] > P['was'] else 'down'} from {V.W.pc(P['was'])}."
    if not _: rest = " ".join(" ".join(x[1:]) for x in V.won_line(D)[:1])   # nothing on the line: lead with the matchup
    s = f"{first} {rest}"; head = f"{N[a]} at {N[h]}, {D['clock']}"
    tags = " ".join(["#FinePrintSports", "#NFL", f"#{TAG[a]}", f"#{TAG[h]}"])
    if len(f"{head}\n\n{s}\n\n{tags}") > 275 and " with a loss." in rest: s = f"{first} {rest[:rest.index(' with a loss.') + 13]}"
    if len(f"{head}\n\n{s}\n\n{tags}") > 275: s = first
    return f"{head}\n\n{s}\n\n{tags}", s, head


def league(D, games=GAMES):
    """What the four cards say about the league, for social/league_check.py: both records and streaks, the kickoff, the starters."""
    import league_block as LB, weekly as W
    g = W.load(games); r = g[g.game_id == D["game_id"]]; x = next(r.itertuples())
    qb = {t: (D["new_qb"][t][0] if t in D.get("new_qb", {}) else n) for t, n in ((x.away_team, x.away_qb_name), (x.home_team, x.home_qb_name))}
    return LB.block(g, [D["away"], D["home"]], streaks=True, games=r, qbs=qb)


def build(gid, out=OUT, check=True):
    from PIL import Image
    from visual.cards import render
    from visual.phone import nfl_game_cards as V
    from visual.platforms import CARD_TALL
    import copycheck
    f = out / f"{gid}_preview.json"   # the suffix keeps it apart from the game's recap file
    if out == OUT and mark(gid).exists() and f.exists(): print("one platform is already out: keeping its cards and caption"); return
    D = collect(gid, check=check); text, plain, head = caption(D); bad = copycheck.problems(text)
    if bad: sys.exit(f"HELD: caption: {'; '.join(bad)}\n{text}")
    C = V.cards(D); pngs = render([p for p, _ in C], out / f"{gid}_preview", size=CARD_TALL)   # strict: text cut off, too small or past the edge stops here
    for p in pngs:
        if Image.open(p).size != (1080, 1440): sys.exit(f"HELD: {p.name} is the wrong size")
    f.write_text(json.dumps({"text": text, "alt": C[0][1], "png": pngs[0].name, "more": [[p.name, x] for p, (_, x) in zip(pngs[1:], C[1:])], "headline": head, "plain": plain,
                             "facts": {"rules": "Never change a score, a percent, or which result (win or loss) a percent goes with.", **D},
                             "league": league(D)}, indent=1, ensure_ascii=False) + "\n")
    print(text)


def preview(gid=None):
    import weekly as W
    g = W.load(GAMES); left = g[~g.done]
    if not gid:
        ids = [i for w in sorted(left.week.unique()) if posted_week(int(w)) for i, _ in featured(g, int(w)) if i in set(left.game_id)]
        if not ids: print("no featured game left in a week with a posted preview: nothing to draw"); return
        gid = ids[0]
    out = ROOT / "out/nfl-game-cards"; out.mkdir(parents=True, exist_ok=True); build(gid, out=out, check=False)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "due": print(due(dt.datetime.now(ET)) or "")
    elif a[0] == "build": OUT.mkdir(parents=True, exist_ok=True); build(a[1])
    elif a[0] in ("wait", "news"):
        import weekly as W
        r = next(W.load(GAMES).query("game_id == @a[1]").itertuples()); at = post_at(r) if a[0] == "wait" else kickoff(r) - dt.timedelta(minutes=NEWS)
        print(max(0, int((at - dt.datetime.now(ET)).total_seconds())))
    else: preview(*a[1:2])
