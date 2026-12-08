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

ROOT = pathlib.Path(__file__).resolve().parent
REPO = ROOT.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(ROOT))
from brand import masthead_html  # noqa: E402
from teams import team_ink  # noqa: E402
from model import home_win_prob, home_margin, SEASON_GAMES  # noqa: E402
from teams import ESPN_ABBR  # noqa: E402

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


def shot_form(team, date, n=10):
    """(avg Fine Print Margin, avg actual margin, games) over the team's last n finals before `date`."""
    import models as M
    xm = xmargins()
    G = M.GAMES[(M.GAMES.date_et < str(date)) & ((M.GAMES.home == team) | (M.GAMES.away == team))].sort_values("date_et").tail(n)
    fp, act, k = 0.0, 0.0, 0
    for g in G.itertuples():
        if str(g.game_id) not in xm:
            continue
        s = 1 if g.home == team else -1
        fp += s * xm[str(g.game_id)]
        act += s * (g.home_score - g.away_score)
        k += 1
    return (fp / k, act / k, k) if k >= 5 else None


def shot_note(A, H, date):
    try:
        a, h = (shot_form(TO_ESPN.get(t["team"], t["team"]), date) for t in (A, H))
    except Exception as e:  # noqa: BLE001
        print("shot form unavailable:", e)
        return None
    if not a or not h:
        return None
    f = lambda t, x: f"<b>{html.escape(t['name'])}</b> {x[0]:+.1f} <span class='sc'>(scoreboard {x[1]:+.1f})</span>".replace("-", "−")
    return f"<b>Fine Print Margin, last 10:</b> {f(A, a)} · {f(H, h)}"


# ---------- Game of the Night ----------
def gotn_score(g, A, H, sc):
    quality = (A["pct"] + H["pct"]) * 20                     # 0-40: two good teams
    p = g["p_home"]
    close = (1 - abs(p - 0.5) * 2) * 25                      # 0-25: a coin flip
    swing = sum(max(sc[t][-1]) - min(sc[t][1]) for t in (A["team"], H["team"]))
    lines = sum(1 for t in (A, H) for ln in (1, 6, 10)
                if min(sc[t["team"]][1]) <= ln < max(sc[t["team"]][-1]))
    stakes = min(swing, 8) * 2 + lines * 5                   # seeding movement, crossing the 1/6/10 lines
    hot = sum(3 for t in (A, H) if t["streak"][0] == "W" and int(t["streak"][1:] or 0) >= 4)
    return quality + close + stakes + hot


def tag_for(g, A, H, sc):
    if g.get("gotn"):
        return None
    seeds = (A["seed"], H["seed"])
    if A["conf"] != H["conf"]:
        return "CROSS-CONFERENCE"
    if all(7 <= s <= 12 for s in seeds):
        return "PLAY-IN RACE"
    if all(s <= 4 for s in seeds):
        return "TOP OF THE " + A["conf"].upper()
    if any(t["streak"][0] == "W" and int(t["streak"][1:] or 0) >= 4 for t in (A, H)):
        return "HOT HAND"
    if any(5 <= s <= 7 for s in seeds):
        return "ON THE LINE"
    return A["conf"].upper()


# ---------- render ----------
def bar(A, H, p):
    ca, ch = team_ink(A["team"]), team_ink(H["team"])
    hp = p * 100
    return (f'<div class="bar"><i style="width:{100 - hp}%;background:{ca}"></i><i style="width:{hp}%;background:{ch}"></i></div>'
            f'<div class="pct"><span style="color:{ca}">{100 - hp:.0f}%</span><span class="lab">FINE PRINT WIN PROB</span>'
            f'<span style="color:{ch}">{hp:.0f}%</span></div>')


def card(g, A, H, sc, date=None):
    T_ = {A["team"]: A, H["team"]: H}
    sub = lambda t: f'{t["w"]}-{t["l"]} · {ORD(t["seed"])} {t["conf"]}'
    tag = tag_for(g, A, H, sc)
    tags = ('<span class="tag big">GAME OF THE NIGHT</span>' if g.get("gotn") else "") + (f'<span class="tag">{tag}</span>' if tag else "")
    bl = [seed_bullet(A, sc, A["conf"]), seed_bullet(H, sc, H["conf"]), line_note(g, A, H)]
    bl += [n for n in (form_note(A), form_note(H)) if n][:2]
    sn = shot_note(A, H, date) if date else None
    if sn:
        bl.append(sn)
    for t in g.get("b2b", []):
        bl.append(f"<b>{html.escape(T_[t]['name'])}</b> is on the second night of a back-to-back")
    ln = luck_note(A) or luck_note(H)
    if ln:
        bl.append(ln)
    return f"""<div class="card{' gotn' if g.get('gotn') else ''}">
      <div class="crow">{tags}<span class="time">{g['time_et']} <em>ET</em><span class="tv">{html.escape(g['tv'])}</span></span></div>
      <div class="match"><span class="tn" style="color:{team_ink(A['team'])}">{html.escape(A['name'])}</span><span class="ts">{sub(A)}</span>
        <span class="at">at</span>
        <span class="tn" style="color:{team_ink(H['team'])}">{html.escape(H['name'])}</span><span class="ts">{sub(H)}</span></div>
      {bar(A, H, g['p_home'])}<ul class="bl">{''.join(f'<li>{b}</li>' for b in bl)}</ul></div>"""


def build_stats(games, T, sc):
    n = len(games)
    first = games[0]["time_et"]
    playing = [T[t] for g in games for t in (g["away"], g["home"])]
    hot = max(playing, key=lambda t: (t["streak"][0] == "W", int(t["streak"][1:] or 0)))
    line_games = sum(1 for g in games if any(
        min(sc[t][1]) <= ln < max(sc[t][-1]) for t in (g["away"], g["home"]) for ln in (6, 10)))
    stats = [(str(n), f"<strong>Game{'s' if n != 1 else ''} tonight</strong>, first tip at {first} PM ET.")]
    if hot["streak"][0] == "W" and int(hot["streak"][1:]) >= 3:
        stats.append((hot["streak"][1:], f"<strong>Straight wins</strong> for {html.escape(hot['name'])}, the longest streak in action."))
    stats.append((str(line_games), f"<strong>Game{'s' if line_games != 1 else ''} that can move a team across the 6th or 10th line</strong> tonight."))
    if len(stats) < 3:
        fav = max(games, key=lambda g: abs(g["p_home"] - 0.5))
        p = max(fav["p_home"], 1 - fav["p_home"])
        stats.append((f"{p*100:.0f}%", "<strong>Biggest favorite</strong> on the slate by our model."))
    return stats[:3]


CSS = """
:root{--paper:#F4EFE6;--ink:#1A1612;--mute:#6E655A;--red:#B4361B;--navy:#1F3A5F;--green:#1E7A4C}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1200px;height:1500px;background:var(--paper)}
body{font-family:Inter,sans-serif;color:var(--ink);-webkit-font-smoothing:antialiased;font-variant-numeric:tabular-nums}
.page{width:1200px;height:1500px;padding:16px 46px 12px;display:flex;flex-direction:column}
h1,.tn,.time,.at,.meta .d,.stat b{font-family:Lora,serif}
.top{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:3px double var(--ink);padding-bottom:12px}
.kicker{font-size:13px;font-weight:800;letter-spacing:.22em;color:var(--red)}
h1{font-weight:700;font-size:50px;line-height:1.02;margin-top:4px;white-space:nowrap}
h1 em{color:var(--red)}
.meta{text-align:right;white-space:nowrap}.meta .d{font-weight:700;font-size:26px}.meta .s{color:#3B342C;font-size:14px;margin-top:3px}
.stats{display:grid;grid-template-columns:1fr 1fr 1fr;border-bottom:1px solid var(--ink)}
.stat{display:flex;align-items:center;gap:12px;padding:10px 16px 10px 0}
.stat+.stat{border-left:1px solid #1A161230;padding-left:16px}
.stat b{font-weight:700;font-size:44px;line-height:1;color:var(--red);white-space:nowrap}
.stat span{font-size:13.5px;line-height:1.3;color:#3B342C}.stat span strong{color:var(--ink)}
.grid{display:flex;flex-direction:column;justify-content:space-evenly;flex:1}
.card{border-top:2px solid var(--ink);padding:12px 0 10px}
.card.gotn{border-top:5px solid var(--ink);background:linear-gradient(180deg,#B4361B0D,transparent 70%)}
.crow{display:flex;align-items:center;gap:10px}
.tag{font-size:12px;font-weight:800;letter-spacing:.16em;color:#3B342C;border:1px solid #3B342C88;border-radius:3px;padding:3px 8px}
.tag.big{color:#fff;background:var(--red);border-color:var(--red)}
.time{margin-left:auto;font-weight:700;font-size:22px;display:flex;align-items:baseline;gap:6px}
.time em{font-family:Inter;font-style:normal;font-size:11px;color:#3B342C;font-weight:700;letter-spacing:.1em}
.tv{font-family:Inter;font-size:12px;font-weight:800;letter-spacing:.1em;color:#fff;background:var(--ink);border-radius:3px;padding:3px 8px;margin-left:4px;align-self:center}
.match{display:flex;align-items:baseline;gap:9px;margin-top:6px;white-space:nowrap}
.match .tn{font-weight:700;font-size:44px;line-height:1.1}
.card.gotn .match .tn{font-style:italic;font-size:50px}
.match .ts{font-size:14px;font-weight:700;letter-spacing:.06em;color:#3B342C}
.match .at{font-style:italic;font-size:24px;color:#3B342C;margin:0 6px}
.bar{display:flex;height:9px;margin-top:10px;gap:3px}.bar i{display:block;height:100%}
.pct{display:flex;justify-content:space-between;align-items:center;margin-top:4px;font-weight:800;font-size:15px}
.pct .lab{font-size:10px;letter-spacing:.2em;color:#3B342C;font-weight:700}
.bl{list-style:none;margin-top:8px}
.bl li{position:relative;font-size:17px;line-height:1.36;padding:2px 0 2px 20px;color:#3B342C}
.bl li::before{content:"";position:absolute;left:0;top:10px;width:8px;height:8px;background:var(--red)}
.bl li b{color:var(--ink)} .bl .sc{color:#3B342C;font-size:.86em}
.dense .match .tn{font-size:30px}.dense .card.gotn .match .tn{font-size:34px}.dense .bl li{font-size:14px;line-height:1.3}
.dense .bl li::before{top:7px;width:7px;height:7px}.dense .card{padding:7px 0 6px}.dense .time{font-size:18px}
.dense .grid{display:grid;grid-template-columns:1fr 1fr;column-gap:30px;align-content:space-between}
footer{display:flex;justify-content:space-between;gap:24px;border-top:1px solid var(--ink);padding-top:8px;margin-top:8px;font-size:11.5px;color:#3B342C;line-height:1.5}
footer b{color:var(--ink)}
"""


def render(date, headline, out, source):
    last = date - dt.timedelta(days=1)
    rows = S.load_csv(ROOT / "data" / f"standings_{last}.csv")
    confs = S.compute(rows)
    rows = [t for c in S.CONFS for t in confs[c]]  # today's order
    T = {t["team"]: t for t in rows}
    games = list(csv.DictReader(open(ROOT / "data" / f"slate_{date}.csv")))
    if not games:
        raise SystemExit(f"no games on {date}")
    wp_src = win_probs(games, T, date)
    sc = scenarios(rows, games)
    best = max(games, key=lambda g: gotn_score(g, T[g["away"]], T[g["home"]], sc))
    best["gotn"] = True
    gf = ROOT / "data" / f"gotn_{date}.json"   # read by nba/live.py: that game's recap gets the Game of the Night treatment
    gf.write_text(json.dumps({"date": str(date), "away": best["away"], "home": best["home"]}) + "\n")
    games.sort(key=lambda g: (not g.get("gotn"),))  # GOTN first, then tip-off order (slate is in tip order)
    stats = build_stats(sorted(games, key=lambda g: g.get("start", "")), T, sc)
    if not headline:
        A, H = T[best["away"]], T[best["home"]]
        headline = f"{html.escape(A['name'])} <em>at</em> {html.escape(H['name'])}"
    n = len(games)
    dens = "dense" if n > 6 else ""
    page = f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body><div class="page {dens}">
    {masthead_html("basketball", size=40, word=24)}
    <header class="top">
      <div><div class="kicker">TONIGHT · {date.strftime('%A, %b').upper()} {date.day} · {n} GAME{'' if n == 1 else 'S'}</div><h1>{headline}</h1></div>
      <div class="meta"><div class="d">{date:%b} {date.day}, {date.year}</div><div class="s">Standings through {last:%b} {last.day}</div></div>
    </header>
    <div class="stats">{''.join(f'<div class="stat"><b>{a}</b><span>{b}</span></div>' for a, b in stats)}</div>
    <div class="grid">{''.join(card(g, T[g['away']], T[g['home']], sc, date) for g in games)}</div>
    <footer>
      <div><b>Seeding</b> comes from every win/loss combination of tonight's games run through the conference table; ties are
        held in today's order. Seeds this early are positioning, not verdicts.</div>
      <div style="text-align:right;white-space:nowrap"><b>Win prob, our line</b> {wp_src}<br><b>Fine Print Margin</b> expected margin from the shots taken, vs the scoreboard<br>Data: {html.escape(source)}</div>
    </footer></div></body></html>"""
    out.parent.mkdir(parents=True, exist_ok=True)
    h = out.with_suffix(".html")
    h.write_text(page)
    subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    "--force-device-scale-factor=2", "--window-size=1200,1500", f"--screenshot={out}", h.as_uri()],
                   check=True, capture_output=True)
    print("wrote", out, "· GOTN", best["away"], "@", best["home"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--headline", help="HTML allowed: wrap the accent word in <em>")
    ap.add_argument("--source", default="ESPN")
    ap.add_argument("--out")
    a = ap.parse_args()
    d = dt.date.fromisoformat(a.date)
    render(d, a.headline, (pathlib.Path(a.out) if a.out else REPO / "out" / f"nba_tonight_{d}.png").resolve(), a.source)
