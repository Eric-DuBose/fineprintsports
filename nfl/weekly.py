"""NFL weekly graphics in the house newspaper style: Tuesday standings and Wednesday week schedule.

Usage: python nfl/weekly.py standings --date 2026-12-08 [--games nfl/raw/games.csv] [--out graphics/nfl/weekly/...png]
       python nfl/weekly.py schedule  --date 2026-12-09
Both read nflverse's games.csv (schedule, scores; nfl/refresh.py or nfl-live downloads it to nfl/raw/games.csv).
Each writes <out>.png and <out>.json (post text + alt text, read by social/post_daily.py).

House model (Fine Print ratings): every team's season point margins, adjusted for opponent and home field,
shrunk toward average (ridge, worth ~3 games of a 0 rating). Line = home edge + rating gap; win prob =
Normal(line / 13.5). PROJ = wins so far + the win prob of every game left. ±xW = wins minus Pythagorean
expected wins (exponent 2.37). Seeds use record, then head-to-head, division and conference record, then point
differential: close to the NFL's tiebreakers but not all of them (the footer says so).
"""
import argparse, colorsys, datetime as dt, html, json, math, pathlib, subprocess, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent
REPO = ROOT.parent
sys.path.insert(0, str(REPO))
from brand import masthead_html  # noqa: E402

SEASON, GAMES_PER, HFA_PRIOR, SD = 2026, 17, 1.5, 13.5
DIVS = {
    "AFC East": ["BUF", "MIA", "NE", "NYJ"], "AFC North": ["BAL", "CIN", "CLE", "PIT"],
    "AFC South": ["HOU", "IND", "JAX", "TEN"], "AFC West": ["DEN", "KC", "LV", "LAC"],
    "NFC East": ["DAL", "NYG", "PHI", "WAS"], "NFC North": ["CHI", "DET", "GB", "MIN"],
    "NFC South": ["ATL", "CAR", "NO", "TB"], "NFC West": ["ARI", "LA", "SF", "SEA"],
}
DIV_OF = {t: d for d, ts in DIVS.items() for t in ts}
CONF_OF = {t: d[:3] for t, d in DIV_OF.items()}
# official team slogan hashtags: one table for every NFL post (nfl/run.py)
sys.path.insert(0, str(ROOT))
from run import TAG  # noqa: E402

PAPER, INK = "#F4EFE6", "#1A1612"
TEAMS = pd.read_csv(ROOT / "ref/teams.csv").sort_values("season").drop_duplicates("team", keep="last").set_index("team")
NICK = {t: TEAMS.nickname.get(t, t) for t in DIV_OF}
TC = pd.read_csv(ROOT / "ref/teamcolors.csv").drop_duplicates("team").set_index("team")


# ---------------------------------------------------------------- colors (same rule as nfl/recap.py)
def _hx(c): c = c.lstrip("#"); return tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))
def _lum(rgb):
    f = lambda v: v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4
    r, g, b = map(f, rgb); return .2126 * r + .7152 * g + .0722 * b
def _con(a, b): la, lb = sorted([_lum(_hx(a)), _lum(_hx(b))], reverse=True); return (la + .05) / (lb + .05)
def _hued(c): r, g, b = _hx(c); return max(r, g, b) - min(r, g, b) >= .08
def ink(t):
    c = TC.color.get(t, INK)
    if not _hued(c) and _hued(TC.color2.get(t, INK)):
        c = TC.color2[t]
    if not _hued(c):
        return INK
    r, g, b = _hx(c); h, l, s = colorsys.rgb_to_hls(r, g, b)
    if _lum((r, g, b)) < .012 and s > .15: l = max(l, .26)
    hexc = lambda: "#%02x%02x%02x" % tuple(int(v * 255) for v in colorsys.hls_to_rgb(h, l, s))
    while _con(hexc(), PAPER) < 4.5 and l > .05: l -= .02
    return hexc()


# ---------------------------------------------------------------- data
def load(path, season=SEASON):
    g = pd.read_csv(path, low_memory=False)
    g = g[(g.season == season) & (g.game_type == "REG")].copy()
    g["done"] = g.home_score.notna() & g.away_score.notna()
    return g


def ratings(done):
    """Ridge least squares: home margin = hfa*(not neutral) + r_home - r_away."""
    teams = sorted(DIV_OF)
    ix = {t: i for i, t in enumerate(teams)}
    n = len(done)
    if n == 0:
        return {t: 0.0 for t in teams}, HFA_PRIOR
    X = np.zeros((n, len(teams) + 1)); y = np.zeros(n)
    for k, r in enumerate(done.itertuples()):
        X[k, ix[r.home_team]] = 1; X[k, ix[r.away_team]] = -1
        X[k, -1] = 0 if r.location == "Neutral" else 1
        y[k] = r.home_score - r.away_score
    lam = np.full(len(teams) + 1, 3.0); lam[-1] = 20.0          # ratings shrink to 0, home edge to its prior
    prior = np.zeros(len(teams) + 1); prior[-1] = HFA_PRIOR
    beta = np.linalg.solve(X.T @ X + np.diag(lam), X.T @ y + lam * prior)
    r = {t: float(beta[ix[t]]) for t in teams}
    m = np.mean(list(r.values()))
    return {t: v - m for t, v in r.items()}, float(beta[-1])


def phi(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def line_for(r, hfa, away, home, neutral=False):
    """Positive = home favored by that many points."""
    return (0 if neutral else hfa) + r[home] - r[away]


def records(g):
    done = g[g.done]
    rec = {t: dict(team=t, w=0, l=0, t=0, pf=0, pa=0, dw=0, dl=0, dt=0, cw=0, cl=0, ct=0, res=[], opp={}) for t in DIV_OF}
    for x in done.sort_values(["gameday", "gametime"]).itertuples():
        for me, them, pf, pa in ((x.home_team, x.away_team, x.home_score, x.away_score),
                                 (x.away_team, x.home_team, x.away_score, x.home_score)):
            R = rec[me]; R["pf"] += pf; R["pa"] += pa
            k = "w" if pf > pa else "l" if pf < pa else "t"
            R[k] += 1; R["res"].append(k.upper())
            if DIV_OF[me] == DIV_OF[them]: R["d" + k] += 1
            if CONF_OF[me] == CONF_OF[them]: R["c" + k] += 1
            o = R["opp"].setdefault(them, [0, 0])
            o[0] += 1 if k == "w" else .5 if k == "t" else 0; o[1] += 1
    for R in rec.values():
        R["gp"] = R["w"] + R["l"] + R["t"]
        pct = lambda w, l, t: (w + t / 2) / (w + l + t) if (w + l + t) else 0
        R["pct"] = pct(R["w"], R["l"], R["t"]); R["dpct"] = pct(R["dw"], R["dl"], R["dt"]); R["cpct"] = pct(R["cw"], R["cl"], R["ct"])
        R["diff"] = R["pf"] - R["pa"]
        s = R["res"][-1:] or ["-"]
        n = 0
        for v in reversed(R["res"]):
            if v != s[0]: break
            n += 1
        R["streak"] = f"{s[0]}{n}" if R["res"] else "–"
        R["last3"] = R["res"][-3:]
        ex = 2.37
        R["xw"] = R["gp"] * (R["pf"] ** ex / (R["pf"] ** ex + R["pa"] ** ex)) if R["pf"] + R["pa"] else 0
        R["luck"] = (R["w"] + R["t"] / 2) - R["xw"]
    return rec


def h2h(R, group):
    w = n = 0
    for o in group:
        if o != R["team"] and o in R["opp"]:
            w += R["opp"][o][0]; n += R["opp"][o][1]
    return w / n if n else .5


def order(rows, same_div):
    """Sort a tied-aware list: pct, then head-to-head among teams on the same pct, division pct (same division), conf pct, diff."""
    out = []
    for pct in sorted({r["pct"] for r in rows}, reverse=True):
        tied = [r for r in rows if r["pct"] == pct]
        grp = [r["team"] for r in tied]
        tied.sort(key=lambda r: (-h2h(r, grp), -(r["dpct"] if same_div else 0), -r["cpct"], -r["diff"], r["team"]))
        out += tied
    return out


def seed(rec):
    for d, ts in DIVS.items():
        for i, r in enumerate(order([rec[t] for t in ts], True), 1):
            r["divrank"] = i
    for conf in ("AFC", "NFC"):
        leaders = order([rec[t] for t in DIV_OF if CONF_OF[t] == conf and rec[t]["divrank"] == 1], False)
        rest = [rec[t] for t in DIV_OF if CONF_OF[t] == conf and rec[t]["divrank"] > 1]
        # only a division's best remaining team can win a tie with another division's team
        rest = order(rest, False)
        wc = []
        pool = list(rest)
        while pool and len(wc) < 10:
            top_pct = pool[0]["pct"]
            cands = [r for r in pool if r["pct"] == top_pct]
            best_by_div = {}
            for r in cands:
                if r["team"] not in [b["team"] for b in best_by_div.values()]:
                    d = DIV_OF[r["team"]]
                    if d not in best_by_div or r["divrank"] < best_by_div[d]["divrank"]:
                        best_by_div[d] = r
            pick = order(list(best_by_div.values()), False)[0]
            wc.append(pick); pool.remove(pick)
        for i, r in enumerate(leaders + wc, 1):
            r["seed"] = i
    for r in rec.values():
        r.setdefault("seed", None)


def project(rec, g, r, hfa):
    for R in rec.values():
        R["proj"] = R["w"] + R["t"] / 2
    for x in g[~g.done].itertuples():
        p = phi(line_for(r, hfa, x.away_team, x.home_team, x.location == "Neutral") / SD)
        rec[x.home_team]["proj"] += p; rec[x.away_team]["proj"] += 1 - p


# ---------------------------------------------------------------- helpers
def wl(R):
    return f"{R['w']}-{R['l']}" + (f"-{R['t']}" if R["t"] else "")
def fpct(p): return f"{p:.3f}".lstrip("0") if p < 1 else "1.000"
def signed(x, nd=0): return f"{x:+.{nd}f}".replace("-", "−") if round(x, nd) else "0"
def nm(t, italic=True):
    return f'<b class="tn" style="color:{ink(t)}">{html.escape(NICK[t])}</b>'
def ordn(n): return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def shot(body, out, css_extra=""):
    base = (REPO / "templates/style.css").read_text() + (REPO / "templates/pressbox.css").read_text()
    out = pathlib.Path(out); out.parent.mkdir(parents=True, exist_ok=True)
    h = out.with_suffix(".html")
    h.write_text(f'<!doctype html><html><head><meta charset="utf-8"><style>{base}{CSS}{css_extra}</style></head>'
                 f'<body>{body}</body></html>')
    subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    "--force-device-scale-factor=2", "--window-size=1200,1500", f"--screenshot={out}", h.as_uri()],
                   check=True, capture_output=True)
    h.unlink()


CSS = """
.card{padding:40px 40px 24px;height:1500px;display:flex;flex-direction:column}
.top{padding-bottom:12px;margin-bottom:6px;align-items:flex-end}
h1{font-size:62px;margin-top:0}
.sub1{display:flex;align-items:center;gap:14px;margin:12px 0 10px;font:600 15px Inter;color:#3B342C}
.sub1 b{font-family:Lora;font-style:italic;font-size:19px;color:var(--ink)}
.meter{flex:none;width:220px;height:10px;background:#1A161214;position:relative}
.meter i{position:absolute;inset:0 auto 0 0;background:#1A1612}
b.tn{font-family:Lora;font-weight:700}
footer{font-size:12px;color:#3B342C;margin-top:auto;padding-top:10px;line-height:1.6;display:flex;justify-content:space-between;gap:20px;align-items:flex-end}
"""

ST_CSS = """
.cols{display:grid;grid-template-columns:1fr 1fr;gap:0 26px}
.conf{font:800 13px Inter;letter-spacing:.16em;color:#3B342C;border-top:4px solid var(--ink);padding:8px 2px 0}
.div{margin-top:6px}
.dh{display:flex;justify-content:space-between;align-items:flex-end;padding:6px 2px 4px;border-bottom:1px solid var(--ink)}
.dh .big{font-size:22px}
.dh .eyebrow{font:800 10.5px Inter;letter-spacing:.1em;color:#3B342C;text-transform:uppercase}
table{width:100%;border-collapse:collapse}
th{font-size:9.5px;color:#3B342C;padding:4px 1px;letter-spacing:.04em;border-bottom:1px solid #1A161240}
td{height:40px;font-size:14px;padding:0 2px;color:#1A1612;border-bottom:1px solid #1A16121F;text-align:center}
td.tm{text-align:left;padding-left:4px} td.tm b.tn{font-size:17px}
tr:first-child td.tm b.tn{font-style:italic}
td.sd{width:30px} .sb{display:inline-block;min-width:20px;padding:1px 0;font:800 12px Inter;border:1.5px solid var(--ink);color:var(--ink)}
.sb.wc{border-color:#A87A12;color:#7A5A0E;background:#D4A02A26}
td.rec{font-weight:700;font-size:15px}
td.pct{font-weight:800;color:var(--ice);background:#1F3A5F14} th.pct{background:#1F3A5F14;color:var(--ice)}
td.num{color:#3B342C}
td.dif{font-weight:700} td.dif.pos{color:#1E7A4C} td.dif.neg{color:#B4361B}
td.stk{font-weight:800;font-size:13px} td.stk.w{color:#1E7A4C} td.stk.l{color:#B4361B}
td.lk{font-weight:600;color:#3B342C} td.lk.hi{font-weight:800;color:#1A1612}
th.fp{color:var(--gold)} td.prj{font-weight:800;color:var(--gold);font-size:15px}
tr.out td{background-color:#1A16120D}
.callouts{display:grid;grid-template-columns:1fr 1.35fr;gap:30px;margin-top:14px}
.co{border-top:1px solid var(--ink);padding-top:9px;display:flex;flex-direction:column;gap:5px}
.co .lbl{font:800 11.5px Inter;letter-spacing:.14em}
.lbl.up{color:#1E7A4C} .lbl.dn{color:#B4361B;margin-top:6px} .lbl.ink{color:#1A1612}
.items{display:flex;flex-wrap:wrap;gap:4px 16px;font:500 15px Inter;color:#3B342C}
.items b.tn{font-style:italic;font-size:16.5px}
.co .sub{font:italic 400 13.5px Lora;color:#3B342C;margin:-1px 0 5px}
.k1,.k5{display:inline-block;min-width:16px;text-align:center;font:800 10px Inter;border:1.5px solid var(--ink);margin-right:5px}
.k5{border-color:#A87A12;color:#7A5A0E;background:#D4A02A26}
"""


# ---------------------------------------------------------------- standings (Tuesday)
def standings(games_csv, date, out):
    g = load(games_csv)
    done = g[g.done]
    wk = int(done.week.max()) if len(done) else 0
    r, hfa = ratings(done)
    rec = records(g); seed(rec); project(rec, g, r, hfa)
    played = sum(R["gp"] for R in rec.values()) / 32 / GAMES_PER

    def row(R):
        s = R["seed"]
        badge = f'<span class="sb{" wc" if s and s > 4 else ""}">{s}</span>' if s and s <= 7 else ""
        luck = round(R["luck"])
        dcls = "pos" if R["diff"] > 0 else "neg" if R["diff"] < 0 else ""
        scls = "w" if R["streak"].startswith("W") else "l" if R["streak"].startswith("L") else ""
        return (f'<tr class="{"" if s and s <= 7 else "out"}"><td class="sd">{badge}</td><td class="tm">{nm(R["team"])}</td>'
                f'<td class="rec">{wl(R)}</td><td class="pct">{fpct(R["pct"])}</td>'
                f'<td class="num">{R["dw"]}-{R["dl"]}{"-" + str(R["dt"]) if R["dt"] else ""}</td>'
                f'<td class="num">{R["pf"]:.0f}</td><td class="num">{R["pa"]:.0f}</td>'
                f'<td class="dif {dcls}">{signed(R["diff"])}</td><td class="stk {scls}">{R["streak"]}</td>'
                f'<td class="lk{" hi" if abs(luck) >= 2 else ""}">{signed(luck)}</td><td class="prj">{R["proj"]:.1f}</td></tr>')

    def div(d):
        rows = sorted((rec[t] for t in DIVS[d]), key=lambda R: R["divrank"])
        lead = rows[0]
        return (f'<div class="div"><div class="dh"><div class="big">{d}</div>'
                f'<div class="eyebrow">{html.escape(NICK[lead["team"]])} lead{"s" if not NICK[lead["team"]].endswith("s") else ""} · '
                f'{wl(lead)}</div></div><table><thead><tr><th></th><th style="text-align:left;padding-left:4px">Team</th>'
                f'<th>W-L</th><th class="pct">PCT</th><th>DIV</th><th>PF</th><th>PA</th><th>DIFF</th><th>STRK</th>'
                f'<th class="fp">±xW</th><th class="fp">PROJ</th></tr></thead><tbody>{"".join(row(R) for R in rows)}</tbody></table></div>')

    allr = list(rec.values())
    item = lambda R, s: f'<span>{nm(R["team"])}&nbsp;{s}</span>'
    hot = sorted([R for R in allr if R["streak"].startswith("W")], key=lambda R: (-int(R["streak"][1:]), -R["diff"]))[:3]
    cold = sorted([R for R in allr if R["streak"].startswith("L")], key=lambda R: (-int(R["streak"][1:]), R["diff"]))[:3]
    says = lambda R: f'{wl(R)}, points say {R["xw"]:.0f}-{R["gp"] - round(R["xw"])}'
    lucky = sorted(allr, key=lambda R: -R["luck"])[:2]
    unlucky = sorted(allr, key=lambda R: R["luck"])[:2]
    call = (f'<div class="co"><div class="lbl up">HOT · WIN STREAKS</div><div class="items">{"".join(item(R, R["streak"]) for R in hot)}</div>'
            f'<div class="lbl dn">COLD · LOSING STREAKS</div><div class="items">{"".join(item(R, R["streak"]) for R in cold)}</div></div>'
            f'<div class="co"><div class="lbl ink">THE FINE PRINT · RECORD VS POINTS</div>'
            f'<div class="items">{"".join(item(R, says(R)) for R in unlucky)}</div>'
            f'<div class="sub">Winning less than their scoring says. Due a better run if it holds.</div>'
            f'<div class="items">{"".join(item(R, says(R)) for R in lucky)}</div>'
            f'<div class="sub">Winning more than their scoring says. Close games have gone their way.</div></div>')
    pub = dt.date.fromisoformat(date)
    stage = ("Early positioning", "Seeds are where teams stand today.") if played < .35 else \
            ("The race takes shape", "Every division game now swings two teams at once.") if played < .7 else \
            ("Stretch run", "Seeds 5 to 8 are where the season gets decided.")
    body = f"""<div class="card theme-pressbox">{masthead_html("football")}
      <header class="top"><h1>NFL Standings</h1>
        <div class="meta"><div class="date">{pub:%b} {pub.day}, {pub.year}</div><div class="thr">Through Week {wk}</div></div></header>
      <div class="sub1"><div class="meter"><i style="width:{played*100:.0f}%"></i></div><span>{played*100:.0f}% of the season played</span>
        <span>·</span><b>{stage[0]}.</b><span>{stage[1]}</span></div>
      <div class="cols">{''.join(f'<div><div class="conf">{c}</div>' + ''.join(div(d) for d in DIVS if d.startswith(c)) + '</div>' for c in ("AFC", "NFC"))}</div>
      <div class="callouts">{call}</div>
      <footer><div><span class="k1">1</span>division leader seed<span style="margin:0 7px">·</span><span class="k5">5</span>wild-card seed
          <span style="margin:0 7px">·</span>shaded: outside the top 7 today<br>
          <b>±xW</b> wins above (+) or below (−) what points scored and allowed predict · <b>PROJ</b> projected final wins<br>
          Seeds use record, head-to-head, division and conference record, then point differential (not every NFL tiebreaker).</div>
        <div style="text-align:right;white-space:nowrap"><b>±xW, PROJ</b> Fine Print models<br>Data: nflverse</div></footer>
    </div>"""
    shot(body, out, ST_CSS)
    # caption
    seeds = {c: sorted([R for R in allr if CONF_OF[R["team"]] == c and R["seed"]], key=lambda R: R["seed"]) for c in ("AFC", "NFC")}
    a1, n1 = seeds["AFC"][0], seeds["NFC"][0]
    bubble = {c: seeds[c][6:8] for c in seeds}
    hook = (f"{NICK[a1['team']]} ({wl(a1)}) hold the AFC's top seed and the {NICK[n1['team']]} ({wl(n1)}) the NFC's "
            f"after Week {wk}.")
    biggest = max(allr, key=lambda R: abs(R["luck"]))
    fine = (f"The fine print: the {NICK[biggest['team']]} are {wl(biggest)}, but their points say "
            f"{biggest['xw']:.0f}-{biggest['gp'] - round(biggest['xw'])}.")
    tags = f"#FinePrintSports #NFL #{TAG.get(a1['team'], NICK[a1['team']])} #{TAG.get(n1['team'], NICK[n1['team']])}"
    text = "\n\n".join([f"NFL standings through Week {wk}", hook, fine, tags])
    if len(text) > 280:
        text = "\n\n".join([f"NFL standings through Week {wk}", hook, tags])
    alt = (f"The Fine Print NFL standings through Week {wk}, all eight divisions with record, win percentage, division record, "
           f"points for and against, differential, streak, wins above or below expectation, and projected final wins. "
           f"AFC top seed: {NICK[a1['team']]} {wl(a1)}. NFC top seed: {NICK[n1['team']]} {wl(n1)}. "
           f"7th seeds: {NICK[bubble['AFC'][0]['team']]} and {NICK[bubble['NFC'][0]['team']]}.")
    facts = {"week": wk, "afc_1": a1["team"], "nfc_1": n1["team"],
             "seeds": {c: [(R["team"], wl(R)) for R in seeds[c][:8]] for c in seeds},
             "biggest_gap": [biggest["team"], wl(biggest), round(biggest["xw"], 1)]}
    return {"text": text, "alt": alt[:1000], "facts": facts}


# ---------------------------------------------------------------- schedule (Wednesday)
SC_CSS = """
.stats{display:grid;grid-template-columns:repeat(3,1fr);border-top:1px solid var(--ink);border-bottom:1px solid var(--ink);margin:12px 0 4px}
.stats>div{display:flex;gap:12px;align-items:center;padding:10px 14px}
.stats>div+div{border-left:1px solid #1A161240}
.stats .n{font:700 42px Lora;color:var(--gold);line-height:1}
.stats .t{font:500 14px Inter;color:#3B342C;line-height:1.3} .stats .t b{color:var(--ink)}
.rows{flex:1;display:flex;flex-direction:column;max-height:1040px}
.rows .g{flex:1 1 0;max-height:84px}
.day{font:800 12.5px Inter;letter-spacing:.16em;color:var(--gold);margin:12px 0 0;padding-bottom:4px;border-bottom:2px solid var(--ink)}
.g{display:grid;grid-template-columns:62px 1fr 170px 230px;align-items:center;gap:12px;padding:5px 2px;border-bottom:1px solid #1A16121F}
.g.gotw{border:2px solid var(--ink);border-left:6px solid var(--gold);padding:8px 8px;margin:4px 0;background:linear-gradient(90deg,#B4361B0D,transparent 70%)}
.tm{font:500 13px Inter;color:#3B342C} .tm b.tn{font-size:21px}
.g.gotw .tm b.tn{font-size:25px;font-style:italic}
.tm .at{font:italic 400 18px Lora;color:#6E655A;margin:0 8px}
.time{font:700 17px Lora;color:var(--ink)} .time small{font:600 10px Inter;color:#6E655A;margin-left:2px}
.wp{display:flex;flex-direction:column;gap:3px}
.wp .bar{display:flex;height:9px;gap:2px} .wp .bar i{display:block;height:100%}
.wp .nums{display:flex;justify-content:space-between;font:800 12px Inter}
.ln{font:600 13.5px Inter;color:#3B342C;text-align:right;line-height:1.3;white-space:nowrap} .ln b{color:var(--ink)}
.tag{display:inline-block;font:800 10.5px Inter;letter-spacing:.14em;color:#fff;background:var(--gold);padding:3px 8px;margin-bottom:3px}
.note{font:italic 400 13.5px Lora;color:#3B342C;margin-top:2px}
"""


def schedule(games_csv, date, out):
    g = load(games_csv)
    d0 = dt.date.fromisoformat(date)
    up = g[~g.done & (pd.to_datetime(g.gameday).dt.date >= d0)]
    if up.empty:
        return None
    wk = int(up.week.min())
    wkg = g[(g.week == wk)].sort_values(["gameday", "gametime"])
    wkg = wkg[~wkg.done]
    r, hfa = ratings(g[g.done])
    rec = records(g); seed(rec)

    def gotw_score(x):
        A, H = rec[x.away_team], rec[x.home_team]
        ln = line_for(r, hfa, x.away_team, x.home_team, x.location == "Neutral")
        stakes = sum(1 for R in (A, H) if R["seed"] and 5 <= R["seed"] <= 9) + (1.5 if DIV_OF[x.home_team] == DIV_OF[x.away_team] else 0)
        return (r[x.away_team] + r[x.home_team]) / 2 + (A["pct"] + H["pct"]) * 5 - abs(ln) * .6 + stakes

    best = max(wkg.itertuples(), key=gotw_score)

    def tm(t):
        R = rec[t]
        return f'{nm(t)} <span>{wl(R)}{" · " + ordn(R["seed"]) + " " + CONF_OF[t] if R["seed"] and R["seed"] <= 7 else ""}</span>'

    rows, cur, lines = [], None, {}
    for x in wkg.itertuples():
        day = dt.date.fromisoformat(x.gameday)
        if day != cur:
            cur = day
            rows.append('<div class="day">' + f"{day:%A}, {day:%b} {day.day}".upper() + "</div>")
        neutral = x.location == "Neutral"
        ln = line_for(r, hfa, x.away_team, x.home_team, neutral)
        p = phi(ln / SD)
        lines[x.game_id] = (ln, p)
        hh, mm = map(int, str(x.gametime).split(":"))
        t12 = f"{(hh - 1) % 12 + 1}:{mm:02d}"
        fav, by = (x.home_team, ln) if ln >= 0 else (x.away_team, -ln)
        our = "pick'em" if by < .5 else f"{NICK[fav]} by {round(by * 2) / 2:g}"
        mk = ""
        if pd.notna(x.spread_line):
            s = float(x.spread_line)
            mk = "Market: pick'em" if s == 0 else f"Market: {NICK[x.home_team if s > 0 else x.away_team]} by {abs(s):g}"
        ca, ch = ink(x.away_team), ink(x.home_team)
        is_best = x.game_id == best.game_id
        rows.append(f'<div class="g{" gotw" if is_best else ""}"><div class="time">{t12}<small>{"PM" if hh >= 12 else "AM"}</small></div>'
                    f'<div class="tm">{"<span class=tag>GAME OF THE WEEK</span><br>" if is_best else ""}{tm(x.away_team)}'
                    f'<span class="at">{"vs" if neutral else "at"}</span>{tm(x.home_team)}</div>'
                    f'<div class="wp"><div class="bar"><i style="flex:{1 - p:.3f};background:{ca}"></i><i style="flex:{p:.3f};background:{ch}"></i></div>'
                    f'<div class="nums"><span style="color:{ca}">{(1 - p) * 100:.0f}%</span><span style="color:{ch}">{p * 100:.0f}%</span></div></div>'
                    f'<div class="ln"><b>Ours:</b> {our}<br>{mk}</div></div>')
    n = len(wkg)
    divg = sum(DIV_OF[x.home_team] == DIV_OF[x.away_team] for x in wkg.itertuples())
    close = sum(1 for v in lines.values() if abs(v[0]) < 3)
    bubble = sum(1 for x in wkg.itertuples() if any(rec[t]["seed"] and 5 <= rec[t]["seed"] <= 9 for t in (x.away_team, x.home_team)))
    first = wkg.iloc[0]
    stats = (f'<div class="stats"><div><div class="n">{n}</div><div class="t"><b>Games in Week {wk}</b>, kicking off '
             f'{dt.date.fromisoformat(first.gameday):%A}.</div></div>'
             f'<div><div class="n">{close}</div><div class="t"><b>Games inside a field goal</b> by our line.</div></div>'
             f'<div><div class="n">{divg}</div><div class="t"><b>Division games</b>, {bubble} with a team on the playoff line (seeds 5-9).</div></div></div>')
    dense = n > 14
    pub = d0
    body = f"""<div class="card theme-pressbox{' dense' if dense else ''}">{masthead_html("football")}
      <header class="top"><div><div class="kicker" style="font:800 13px Inter;letter-spacing:.22em;color:var(--gold)">THE WEEK AHEAD</div>
        <h1>NFL Week {wk}</h1></div>
        <div class="meta"><div class="date">{pub:%b} {pub.day}, {pub.year}</div><div class="thr">Records through Week {wk - 1}</div></div></header>
      {stats}
      <div class="rows">{''.join(rows)}</div>
      <footer><div><b>Win prob, our line</b> Fine Print ratings: season point margins adjusted for opponent and home field.
          Seeds are today's (1-4 division leaders, 5-7 wild cards). All times ET.</div>
        <div style="text-align:right;white-space:nowrap">Data: nflverse</div></footer>
    </div>"""
    extra = SC_CSS + (".g{padding:3px 2px}.tm b.tn{font-size:19px}.g.gotw .tm b.tn{font-size:22px}.day{margin-top:8px}" if dense else "")
    shot(body, out, extra)
    A, H = best.away_team, best.home_team
    ln, p = lines[best.game_id]
    fav = H if ln >= 0 else A
    bday = dt.date.fromisoformat(best.gameday)
    hook = (f"Game of the Week: {NICK[A]} ({wl(rec[A])}) at {NICK[H]} ({wl(rec[H])}), {bday:%A}. "
            f"Our model makes the {NICK[fav]} {max(p, 1 - p) * 100:.0f}% favorites.")
    extra_line = f"{close} of {n} games are inside a field goal by our line."
    tags = f"#FinePrintSports #NFL #{TAG.get(A, NICK[A])} #{TAG.get(H, NICK[H])}"
    text = "\n\n".join([f"NFL Week {wk}: every game, every line", hook, extra_line, tags])
    if len(text) > 280:
        text = "\n\n".join([f"NFL Week {wk}: every game, every line", hook, tags])
    alt = (f"The Fine Print NFL Week {wk} schedule: all {n} games with kickoff time (ET), records, playoff seeds, "
           f"Fine Print win probability and line, and the market line. Game of the Week: {NICK[A]} at {NICK[H]}, {bday:%A}.")
    facts = {"week": wk, "games": n, "gotw": [A, H, round(p, 3)], "close": close, "division_games": divg}
    return {"text": text, "alt": alt[:1000], "facts": facts}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["standings", "schedule"])
    ap.add_argument("--date", required=True, help="publish date, ET (YYYY-MM-DD)")
    ap.add_argument("--games", default=str(ROOT / "raw/games.csv"))
    ap.add_argument("--out")
    a = ap.parse_args()
    out = pathlib.Path(a.out or REPO / f"graphics/nfl/weekly/nfl_{a.kind}_{a.date}.png").resolve()
    if a.kind == "standings":   # wait for the whole slate (Monday night) before building
        g = load(a.games)
        late = g[~g.done & (g.gameday < a.date)]
        if not len(g[g.done]) or len(late):
            print(f"not final yet: {len(late)} game(s) before {a.date} have no score in {a.games}"); sys.exit(0)
    cap = (standings if a.kind == "standings" else schedule)(a.games, a.date, out)
    if cap is None:
        print("no upcoming NFL games: nothing rendered"); sys.exit(0)
    cap["png"] = out.name
    out.with_suffix(".json").write_text(json.dumps(cap, indent=1, ensure_ascii=False) + "\n")
    print("wrote", out)
    print(cap["text"])
