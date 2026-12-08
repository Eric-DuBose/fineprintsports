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
from brand import masthead_html  # noqa: E402
from teams import team_ink  # noqa: E402
from model import home_win_prob, home_margin, SEASON_GAMES  # noqa: E402
from teams import ESPN_ABBR  # noqa: E402

SLATE = None
TO_ESPN = {v: k for k, v in ESPN_ABBR.items() if k not in ("PHO", "BRK", "CHO")}


def win_probs(games, T, date):
    """Shared calibrated model (nba/models.py pregame_wp: ridge power ratings, fitted home court,
    back-to-back adjustment). Falls back to nba/model.py's margin model if the season tables are missing."""
    last = date - dt.timedelta(days=1)
    played = set()
    gl = ROOT / "data" / f"games_{last}.csv"
    if gl.exists():
        played = {t for g in csv.DictReader(open(gl)) for t in (g["away"], g["home"])}
    try:
        import models as M
        ratings = M.power(date.isoformat())
        for g in games:
            h, a = TO_ESPN.get(g["home"], g["home"]), TO_ESPN.get(g["away"], g["away"])
            g["p_home"], g["margin"] = M.pregame_wp(h, a, ratings=ratings,
                                                    b2b_home=g["home"] in played, b2b_away=g["away"] in played)
            g["b2b"] = [t for t in (g["away"], g["home"]) if t in played]
        return "Fine Print power ratings (fitted home court, back-to-backs)"
    except Exception as e:  # noqa: BLE001
        print("models.pregame_wp unavailable, using model.py:", e)
        for g in games:
            g["p_home"] = home_win_prob(T[g["home"]]["fpr"], T[g["away"]]["fpr"])
            g["margin"] = home_margin(T[g["home"]]["fpr"], T[g["away"]]["fpr"])
            g["b2b"] = []
        return "Fine Print margin model (home court)"
import standings as S  # noqa: E402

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
    """Expected margin from shots taken, per final (cached in nba/data/xmargin.csv, only new games are computed)."""
    import models as M
    done = {}
    if XM.exists():
        done = {r["game_id"]: float(r["xm"]) for r in csv.DictReader(open(XM))}
    new = [g for g in M.GAMES.itertuples() if str(g.game_id) not in done]
    for g in new:
        try:
            e = M.expected_points(g.game_id)
            done[str(g.game_id)] = e[g.home]["xpts"] - e[g.away]["xpts"]
        except Exception:  # noqa: BLE001  (a game with no shot data is simply skipped)
            pass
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
ROWS = [("net", "Net rating", True, "{:+.1f}"), ("ortg", "Offense", True, "{:.1f}"), ("drtg", "Defense", False, "{:.1f}"),
        ("fpm", "Shot quality", True, "{:+.1f}"), ("efg", "Shooting eFG%", True, "{:.1%}"),
        ("tovr", "Turnover %", False, "{:.1%}"), ("orbr", "Off. rebound %", True, "{:.1%}")]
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


def dots(stat, win, tabs, A, H, better_hi, fmt):
    """One dumbbell: both teams' values on the league's range for that stat, better always to the right."""
    tab = tabs[win][stat]
    va, vh = tab.get(A["code"]), tab.get(H["code"])
    if va is None or vh is None:
        return '<div class="dp"></div>'
    vals = list(tab.values()); lo, hi = min(vals), max(vals)
    pos = lambda v: (v - lo) / ((hi - lo) or 1) if better_hi else (hi - v) / ((hi - lo) or 1)
    pa, ph = pos(va), pos(vh)
    ca, ch = team_ink(A["team"]), team_ink(H["team"])
    lead = (va > vh) == better_hi
    wa, wh = ("800", "500") if lead else ("500", "800")
    x0, x1 = min(pa, ph) * 100, max(pa, ph) * 100
    return (f'<div class="dp"><span class="v" style="color:{ca};font-weight:{wa}">{fmt.format(va).replace("-", "−")}</span>'
            f'<div class="tr"><i class="ln" style="left:{x0:.1f}%;width:{x1 - x0:.1f}%"></i>'
            f'<b style="left:{pa * 100:.1f}%;background:{ca}"></b><b style="left:{ph * 100:.1f}%;background:{ch}"></b></div>'
            f'<span class="v" style="color:{ch};font-weight:{wh}">{fmt.format(vh).replace("-", "−")}</span></div>')


def donut(pa, ca, ch, size=62):
    """Modeled win probability as a ring split by chance (away left to right around the circle), not a bar."""
    r, c = 15.9155, 2 * 3.14159265 * 15.9155
    la = pa * c
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 42 42" style="flex:none">'
            f'<circle cx="21" cy="21" r="{r}" fill="none" stroke="{ch}" stroke-width="6"/>'
            f'<circle cx="21" cy="21" r="{r}" fill="none" stroke="{ca}" stroke-width="6" stroke-dasharray="{la:.2f} {c - la:.2f}" '
            f'stroke-dashoffset="{c / 4:.2f}"/><circle cx="21" cy="21" r="{r - 3.6}" fill="#F4EFE6"/></svg>')


# ---------- notes for the card ----------
def inj_note(team_name, rows, cost):
    if not rows:
        return None
    bits = ", ".join(f"{html.escape(n)} ({'out' if 'out' in s.lower() else 'questionable'}, −{p:.1f})" for n, s, p in rows[:3])
    return f"<b>{html.escape(team_name)}</b> without {bits}" if all("out" in s.lower() for _, s, _ in rows[:3]) else f"<b>{html.escape(team_name)}</b>: {bits}"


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
    elif q >= 20:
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
    played = set()
    gl = ROOT / "data" / f"games_{last}.csv"
    if gl.exists():
        played = {t for g in csv.DictReader(open(gl)) for t in (g["away"], g["home"])}
    rating = P.ratings(str(date)); prof = P.profile(str(date))
    inj = P.fetch_injuries(date)
    vals = P.player_values() if inj else None
    for g in games:
        h, a = TO_ESPN.get(g["home"], g["home"]), TO_ESPN.get(g["away"], g["away"])
        g["b2b"] = [t for t in (g["away"], g["home"]) if t in played]
        g["pred"] = P.predict(h, a, str(date), rating=rating, prof=prof,
                              b2b=[TO_ESPN.get(t, t) for t in g["b2b"]], inj=inj, vals=vals)
        g["p_home"], g["margin"] = g["pred"]["p_home"], g["pred"]["margin"]
    rk = {c: i for i, c in enumerate(prof.net.sort_values(ascending=False).index)}
    return T, rows, games, rk, inj, stat_tables(date)


def card(g, A, H, sc, date, tabs, dens, rk, n_games=0):
    pr = g["pred"]
    ph = pr["p_home"]
    fav, dog = (H, A) if ph >= 0.5 else (A, H)
    pf = max(ph, 1 - ph)
    sf, sd = (pr["score_home"], pr["score_away"]) if fav is H else (pr["score_away"], pr["score_home"])
    sub = (lambda t: f'{t["w"]}-{t["l"]} · {ORD(t["seed"])} {t["conf"]}') if dens == "full" else (lambda t: f'{t["w"]}-{t["l"]}')
    tag = ('<span class="tag big">GAME OF THE NIGHT</span>' if g.get("gotn") else "") + \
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
    ca, ch = team_ink(A["team"]), team_ink(H["team"])
    panel = "".join(
        f'<div class="sr"><span class="sl">{lab}</span>{dots(k, "ytd", tabs, A, H, hi, fmt)}{dots(k, "l10", tabs, A, H, hi, fmt)}</div>'
        for k, lab, hi, fmt in nrows)
    return f"""<div class="card{' gotn' if g.get('gotn') else ''}">
      <div class="lc">
        <div class="crow">{tag}<span class="time">{g['time_et']} <em>ET</em><span class="tv">{html.escape(g['tv'])}</span></span></div>{whyl}
        <div class="match"><div><span class="tn" style="color:{ca}">{html.escape(A['name'])}</span> <span class="ts">{sub(A)}</span></div>
          <div class="at">at</div>
          <div><span class="tn" style="color:{ch}">{html.escape(H['name'])}</span> <span class="ts">{sub(H)}</span></div></div>
        <div class="pred">{donut(1 - ph, ca, ch, {'full': 62, 'mid': 50, 'dense': 40, 'tiny': 34}[dens])}<div class="pt"><div class="pk">MODELED WINNER</div>
          <div class="pw" style="color:{team_ink(fav['team'])}">{html.escape(fav['name'])} <span>{pf * 100:.0f}%</span></div>
          <div class="ps">Projected final: <b>{html.escape(fav['name'])} {sf}</b>, {html.escape(dog['name'])} {sd}</div></div></div>
        <ul class="bl">{bl}</ul></div>
      <div class="rc"><div class="sh"><span class="who"><b style="background:{ca}"></b>{html.escape(A['code'])}<b style="background:{ch}"></b>{html.escape(H['code'])}</span>
        <span class="wn">YEAR TO DATE</span><span class="wn">LAST 10</span></div>{panel}</div></div>"""


CSS = """
:root{--paper:#F4EFE6;--ink:#1A1612;--red:#B4361B}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1200px;height:1500px;background:var(--paper)}
body{font-family:Inter,sans-serif;color:var(--ink);-webkit-font-smoothing:antialiased;font-variant-numeric:tabular-nums}
.page{width:1200px;height:1500px;padding:16px 46px 12px;display:flex;flex-direction:column}
h1,.tn,.time,.at,.stat b,.pw{font-family:Lora,serif}
.top{border-bottom:3px double var(--ink);padding-bottom:10px}
.kicker{font-size:13px;font-weight:800;letter-spacing:.22em;color:var(--red)}
h1{font-weight:700;font-size:50px;line-height:1.02;margin-top:2px}
.stats{display:grid;grid-template-columns:1fr 1fr 1fr;border-bottom:1px solid var(--ink)}
.stat{display:flex;align-items:center;gap:12px;padding:9px 16px 9px 0}
.stat+.stat{border-left:1px solid #1A161230;padding-left:16px}
.stat b{font-weight:700;font-size:40px;line-height:1;color:var(--red);white-space:nowrap}
.stat span{font-size:13.5px;line-height:1.3;color:#3B342C}.stat span strong{color:var(--ink)}
.grid{display:flex;flex-direction:column;justify-content:space-evenly;flex:1}
.card{border-top:2px solid var(--ink);padding:10px 0 8px;display:grid;grid-template-columns:480px 1fr;column-gap:26px;align-items:center}
.card.gotn{border-top:5px solid var(--ink);background:linear-gradient(180deg,#B4361B0D,transparent 75%)}
.crow{display:flex;align-items:center;gap:10px}
.tag{font-size:12px;font-weight:800;letter-spacing:.16em;color:#fff;background:var(--red);border-radius:3px;padding:3px 8px;white-space:nowrap}
.why{font-size:12.5px;font-weight:600;color:#3B342C;margin-top:4px}
.time{margin-left:auto;font-weight:700;font-size:21px;display:flex;align-items:baseline;gap:6px;white-space:nowrap}
.time em{font-family:Inter;font-style:normal;font-size:11px;color:#3B342C;font-weight:700;letter-spacing:.1em}
.tv{font-family:Inter;font-size:11.5px;font-weight:800;letter-spacing:.1em;color:#fff;background:var(--ink);border-radius:3px;padding:3px 7px;margin-left:4px;align-self:center}
.match{margin-top:5px}.match>div{white-space:nowrap}
.match .tn{font-weight:700;font-size:29px;line-height:1.05}
.card.gotn .match .tn{font-style:italic}
.match .ts{font-size:13px;font-weight:700;letter-spacing:.05em;color:#3B342C;margin-left:6px}
.match .at{font-style:italic;font-size:17px;color:#3B342C;line-height:1}
.pred{display:flex;align-items:center;gap:12px;margin-top:6px;padding:6px 0;border-top:1px solid #1A161230;border-bottom:1px solid #1A161230}
.pk{font-size:10.5px;font-weight:800;letter-spacing:.2em;color:#3B342C}
.pw{font-weight:700;font-size:25px;line-height:1.1}.pw span{font-family:Inter;font-size:25px;font-weight:800;margin-left:4px;color:var(--ink)}
.ps{font-size:14.5px;color:#3B342C;margin-top:2px}.ps b{color:var(--ink)}
.bl{list-style:none;margin-top:7px}
.bl li{position:relative;font-size:13.5px;line-height:1.32;padding:1.5px 0 1.5px 15px;color:#3B342C}
.bl li::before{content:"";position:absolute;left:0;top:7px;width:7px;height:7px;background:var(--red)}
.bl li b{color:var(--ink)}
.sh,.sr{display:grid;grid-template-columns:128px 1fr 1fr;column-gap:14px;align-items:center}
.sh{font-size:10.5px;font-weight:800;letter-spacing:.14em;color:#3B342C;padding-bottom:5px;border-bottom:1.5px solid var(--ink)}
.sh .who{letter-spacing:.06em;font-size:13px;display:flex;align-items:center;gap:5px}
.sh .who b{width:11px;height:11px;border-radius:50%;display:inline-block;margin-left:4px}.sh .who b:first-child{margin-left:0}
.sh .wn{text-align:center}
.sr{padding:var(--rp,6px) 0;border-bottom:1px solid #1A161220}
.sl{font-size:13.5px;font-weight:700}
.dp{display:grid;grid-template-columns:50px 1fr 50px;align-items:center;column-gap:6px}
.dp .v{font-size:13.5px;white-space:nowrap}.dp .v:first-child{text-align:right}
.tr{position:relative;height:14px;margin:0 7px}
.tr::before{content:"";position:absolute;left:0;right:0;top:6px;height:2px;background:#1A161226}
.tr .ln{position:absolute;top:5.5px;height:3px;background:#1A161255}
.tr b{position:absolute;top:1px;width:12px;height:12px;border-radius:50%;margin-left:-6px;border:2px solid var(--paper);box-shadow:0 0 0 1px #1A161240}
.mid .pw,.mid .pw span{font-size:20px}.mid .ps{font-size:13px}.mid .why,.dense .why,.tiny .why{margin-top:2px}.mid{--rp:5px}
.mid .match,.dense .match,.tiny .match{display:flex;align-items:baseline;gap:7px;margin-top:3px}
.mid .match .tn{font-size:24px}.dense .match .tn{font-size:20px}.mid .match .ts{font-size:12px}.dense .match .ts,.tiny .match .ts{font-size:11px;margin-left:3px}.mid .match .at,.dense .match .at,.tiny .match .at{font-size:14px}
.tiny .match .tn{font-size:17px}.tiny .pk,.tiny .ps b+*{display:none}
.tiny .pred{margin-top:3px;padding:3px 0}.tiny .pw,.tiny .pw span{font-size:15px}.tiny .ps{font-size:11.5px;margin-top:0}
.tiny{--rp:2.5px}.tiny .card{padding:4px 0 3px}.tiny .sh{padding-bottom:3px}.tiny .sl{font-size:12px}.tiny .dp .v{font-size:12px}
.tiny .why{display:none}.tiny .pred svg{display:none}.tiny .pt{display:flex;align-items:baseline;gap:10px}.tiny .pred{border:0;padding:1px 0;margin-top:1px}.tiny .crow{gap:6px}.micro .stats{display:none}.micro .top{padding-bottom:4px}.micro h1{font-size:34px}.tiny .time{font-size:15px}.tiny .tv{font-size:10px;padding:2px 5px}.tiny .tag{font-size:10px;padding:2px 6px}.dense .pw,.dense .pw span{font-size:18px}.dense .ps{font-size:12.5px}.dense .pk{display:none}
.dense .pred{margin-top:4px;padding:4px 0}.dense .bl li{font-size:12px}.dense{--rp:3.5px}
.dense .card,.mid .card{padding:6px 0 5px}
footer{display:flex;justify-content:space-between;gap:24px;border-top:1px solid var(--ink);padding-top:8px;margin-top:6px;font-size:11px;color:#3B342C;line-height:1.5}
footer b{color:var(--ink)}
"""


def render(date, headline, out, source):
    import predict as P
    T, rows, games, rk, inj, tabs = prepare(date)
    sc = scenarios(rows, games)
    for g in games:
        g["score"], g["why"] = gotn_score(g, T[g["away"]], T[g["home"]], sc, rk)
    best = max(games, key=lambda g: g["score"])
    best["gotn"] = True
    gf = ROOT / "data" / f"gotn_{date}.json"   # read by nba/live.py: that game's recap gets the Game of the Night treatment
    gf.write_text(json.dumps({"date": str(date), "away": best["away"], "home": best["home"]}) + "\n")
    games.sort(key=lambda g: (not g.get("gotn"),))  # GOTN first, then tip-off order (slate is in tip order)
    n = len(games)
    dens = "full" if n <= 4 else "mid" if n <= 6 else "dense" if n <= 8 else "tiny"
    close = min(games, key=lambda g: abs(g["margin"]))
    fav = max(games, key=lambda g: abs(g["p_home"] - 0.5))
    pf = max(fav["p_home"], 1 - fav["p_home"])
    fav_t = T[fav["home"]] if fav["p_home"] >= 0.5 else T[fav["away"]]
    first = sorted(games, key=lambda g: g.get("start", ""))[0]["time_et"]
    stats = [(str(n), f"<strong>Game{'s' if n != 1 else ''} tonight</strong>, first tip at {first} PM ET."),
             (f"{abs(close['margin']):.0f}", f"<strong>Closest call</strong> by our model: {html.escape(T[close['away']]['name'])} at "
                                              f"{html.escape(T[close['home']]['name'])}, a {abs(close['margin']):.0f}-point game."),
             (f"{pf * 100:.0f}%", f"<strong>Biggest favorite:</strong> {html.escape(fav_t['name'])} by our model.")]
    cards = ''.join(card(g, T[g['away']], T[g['home']], sc, date, tabs, dens, rk, n) for g in games)
    day = f"{date:%A}, {date:%B} {date.day}, {date.year}"
    last = date - dt.timedelta(days=1)
    inj_txt = " Injuries: ESPN report at the time of publishing; players out cost their team points over a replacement." if inj else ""
    page = f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body><div class="page {dens}{" micro" if n >= 13 else ""}">
    {masthead_html("basketball", size=40, word=24, center=day)}
    <header class="top"><div class="kicker">TONIGHT · {n} GAME{'' if n == 1 else 'S'}</div><h1>{headline or 'NBA Schedule'}</h1></header>
    <div class="stats">{''.join(f'<div class="stat"><b>{a}</b><span>{b}</span></div>' for a, b in stats)}</div>
    <div class="grid">{cards}</div>
    <footer>
      <div><b>Model:</b> Fine Print team ratings (real margin plus the margin the shots deserved), fitted home court, back-to-backs{', injuries' if inj else ''};
        projected score from pace, offense and defense. <b>Dots:</b> each team on the league's range, better to the right; bold = leader.
        <b>Shot-quality margin:</b> expected margin from the shots taken.{inj_txt}</div>
      <div style="text-align:right;white-space:nowrap">Standings through {last:%b} {last.day}<br>Data: {html.escape(source)}</div>
    </footer></div></body></html>"""
    out.parent.mkdir(parents=True, exist_ok=True)
    h = out.with_suffix(".html")
    h.write_text(page)
    subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    "--force-device-scale-factor=2", "--window-size=1200,1500", f"--screenshot={out}", h.as_uri()],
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
