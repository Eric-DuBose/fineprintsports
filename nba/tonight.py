"""NBA 'Tonight' preview graphic — Press Box house style, modelled on the NHL desk's tonight.py.

  python3 nba/tonight.py --date 2026-12-07            # reads nba/data/standings_<D-1>.csv + slate_<D>.csv
  python3 nba/tonight.py --date 2026-12-07 --headline 'The <em>Play-In</em> Shuffle'

The page is tonight_page.py, shared with the NHL (approved by Eric, Dec 22 2026). Each game: modeled winner (logo, full name,
xx.x%), a callout for both teams, the season series, a seeding line only when tonight moves a team (every win/loss combination
run through the conference table), who is out and what it costs, and six numbers with league rank and last 10.
Game of the Night: the highest score for quality + closeness + seeding stakes (see gotn_score).
Wording follows Eric's rule: positioning, not verdicts, early in the season.
"""
import argparse, json, csv, datetime as dt, html, itertools, pathlib, re, sys
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent
REPO = ROOT.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(ROOT))
from teams import ESPN_ABBR  # noqa: E402

SLATE = None
TO_ESPN = {v: k for k, v in ESPN_ABBR.items() if k not in ("PHO", "BRK", "CHO")}


import standings as S  # noqa: E402
import cup  # noqa: E402

ORD = lambda n: f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


# ---------- seeding scenarios ----------
def seeds_after(rows, results):
    """results: {team: +1 win / -1 loss}. Returns {team: seed} with ties held in today's order."""
    out = {}
    for conf in S.CONFS:
        team = [t for t in rows if t["conf"] == conf]  # already in today's order
        def pct(t):
            w, l = t["w"], t["l"]
            r = results.get(t["team"])
            if r == 1:
                w += 1
            elif r == -1:
                l += 1
            return w / (w + l)
        for i, t in enumerate(sorted(team, key=lambda t: -pct(t)), 1):
            out[t["team"]] = i
    return out


def scenarios(rows, games):
    """Exhaustive: for each team playing, the set of seeds it can finish the night with after a win and a loss."""
    res = {t: {1: set(), -1: set()} for g in games for t in (g["away"], g["home"])}
    for combo in itertools.product((0, 1), repeat=len(games)):
        results = {}
        for g, home_wins in zip(games, combo):
            results[g["home"]], results[g["away"]] = (1, -1) if home_wins else (-1, 1)
        sd = seeds_after(rows, results)
        for t, r in results.items():
            res[t][r].add(sd[t])
    return res


# ---------- notes ----------
# ---------- shot-quality form (Fine Print Margin) ----------
XM = ROOT / "data" / "xmargin.csv"


def xmargins():
    """Expected margin per final, the same number the game recap prints (models.replay_points; cached in nba/data/xmargin.csv,
    only new games are computed)."""
    import models as M
    done = {}
    if XM.exists():
        done = {r["game_id"]: float(r["xm"]) for r in csv.DictReader(open(XM))}
    new = [g for g in M.GAMES.itertuples() if str(g.game_id) not in done]
    for g in new:
        try:
            e = M.replay_points(g.game_id)
            done[str(g.game_id)] = e[g.home] - e[g.away]
        except Exception as err:  # noqa: BLE001  (a game with no shot data is skipped, and the skip is logged)
            print(f"xmargin: skipped {g.game_id} ({g.away} at {g.home}, {g.date_et}): {type(err).__name__} {err}")
    if new:
        with open(XM, "w", newline="") as f:
            w = csv.writer(f); w.writerow(["game_id", "xm"])
            w.writerows(sorted(done.items()))
    return done


def fpm_table(date, n=None):
    """{team: average Fine Print Margin per game} over each team's last n finals before date (all if n is None)."""
    import models as M
    xm = xmargins()
    G = M.GAMES[M.GAMES.date_et < str(date)].sort_values("date_et")
    per = {}
    for g in G.itertuples():
        x = xm.get(str(g.game_id))
        if x is None:
            continue
        per.setdefault(g.home, []).append(x); per.setdefault(g.away, []).append(-x)
    return {t: float(np.mean(v[-n:] if n else v)) for t, v in per.items() if len(v) >= 4}


# ---------- the comparison panel ----------


def stat_tables(date):
    """{window: {stat: {team: value}}} for YTD and the last 10 games."""
    import predict as P
    out = {}
    for win, n in (("ytd", None), ("l10", 10)):
        prof = P.profile(str(date), n)
        d = {k: prof[k].to_dict() for k in ("net", "ortg", "drtg", "efg", "tovr", "orbr")}
        d["fpm"] = fpm_table(date, n)
        out[win] = d
    return out


THRESH = {"net": 1.0, "ortg": 1.0, "drtg": 1.0, "fpm": 1.0, "efg": 0.01, "tovr": 0.01, "orbr": 0.01}


# ---------- notes for the card ----------
# ---------- Game of the Night: modeled, with the reason on the card ----------
def gotn_score(g, A, H, sc, rk):
    """0-100. Quality 40 (how good both teams are by our net-rating rank), closeness 30 (our projected margin),
    stakes 20 (seeding movement, crossing the 1st/6th/10th lines), form 10 (hot teams). Returns (score, why)."""
    n = len(rk)
    q = (1 - (rk[A["code"]] + rk[H["code"]]) / (2 * (n - 1))) * 40
    m = abs(g["pred"]["margin"])
    close = max(0.0, 1 - m / 10) * 30
    swing = sum(max(sc[t][-1]) - min(sc[t][1]) for t in (A["team"], H["team"]))
    lines = sum(1 for t in (A, H) for ln in (1, 6, 10) if min(sc[t["team"]][1]) <= ln < max(sc[t["team"]][-1]))
    stakes = min(20.0, min(swing, 6) * 1.5 + lines * 4)
    hot = sum(5 for t in (A, H) if t["streak"][0] == "W" and int(t["streak"][1:] or 0) >= 4)
    why = []
    worst = max(rk[A["code"]], rk[H["code"]])
    if worst < 5:
        why.append("two top-5 teams by net rating")
    elif worst < 10:
        why.append("two top-10 teams by net rating")
    elif worst < n / 2:
        why.append("two teams from the top half by net rating")
    if close >= 18:
        why.append(f"a projected {m:.0f}-point game" if m >= 1 else "a projected toss-up")
    if lines:
        why.append("seeding lines in play")
    if hot:
        why.append("a team on a long win streak")
    return q + close + stakes + min(hot, 10), " · ".join(why[:2])


def prepare(date):
    """Everything the card needs for one date: standings table, slate with predictions, stat tables, injuries."""
    import predict as P
    import models as M
    last = date - dt.timedelta(days=1)
    rows = S.load_csv(ROOT / "data" / f"standings_{last}.csv")
    confs = S.compute(rows)
    rows = [t for c in S.CONFS for t in confs[c]]  # today's order
    T = {t["team"]: t for t in rows}
    for t in rows:
        t["code"] = TO_ESPN.get(t["team"], t["team"])
    games = list(csv.DictReader(open(SLATE or ROOT / "data" / f"slate_{date}.csv")))
    if not games:
        raise SystemExit(f"no games on {date}")
    # back-to-backs: teams in last night's finals, from the season tables already loaded (ESPN codes, as games.csv).
    # The card used to read nba/data/games_<last>.csv, which exists for few dates, and then assumed no back-to-backs.
    # (models.back_to_back, the same test the recap's pregame number uses)
    y = M.GAMES[M.GAMES.date_et == last.isoformat()]
    if y.empty and (M.GAMES.date_et < last.isoformat()).any():
        print(f"note: no finals on {last} in nba/data/games.csv; no team is marked on a back-to-back")
    xmargins()   # bring the shot-quality cache up to date for the stat tables
    rating = P.ratings(str(date)); prof = P.profile(str(date))
    inj = P.fetch_injuries(date)
    vals = P.player_values(str(date)) if (inj and not M.AVAILABILITY) else None   # the legacy cost only
    for g in games:
        h, a = TO_ESPN.get(g["home"], g["home"]), TO_ESPN.get(g["away"], g["away"])
        g["b2b"] = [t for t in (g["away"], g["home"]) if M.back_to_back(TO_ESPN.get(t, t), str(date))]
        g["pred"] = P.predict(h, a, str(date), rating=rating, prof=prof,
                              b2b=[TO_ESPN.get(t, t) for t in g["b2b"]], inj=inj, vals=vals,
                              neutral=cup.neutral(date, h, a))
        g["p_home"], g["margin"] = g["pred"]["p_home"], g["pred"]["margin"]
        # availability term above 4 points: a human look before the post (Model Reviewer F3, Dec 12 2026)
        term = g["pred"].get("inj_pts_away", 0) - g["pred"].get("inj_pts_home", 0)
        if M.AVAILABILITY and abs(term) > 4:
            print(f"::notice::NBA {g['away']} at {g['home']}: availability moves the margin {term:+.1f} points; "
                  "check the injury notes before the 5 PM post")
    try:
        shadow_log(date, games, inj)
    except Exception as e:  # noqa: BLE001  (the card never waits on the shadow log)
        print("availability shadow log failed:", e)
    rk = {c: i for i, c in enumerate(prof.net.sort_values(ascending=False).index)}
    return T, rows, games, rk, inj, stat_tables(date)


SHADOW = ROOT / "data" / "availability_shadow.csv"


def shadow_log(date, games, inj):
    """Pre-registered forward test (Dec 12 2026, docs/whitepapers/review/nba-injuries.md): for every game on the card,
    the posted home chance and the one the other availability path gives (models.AVAILABILITY flipped: version 3 or
    the Dec 9 Game Score cost), from the same report. Never posted; scored at each monthly run. One row per game and
    date (a re-render replaces the day's rows)."""
    import predict as P
    import models as M
    on = M.AVAILABILITY
    other = {}
    try:
        M.AVAILABILITY = not on
        rt = P.ratings(str(date))
        vals = P.player_values(str(date)) if (inj and not M.AVAILABILITY) else None
        for g in games:
            h, a = TO_ESPN.get(g["home"], g["home"]), TO_ESPN.get(g["away"], g["away"])
            other[(g["away"], g["home"])] = P.predict(h, a, str(date), rating=rt, b2b=[TO_ESPN.get(t, t) for t in g["b2b"]],
                                                      inj=inj, vals=vals, neutral=cup.neutral(date, h, a))["p_home"]
    finally:
        M.AVAILABILITY = on
    cols = ["date", "away", "home", "posted", "p_v3", "p_v2", "report_entries"]
    old = [r for r in csv.DictReader(open(SHADOW))] if SHADOW.exists() else []
    old = [r for r in old if r["date"] != str(date)]
    for g in games:
        mine, oth = g["p_home"], other[(g["away"], g["home"])]
        old.append({"date": str(date), "away": g["away"], "home": g["home"], "posted": "v3" if on else "v2",
                    "p_v3": f"{(mine if on else oth):.6f}", "p_v2": f"{(oth if on else mine):.6f}",
                    "report_entries": len(inj or [])})
    with open(SHADOW, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(old)


def tv(g):
    """National games only; a local broadcast needs no label."""
    return "" if "local" in g["tv"].lower() else g["tv"]


# ---------- the shared Tonight page (tonight_page.py) ----------
import pandas as pd
import tonight_page as TP
import logo_ink
FULL = {t: v[2] for t, v in __import__("teams").TEAMS.items()}
NICK = {t: ("Trail Blazers" if t == "POR" else v.split()[-1]) for t, v in FULL.items()}
PB = pd.read_csv(ROOT / "data" / "player_box.csv", dtype={"game_id": str})


METRICS = [("ortg", "Points per 100", "OFFENSE", True, "{:.1f}"), ("drtg", "Allowed per 100", "DEFENSE", False, "{:.1f}"), ("fpm", "Shot quality", "SHOT QUAL", True, "{:+.1f}"),
           ("efg", "Shooting eFG%", "eFG%", True, "{:.1f}"), ("tovr", "Turnover %", "TOV%", False, "{:.1f}"), ("orbr", "Off. rebound %", "REB%", True, "{:.1f}")]


def tcell(k, code, hi, fmt, tabs):
    ytd, l10 = tabs["ytd"][k], tabs["l10"][k]; m = 100 if k in ("efg", "tovr", "orbr") else 1
    r = 1 + sorted(ytd, key=lambda t: -ytd[t] if hi else ytd[t]).index(code); d = (l10[code] - ytd[code]) * (1 if hi else -1)
    cls, ar = ("fl", "▬") if abs(d) < THRESH[k] else ("up", "▲") if d > 0 else ("dn", "▼")
    z = lambda v: fmt.format(m * v) if any(c in "123456789" for c in fmt.format(m * v)) else "0.0"
    return dict(v=z(ytd[code]), rank=ORD(r), l10=z(l10[code]), cls=cls, arrow=ar)


def recent(code, date):
    import models as M
    g = M.GAMES[(M.GAMES.date_et < str(date)) & ((M.GAMES.home == code) | (M.GAMES.away == code))].sort_values("date")
    return [dict(gid=r.game_id, day=r.date_et, home=r.home == code, opp=r.away if r.home == code else r.home,
                 pf=int(r.home_score if r.home == code else r.away_score), pa=int(r.away_score if r.home == code else r.home_score)) for r in g.itertuples()]


def form(t, date, b2b):
    n = int(t["streak"][1:]) if t["streak"][1:].isdigit() else 0
    if n >= 4: return f"{'has won' if t['streak'][0] == 'W' else 'has lost'} {n} straight" + (" and played last night" if b2b else "")
    w10 = int(t["l10"].split("-")[0])
    if w10 >= 7 or w10 <= 3: return f"is {t['l10']} in its last 10" + (" and played last night" if b2b else "")
    x = recent(t["code"], date)[-1]; d = (date - dt.date.fromisoformat(x["day"])).days
    dy = "last night" if d == 1 else f"on {dt.date.fromisoformat(x['day']):%A}"
    opp = __import__("teams").TEAMS[__import__("teams").abbr(x["opp"])][0].replace("LA Lakers", "the Lakers").replace("LA Clippers", "the Clippers")
    return f"{'beat' if x['pf'] > x['pa'] else 'lost to'} {opp} {max(x['pf'], x['pa'])}-{min(x['pf'], x['pa'])} {dy}"


def star(t, date, out, least=25):
    """The player carrying the team right now: 25+ points a game over the team's last 5 (4 or more played, not on the out list)."""
    ids = [g["gid"] for g in recent(t["code"], date)[-5:]]
    b = PB[PB.game_id.isin(ids) & (PB.team == t["code"]) & (PB.dnp != True)]   # noqa: E712
    b = b.assign(PTS=pd.to_numeric(b.PTS, errors="coerce")).groupby("name").PTS.agg(["mean", "size"])
    b = b[(b["size"] >= 4) & ~b.index.isin(out)].sort_values("mean", ascending=False)
    if len(b) and b["mean"].iloc[0] >= least:
        n = int(b["size"].iloc[0]); return f"{b.index[0]} has averaged {b['mean'].iloc[0]:.0f} points in {'the last 5' if n == 5 else '4 of the last 5'}"
    return None


def trait(t, rows, home, lead):
    """Home or road record, or scoring, whichever sits closest to the top or bottom of the league."""
    nk, best = NICK[TK(t)], []
    pct = lambda r: (lambda w, l: w / max(w + l, 1))(*map(int, r.split("-")))
    for f, lab, v, hi in (("home" if home else "away", "at home" if home else "on the road", lambda x: pct(x["home" if home else "away"]), True),
                          ("ppg", None, lambda x: float(x["ppg"]), True), ("opp_ppg", None, lambda x: float(x["opp_ppg"]), False)):
        o = sorted((v(x) for x in rows), reverse=hi); r = 1 + o.index(v(t)); tie = o.count(v(t)) > 1; n = len(rows)
        lo = n + 1 - (r + o.count(v(t)) - 1)
        good = r <= lo; k = min(r, lo); pl = ("tied for " if tie else "") + (ORD(k) + "-" if k > 1 else "")
        if lab: s = f"The {nk} are {t[f]} {lab}, {pl}{'best' if good else 'worst'} in the NBA"
        elif f == "ppg": s = f"The {nk} score {float(t[f]):.1f} points a game, {pl if pl else 'the '}{'most' if good else 'fewest'} in the NBA"
        else: s = f"The {nk} allow {float(t[f]):.1f} points a game, {pl if pl else 'the '}{'fewest' if good else 'most'} in the NBA"
        best.append((k, s))
    k, s = min(best, key=lambda x: x[0])
    return (star(t, *lead, least=15) if k > 6 else None) or s   # a middle-of-the-pack rank is no story: name the leading scorer


TK = lambda t: ESPN_ABBR.get(t["team"], t["team"])


def series(A, H, date):
    import predict as P
    gs = P.head_to_head(A["code"], H["code"], str(date))
    if not gs: return "First meeting this season."
    w = {A["code"]: 0, H["code"]: 0}
    for _, h, a, hs, as_ in gs: w[h if hs > as_ else a] += 1
    wa, wh = w[A["code"]], w[H["code"]]
    if len(gs) == 1: return f"{(A if wa else H)['name']} won the first meeting {max(gs[0][3:])}-{min(gs[0][3:])}."
    if wa == wh: return f"The season series is tied {wa}-{wh}."
    return f"{(A if wa > wh else H)['name']} leads the season series {max(wa, wh)}-{min(wa, wh)}."


def stakes(A, H, sc):
    """What tonight does to the seeding, only when a win or a loss moves a team."""
    out = []
    for t in (A, H):
        w, l = sc[t["team"]][1], sc[t["team"]][-1]
        if len(w) != 1 or len(l) != 1 or w == l: continue
        up, dn, nm = min(w), max(l), html.escape(t["name"])
        if up < t["seed"] and dn > t["seed"]: out.append(f"{nm} is {ORD(t['seed'])} in the {t['conf']}: {ORD(up)} with a win, {ORD(dn)} with a loss.")
        elif up < t["seed"]: out.append(f"A win moves {nm} from {ORD(t['seed'])} to {ORD(up)} in the {t['conf']}.")
        elif dn > t["seed"]: out.append(f"A loss drops {nm} from {ORD(t['seed'])} to {ORD(dn)} in the {t['conf']}.")
    return out[:1]


REPORT = [True]      # False when ESPN's injury report could not be read at all: the page then says so instead of "no key player out"


def who_is_out(t, rows_, ink):
    lab = lambda s: "missed last game" if s == "missed last 1" else s.lower().replace("day-to-day", "day to day") + (" games" if s.startswith("missed") else "")
    if not rows_: return (html.unescape(t["name"]), ink, f'<span style="color:#6E655A;font-weight:600">{"no key player out" if REPORT[0] else "no injury report"}</span>')
    n, s, p = rows_[0]; more = f' <span style="color:#6E655A;font-weight:600">+{len(rows_) - 1} more</span>' if len(rows_) > 1 else ""
    tot = max(1, round(sum(r[2] for r in rows_)))
    return (n, ink, f'<span style="display:flex;gap:14px;align-items:baseline"><span style="color:#6E655A;font-weight:600">{lab(s)}{more}</span><b style="color:{ink};font-size:19px">\u2212{tot}</b></span>')


def game(g, T, rows, sc, date, tabs):
    A, H = T[g["away"]], T[g["home"]]; pr = g["pred"]; ca, ch = logo_ink.inks("nba", TK(A), TK(H))
    b2b = lambda t: t["team"] in g.get("b2b", [])
    side = lambda t, c: dict(abbr=TK(t), city=t["name"], full=FULL[TK(t)], ink=c, sub=f'{t["w"]}-{t["l"]} · {ORD(t["seed"])} {t["conf"]}', subs=f'{t["w"]}-{t["l"]}')
    def note(t, home, out):
        o = [r[0] for r in out]; f = form(t, date, b2b(t))
        if t["name"].startswith("LA "): f = re.sub("^is ", "are ", re.sub("^has ", "have ", f)).replace("its last", "their last")
        return f"<b>{html.escape(t['name'].replace('LA ', 'The ', 1) if t['name'].startswith('LA ') else t['name'])}</b> {f}. {star(t, date, o) or trait(t, rows, home, (date, o))}."
    st = [(l, s, tcell(k, A["code"], hi, f, tabs), tcell(k, H["code"], hi, f, tabs)) for k, l, s, hi, f in METRICS]
    conf = f'{A["conf"].upper()} VS {H["conf"].upper()}' if A["conf"] != H["conf"] else f'{A["conf"].upper()}ERN CONFERENCE'
    hh, mm = map(int, g["time_et"].split(":")); p = pr["p_home"]
    return dict(time=g["time_et"], order=(hh + (12 if hh < 11 else 0), mm), tv=tv(g), gotn=bool(g.get("gotn")),
                tags=(["NBA CUP FINAL" if g.get("cup") else "GAME OF THE NIGHT"] if g.get("gotn") else []) + [conf], away=side(A, ca), home=side(H, ch),
                fav="home" if p >= .5 else "away", pct=100 * max(p, 1 - p),
                notes=dict(away=note(A, False, pr["inj_away"]), home=note(H, True, pr["inj_home"]), both=[series(A, H, date)] + stakes(A, H, sc)),
                box=dict(title="WHO IS OUT", sub="POINTS IT COSTS THE TEAM", rows=[who_is_out(A, pr["inj_away"], ca), who_is_out(H, pr["inj_home"], ch)]), stats=st, short=st)


NUM = {1: "One", 2: "Two", 3: "Three", 4: "Four", 5: "Five", 6: "Six", 7: "Seven", 8: "Eight", 9: "Nine", 10: "Ten", 11: "Eleven", 12: "Twelve", 13: "Thirteen", 14: "Fourteen", 15: "Fifteen"}


def strip(rows, playing):
    """Three numbers under the headline, from tonight's teams: the longest win streak, the best record, the longest losing streak."""
    P_ = [t for t in rows if t["team"] in playing]; n = lambda t, k: int(t["streak"][1:]) if t["streak"][0] == k else 0
    w, l = max(P_, key=lambda t: n(t, "W")), max(P_, key=lambda t: n(t, "L")); b = max(P_, key=lambda t: t["w"] / (t["w"] + t["l"]))
    top = max(t["w"] / (t["w"] + t["l"]) for t in rows) == b["w"] / (b["w"] + b["l"])
    def who(k, m):
        ts = [t["name"].replace("LA ", "the ") for t in P_ if n(t, k) == m]
        return " and ".join(ts) if len(ts) < 3 else f"{len(ts)} teams"
    won, lost = who("W", n(w, "W")), who("L", n(l, "L"))
    return [(n(w, "W"), f"<strong>Straight wins</strong> for {won}, the longest streak playing tonight."),
            (f"{b['w']}-{b['l']}", f"<strong>{b['name']}'s record</strong>, the best {'in the NBA' if top else 'of any team tonight'}."),
            (n(l, "L"), f"<strong>Straight losses</strong> for {lost}, the longest skid tonight.")]


def render(date, headline, out, source, asof=None):
    T, rows, games, rk, inj, tabs = prepare(date); REPORT[0] = bool(inj); sc = scenarios(rows, games)
    for g in games:
        g["cup"] = cup.neutral(date, g["away"], g["home"]); g["score"], g["why"] = gotn_score(g, T[g["away"]], T[g["home"]], sc, rk)
    best = max(games, key=lambda g: g["score"]); best["gotn"] = True
    gf = ROOT / "data" / f"gotn_{date}.json"   # read by nba/live.py: that game's recap gets the Game of the Night treatment
    gf.write_text(json.dumps({"date": str(date), "away": best["away"], "home": best["home"]}) + "\n")
    if not headline and cup.cup_final_on(date, games): headline = "NBA Cup <em>Final</em>"
    gs = [game(g, T, rows, sc, date, tabs) for g in sorted(games, key=lambda g: (not g.get("gotn"), -g["score"]))]
    n = len(gs); first = min(gs, key=lambda g: g["order"])["time"]; last = date - dt.timedelta(days=1)
    out.parent.mkdir(parents=True, exist_ok=True)
    TP.render(out, "nba", "basketball", f"TONIGHT IN THE NBA · {date:%A}, {date:%b} {date.day} · {n} GAME{'' if n == 1 else 'S'}".upper(),
          headline or f"{NUM[n]} Game{'' if n == 1 else 's'}, Starting at <em>{first}</em>", f"{date:%b} {date.day}, {date.year}", f"{last:%b} {last.day}",
          strip(rows, {t for g in games for t in (g["away"], g["home"])}), gs,
          "<b>Win chance</b> is our model: scoring margin against the schedule, home court, back-to-backs, injuries. <b>Last 10</b>: ▲ better than the season, ▼ worse, ▬ about the same. "
          "<b>Shot quality</b>: the margin a team's shots usually produce. <b>Who is out</b>: ESPN report" + (f" as of {asof}" if asof else "") + " and recent games missed.", f"<b>TV</b> national only<br>Data: {html.escape(source)}")
    print("wrote", out, "· GOTN", best["away"], "@", best["home"], "·", best["why"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--headline", help="optional; default is 'Ten Games, Starting at 7:00'")
    ap.add_argument("--source", default="ESPN")
    ap.add_argument("--out")
    ap.add_argument("--asof", help="when the injury list was read, printed when it could not be read again before posting")
    ap.add_argument("--slate", help=argparse.SUPPRESS)  # layout tests with a longer slate
    a = ap.parse_args()
    d = dt.date.fromisoformat(a.date)
    SLATE = a.slate
    render(d, a.headline, (pathlib.Path(a.out) if a.out else REPO / "out" / f"nba_tonight_{d}.png").resolve(), a.source, a.asof)
