"""NBA 'Tonight' preview graphic — Press Box house style, modelled on the NHL desk's tonight.py.

  python3 nba/tonight.py --date 2026-12-07            # reads nba/data/standings_<D-1>.csv + slate_<D>.csv
  python3 nba/tonight.py --date 2026-12-07 --headline 'The <em>Play-In</em> Shuffle'

Each card: tag, tip time and TV, both teams (record and seed), the Fine Print win probability bar, then:
  - seeding: every win/loss combination of tonight's games run through the conference table (exhaustive),
    so "Win → 9th" is true whatever else happens tonight; ranges mean it depends on other games
  - our line (nba/model.py) next to ESPN's when one is posted
  - form: streaks, last 10, and the record-vs-margin note when it's big
Game of the Night: the highest score for quality + closeness + seeding stakes (see gotn_score).
Wording follows Eric's rule: positioning, not verdicts, early in the season.
"""
import argparse, json, csv, datetime as dt, html, itertools, pathlib, subprocess, sys
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent
REPO = ROOT.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(ROOT))
from brand import masthead_html, team_logo  # noqa: E402
from teams import team_ink, team_inks  # noqa: E402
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


def seed_txt(s):
    lo, hi = min(s), max(s)
    return ORD(lo) if lo == hi else f"{ORD(lo)}–{ORD(hi)}"


def zone(seed):
    return "playoff position" if seed <= 6 else "play-in position" if seed <= 10 else "outside the play-in"


def seed_bullet(t, sc, conf):
    w, l = sc[t["team"]][1], sc[t["team"]][-1]
    nm = f"<b>{html.escape(t['name'])}</b>"
    if w == l and len(w) == 1:
        return f"{nm} stays {ORD(t['seed'])} in the {conf} either way"
    win = f"win → {seed_txt(w)}"
    if zone(min(w)) != zone(t["seed"]):
        win += f" (can climb into {zone(min(w))})"
    loss = f"loss → {seed_txt(l)}"
    if zone(max(l)) != zone(t["seed"]):
        loss += f" (can drop {'out of the play-in' if max(l) > 10 else 'into the play-in'})"
    bits = [win, loss]
    return f"{nm} ({ORD(t['seed'])}): " + " · ".join(bits)


# ---------- notes ----------
def form_note(t):
    n = int(t["streak"][1:]) if t["streak"][1:].isdigit() else 0
    nm = f"<b>{html.escape(t['name'])}</b>"
    if n >= 4:
        return f"{nm} {'has won' if t['streak'][0] == 'W' else 'has lost'} {n} straight"
    w10 = int(t["l10"].split("-")[0])
    if w10 >= 8:
        return f"{nm} is {t['l10']} in its last 10"
    if w10 <= 2:
        return f"{nm} is {t['l10']} in its last 10"
    return None


def luck_note(t):
    luck = t["luck"]
    if abs(luck) < 2.5:
        return None
    nm = f"<b>{html.escape(t['name'])}</b>"
    rec = f"{round(t['xw'])}-{t['gp'] - round(t['xw'])}"
    if luck > 0:
        return f"<b>Fine print:</b> {nm} is {t['w']}-{t['l']}, but its margin says {rec}"
    return f"<b>Fine print:</b> {nm} is {t['w']}-{t['l']}; its margin says {rec}, better than the record"


def line_note(g, A, H):
    m = g["margin"]
    fav, by = (H, m) if m >= 0 else (A, -m)
    by = round(by * 2) / 2
    ours = "<b>Our line:</b> pick'em" if by < 1 else f"<b>Our line:</b> {html.escape(fav['name'])} by {by:g}"
    if g.get("line"):
        ours += f" · ESPN: {html.escape(g['line'])}"
    return ours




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
ROWS = [("ortg", "Offense", True, "{:.1f}"), ("drtg", "Defense", False, "{:.1f}"),
        ("fpm", "Shot quality", True, "{:+.1f}"), ("efg", "Shooting eFG%", True, "{:.1%}"),
        ("tovr", "Turnover %", False, "{:.1%}"), ("orbr", "Off. rebound %", True, "{:.1%}"),
        ("net", "Net rating", True, "{:+.1f}")]
NROWS = {"full": 7, "mid": 4, "dense": 3, "tiny": 2}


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


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def num(v, fmt):
    """A number as printed: true minus sign, and a value that rounds to zero never shows a sign (-0.0, +0.0)."""
    s = fmt.format(v)
    if not any(c in "123456789" for c in s):
        s = s.lstrip("+-")
    return s.replace("-", "−")


def cells(stat, tabs, code, better_hi, fmt):
    """HTML for one team on one stat row: the number (year to date), rank in the league (1 = best), last-10 number with a trend arrow."""
    ytd, l10 = tabs["ytd"][stat], tabs["l10"][stat]
    if code not in ytd:
        return '<span></span><span></span><span></span>'
    order = sorted(ytd, key=lambda t: -ytd[t] if better_hi else ytd[t])
    rank = order.index(code) + 1
    f = lambda v: num(v, fmt)
    out = f'<span class="n">{f(ytd[code])}</span><span class="rk">{ordinal(rank)}</span>'
    if code in l10:
        d = (l10[code] - ytd[code]) * (1 if better_hi else -1)
        if abs(l10[code] - ytd[code]) < THRESH[stat]:
            arrow, cls = "▬", "fl"
        else:
            arrow, cls = ("▲", "up") if d > 0 else ("▼", "dn")
        out += f'<span class="l10 {cls}">{f(l10[code])} <i>{arrow}</i></span>'
    else:
        out += '<span></span>'
    return out


# ---------- notes for the card ----------
def inj_note(team_name, rows, cost):
    """'Hawks without CJ McCollum (out, −2)'. Labels come from predict.py: out, suspended, day-to-day, or
    'missed last N' for a player not on the report who sat his team's recent games (availability.py)."""
    if not rows:
        return None
    def lab(s):
        s = s.lower()
        return ("out" if s == "out" or s.startswith("out") else "suspended" if "suspen" in s
                else s if s.startswith("missed") else "day-to-day")
    bits = ", ".join(f"{html.escape(n)} ({lab(s)}, −{p:.0f})" for n, s, p in rows[:3])   # whole points
    sure = all(lab(s) in ("out", "suspended") for _, s, _ in rows[:3])
    return f"<b>{html.escape(team_name)}</b> without {bits}" if sure else f"<b>{html.escape(team_name)}</b>: {bits}"


def h2h_note(A, H, date):
    import predict as P
    gs = P.head_to_head(A["code"], H["code"], str(date))
    if not gs:
        return f"<b>First meeting</b> of the season"
    w = {A["code"]: 0, H["code"]: 0}
    for _, h, a, hs, as_ in gs:
        w[h if hs > as_ else a] += 1
    d, h, a, hs, as_ = gs[-1]
    win, los = (h, a) if hs > as_ else (a, h)
    nm = lambda c: A["name"] if c == A["code"] else H["name"]
    day = dt.date.fromisoformat(d)
    lead = f"{nm(A['code'])} {w[A['code']]}-{w[H['code']]}" if w[A["code"]] >= w[H["code"]] else f"{nm(H['code'])} {w[H['code']]}-{w[A['code']]}"
    return (f"<b>Season series:</b> {html.escape(lead)} · last: {html.escape(nm(win))} {max(hs, as_)}-{min(hs, as_)}, {day:%b} {day.day}")


def situation_notes(g, A, H):
    out = []
    for t in g.get("b2b", []):
        nm = A["name"] if t == A["team"] else H["name"]
        out.append(f"<b>{html.escape(nm)}</b> is on the second night of a back-to-back")
    for t in (A, H):
        n = form_note(t)
        if n:
            out.append(n)
    return out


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


def card(g, A, H, sc, date, tabs, dens, rk, n_games=0):
    pr = g["pred"]
    ph = pr["p_home"]
    fav, dog = (H, A) if ph >= 0.5 else (A, H)
    pf = max(ph, 1 - ph)
    sf, sd = (pr["score_home"], pr["score_away"]) if fav is H else (pr["score_away"], pr["score_home"])
    sub = (lambda t: f'{t["w"]}-{t["l"]} · {ORD(t["seed"])} {t["conf"]}') if dens == "full" else (lambda t: f'{t["w"]}-{t["l"]}')
    tag = ('<span class="tag big">' + ("NBA CUP FINAL" if g.get("cup") else "GAME OF THE NIGHT") + '</span>' if g.get("gotn") else "") + \
        ""
    whyl = f'<div class="why">Why: {html.escape(g["why"])}</div>' if g.get("gotn") and g.get("why") else ""
    notes = []
    for t, rows_ in ((A, pr["inj_away"]), (H, pr["inj_home"])):
        n = inj_note(t["name"], rows_, 0)
        if n:
            notes.append(n)
    notes.append(h2h_note(A, H, date))
    notes += situation_notes(g, A, H)
    if g.get("line"):
        notes.append(f"<b>ESPN line:</b> {html.escape(g['line'])}")
    seed = seed_bullet(A, sc, A["conf"]) if abs(A["seed"] - 8) <= 4 or abs(H["seed"] - 8) <= 4 else None
    if seed and dens == "full":
        notes.append(seed_bullet(H, sc, H["conf"]))
    cap = {"full": 3, "mid": 1, "dense": 1, "tiny": 0}[dens]
    bl = "".join(f"<li>{b}</li>" for b in notes[:cap])
    nrows = [r for r in ROWS][:(3 if dens == "tiny" and n_games <= 10 else NROWS[dens])]
    ca, ch = team_inks(A["team"], H["team"])
    panel = "".join(
        f'<div class="sr"><span class="sl">{lab}</span><div class="tb">{cells(k, tabs, A["code"], hi, fmt)}</div><div class="tb">{cells(k, tabs, H["code"], hi, fmt)}</div></div>'
        for k, lab, hi, fmt in nrows)
    return f"""<div class="card{' gotn' if g.get('gotn') else ''}">
      <div class="lc">
        <div class="crow">{tag}<span class="time">{g['time_et']} <em>ET</em><span class="tv">{html.escape(g['tv'])}</span></span></div>{whyl}
        <div class="match"><div><span class="tn" style="color:{ca}">{team_logo("nba", A["team"], 30)} {html.escape(A['name'])}</span> <span class="ts">{sub(A)}</span></div>
          <div class="at">{"vs" if g.get("cup") else "at"}</div>
          <div><span class="tn" style="color:{ch}">{team_logo("nba", H["team"], 30)} {html.escape(H['name'])}</span> <span class="ts">{sub(H)}</span></div></div>
        <div class="pred" style="color:{ch if fav is H else ca}">Modeled winner: <b>{html.escape(fav['name'])}</b> {pf * 100:.0f}% · projected {sf}-{sd}</div>
        <ul class="bl">{bl}</ul></div>
      <div class="rc"><div class="sh"><span></span><div class="tb"><b class="tnm" style="color:{ca}">{html.escape(A['name'])}</b><span>YTD</span><span>RANK</span><span>LAST 10</span></div><div class="tb"><b class="tnm" style="color:{ch}">{html.escape(H['name'])}</b><span>YTD</span><span>RANK</span><span>LAST 10</span></div></div>{panel}</div></div>"""


def row(g, A, H, tabs):
    """Compact game row (slates with many games): matchup and modeled winner on the left; each team's season number
    and last-10 number with a trend arrow for four stats on the right. Real values, no ranks."""
    pr = g["pred"]; ph = pr["p_home"]
    fav = H if ph >= 0.5 else A
    pf = max(ph, 1 - ph)
    sf, sd = (pr["score_home"], pr["score_away"]) if fav is H else (pr["score_away"], pr["score_home"])
    ca, ch = team_inks(A["team"], H["team"])
    stats = [r for r in ROWS if r[0] in ("net", "ortg", "drtg", "fpm")]

    def line(t, col):
        out = f'<span class="rc2" style="color:{col}">{html.escape(t["name"])}</span>'
        for k, lab, hi, fmt in stats:
            ytd, l10 = tabs["ytd"][k].get(t["code"]), tabs["l10"][k].get(t["code"])
            if ytd is None or l10 is None:
                out += '<span></span>'
                continue
            f = lambda v: num(v, fmt)
            d = (l10 - ytd) * (1 if hi else -1)
            arrow, cls = ("▬", "fl") if abs(l10 - ytd) < THRESH[k] else (("▲", "up") if d > 0 else ("▼", "dn"))
            out += f'<span class="g"><b>{f(ytd)}</b><span class="l10 {cls}">{f(l10)} <i>{arrow}</i></span></span>'
        return f'<div class="rln">{out}</div>'
    return f"""<div class="crow2"><div class="rl"><div class="rt">{g['time_et']} ET · {html.escape(g['tv'])}</div>
      <div class="rm"><b style="color:{ca}">{html.escape(A['name'])}</b> {A['w']}-{A['l']} <i>at</i> <b style="color:{ch}">{html.escape(H['name'])}</b> {H['w']}-{H['l']}</div>
      <div class="rw" style="color:{ch if fav is H else ca}">Modeled winner: <b>{html.escape(fav['name'])}</b> {pf * 100:.0f}% · projected {sf}-{sd}</div></div>
      <div class="rr2">{line(A, ca)}{line(H, ch)}</div></div>"""


CSS = """
:root{--paper:#F4EFE6;--ink:#1A1612;--red:#B4361B;--mute:#3B342C;--up:#1E7A4C;--dn:#B4361B}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1200px;height:1500px;background:var(--paper)}
body{font-family:Inter,sans-serif;color:var(--ink);-webkit-font-smoothing:antialiased;font-variant-numeric:tabular-nums}
.page{width:1200px;height:1500px;padding:16px 46px 12px;display:flex;flex-direction:column}
.top{border-bottom:3px double var(--ink);padding-bottom:10px}
.kicker{font-size:13px;font-weight:800;letter-spacing:.22em;color:var(--red)}
h1{font-weight:800;font-size:46px;line-height:1.02;margin-top:2px;letter-spacing:-.01em}
.stats{display:grid;grid-template-columns:1fr 1fr 1fr;border-bottom:1px solid var(--ink)}
.stat{display:flex;align-items:center;gap:12px;padding:9px 16px 9px 0}
.stat+.stat{border-left:1px solid #1A161230;padding-left:16px}
.stat b{font-weight:800;font-size:36px;line-height:1;color:var(--red);white-space:nowrap}
.stat span{font-size:13.5px;line-height:1.3;color:var(--mute)}.stat span strong{color:var(--ink)}
.grid{display:flex;flex-direction:column;flex:1;margin-top:4px}.grid.allfull>.card{flex:1 1 auto}.grid>.crow2{flex:1 1 0}.grid>.card:not(:last-of-type){}
.card{border-top:2px solid var(--ink);padding:10px 0 8px;display:grid;grid-template-columns:400px 1fr;column-gap:26px;align-items:center}
.card.gotn{border-top:5px solid var(--ink);background:linear-gradient(180deg,#B4361B0D,transparent 75%)}
.crow{display:flex;align-items:center;gap:10px}
.tag{font-size:12px;font-weight:800;letter-spacing:.16em;color:#fff;background:var(--red);border-radius:3px;padding:3px 8px;white-space:nowrap}
.why{font-size:13px;font-weight:600;color:var(--mute);margin-top:4px}
.time{margin-left:auto;font-weight:800;font-size:20px;display:flex;align-items:baseline;gap:6px;white-space:nowrap}
.time em{font-style:normal;font-size:11px;color:var(--mute);font-weight:700;letter-spacing:.1em}
.tv{font-size:11.5px;font-weight:800;letter-spacing:.1em;color:#fff;background:var(--ink);border-radius:3px;padding:3px 7px;margin-left:4px;align-self:center}
.match{margin-top:5px}.match>div{white-space:nowrap}
.match .tn{font-weight:800;font-size:28px;line-height:1.08;letter-spacing:-.01em}
.match .ts{font-size:13px;font-weight:700;letter-spacing:.04em;color:var(--mute);margin-left:6px}
.match .at{font-size:13px;font-weight:600;color:var(--mute);line-height:1.2}
.pred{font-size:14px;font-weight:500;white-space:nowrap;margin-top:8px;padding:8px 0;border-top:1px solid #1A161230;border-bottom:1px solid #1A161230}
.pred b{font-weight:800}
.bl{list-style:none;margin-top:7px}
.bl li{position:relative;font-size:13.5px;line-height:1.32;padding:1.5px 0 1.5px 15px;color:var(--mute)}
.bl li::before{content:"";position:absolute;left:0;top:7px;width:7px;height:7px;background:var(--red)}
.bl li b{color:var(--ink)}
.sh,.sr{display:grid;grid-template-columns:108px 1fr 1fr;column-gap:16px;align-items:center}
.tb{display:grid;grid-template-columns:76px 42px 1fr;align-items:baseline;column-gap:6px;padding-left:12px}.tb+.tb{border-left:2px solid var(--ink)}.tb .tnm{grid-column:1/-1;font-size:16px;font-weight:800;text-align:left;padding-bottom:3px}
.sh{font-size:10.5px;font-weight:800;letter-spacing:.12em;color:var(--mute);padding-bottom:5px;border-bottom:1.5px solid var(--ink)}
.sh .tb span{white-space:nowrap}
.sr{padding:var(--rp,7px) 0;border-bottom:1px solid #1A161220}
.sl{font-size:14px;font-weight:700}
.n{font-size:18px;font-weight:800;text-align:right}
.rk{font-size:12.5px;font-weight:600;color:var(--mute)}
.l10{font-size:14.5px;font-weight:600}
.l10 i{font-style:normal;font-size:11px;margin-left:2px}
.up i{color:var(--up)}.dn i{color:var(--dn)}.fl i{color:#6E655A}
.mid .match .tn{font-size:23px}.mid .pred{font-size:14px;padding:6px 0;margin-top:5px}.mid .why,.dense .why,.tiny .why{margin-top:2px}.mid{--rp:5px}
.mid .match,.dense .match,.tiny .match{display:flex;align-items:baseline;gap:7px;margin-top:3px}
.mid .match .ts{font-size:12px}.mid .match .at,.dense .match .at,.tiny .match .at{font-size:12px}
.mid .n{font-size:16px}.mid .l10{font-size:13.5px}.mid .sl{font-size:13px}
.dense .match .tn{font-size:19px}.dense .match .ts,.tiny .match .ts{font-size:11px;margin-left:3px}
.dense .pred{font-size:13px;margin-top:4px;padding:4px 0}.dense .bl li{font-size:12px}.dense{--rp:3.5px}
.dense .n{font-size:14px}.dense .l10{font-size:12.5px}.dense .sl{font-size:12px}.dense .rk{font-size:11.5px}
.dense .card,.mid .card{padding:6px 0 5px}
.tiny .match .tn{font-size:16px}.tiny .pred{border:0;padding:1px 0;margin-top:1px;font-size:12px}
.tiny{--rp:2.5px}.tiny .card{padding:4px 0 3px}.tiny .sh{padding-bottom:3px}.tiny .sl{font-size:12px}.tiny .n{font-size:13px}.tiny .l10{font-size:12px}.tiny .rk{font-size:11px}
.tiny .why{display:none}.micro .stats{display:none}.micro .top{padding-bottom:4px}.micro h1{font-size:32px}
.tiny .time{font-size:14px}.tiny .tv{font-size:10px;padding:2px 5px}.tiny .tag{font-size:10px;padding:2px 6px}.tiny .crow{gap:6px}
.top{display:flex;align-items:baseline;gap:18px;padding-bottom:6px}.top h1{font-size:34px;margin-top:0}.top .kicker{order:2}
.sect{font-size:11px;font-weight:800;letter-spacing:.14em;color:var(--mute);border-top:2px solid var(--ink);padding:8px 0 3px;display:grid;grid-template-columns:400px 1fr;column-gap:26px}
.sect .cols{display:grid;grid-template-columns:112px repeat(4,1fr);column-gap:8px}.sect .cols span{white-space:nowrap}
.crow2{border-top:1px solid #1A161230;padding:5px 0;display:grid;grid-template-columns:400px 1fr;column-gap:26px;align-items:center}
.rt{font-size:11px;font-weight:700;letter-spacing:.06em;color:var(--mute)}
.rm{font-size:15px;font-weight:600;color:var(--mute);white-space:nowrap}.rm b{font-weight:800;font-size:16px}.rm i{font-style:normal;font-size:12px}
.rw{font-size:12.5px;white-space:nowrap}.rw b{font-weight:800}
.rln{display:grid;grid-template-columns:112px repeat(4,1fr);column-gap:8px;align-items:baseline;padding:2px 0}.rln+.rln{border-top:1.5px solid var(--ink)}
.rc2{font-size:13px;font-weight:800;text-align:left;white-space:nowrap}
.rln .g{display:flex;gap:8px;align-items:baseline;white-space:nowrap}.rln .g b{font-size:14.5px;font-weight:800}.rln .l10{font-size:12.5px}
footer{display:flex;justify-content:space-between;gap:24px;border-top:1px solid var(--ink);padding-top:8px;margin-top:6px;font-size:11px;color:var(--mute);line-height:1.5}
footer b{color:var(--ink)}
"""


def render(date, headline, out, source):
    import predict as P
    T, rows, games, rk, inj, tabs = prepare(date)
    if not headline and cup.cup_final_on(date, games):
        headline = 'NBA Cup <em>Final</em>'   # one-off title; the game is at a neutral site, so no home-court edge
    sc = scenarios(rows, games)
    for g in games:
        g["cup"] = cup.neutral(date, g["away"], g["home"])
        g["score"], g["why"] = gotn_score(g, T[g["away"]], T[g["home"]], sc, rk)
    best = max(games, key=lambda g: g["score"])
    best["gotn"] = True
    gf = ROOT / "data" / f"gotn_{date}.json"   # read by nba/live.py: that game's recap gets the Game of the Night treatment
    gf.write_text(json.dumps({"date": str(date), "away": best["away"], "home": best["home"]}) + "\n")
    n = len(games)
    nfull = 4 if n <= 4 else 3 if n <= 7 else 2 if n <= 11 else 1   # same volume rule as the NHL card
    ranked = sorted(games, key=lambda g: (not g.get("gotn"), -g["score"]))
    feat = ranked[:nfull]
    feat.sort(key=lambda g: (not g.get("gotn"), g.get("start", ""), g["time_et"]))
    rest = [g for g in games if g not in feat]
    cards = ''.join(card(g, T[g['away']], T[g['home']], sc, date, tabs, "full", rk, n) for g in feat)
    if rest:
        heads = "".join(f"<span>{h}</span>" for h in ("OFFENSE", "DEFENSE", "SHOT QUALITY", "NET RATING"))
        cards += (f'<div class="sect"><span>ALSO TONIGHT · SEASON, LAST 10, TREND</span>'
                  f'<div class="cols"><span></span>{heads}</div></div>' + ''.join(row(g, T[g['away']], T[g['home']], tabs) for g in rest))
    dens = "full"
    day = f"{date:%A}, {date:%B} {date.day}, {date.year}"
    last = date - dt.timedelta(days=1)
    # say injuries were counted only when at least one reported player was actually priced into a win chance
    priced = any(g["pred"]["inj_home"] or g["pred"]["inj_away"] for g in games)
    inj_txt = (" Injuries: ESPN report at the time of publishing and recent games missed; each absence is priced by the"
               " player's box-score value (Game Score) and the minutes his replacements take." if priced else "")
    tall = 580 if n == 1 else 1500   # a one-game card (the Cup final) would leave the page empty
    page = f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}.page{{height:{tall}px}}{'.grid.allfull>.card{flex:0 0 auto}' if n == 1 else ''}</style></head><body><div class="page full">
    {masthead_html("basketball", size=40, word=24, center=day)}
    <header class="top"><div class="kicker">TONIGHT · {n} GAME{'' if n == 1 else 'S'}</div><h1>{headline or 'NBA Schedule'}</h1></header>
    <div class="grid{" allfull" if not rest else ""}">{cards}</div>
    <footer>
      <div><b>Model:</b> Fine Print team ratings (scoring margin against the schedule, adjusted for who played; last season's rating early on), home court (none in the neutral-site Cup final), back-to-backs{', injuries' if priced else ''};
        projected score from pace, offense and defense. <b>Rank:</b> among 30 teams, 1st is best (lowest for defense and turnovers). <b>Last 10:</b> the arrow shows better or worse than the season.
        <b>Shot-quality margin:</b> expected margin from the shots taken.{inj_txt}</div>
      <div style="text-align:right;white-space:nowrap">Standings through {last:%b} {last.day}<br>Data: {html.escape(source)}{'<br>Gamble responsibly. 21+.' if 'ESPN line:' in cards else ''}</div>
    </footer></div></body></html>"""
    out.parent.mkdir(parents=True, exist_ok=True)
    h = out.with_suffix(".html")
    h.write_text(page)
    subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    "--force-device-scale-factor=2", f"--window-size=1200,{tall}", f"--screenshot={out}", h.as_uri()],
                   check=True, capture_output=True)
    print("wrote", out, "· GOTN", best["away"], "@", best["home"], "·", best["why"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--headline", help="optional; default is 'NBA Schedule'")
    ap.add_argument("--source", default="ESPN")
    ap.add_argument("--out")
    ap.add_argument("--slate", help=argparse.SUPPRESS)  # layout tests with a longer slate
    a = ap.parse_args()
    d = dt.date.fromisoformat(a.date)
    SLATE = a.slate
    render(d, a.headline, (pathlib.Path(a.out) if a.out else REPO / "out" / f"nba_tonight_{d}.png").resolve(), a.source)
