"""NFL weekly graphics in the house newspaper style: Tuesday standings and Wednesday week schedule.

Usage: python nfl/weekly.py standings --date 2026-12-08 [--games nfl/raw/games.csv] [--out graphics/nfl/weekly/...png]
       python nfl/weekly.py schedule  --date 2026-12-09
Both read nflverse's games.csv (schedule, scores; nfl/refresh.py or nfl-live downloads it to nfl/raw/games.csv).
Each writes <out>.png and <out>.json (post text + alt text, read by social/post_daily.py).

House model (Fine Print ratings): every team's season point margins, adjusted for opponent and home field,
shrunk toward average (ridge, worth ~3 games of a 0 rating). Line = home edge + rating gap; win prob =
Normal(line / 13.5). PROJ = wins so far + the win prob of every game left. ±xW = wins minus Pythagorean
expected wins (exponent 2.37). Seeds and division ranks come from sim.py's NFL tiebreaking procedure (seed() is a
thin wrapper over it), the same code the season simulation uses; net touchdowns and the coin toss are left out.
"""
import re
import argparse, colorsys, datetime as dt, html, json, math, pathlib, subprocess, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent
REPO = ROOT.parent
sys.path.insert(0, str(REPO))
from brand import masthead_html  # noqa: E402
from visual import fit  # noqa: E402
sys.path.insert(0, str(REPO / 'social'))
from hook import hook, TOP_MODEL  # noqa: E402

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
from inks import game_inks  # noqa: E402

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

def pair_colors(a, h):
    """Display colors for the two teams in one game: their usual colors unless those clash (team_colors.py has the rule)."""
    return game_inks(a, h, usual=ink)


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
    rec = {t: dict(team=t, w=0, l=0, t=0, pf=0, pa=0, dw=0, dl=0, dt=0, cw=0, cl=0, ct=0, res=[], opp={}, vs={}) for t in DIV_OF}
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
            v = R["vs"].setdefault(them, {"w": 0, "l": 0, "t": 0, "pf": 0, "pa": 0})   # for the tiebreakers (seed)
            v[k] += 1; v["pf"] += pf; v["pa"] += pa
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


def seed(rec):
    """Division ranks (divrank) and conference ranks (seed 1-16: four division winners, then the rest) for today's
    standings. A thin wrapper over sim.py's NFL tiebreaking procedure, so the badges and the simulation can never
    disagree on how a tie is broken."""
    W = np.zeros((32, 32)); T = np.zeros((32, 32)); PF = np.zeros((32, 32))
    for t, R in rec.items():
        i = SIM.IX[t]
        for o, v in R["vs"].items():
            j = SIM.IX[o]; W[i, j] += v["w"]; T[i, j] += v["t"]; PF[i, j] += v["pf"]
    st = SIM.Standings(W, T, PF)
    for c in (0, 1):
        divs, conf = SIM.conference_order(st, c)
        for o in divs.values():
            for k, i in enumerate(o, 1): rec[SIM.TEAMS[i]]["divrank"] = k
        for k, i in enumerate(conf, 1): rec[SIM.TEAMS[i]]["seed"] = k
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
LOGO_DIR = REPO / "assets/logos/nfl"
USE_LOGOS = __import__("os").environ.get("FP_LOGOS", "1") != "0"   # FP_LOGOS=0 renders the old no-logo look for before/after
def logo(t, full=False):
    """full=True: the uncropped logo (the standings, approved by Eric Dec 22 2026)."""
    f = (REPO / "assets/logos/nfl_full" if full else LOGO_DIR) / f"{t}.png"
    return f'<img class="lg" src="{f.as_uri()}" alt="">' if USE_LOGOS and f.exists() else ""
def nm(t, italic=True):
    return f'<b class="tn" style="color:{ink(t)}">{html.escape(NICK[t])}</b>'
def ordn(n): return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"



sys.path.insert(0, str(ROOT))
import sim as SIM  # noqa: E402
import league_block as LB  # noqa: E402


def team_stats(stats_csv, games):
    """Per-game passing / rushing yards for and against and points for / against, with NFL ranks (1 = best).
    stats_csv: nflverse stats_team_week_<season>.csv. Returns {team: {key: (value, rank)}} or {} when the file is missing."""
    if not pathlib.Path(stats_csv).exists():
        return {}
    d = pd.read_csv(stats_csv)
    d = d[(d.season == SEASON) & (d.season_type == "REG")]
    d = d.assign(epa=d.passing_epa.fillna(0) + d.rushing_epa.fillna(0), plays=d.attempts + d.sacks_suffered + d.carries)
    opp = d[["game_id", "team", "passing_yards", "rushing_yards", "epa", "plays"]].rename(
        columns={"team": "opponent_team", "passing_yards": "pass_allowed", "rushing_yards": "rush_allowed",
                 "epa": "epa_allowed", "plays": "plays_allowed"})
    d = d.merge(opp, on=["game_id", "opponent_team"], how="left")
    g = d.groupby("team").agg(gp=("game_id", "nunique"), pass_off=("passing_yards", "sum"), pass_def=("pass_allowed", "sum"),
                              rush_off=("rushing_yards", "sum"), rush_def=("rush_allowed", "sum"),
                              epa=("epa", "sum"), plays=("plays", "sum"), epa_a=("epa_allowed", "sum"), plays_a=("plays_allowed", "sum"))
    # EPA per play (nflverse/nflfastR expected points added) on passes, sacks and runs, offense and the defense's opponents
    g["epa_off"] = g.epa / g.plays; g["epa_def"] = g.epa_a / g.plays_a
    for k in ("pass_off", "pass_def", "rush_off", "rush_def"):
        g[k] = g[k] / g.gp
    done = games[games.done]
    pf, pa, n = {}, {}, {}
    for x in done.itertuples():
        for t, f_, a_ in ((x.home_team, x.home_score, x.away_score), (x.away_team, x.away_score, x.home_score)):
            pf[t] = pf.get(t, 0) + f_; pa[t] = pa.get(t, 0) + a_; n[t] = n.get(t, 0) + 1
    g["pts_for"] = pd.Series({t: pf[t] / n[t] for t in n}); g["pts_against"] = pd.Series({t: pa[t] / n[t] for t in n})
    out = {t: {} for t in g.index}
    for k, high_good in (("pass_off", True), ("pass_def", False), ("rush_off", True), ("rush_def", False), ("pts_for", True), ("pts_against", False),
                         ("epa_off", True), ("epa_def", False)):
        rk = g[k].rank(ascending=not high_good, method="min")
        for t in g.index:
            out[t][k] = (float(g[k][t]), int(rk[t]))
    return out


# Long names ("Commanders by 5.5", "Commanders (6-6-1)") step down in size until they fit their column; the schedule page
# then fails the render if any still touches the next one.
FIT_JS = """<script>addEventListener('load',()=>{const cells=[...document.querySelectorAll('.g .tl>div,.g .stk>div,.g .pk')];
const wide=e=>{const c=(e.closest('.stk,.tl')||e).getBoundingClientRect(),r=document.createRange();r.selectNodeContents(e);
const b=r.getBoundingClientRect();return b.width&&(b.right>c.right-3||b.left<c.left+(e.closest('.tl')?0:3))};
cells.forEach(e=>{const parts=[e,...e.querySelectorAll('b,.rc')];for(let k=0;k<14&&wide(e);k++)
parts.forEach(p=>{p.style.fontSize=(parseFloat(getComputedStyle(p).fontSize)*.98)+'px'})});
setTimeout(()=>{const bad=cells.filter(wide).map(e=>'cell too wide '+e.textContent.slice(0,30));
document.querySelectorAll('.top').forEach(t=>{const k=[...t.children].filter(e=>e.getBoundingClientRect().width>0);
for(let i=0;i<k.length;i++){const a=k[i].getBoundingClientRect();
if(a.right>t.getBoundingClientRect().right+1||a.left<t.getBoundingClientRect().left-1)bad.push('overflow '+k[i].className+k[i].tagName);
if(k[i].scrollWidth>k[i].clientWidth+1)bad.push('clipped '+k[i].tagName);
for(let j=i+1;j<k.length;j++){const b=k[j].getBoundingClientRect();
if(a.left<b.right-1&&b.left<a.right-1&&a.top<b.bottom-1&&b.top<a.bottom-1)bad.push('overlap '+k[i].tagName+'/'+k[j].tagName+' '+k[i].textContent.slice(0,20))}}});
document.body.setAttribute('data-fit-problems',bad.join('; '))},300)})</script>"""


def shot(body, out, css_extra="", h_px=1500, w_px=1200):
    base = (REPO / "templates/style.css").read_text() + (REPO / "templates/pressbox.css").read_text()
    out = pathlib.Path(out); out.parent.mkdir(parents=True, exist_ok=True)
    h = out.with_suffix(".html")
    h.write_text(f'<!doctype html><html><head><meta charset="utf-8"><style>{base}{CSS}{css_extra}</style></head>'
                 f'<body>{body}{FIT_JS}</body></html>')
    chk = subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--virtual-time-budget=2000",
                          f"--window-size={w_px},{h_px}", "--dump-dom", h.as_uri()], check=True, capture_output=True, text=True).stdout
    fit.shot(h, out, w_px, h_px, strict=False)   # a long page is drawn smaller; the post carries the phone cards
    m = re.search(r'data-fit-problems="([^"]*)"', chk)
    if m and m.group(1): fit.flaw(out, f"Layout check failed for {out.name}: {m.group(1)}")
    h.unlink()


def mast(d):
    return masthead_html("football", center=f"{d:%B} {d.day}, {d.year}")


CSS = """
.card{padding:40px 40px 24px;height:1500px;display:flex;flex-direction:column}
.top{padding-bottom:12px;margin-bottom:6px;align-items:flex-end}
h1{font-size:62px;margin-top:0}
.meta .thr{font:800 17px Inter;color:var(--ink);letter-spacing:.02em}
.mid{text-align:right;white-space:nowrap;font:700 42px Lora,serif;line-height:1;color:var(--ink);padding-bottom:6px}
b.tn{font-family:Lora;font-weight:700}
footer{font-size:12px;color:#3B342C;margin-top:auto;padding-top:10px;border-top:2px solid var(--ink);line-height:1.6;display:flex;justify-content:space-between;gap:20px;align-items:flex-end}
.sb{display:inline-block;min-width:22px;padding:1px 0;font:800 12px Inter;border:1.5px solid var(--ink);color:var(--ink);text-align:center}
.sb.wc{border-color:#8A8680;color:#1A1612;background:#CFCBC2}
.sb.out{border-color:transparent;color:#8A8074;font-weight:700}
"""

ST_CSS = """/* one font, dark text on every row, plain Super Bowl odds (approved by Eric, Dec 22 2026) */
.card *{font-family:Inter,sans-serif}.mast *,.wm{font-family:inherit}
b.tn{font-family:Inter,sans-serif!important}
.oh span{font-family:Inter,sans-serif!important}
.card td{letter-spacing:-.025em}td.tm{padding-right:8px!important}.card tr.out td:first-child,.card tr.out td:first-child *{color:#1A1612!important;opacity:1!important}.sbn{font-weight:800!important;font-size:19px!important}
tr td.dif.pos,tr td.stk.w{color:#1E7A4C!important}tr td.dif.neg,tr td.stk.l,tr td.prj,tr.out td.prj{color:#B4361B!important}
td.num,td.rec,td.po,.dh .eyebrow,th,.conf,tr.out td,footer{color:#1A1612!important}
th.fp{color:#B4361B!important}
tr.lead td.tm b.tn{font-style:normal!important}
b.tn{letter-spacing:-.01em}td.tm b.tn{font-size:16px!important}
.mid{font-size:34px!important}h1{letter-spacing:-.03em!important}
.odds .oh span{font-style:normal!important}

.cols{display:grid;grid-template-columns:1fr 1fr;gap:0 26px}
.conf{font:800 13px Inter;letter-spacing:.16em;color:#3B342C;border-top:4px solid var(--ink);padding:8px 2px 0}
.dh{display:flex;justify-content:space-between;align-items:flex-end;padding:5px 2px 3px;border-bottom:1px solid var(--ink);margin-top:4px}
.dh .big{font-size:21px}
.dh .eyebrow{font:800 10.5px Inter;letter-spacing:.1em;color:#3B342C;text-transform:uppercase}
table{width:100%;border-collapse:collapse}
th{font-size:9.5px;color:#3B342C;padding:3px 1px;letter-spacing:.04em;border-bottom:1px solid #1A161240}
td{height:35px;font-size:14px;padding:0 2px;color:#1A1612;border-bottom:1px solid #1A16121F;text-align:center}
td.tm{text-align:left;padding-left:4px} td.tm b.tn{font-size:17px}
tr.lead td.tm b.tn{font-style:italic}
td.sd{width:30px}
img.lg{height:26px;width:26px;object-fit:contain;flex:none}
.tw{display:inline-flex;align-items:center;gap:7px} .tl img.lg{height:22px;width:22px;margin-right:6px}
td.rec{font-weight:700;font-size:15px}
td.pct{font-weight:800;color:var(--ink)}
td.num{color:#3B342C}
td.dif{font-weight:700} td.dif.pos{color:#1E7A4C} td.dif.neg{color:#B4361B}
td.stk{font-weight:800;font-size:13px} td.stk.w{color:#1E7A4C} td.stk.l{color:#B4361B}
th.fp{color:var(--gold)} td.prj{font-weight:800;color:var(--gold);font-size:15px}
td.po{font-weight:700;color:#3B342C;font-size:13px}
tr.out td{background-color:#1A16120D}
.odds{margin-top:12px;border-top:4px solid var(--ink);flex:1;display:flex;flex-direction:column}
.ocols{flex:1}.ocols>div{display:flex}.ocols table{height:100%}
.odds .oh{display:flex;justify-content:space-between;align-items:baseline;padding:7px 2px 4px}
.odds .oh .big{font-size:24px} .odds .oh span{font:italic 400 13px Lora;color:#3B342C}
.ocols{display:grid;grid-template-columns:1fr 1fr;gap:0 26px}
.ocols table td{font-size:14.5px}
.ocols td.tm b.tn{font-size:15.5px}
.ocols th.l{text-align:left;padding-left:4px}
.k1,.k5{display:inline-block;min-width:16px;text-align:center;font:800 10px Inter;border:1.5px solid var(--ink);margin-right:5px}
.k5{border-color:#A87A12;color:#7A5A0E;background:#D4A02A26}
"""

SC_CSS = """
.top{align-items:center}
.callout{text-align:right;font:700 62px Lora,serif;line-height:.98;white-space:nowrap;color:var(--ink);letter-spacing:-.01em}
.hdr,.g{display:grid;grid-template-columns:56px 230px repeat(6,66px) 128px 168px 158px 158px;gap:0;align-items:center}
.hdr{padding:12px 0 10px;font:700 12px Inter;letter-spacing:.07em;color:#3B342C;border-bottom:1px solid var(--ink);line-height:1.45}
.hdr div{text-align:center} .hdr div:nth-child(2){text-align:left;padding-left:10px}
.chart{position:relative;flex:1;display:flex;flex-direction:column}
.chart:before,.chart:after{content:'';position:absolute;top:0;bottom:0;width:1.5px;background:#1A161255;z-index:2;pointer-events:none}
.chart:before{left:286px}.chart:after{left:682px}
.day{font:800 13px Inter;letter-spacing:.18em;color:var(--gold);margin:14px 0 0;padding-bottom:5px;border-bottom:2px solid var(--ink)}
.rows{flex:1;display:flex;flex-direction:column}
.g,.g *{font-family:Inter,sans-serif}
.g{flex:1 1 0;max-height:130px;padding:3px 0;border-bottom:1.5px solid #1A161280}
.g>div{padding:0 4px}.g>.tl{padding-left:10px}
.time{font:700 15px Inter;color:var(--ink)} .time small{font:600 10px Inter;color:#6E655A;margin-left:2px}
.tl{display:flex;flex-direction:column;justify-content:center;gap:5px}
.tl>div{height:25px;display:flex;align-items:center;white-space:nowrap;font:500 16px Inter;color:#3B342C}
.tl b.tn{font:700 16px Inter} .tl .rc{font:600 16px Inter;color:var(--ink);margin-left:5px}
.tl .sb{margin-right:6px}
.tl img.lg{height:22px;width:22px;max-width:22px;margin-right:6px;flex:none}
.fl>div{height:25px;display:flex;align-items:center;justify-content:center}
.fl{display:flex;flex-direction:column;justify-content:center;gap:5px}
.pill{font:800 9.5px Inter;letter-spacing:.06em;padding:3px 6px;border:1.5px solid #1A1612;color:#1A1612;white-space:nowrap}
.pill.po{background:#D4A02A33;border-color:#A87A12;color:#6B4D08}
.pill.dv{background:#1A1612;color:#F4EFE6}
.pill.lk{background:#1E7A4C;border-color:#1E7A4C;color:#fff}
.pill.ls{background:#B4361B;border-color:#B4361B;color:#fff}
.sx{display:flex;flex-direction:column;justify-content:center;gap:5px}
.sx>div{height:25px;display:flex;align-items:center;justify-content:flex-end;padding-right:2px;font:600 15px Inter;color:#1A1612;white-space:nowrap;font-variant-numeric:tabular-nums}
.sx i{font:700 11px Inter;font-style:normal;margin-left:4px;color:#8A8074;width:17px;text-align:left;font-variant-numeric:tabular-nums}
.g.z{background:#1A16120B}
.g>.sx:nth-child(5),.g>.sx:nth-child(7),.hdr>div:nth-child(5),.hdr>div:nth-child(7){box-shadow:inset 1px 0 0 #1A161226}
.grp{display:grid;grid-template-columns:286px repeat(3,132px) 1fr;padding-top:10px;font:800 12px Inter;letter-spacing:.12em;color:var(--ink)}
.grp>div{text-align:center;border-bottom:1.5px solid var(--ink);margin:0 8px;padding-bottom:4px}.grp>div:first-child,.grp>div:last-child{border:0}
.sx i.hi{color:#1E7A4C} .sx i.lo{color:#B4361B}
.pk{font:600 15px Inter;color:#3B342C;text-align:center;line-height:1.3;white-space:nowrap}
.stk{display:flex;flex-direction:column;justify-content:center;gap:5px;text-align:center}
.stk>div{height:25px;display:flex;align-items:center;justify-content:center;font:500 15px Inter;color:#1A1612;white-space:nowrap}
.stk b{font-weight:700}
.stats{display:grid;grid-template-columns:.8fr .8fr 1.2fr 1.4fr;border-top:1px solid var(--ink);border-bottom:1px solid var(--ink);margin:14px 0 10px}
.stats>div{display:flex;gap:14px;align-items:center;padding:14px 18px}
.stats>div+div{border-left:1px solid #1A161240}
.stats .n{font:700 38px Lora;color:var(--gold);line-height:1;white-space:nowrap}
.stats .t{font:500 14.5px Inter;color:#3B342C;line-height:1.45} .stats .t b{color:var(--ink)}
.stats .lw{margin-left:auto;padding-left:12px;border-left:1px solid #1A161240;text-align:center}
.stats .lw .m{font:700 24px Lora;color:var(--ink);line-height:1.1;white-space:nowrap} .stats .lw .t{font:700 11px Inter;letter-spacing:.12em;text-transform:uppercase;margin-top:4px;white-space:nowrap}
"""

ST2_CSS = """
.confh{font:800 13px Inter;letter-spacing:.16em;color:#fff;background:#1A1612;padding:5px 10px;margin:12px 0 4px}
.sec{font:800 12.5px Inter;letter-spacing:.16em;color:var(--gold);margin:12px 0 2px;padding-bottom:3px;border-bottom:2px solid var(--ink)}
.cols2{display:grid;grid-template-columns:1fr 1fr;gap:0 30px}
.blk{margin:8px 0 6px;break-inside:avoid}
.bh{font:italic 700 17px Lora;color:var(--ink);margin-bottom:3px} .bh b.tn{font-size:19px;font-style:normal}
.ln{font:500 14.5px Inter;color:#1A1612;padding:3px 0 3px 12px;border-left:3px solid #1A161230;margin:2px 0}
.ln .or{display:inline-block;width:30px;font:800 11px Inter;color:#6E655A}
.ln b{font-weight:800}
.none{font:italic 400 15px Lora;color:#3B342C;padding:4px 0}
.sit{font:500 14.5px Inter;color:#1A1612;margin:2px 0 0 12px;line-height:1.4}
.sit b{font-weight:800} .sit .up{color:#1E7A4C;font-weight:800} .sit .dn{color:#B4361B;font-weight:800}
.elim{font:500 14.5px Inter;color:#1A1612;line-height:1.5}
"""

N_SIM = 10000
SCENARIOS_LIVE = False      # retired by Eric, Dec 22 2026: keep off
BIG_CSS = """
.card{width:1440px;height:1800px}
.hdr,.g{grid-template-columns:52px 270px repeat(6,76px) 124px 160px 150px 148px}
.chart:before{left:322px}.chart:after{left:778px}
.grp{grid-template-columns:322px repeat(3,152px) 1fr}
.tl>div,.sx>div,.stk>div{height:32px}
.tl>div{font-size:21px}.tl b.tn,.tl .rc{font-size:21px}.tl img.lg{height:28px;width:28px;max-width:28px}
.sx>div{font-size:18px}.sx i{font-size:12.5px;width:20px}
.stk>div{font-size:18px}.pk{font-size:18px}
.time{font-size:20px}
.g{max-height:170px}
.hdr{font-size:13px;letter-spacing:.04em}.grp{font-size:14px;letter-spacing:.08em;white-space:nowrap}
.day{font-size:16px}
.stats{grid-template-columns:.85fr .95fr 1.1fr 1.2fr}.stats .t{font-size:17px}.stats .t b{white-space:nowrap}.stats .n{font-size:46px}.stats .lw .m{font-size:28px}.stats .lw .t{font-size:12.5px}
footer{font-size:15px}
"""   # second image (playoff scenarios): held for Eric's review
_SIM = {}


def sim_for(games_csv):
    key = str(games_csv)
    if key not in _SIM:
        _SIM[key] = SIM.run(games_csv, S=N_SIM)
        st = _SIM[key].get("availability")
        print(f"quarterback rule: {'player availability, ' + st if SIM.avail_used(st) else 'flat (' + str(st) + ')'}")
        if fallback(_SIM[key]):
            print("WARNING the availability model is switched on but its data did not load: this run uses the flat "
                  "quarterback rule, and the graphic and its JSON say so")
        sh = _SIM[key].get("shadow")
        if sh is not None: print(f"shadow availability model: {sh.get('status')}, {len(sh.get('games', []))} games logged")
    return _SIM[key]


def fallback(R):
    """True when sim.AVAIL is on but the run fell back to the flat quarterback rule (Model Reviewer finding 1)."""
    return SIM.AVAIL and not SIM.avail_used(R.get("availability"))


FALLBACK_NOTE = "This week's quarterback changes use the simpler flat rule: the player data did not refresh."


def model_note(R):
    """What priced the quarterback changes in this run, for the post's JSON (never for the caption)."""
    return {"qb_rule": "availability" if SIM.avail_used(R.get("availability")) else "flat",
            "availability": R.get("availability"), "fallback": fallback(R)}


def pc(x, nd=0):
    v = x * 100
    if x < 1 and v >= (99.5 if nd == 0 else 99.95): return ">99%" if nd == 0 else ">99.9%"   # 100% only when every simulation agrees
    if 0 < v < (0.5 if nd == 0 else 0.05): return "<1%" if nd == 0 else "<0.1%"
    return f"{v:.{nd}f}%"


def proj_rec(T): return f"{T['proj_w']}-{T['proj_l']}" + (f"-{T['proj_t']}" if T["proj_t"] else "")


def badge(R):
    s = R["seed"]
    if not s: return ""
    cls = "" if s <= 4 else " wc" if s <= 7 else " out"
    return f'<span class="sb{cls}">{s}</span>'


# ---------------------------------------------------------------- standings (Tuesday)
def standings(games_csv, date, out):
    g = load(games_csv)
    done = g[g.done]
    wk = int(done.week.max()) if len(done) else 0
    r, hfa = ratings(done)
    rec = records(g); seed(rec)
    R_ = sim_for(games_csv)
    TM = R_["teams"]

    def row(R, first):
        s = R["seed"]; t = TM[R["team"]]
        dcls = "pos" if R["diff"] > 0 else "neg" if R["diff"] < 0 else ""
        scls = "w" if R["streak"].startswith("W") else "l" if R["streak"].startswith("L") else ""
        return (f'<tr class="{"lead" if first else ""}{"" if s and s <= 7 else " out"}"><td class="sd">{badge(R)}</td><td class="tm"><span class="tw">{logo(R["team"], full=True)}{nm(R["team"])}</span></td>'
                f'<td class="rec">{wl(R)}</td><td class="pct">{fpct(R["pct"])}</td>'
                f'<td class="num">{R["dw"]}-{R["dl"]}{"-" + str(R["dt"]) if R["dt"] else ""}</td>'
                f'<td class="num">{R["pf"]:.0f}</td><td class="num">{R["pa"]:.0f}</td>'
                f'<td class="dif {dcls}">{signed(R["diff"])}</td><td class="stk {scls}">{R["streak"]}</td>'
                f'<td class="prj">{proj_rec(t)}</td><td class="po">{pc(t["playoffs"])}</td></tr>')

    def div(d):
        rows = sorted((rec[t] for t in DIVS[d]), key=lambda R: R["divrank"])
        lead = rows[0]
        return (f'<div class="dh"><div class="big">{d}</div>'
                f'</div><table><thead><tr><th></th><th style="text-align:left;padding-left:4px">Team</th>'
                f'<th>W-L</th><th>PCT</th><th>DIV</th><th>PF</th><th>PA</th><th>DIFF</th><th>STRK</th>'
                f'<th class="fp">PROJ</th><th class="fp">PLAYOFFS</th></tr></thead><tbody>{"".join(row(R, i == 0) for i, R in enumerate(rows))}</tbody></table>')

    # nine rows a side, fewer once a conference has fewer teams that can still win it (never a row of zeros)
    n_odds = min(9, *(sum(TM[t]["sb"] > 0 for t in TM if CONF_OF[t] == c) for c in ("AFC", "NFC")))

    def odds(c):
        ts = sorted([t for t in TM if CONF_OF[t] == c], key=lambda t: -TM[t]["sb"])[:n_odds]
        rows = "".join(
            f'<tr><td class="tm"><span class="tw">{logo(t, full=True)}{nm(t)}</span></td><td class="num">{pc(TM[t]["playoffs"])}</td><td class="num">{pc(TM[t]["division"])}</td>'
            f'<td class="num">{pc(TM[t]["seed1"])}</td><td class="num">{pc(TM[t]["conf"])}</td>'
            f'<td class="sbn" style="color:{ink(t)}!important">{pc(TM[t]["sb"])}</td></tr>' for t in ts)
        return (f'<div><table><thead><tr><th class="l">{c}</th><th>PLAYOFFS</th><th>DIVISION</th><th>#1 SEED</th><th>CONF.</th>'
                f'<th class="fp">SUPER BOWL</th></tr></thead><tbody>{rows}</tbody></table></div>')

    pub = dt.date.fromisoformat(date)
    body = f"""<div class="card theme-pressbox">{mast(pub)}
      <header class="top"><h1>NFL Standings</h1>
        <div class="mid">Through Week {wk}</div></header>
      <div class="cols">{''.join(f'<div><div class="conf">{c}</div>' + ''.join(div(d) for d in DIVS if d.startswith(c)) + '</div>' for c in ("AFC", "NFC"))}</div>
      <div class="odds"><div class="oh"><div class="big">Who wins it all</div>
        <span>Odds from {N_SIM:,} simulations of the rest of the season and the playoffs</span></div>
        <div class="ocols">{odds("AFC")}{odds("NFC")}</div></div>
      <footer><div><span class="sb" style="margin-right:4px">1</span>division winner (seeds 1-4)<span style="margin:0 7px">·</span><span class="sb wc" style="margin-right:4px">5</span>wild card (5-7)
          <span style="margin:0 7px">·</span><b>PROJ</b> average final record, rounded<br>
          <b>Ties in record</b> are broken by the NFL's procedure: head-to-head, division and conference record, common games, strength of victory and schedule, then points. Net touchdowns and the coin toss are left out.<br>
          Playoffs, #1 seed, conference and Super Bowl odds come from the same simulation.{('<br>' + FALLBACK_NOTE) if fallback(R_) else ''}</div>
        <div style="text-align:right;white-space:nowrap"><b>PROJ, odds</b> Fine Print season simulation<br>Data: nflverse</div></footer>
    </div>"""
    shot(body, out, ST_CSS)
    allr = list(rec.values())
    top = sorted(TM.items(), key=lambda kv: -kv[1]["sb"])[:3]
    seeds = {c: sorted([R for R in allr if CONF_OF[R["team"]] == c and R["seed"]], key=lambda R: R["seed"]) for c in ("AFC", "NFC")}
    a1, n1 = seeds["AFC"][0], seeds["NFC"][0]
    # Story (Eric, Dec 8): who's on top, who's hot, who our model likes. Plain records, no "sims" or odds jargon.
    fav = top[0][0]
    hot = sorted((R for R in allr if R["streak"].startswith("W") and R["streak"][1:].isdigit() and int(R["streak"][1:]) >= 3),
                 key=lambda R: (-int(R["streak"][1:]), -R["pct"]))
    plain = f"The {NICK[a1['team']]} ({wl(a1)}) and {NICK[n1['team']]} ({wl(n1)}) hold the top seeds."
    if fav not in (a1["team"], n1["team"]):
        plain = plain[:-1] + f", but our model likes the {NICK[fav]} ({wl(rec[fav])}) most to win the Super Bowl."
    else:
        plain += f" Our model gives the {NICK[fav]} the best Super Bowl chance, {top[0][1]['sb'] * 100:.0f}%."
    if hot and hot[0]["team"] not in (a1["team"], n1["team"], fav) and len(plain) < 140:
        plain += f" The {NICK[hot[0]['team']]} have won {int(hot[0]['streak'][1:])} straight."
    facts = {"week": wk, "afc_1": [NICK[a1["team"]], wl(a1)], "nfc_1": [NICK[n1["team"]], wl(n1)],
             "super_bowl_favorite": [NICK[fav], wl(rec[fav]), f"{top[0][1]['sb'] * 100:.0f}%"],
             "hottest": [NICK[hot[0]["team"]], wl(hot[0]), hot[0]["streak"]] if hot else None}
    named = list(dict.fromkeys([a1["team"], n1["team"], fav] + ([hot[0]["team"]] if hot and hot[0]["team"] in plain else [])))
    named = [t for t in named if NICK[t] in plain]
    tags = "#FinePrintSports #NFL " + " ".join(f"#{TAG.get(t, NICK[t])}" for t in named)
    headline = f"NFL standings through Week {wk}"
    text = "\n\n".join([headline, hook(plain, facts, "NFL standings", 200, model=TOP_MODEL), tags])
    eq_alt = ""
    try:   # Eric's picks vs the model for the week in review (nfl/eric_picks.py); numbers come only from the grader
        import eric_picks as EPK
        eb = EPK.board_for(pd.read_csv(games_csv, low_memory=False), SEASON, wk)
        if eb["week"]:
            facts["eric_equation"] = {"week": wk, "week_math": eb["week"]["math"], "week_eric": eb["week"]["eric"],
                                      "season_math": eb["math"], "season_eric": eb["eric"]}
            line = f"The Eric Equation vs. The Math, Week {wk}: Math {eb['week']['math']}, Eric {eb['week']['eric']}. Season: Math {eb['math']}, Eric {eb['eric']}."
            eq_alt = " " + line
            if len(text) + len(line) + 2 <= 270: text = text.replace("\n\n#FinePrintSports", f"\n\n{line}\n\n#FinePrintSports", 1)
    except Exception as ex:
        print(f"Eric Equation line skipped ({ex})")
    alt = (f"The Fine Print NFL standings through Week {wk}: all eight divisions with record, win percentage, division record, "
           f"points for and against, differential, streak, average projected final record and playoff odds, plus a Super Bowl odds table "
           f"for each conference from {N_SIM:,} simulations. Top Super Bowl odds: "
           + ", ".join(f"{NICK[t]} {v['sb'] * 100:.0f} percent" for t, v in top) + "." + eq_alt)
    return {"text": text, "alt": alt[:1000], "facts": facts, "headline": headline, "plain": plain, "model": model_note(R_),
            "league": LB.block(g, seeds=True, streaks=True),   # every record, seed and streak on the page, for social/league_check.py
            "league_tags": ["NFL", *dict.fromkeys(TAG[t] for t in named + [t for t, _ in top])],
            "title_odds": {k: round(v["sb"] * 100, 2) for k, v in TM.items()}}   # Thursday's Super Bowl card prints these (nfl/playoff_post.py)


# ---------------------------------------------------------------- schedule (Wednesday)
def donut(pa, ca, ch, size=46):
    """Split ring: away share first (clockwise from the top), home share second."""
    rr = size / 2 - 6; c = 2 * math.pi * rr; a = c * (1 - pa)
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 {size} {size}" style="transform:rotate(-90deg)">'
            f'<circle cx="{size / 2}" cy="{size / 2}" r="{rr}" fill="none" stroke="{ch}" stroke-width="9"/>'
            f'<circle cx="{size / 2}" cy="{size / 2}" r="{rr}" fill="none" stroke="{ca}" stroke-width="9" stroke-dasharray="{a:.1f} {c:.1f}"/>'
            f'<circle cx="{size / 2}" cy="{size / 2}" r="{rr + 5}" fill="none" stroke="#F4EFE6" stroke-width="2" stroke-dasharray="1.5 {c + 30:.1f}"/></svg>')


SIM_NOW = None
STATS = {}


_SCORE_FREQ = {}


def score_freq(games_csv):
    """How often each final score (winner points, loser points) happened in real NFL games since 2010, lightly smoothed."""
    key = str(games_csv)
    if key not in _SCORE_FREQ:
        G = pd.read_csv(games_csv, low_memory=False)
        G = G[(G.season >= 2010) & G.home_score.notna() & (G.home_score != G.away_score)]
        w = np.maximum(G.home_score, G.away_score).astype(int); l = np.minimum(G.home_score, G.away_score).astype(int)
        pair = pd.Series(1, index=pd.MultiIndex.from_arrays([w, l])).groupby(level=[0, 1]).sum()
        team = pd.concat([w, l]).value_counts()
        _SCORE_FREQ[key] = (pair.to_dict(), (team / team.sum()).to_dict(), len(G))
    return _SCORE_FREQ[key]


TOTAL_WIDTH = 1.0   # points of give on our expected total when naming a score (nfl/review/totals_review.py picks it on 2013-18)


def score_pick(gm, games_csv):
    """Our final score pick. The margin is the line we print, to the nearest whole point (a half-point line allows the
    whole number on either side), so the score never contradicts the line. Among those scores we name the one that best
    combines how often it is a real NFL final with how close it is to our expected total. The winner is the team we pick."""
    pair, team, n = score_freq(games_csv)
    line, t = max(round(abs(gm["margin_med"]) * 2) / 2, 0.5), gm["total_med"]
    best, best_s = (24, 20), -1e9
    for w in range(10, 60):
        for l in range(0, w):
            if abs((w - l) - line) > 0.5: continue
            f = (pair.get((w, l), 0) + 2 * n * team.get(w, 1e-4) * team.get(l, 1e-4)) / (3 * n)
            sc = math.log(f) - ((w + l) - t) ** 2 / (2 * TOTAL_WIDTH ** 2)
            if sc > best_s:
                best, best_s = (w, l), sc
    return best


def season_record(games_csv, wk):
    """Our record this season before week wk, graded from the frozen picks (nfl/pick_record.py ledger): the picks as
    they were first posted, and for the weeks before the preview launched a backtest of the model as it stood at launch.
    A model change, a repost or a re-render never rewrites it (Model Reviewer finding 6 and re-review finding 1, Dec 12
    2026). A posted week the ledger workflow has not locked yet is counted from its first-posted JSON, read without
    writing: a render never changes a tracked file outside graphics/. None when there is nothing to report yet."""
    import pick_record as PR
    G = pd.read_csv(games_csv, low_memory=False)
    REC = PR.posted_record(G, SEASON, wk)
    for k in ("all", "last"):   # "7-8", as the Scorecard prints it; pushes only when there are some
        if REC: REC[k]["ats"] = REC[k]["ats"].removesuffix("-0")
    return REC


def record_note(REC):
    """Footer sentence on what the record counts."""
    bt = REC.get("backtest_weeks") if REC else None
    if not bt:
        return "Record: our picks as posted; spread record is W-L-push."
    span = f"Week {bt[0]}" if bt[0] == bt[1] else f"Weeks {bt[0]}-{bt[1]}"
    return (f"Record: {span} replay the model as it stood at launch, each week from earlier games only; later weeks are "
            f"our picks as posted. Spread record is W-L-push; from Week 15 it grades our score picks, as on the Scorecard.")


def team_flags(tm, sw, now):
    """Plain-text flags for one team from the simulation. Thresholds on simulated odds, never called a clinch (it is not a proof)."""
    nk = NICK[tm]; out = []
    po_w, po_l = sw["playoffs"]; dv_w, dv_l = sw["division"]; s1_w, s1_l = sw["seed1"]
    if po_w >= .99 and now["playoffs"] < .95: out.append((0, f"{nk}: a win makes the playoffs a near-lock (99%+)"))
    if po_l <= .01 and now["playoffs"] > .05: out.append((0, f"{nk}: a loss all but ends playoff hopes (under 1%)"))
    if dv_w >= .99 and now["division"] < .9: out.append((1, f"{nk}: a win all but clinches the division (99%+)"))
    if s1_w >= .99 and now["seed1"] < .9: out.append((1, f"{nk}: a win all but clinches the #1 seed (99%+)"))
    return out


def flags_for(gm, rec):
    """The most important thing riding on this game. Always states both directions: odds now, with a win, with a loss."""
    out = []
    for tm, sw in gm["swing"].items():
        out += team_flags(tm, sw, SIM_NOW[tm])
    if not out:
        best = max(gm["swing"].items(), key=lambda kv: abs(kv[1]["playoffs"][0] - kv[1]["playoffs"][1]))
        w, l = best[1]["playoffs"]
        if abs(w - l) >= .15:
            out.append((2, f"{NICK[best[0]]} playoff odds: {SIM_NOW[best[0]]['playoffs'] * 100:.0f}% now, {w * 100:.0f}% with a win, {l * 100:.0f}% with a loss"))
        else:
            bd = max(gm["swing"].items(), key=lambda kv: abs(kv[1]["division"][0] - kv[1]["division"][1]))
            w, l = bd[1]["division"]
            if abs(w - l) >= .15:
                out.append((3, f"{NICK[bd[0]]} division odds: {SIM_NOW[bd[0]]['division'] * 100:.0f}% now, {w * 100:.0f}% with a win, {l * 100:.0f}% with a loss"))
    out.sort()
    return out[0][1] if out else ""


def leverage(gm):
    return sum(abs(v["playoffs"][0] - v["playoffs"][1]) + abs(v["division"][0] - v["division"][1]) +
               abs(v["seed1"][0] - v["seed1"][1]) + abs(v["sb"][0] - v["sb"][1]) for v in gm["swing"].values()) * 100


def eric_for_week(wk):
    """Eric's winner-and-score picks for this week's games, {game_id: (winner, winner_pts, loser, loser_pts)} (nfl/eric_picks.py)."""
    import eric_picks as EPK
    P = EPK.load(SEASON); P = P[P.week == wk]
    out = {}
    for r in P.itertuples():
        w, ws, l, ls = (r.home, r.home_score, r.away, r.away_score) if r.home_score > r.away_score else (r.away, r.away_score, r.home, r.home_score)
        out[r.game_id] = (w, int(ws), l, int(ls))
    return out


def schedule(games_csv, date, out):
    global SIM_NOW, STATS
    from visual.phone import nfl_week as NW
    g = load(games_csv)
    d0 = dt.date.fromisoformat(date)
    up = g[~g.done & (pd.to_datetime(g.gameday).dt.date >= d0)]
    if up.empty:
        return None
    wk = int(up.week.min())
    EP = eric_for_week(wk)
    wkg = g[(g.week == wk)].sort_values(["gameday", "gametime"])
    wkg = wkg[~wkg.done]
    rec = records(g); seed(rec)
    STATS = team_stats(pathlib.Path(games_csv).with_name(f"stats_team_week_{SEASON}.csv"), g)
    R_ = sim_for(games_csv); SIM_NOW = R_["teams"]
    SG = {x["game_id"]: x for x in R_["games"] if x["week"] == wk}
    lev = {gid: leverage(x) for gid, x in SG.items()}
    ranked = sorted(lev, key=lambda k: -lev[k])
    best_id = ranked[0]

    def side(t, col):
        R = rec[t]
        return f'<span class="t">{badge(R)}<b class="tn" style="color:{col}">{html.escape(NICK[t])}</b> <span class="rc">({wl(R)})</span></span>'

    XT = {}   # our expected total per game, saved in the JSON so the monthly refinement can grade it
    SP = {}   # model score pick per game, saved in the JSON so recaps can show it next to Eric's (nfl/eric_picks.py)
    rows, cur, picks, games_html = [], None, [], []
    card_games = []   # what the phone cards print (visual/phone/nfl_week.py)
    posted = []   # the lines this preview prints; locked into the pick ledger the first time it posts live (pick_record.lock_posted)

    def rk(r_):
        return "hi" if r_ <= 8 else "lo" if r_ >= 25 else ""

    def cell(t, k, nd):
        if t not in STATS or k not in STATS[t]:
            return "<div>–</div>"
        v, r_ = STATS[t][k]
        txt = ((".00" if round(v, 2) == 0 else f"{v:+.2f}".replace("0.", ".", 1).replace("-", "−")) if nd == 2 else f"{v:.{nd}f}")
        return f'<div>{txt}<i class="{rk(r_)}">{r_}</i></div>'

    def pill(t, gm):
        sw = gm["swing"][t]; now = SIM_NOW[t]
        po_w, po_l = sw["playoffs"]; dv_w, dv_l = sw["division"]
        if po_w >= .99 and now["playoffs"] < .95: return '<span class="pill lk">NEAR-LOCK</span>'
        if po_l <= .01 and now["playoffs"] > .05: return '<span class="pill ls">LONG SHOT</span>'
        if abs(po_w - po_l) >= .15: return '<span class="pill po">PLAYOFFS</span>'
        if abs(dv_w - dv_l) >= .15: return '<span class="pill dv">DIVISION</span>'
        return ""

    for x in wkg.itertuples():
        day = dt.date.fromisoformat(x.gameday)
        gm = SG[x.game_id]
        p = gm["p_home"]
        hh, mm = map(int, str(x.gametime).split(":"))
        t12 = f"{(hh - 1) % 12 + 1}:{mm:02d}"
        fav = gm["fav"]; by = abs(gm["margin_med"])
        # always a whole or half point (Eric, Dec 9); the ATS record grades this same printed line
        byh = round(by * 2) / 2
        modeled = "Pick'em" if byh == 0 else f"{NICK[x.home_team if gm['margin_med'] > 0 else x.away_team]} by {byh:g}"
        mk = "–"
        if pd.notna(x.spread_line):
            s_ = float(x.spread_line)
            mk = "Pick'em" if s_ == 0 else f"{NICK[x.home_team if s_ > 0 else x.away_team]} by {abs(s_):g}"
        posted.append({"season": SEASON, "week": wk, "game_id": x.game_id, "away": x.away_team, "home": x.home_team,
                       "pick": fav, "win_pct": round(max(p, 1 - p) * 100), "our_line": float(byh if gm["margin_med"] > 0 else -byh) + 0.0,
                       "market_line": float(x.spread_line) if pd.notna(x.spread_line) else None,
                       "model": "flat quarterback rule" if not SIM.avail_used(R_.get("availability")) else "player availability"})
        w_, l_ = score_pick(gm, games_csv)
        wn, ln_ = fav, (gm["away"] if fav == gm["home"] else gm["home"])
        picks.append(f"{NICK[wn]} {w_}, {NICK[ln_]} {l_}"); SP[x.game_id] = [wn, int(w_), ln_, int(l_)]; XT[x.game_id] = round(gm["total_med"], 1)
        ca, ch = pair_colors(x.away_team, x.home_team)
        cols = {x.away_team: ca, x.home_team: ch}
        teams = (x.away_team, x.home_team)
        card_games.append({"game_id": x.game_id, "date": x.gameday, "time": f"{t12} {'PM' if hh >= 12 else 'AM'}", "away": x.away_team, "home": x.home_team, "pick": fav, "p": round(max(p, 1 - p), 4),
                           "score": [int(w_), int(l_)], "ours": posted[-1]["our_line"], "market": posted[-1]["market_line"], "swing": gm["swing"]})
        tl = "".join(f'<div>{badge(rec[t])}{logo(t)}<b class="tn" style="color:{cols[t]}">{html.escape(NICK[t])}</b><span class="rc">({wl(rec[t])})</span></div>' for t in teams)
        fl = "".join(f"<div>{pill(t, gm)}</div>" for t in teams)
        sx = "".join(f'<div class="sx">{"".join(cell(t, k, nd) for t in teams)}</div>' for k, nd in
                     (("pass_off", 0), ("pass_def", 0), ("rush_off", 0), ("rush_def", 0), ("pts_for", 1), ("pts_against", 1)))
        ep = EP.get(x.game_id)
        eric_cell = (f'<div class="stk"><div><b>{NICK[ep[0]]} {ep[1]}</b></div><div>{NICK[ep[2]]} {ep[3]}</div></div>' if ep else '<div class="stk"><div>–</div></div>')
        games_html.append((day, lambda z, eric_cell=eric_cell, t12=t12, hh=hh, tl=tl, sx=sx, cols=cols, fav=fav, p=p, mk=mk, modeled=modeled, wn=wn, w_=w_, ln_=ln_, l_=l_:
            f'<div class="g{" z" if z else ""}"><div class="time">{t12}<small>{"PM" if hh >= 12 else "AM"}</small></div>'
            f'<div class="tl">{tl}</div>{sx}'
            f'<div class="pk" style="color:{cols[fav]};font-weight:700">{NICK[fav]}<br>{pc(max(p, 1 - p))}</div>'
            f'<div class="stk"><div>{mk}</div><div>{modeled}</div></div>'
            f'<div class="stk"><div><b>{NICK[wn]} {w_}</b></div><div>{NICK[ln_]} {l_}</div></div>{eric_cell}</div>'))
    n = len(wkg)
    close = sum(1 for x in SG.values() if abs(x["margin_med"]) < 3)
    bubble = sum(1 for x in wkg.itertuples() if any(.1 < SIM_NOW[t]["playoffs"] < .9 for t in (x.away_team, x.home_team)))
    divg = sum(DIV_OF[x.home_team] == DIV_OF[x.away_team] for x in wkg.itertuples())
    first = wkg.iloc[0]
    REC = season_record(games_csv, wk)
    if REC:
        su, ats, ls = REC["all"]["su"], REC["all"]["ats"], REC["last"]
        span = f"Weeks 1-{REC['through']}" if REC["through"] > 1 else "Week 1"
        lw = f'Week {REC["through"]}'
        rec_html = (f'<div class="rec"><div class="n">{su}</div><div class="t"><b>Picking winners</b><br>{span}</div>'
                    f'<div class="lw"><div class="m">{ls["su"]}</div><div class="t">{lw}</div></div></div>'
                    f'<div class="rec"><div class="n">{ats}</div><div class="t"><b>Against the spread</b><br>{span}</div>'
                    f'<div class="lw"><div class="m">{ls["ats"]}</div><div class="t">{lw}</div></div></div>')
    else:
        rec_html = (f'<div><div class="n">{n}</div><div class="t"><b>Games in Week {wk}</b>, kicking off '
                    f'{dt.date.fromisoformat(first.gameday):%A}.</div></div><div></div>')
    stats = (f'<div class="stats">'
             f'<div><div class="n">{close}</div><div class="t"><b>Close games</b><br>within a field goal</div></div>'
             f'<div><div class="n">{bubble}</div><div class="t"><b>Playoff-line games</b><br>a team at 10% to 90%</div></div>'
             f'{rec_html}</div>')
    G = SG[best_id]
    gday = dt.date.fromisoformat(g[g.game_id == best_id].gameday.iloc[0])
    callout = f'<div class="callout">GOTW: {NICK[G["away"]]} at {NICK[G["home"]]}</div>'
    pub = d0
    half_n = (n + 1) // 2           # two images: first half of the slate by kickoff, then the rest
    parts = [games_html[:half_n], games_html[half_n:]]
    out2 = pathlib.Path(out).with_name(pathlib.Path(out).stem + "_2.png")

    def page(part, k):
        rws, cur_ = [], None
        for i, (day, mk_row) in enumerate(part):
            if day != cur_:
                cur_ = day
                rws.append('<div class="day">' + f"{day:%A}, {day:%b} {day.day}".upper() + "</div>")
            rws.append(mk_row(i % 2 == 1))
        head = (f'<header class="top"><h1>NFL Week {wk}</h1>{callout}</header>' if k == 1 else
                f'<header class="top"><h1>NFL Week {wk}</h1><div class="callout">Part 2 of 2</div></header>')
        return f"""<div class="card theme-pressbox">{mast(pub)}
      {head}
      {stats}
      <div class="chart"><div class="grp"><div></div><div>PASS YARDS</div><div>RUSH YARDS</div><div>POINTS</div><div></div></div><div class="hdr"><div>ET</div><div>MATCHUP</div><div>FOR</div><div>ALLOWED</div><div>FOR</div><div>ALLOWED</div><div>FOR</div><div>ALLOWED</div><div>MODELED<br>WINNER</div><div>MARKET LINE<br>FINE PRINT LINE</div><div>FINE PRINT<br>MODEL PICK</div><div>THE ERIC EQUATION<br>PICK</div></div>
      <div class="rows">{''.join(rws)}</div></div>
      <footer><div>Per-game averages this season with NFL rank (<span style="color:#1E7A4C;font-weight:700">top 8</span>, <span style="color:#B4361B;font-weight:700">bottom 8</span>; allowed stats rank low to high).<br>
          Fine Print line: our expected margin. Score pick: the real NFL final closest to our line and total. {record_note(REC)}<br>
          Badge = seed today. All times ET. The Fine Print is not a betting service. Gamble responsibly. 21+.{(' ' + FALLBACK_NOTE) if fallback(R_) else ''}</div>
        <div style="text-align:right;white-space:nowrap">Data: nflverse</div></footer>
    </div>"""

    for k, (part, path) in enumerate(((parts[0], out), (parts[1], out2)), 1):
        if part:
            shot(page(part, k), path, SC_CSS + BIG_CSS, 1800, 1440)
    stakes_png = pathlib.Path(out).with_name(pathlib.Path(out).stem + "_stakes.png")
    # Playoff scenarios image (second image) is held until Eric has reviewed the clinch/elimination logic (Dec 9 2026).
    has_sc = SCENARIOS_LIVE and stakes(wk, wkg, SG, rec, SIM_NOW, g, stakes_png, pub, games_csv)
    A, H = G["away"], G["home"]
    plain = (f"Game of the Week: the {NICK[A]} ({wl(rec[A])}) at the {NICK[H]} ({wl(rec[H])}), {gday:%A}. "
             f"No game this week does more to shape the playoff race.")
    top3 = [SG[k] for k in ranked[:3]]
    facts = {"week": wk, "games": n, "game_of_the_week": [NICK[A], NICK[H], round(lev[best_id])],
             "next_biggest": [[NICK[x["away"]], NICK[x["home"]]] for x in top3[1:]],
             "games_inside_field_goal": close}
    if REC:
        facts["our_record"] = {"through_week": REC["through"], "straight_up": REC["all"]["su"], "vs_spread_w_l_push": REC["all"]["ats"],
                               f"week_{REC['through']}_straight_up": REC["last"]["su"], f"week_{REC['through']}_vs_spread": REC["last"]["ats"]}
        facts["our_record"]["spread_rule"] = ("From Week 15, a score pick exactly equal to the closing line takes no side and isn't counted, so a "
                                              "week's spread record can add up to fewer than its games. A third number is games that landed on the line.")   # the Copy Editor held the Week 16 Scorecard over this
        if REC.get("backtest_weeks"):   # weeks before launch are a replay of the launch model, not posted picks
            facts["our_record"]["weeks_replayed_before_launch"] = "{}-{}".format(*REC["backtest_weeks"])
    tags = f"#FinePrintSports #NFL #{TAG.get(A, NICK[A])} #{TAG.get(H, NICK[H])}"
    headline = f"NFL Week {wk}: our picks and final scores" + (", plus playoff scenarios" if has_sc else "")
    text = "\n\n".join([headline, hook(plain, facts, "NFL weekly preview", 200, model=TOP_MODEL), tags])
    alt = (f"The Fine Print NFL Week {wk} preview, part 1 of 2 (all {n} games across two images) with kickoff time (ET), records and seeds, the modeled winner and win chance, "
           f"the market line, our line and our final score pick" + (", and Eric's own score pick (The Eric Equation). " if EP else ". ")
           + (f"Our record this season through Week {REC['through']}: {REC['all']['su']} picking winners, "
              f"{REC['all']['ats']} against the spread"
              + (f" (Weeks {REC['backtest_weeks'][0]}-{REC['backtest_weeks'][1]} replay the model as it stood at launch)" if REC.get("backtest_weeks") else "")
              + ". " if REC else "") +
           f"Game of the Week: {NICK[A]} at {NICK[H]}, {gday:%A}.")
    alt2 = (f"The Fine Print Week {wk} playoff scenarios: which teams can clinch a playoff spot or be eliminated with this week's results.")
    res = {"text": text, "alt": alt[:1000], "facts": facts, "headline": headline, "plain": plain,
           "league_tags": ["NFL", *dict.fromkeys(TAG[x[s]] for x in top3 for s in ("away", "home"))],
           "model": model_note(R_), "posted_picks": posted, "score_picks": SP, "expected_totals": XT,
           "cards": NW.data(card_games, SIM_NOW, rec, STATS, best_id, lev)}
    res["league"] = LB.block(g, seeds=True, games=g[g.game_id.isin(SG)])   # teams, date and kickoff of every game listed, records and seeds
    if R_.get("shadow") is not None:   # availability model in shadow: its lines for the same games, never printed
        res["shadow"] = R_["shadow"]
    if parts[1]:
        res.update(png2=out2.name, alt2=(f"The Fine Print NFL Week {wk} preview, part 2 of 2: the rest of the week's games with our picks, "
                                          f"lines and final score picks.")[:1000])
    if stakes_png.exists():
        stakes_png.unlink()
    return res


# ---------------------------------------------------------------- clinch / elimination scenarios (exact, conservative)
def scenario_state(g):
    done = g[g.done]; left = g[~g.done]
    wins = {t: 0.0 for t in DIV_OF}; rem = {t: 0 for t in DIV_OF}
    for x in done.itertuples():
        if x.home_score > x.away_score: wins[x.home_team] += 1
        elif x.home_score < x.away_score: wins[x.away_team] += 1
        else: wins[x.home_team] += .5; wins[x.away_team] += .5
    for x in left.itertuples():
        rem[x.home_team] += 1; rem[x.away_team] += 1
    return wins, rem


def _units(t, forced, wk_games, wins, rem):
    """(guaranteed final win units, best possible final win units) for team t given forced results of this week's games.
    forced[gid] = (team, kind): kind 'win' (+1 at least), 'wintie' (+0.5 at least), 'losstie' (at most +0.5, not a win)."""
    lo = wins[t]; hi = wins[t] + rem[t]
    for gid, (home, away) in wk_games.items():
        if t not in (home, away): continue
        f = forced.get(gid)
        if not f: continue
        ft, kind = f
        mine = ft == t
        if kind == "win":                       # ft wins outright
            if mine: lo += 1
            else: hi -= 1                       # opponent lost: gets nothing
        elif kind == "wintie":                  # ft wins or ties
            if mine: lo += .5
            else: hi -= 0.5                     # opponent at most ties... opponent gets at most 0.5
        elif kind == "losstie":                 # ft loses or ties (not a win)
            if mine: hi -= .5
            else: lo += .5
    return lo, hi


def can_clinch(T, conf, forced, wk_games, wins, rem):
    lo_T, _ = _units(T, forced, wk_games, wins, rem)
    c = sum(1 for X in conf if X != T and _units(X, forced, wk_games, wins, rem)[1] >= lo_T)
    return c <= 2


def is_eliminated(T, conf, forced, wk_games, wins, rem):
    _, hi_T = _units(T, forced, wk_games, wins, rem)
    c = sum(1 for X in conf if X != T and _units(X, forced, wk_games, wins, rem)[0] > hi_T)
    return c >= 7


def find_scenarios(T, game, mode, wk_games, wins, rem, max_len=4, cap=6):
    """Minimal sets of this week's results that guarantee T clinches a playoff spot (mode 'clinch', T wins) or is eliminated
    (mode 'elim', T loses/ties). Returns a list of lists of (team, kind); [] means no such set exists (or it is unconditional if None)."""
    gid, (home, away) = game
    conf = [t for t in DIV_OF if CONF_OF[t] == CONF_OF[T]]
    test = can_clinch if mode == "clinch" else is_eliminated
    base = {gid: (T, "win")} if mode == "clinch" else {gid: (home if T == away else away, "wintie")}
    # NB: for elimination "T loses or ties" is encoded as the opponent winning or tying
    if mode == "clinch":
        pass
    if test(T, conf, base, wk_games, wins, rem):
        return [[]]
    cands = []
    for g2, (h2, a2) in wk_games.items():
        if g2 == gid: continue
        for X, O in ((h2, a2), (a2, h2)):
            if CONF_OF[X] != CONF_OF[T] and CONF_OF[O] != CONF_OF[T]: continue
            if CONF_OF[X] == CONF_OF[T] and X != T:
                kind = "losstie" if mode == "clinch" else "wintie"   # clinch: rivals fail to win; elim: rivals win/tie
                cands.append((g2, X, kind))
    found = []
    import itertools
    for k in range(1, max_len + 1):
        for combo in itertools.combinations(cands, k):
            games_used = [c[0] for c in combo]
            if len(set(games_used)) < k: continue
            fs = dict(base)
            for g2, X, kind in combo: fs[g2] = (X, kind)
            sset = {(g2, X, kind) for g2, X, kind in combo}
            if any(f <= sset for f in found): continue
            if test(T, conf, fs, wk_games, wins, rem):
                found.append(sset)
                if len(found) >= cap: return [[(X, kind) for g2, X, kind in sorted(f)] for f in found]
    return [[(X, kind) for g2, X, kind in sorted(f)] for f in found]


def scenarios(g, wkg):
    """Per team: clinch and elimination scenario lists for this week, plus teams already eliminated or clinched."""
    wins, rem = scenario_state(g)
    wk_games = {x.game_id: (x.home_team, x.away_team) for x in wkg.itertuples()}
    out = {"clinch": {}, "elim": {}, "already_out": [], "already_in": []}
    for T in sorted(DIV_OF):
        conf = [t for t in DIV_OF if CONF_OF[t] == CONF_OF[T]]
        if is_eliminated(T, conf, {}, wk_games, wins, rem):
            out["already_out"].append(T); continue
        if can_clinch(T, conf, {}, wk_games, wins, rem):
            out["already_in"].append(T); continue
        game = next(((gid, hv) for gid, hv in wk_games.items() if T in hv), None)
        if not game: continue
        c = find_scenarios(T, game, "clinch", wk_games, wins, rem)
        if c: out["clinch"][T] = (game, c)
        e = find_scenarios(T, game, "elim", wk_games, wins, rem)
        if e: out["elim"][T] = (game, e)
    return out


def _fmt_leg(T, game, kind, is_main):
    opp = game[1][0] if T == game[1][1] else game[1][1]
    return f'{NICK[T]} win'


def stakes(wk, wkg, SG, rec, TMS, g, out, pub, games_csv=None):
    """Playoff scenarios image in the league's format (nfl/clinch.py: the NFL tiebreakers, ties allowed, checked
    against every way the rest of the season can go). Returns False (and draws nothing) when nothing can be settled."""
    import clinch as CL
    R = CL.week(CL.Season(games_csv))
    if not any(isinstance(v, list) and v for r in R.values() for v in r.values()):
        return False

    def tn(t): return f'<b class="tn" style="color:{ink(t)}">{NICK[t]}</b>'

    def leg(sc): return " + ".join(f"{tn(t)} {o}" for t, o in sc)

    def block(T, head, scs):
        lines = "".join(f'<div class="ln"><span class="or">{"" if i == 0 else "OR"}</span><b>{i + 1})</b> {leg(sc_)}</div>'
                        for i, sc_ in enumerate(scs))
        return f'<div class="blk"><div class="bh">{tn(T)} ({wl(rec[T])}) {head}</div>{lines}</div>'

    body_c = ""
    for c in ("AFC", "NFC"):
        part = ""
        for T in sorted(R, key=lambda t: (-(rec[t]["w"] + rec[t]["t"] / 2), t)):
            if CONF_OF[T] != c: continue
            r = R[T]
            if isinstance(r.get("division"), list) and r["division"]:
                part += block(T, f"clinches the {DIV_OF[T]} title with:", r["division"])
            if isinstance(r.get("berth"), list) and r["berth"]:
                part += block(T, "clinches a playoff berth with:", r["berth"])
        body_c += f'<div class="confh">{c}</div>' + (part or f'<div class="none">Nothing can be settled in the {c} in Week {wk}.</div>')
    out_txt = lambda ts: ", ".join(tn(t) for t in ts) or "none"
    ai = [t for t, r in R.items() if r.get("berth") == "already"]
    status = (f'<div class="sec">ALREADY DECIDED ENTERING WEEK {wk}</div><div class="elim">'
              f'<b>Clinched a playoff spot:</b> {out_txt(ai)}</div>')
    body = f"""<div class="card theme-pressbox">{mast(pub)}
      <header class="top"><h1>Week {wk} Playoff Scenarios</h1></header>
      <div class="sec">CLINCHING SCENARIOS THIS WEEK</div>
      {body_c}
      {status}
      <footer><div>Each line is a set of this week's results that settles it no matter how every other game this season ends,
          ties included, using the NFL's tiebreakers. Scenarios are minimal: a team's own win or loss is listed only when it matters.</div>
        <div style="text-align:right;white-space:nowrap">Data: nflverse</div></footer>
    </div>"""
    nblk = body.count('class="blk"'); nln = body.count('class="ln"')
    hpx = max(820, 760 + 58 * nblk + 30 * nln)
    shot(body, out, ST2_CSS + f".card{{height:{hpx}px}}", hpx)
    return True


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["standings", "schedule"])
    ap.add_argument("--date", required=True, help="publish date, ET (YYYY-MM-DD)")
    ap.add_argument("--games", default=str(ROOT / "raw/games.csv"))
    ap.add_argument("--out")
    ap.add_argument("--sims", type=int, default=100000)   # 10,000 moved a printed number by a point against the same day's other posts
    a = ap.parse_args()
    N_SIM = a.sims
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
