"""'Tonight' preview graphic — Press Box house style (see DESIGN.md).

Each card: division label(s), time, national TV, win probability, then three bullets:
  IF     an outcome and its resulting standings action (from scenarios.py, exhaustive)
  WATCH  other teams/games that can change that impact regardless of this result
  NOTE   milestones and streaks (streaks from data/history; milestones from sourced previews). No 3-2-1 here.
Optional ★ line only where a 3-2-1 playoff flip is possible, with its exact condition.
Density adapts to slate size: roomy (<=6 games), standard (7-9), compact (10+).
"""
import html, subprocess, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import build
from brand import team_logo
def LG(t, h): return team_logo("nhl", t, h) + (" " if team_logo("nhl", t, h) else "")
sys.path.insert(0, str(pathlib.Path(__file__).parent / "nhl" / "game"))
import pregame
from pandas import Timestamp as pd_ts

ROOT = pathlib.Path(__file__).parent
DATE_LABEL, DATE_LONG, THROUGH = "SATURDAY, DEC 19", "Dec 19, 2026", "Dec 18"
SNAP = "data/standings_2026-12-18.csv"
HEADLINE = "Nine Games, Starting at <em>Noon</em>"
build.PANEL_BG = "#F4EFE6"
teams = {t["team"]: t for ts in build.compute(build.load_csv(ROOT / SNAP)).values() for t in ts}
DIV = {"Atlantic": "ATLANTIC", "Metropolitan": "METROPOLITAN", "Central": "CENTRAL", "Pacific": "PACIFIC"}
ORD = {1: "1st", 2: "2nd", 3: "3rd"}

# away, home, time ET, national TV, home win %, IF, WATCH, NOTE, ★ (or None)
HERO = None
GOTN = {"MTL@MIN"}
GAMES = [
    ("BOS", "NJD", "12:00", "ESPN+", None,
     ["<b>Bruins win</b> → past Montreal into 4th in the Atlantic if the Canadiens lose in regulation",
      "<b>Either result</b> → New Jersey stays 2nd in the Metro"],
     None,
     "<b>New Jersey</b> won 5-3 in Boston on Dec 12. The Bruins are 4-6 in their last 10", None),
    ("CGY", "FLA", "1:00", "NHLN", None,
     "<b>Either result</b> → Florida stays 2nd in the Atlantic",
     "<b>Los Angeles</b> (at CBJ, 7:00) can pass Calgary for 6th if the Flames lose in regulation",
     "<b>Calgary</b> has lost 3 straight, the last 2 in overtime. Florida is 6-2-2 in its last 10", None),
    ("UTA", "EDM", "3:30", "ESPN+", None,
     ["<b>Mammoth get a point</b> → hold 3rd in the Central, a playoff position for now",
      "<b>Either result</b> → Edmonton stays 1st in the Pacific"],
     "<b>Dallas</b> (at WPG, 7:00) can take 3rd with a win if Utah loses in regulation",
     "<b>Each team</b> won once on the road in October. Utah shut out Carolina 1-0 on Thursday", None),
    ("STL", "WSH", "7:00", "ESPN+", None,
     ["<b>Capitals win</b> → past the Rangers into 4th in the Metro",
      "<b>Blues get a point</b> → stay ahead of Winnipeg in 6th in the Central"],
     None,
     "<b>Washington</b> won 4-1 in St. Louis on Nov 28. The Blues won 5-3 in Boston on Thursday",
     "Under 3-2-1, a regulation win puts either team in a playoff spot"),
    ("DAL", "WPG", "7:00", "ESPN+", None,
     ["<b>Stars get a point</b> → past Nashville into 4th in the Central",
      "<b>Stars win</b> → into 3rd if Utah loses in regulation"],
     None,
     "<b>Winnipeg</b> won 8-3 in Dallas on Nov 12. They play again Sunday in Winnipeg", None),
    ("TBL", "TOR", "7:00", "ESPN+", None,
     ["<b>Lightning get a point</b> → hold 3rd in the Atlantic, a playoff position for now",
      "<b>Either result</b> → Toronto stays 7th in the Atlantic"],
     "<b>Montreal</b> (at MIN, 7:00) can take 3rd with a win if Tampa Bay loses in regulation",
     "<b>Tampa Bay</b> tied Calgary with 56 seconds left Thursday and won in OT. Toronto is 3-4-3 in its last 10", None),
    ("MTL", "MIN", "7:00", "ESPN+", None,
     ["<b>Canadiens win</b> → into 3rd in the Atlantic if Tampa Bay loses in regulation",
      "<b>Either result</b> → Minnesota stays 1st in the Central"],
     "<b>Boston</b> (at NJD, noon) can pass Montreal with a win if the Canadiens lose in regulation",
     "<b>Minnesota</b> won 2-1 in OT in Montreal on Nov 10. The Canadiens lost in OT in Buffalo last night", None),
    ("LAK", "CBJ", "7:00", "ESPN+", None,
     ["<b>Blue Jackets win</b> → past Pittsburgh into 7th in the Metro",
      "<b>Kings win</b> → past Calgary into 6th in the Pacific if the Flames lose in regulation"],
     None,
     "<b>Both teams</b> won in overtime on Thursday, Los Angeles in Pittsburgh and Columbus at home against Seattle", None),
    ("SJS", "VAN", "10:00", "ESPN+", None,
     ["<b>Sharks get a point</b> → past Anaheim into 3rd in the Pacific, a playoff position for now",
      "<b>Either result</b> → Vancouver stays 8th in the Pacific"],
     None,
     "<b>San Jose</b> has won 3 straight and beat Vancouver twice at home. The Canucks are 1-8-1 in their last 10",
     "Under 3-2-1, San Jose stays out of a playoff spot even with a win"),
]
STATS = [("17", "<strong>Seconds left</strong> when Colorado tied Carolina last night. The Hurricanes won in OT."),
         ("4", "<strong>Overtime games</strong> out of 8 last night."),
         ("9", "<strong>Games today</strong>, starting with Boston at New Jersey at noon.")]
BUZZ = {"BOS@NJD": "Matinee", "CGY@FLA": "Matinee", "UTA@EDM": "Matinee", "STL@WSH": "Cross-Conference",
        "DAL@WPG": "Back-to-Back", "TBL@TOR": "Rivals", "MTL@MIN": "Cross-Conference", "LAK@CBJ": "Cross-Conference",
        "SJS@VAN": "Late Shift"}
_t = lambda g: (lambda h, m: ((h + 12) if h < 11 else h, m))(*map(int, g[2].split(":")))  # "12:30" is noon; 1:00-10:59 are PM
try:   # the stat panel (league rank, last 10) needs the season's xG; without it there is no card to render
    _ST, _LG = pregame.team_stats(); _T = pregame.table()
except Exception as e:
    raise SystemExit(f"Tonight card: team stats unavailable ({type(e).__name__}: {e}). Rebuild nhl/game/data/xg_model.pkl "
                     "with python nhl/game/xg.py, then rerun.")
MODEL, MODEL_ERROR, MODEL_V, NEWS = {}, None, None, {}
STARTERS = {}   # confirmed starting goalies, {"BOS": "Michael DiPietro"} (NHL.com game center); anyone missing is projected
try:   # our own pregame model v3 (nhl/game/pregame_v3.py, adopted Dec 11): 5v5 xG share, starting goalie, special teams,
       # lineup vs usual (injuries, scratches), back-to-back -> win chance. _R (v2's xG rating) stays for the stat panel.
    import pregame_v3
    _R = pregame.ratings(_T)
    _ids = {v: k for k, v in pregame.ID.items()}
    _P, _DET = pregame_v3.slate(str(pd_ts(DATE_LONG).date()), [(g[0], g[1]) for g in GAMES + ([HERO] if HERO else [])], STARTERS)
    NEWS = _DET.get("news") or {}
    print(f"pregame v3 {NEWS.get('status', 'news not run')}; "
          f"{'posted number uses it' if NEWS.get('used') else 'posted number does not use it (shadow only)'}", file=sys.stderr)
    MODEL = {k: (100 * p, _R[_ids[k[:3]]], _R[_ids[k[4:]]]) for k, p in _P.items()}   # all games or none
    MODEL_V = "v3"
except Exception as e:
    print(f"WARNING: pregame v3 unavailable ({type(e).__name__}: {e}); trying v2.", file=sys.stderr)
    try:   # v2: 5v5 xG share shrunk toward last season's (the house model until Dec 11)
        _R = pregame.ratings(_T); _LR, _N = pregame.fit(_T)
        _M = {}
        for g in GAMES + ([HERO] if HERO else []):
            a, h = g[0], g[1]; ia, ih = [k for k, v in pregame.ID.items() if v == a][0], [k for k, v in pregame.ID.items() if v == h][0]
            _M[f"{a}@{h}"] = (100 * pregame.win_prob(_LR, _R, ih, ia), _R[ia], _R[ih])
        MODEL, MODEL_V = _M, "v2"
    except Exception as e2:   # never publish a stand-in number: the card says the win chance is unavailable
        MODEL_ERROR = f"{type(e2).__name__}: {e2}"
        print(f"WARNING: Fine Print pregame model unavailable ({MODEL_ERROR}). The card shows 'win chance unavailable' and "
              "Game of the Night gives every game the same half credit for closeness. Fix the error above and rerun "
              "(after a fresh checkout, rebuild nhl/game/data/xg_model.pkl with python nhl/game/xg.py).", file=sys.stderr)
MODEL_NOTE = ("<b>Win chance</b> is our model: 5v5 FP-xG share, starting goalies, special teams, who is in the lineup, back-to-backs and home ice." if MODEL_V != "v2" else
              "<b>Win chance</b> is our model: 5v5 FP-xG share this season, leaning on last season's early on, plus home ice.")
_hp = lambda g: MODEL[f"{g[0]}@{g[1]}"][0] if MODEL else None
GAMES[:] = [g[:4] + (_hp(g),) + g[5:] for g in GAMES]
HERO = HERO[:4] + (_hp(HERO),) + HERO[5:] if HERO else HERO
GAMES.sort(key=_t)  # start-time order, filled left to right, row by row


def nm(a):
    return html.escape(teams[a]["name"])


def sub(a):
    t = teams[a]
    return f'{t["pts"]} PTS · {ORD.get(t["rank"], str(t["rank"]) + "th")}'


def divs(a, h):
    return BUZZ[f"{a}@{h}"].upper()


def bar(a, h, hp):
    if hp is None:
        return '<div class="nobar">Fine Print win chance unavailable</div>'
    ca, ch = build.team_ink(a), build.team_ink(h)
    return (f'<div class="bar"><i style="width:{100 - hp}%;background:{ca}"></i><i style="width:{hp}%;background:{ch}"></i></div>'
            f'<div class="pct"><span style="color:{ca}">{100 - hp:.0f}%</span><span class="lab">FINE PRINT WIN CHANCE</span>'
            f'<span style="color:{ch}">{hp:.0f}%</span></div>')


METRICS = [("gf", "Goals for / game", "{:.2f}", False), ("ga", "Goals against / game", "{:.2f}", True),
           ("sf", "Shots / game", "{:.1f}", False), ("pp", "Power play %", "{:.1f}", False),
           ("pk", "Penalty kill %", "{:.1f}", False), ("xg", "xG share (5v5)", "{:.1f}", False)]


inks = build.team_inks   # shared close-colour handling (alternate brand colour, else lightened)


def modeled(a, h, hp):
    """Modeled winner: the winner's name and chance, same type as the team names."""
    if hp is None:
        return '<div class="mw"><span class="k">MODELED WINNER</span><span class="nm">Win chance unavailable</span></div>'
    w, wp = (h, hp) if hp >= 100 - hp else (a, 100 - hp)
    IC = dict(zip((a, h), inks(a, h)))
    return (f'<div class="mw"><span class="k">MODELED WINNER</span>'
            f'<span class="nm" style="color:{IC[w]}">{html.escape(teams[w]["name"])} {max(hp, 100 - hp):.0f}%</span></div>')


def rank(k, t, low):
    """League rank (1 = best of 32) by year-to-date value."""
    vals = sorted((v[k][0] for v in _ST.values()), reverse=not low)
    return 1 + vals.index(_ST[t][k][0])


def trend(k, t, low):
    """Last-10 vs year-to-date, in the better direction: up, down or flat (within 4% of the league range)."""
    lo, hi = _LG[k]; y, l = _ST[t][k]; d = (y - l if low else l - y) / (hi - lo)
    return ("up", "▲") if d > .04 else ("down", "▼") if d < -.04 else ("flat", "▬")


def cell(k, fmt, low, t, c):
    r = rank(k, t, low); cls, arrow = trend(k, t, low)
    suf = "th" if 10 <= r % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(r % 10, "th")
    return (f'<div class="cl"><b style="color:{c}">{fmt.format(_ST[t][k][0])}</b><span class="rk">{r}{suf}</span>'
            f'<span class="tr {cls}">{arrow} {fmt.format(_ST[t][k][1])}</span></div>')


def dots(a, h):
    """Six-metric comparison: each team's year-to-date number, league rank, and last-10 trend."""
    ca, ch = inks(a, h)
    rows = "".join(f'<div class="mr">{cell(k, fmt, low, a, ca)}<span class="ml">{label}</span>{cell(k, fmt, low, h, ch)}</div>'
                   for k, label, fmt, low in METRICS)
    head_ = (f'<div class="mh"><span style="color:{ca}">{html.escape(teams[a]["name"])}</span>'
             f'<span class="lg">YEAR TO DATE · LEAGUE RANK · LAST 10</span>'
             f'<span style="color:{ch}">{html.escape(teams[h]["name"])}</span></div>')
    return f'<div class="dp">{head_}{rows}</div>'


def xgline(a, h):
    """Model strip: 5v5 xG share, season and last 10, each side in its team color."""
    m = MODEL.get(f"{a}@{h}")
    if not m: return ""
    _, ra, rh = m
    f = lambda t, r: (f'<span class="xs" style="color:{build.team_ink(t)}"><b>{100 * r[1]:.0f}%</b> season'
                      f' <i>·</i> <b>{100 * r[2]:.0f}%</b> last 10</span>')
    return f'<div class="xg">{f(a, ra)}<span class="lab">5V5 xG SHARE</span>{f(h, rh)}</div>'


def bullets(ifs, watch, note, star):
    """Fixed order (outcome, watch, note) with uniform theme markers; no row labels."""
    ifs = ifs if isinstance(ifs, list) else [ifs]
    li = "".join(f"<li>{x}</li>" for x in ifs + [w for w in (watch, note) if w])
    if star:
        li += f'<li class="starline"><span class="k star">★ 3-2-1</span> {star}</li>'
    return f'<ul class="bl">{li}</ul>'


def head(a, h, tm, tv):
    return (f'<div class="crow"><span class="tag">{divs(a, h)}</span>'
            f'<span class="time">{tm} <em>ET</em><span class="tv">{tv}</span></span></div>')


def card(g):
    a, h, tm, tv, hp, i, w, n, s = g
    g_on = f"{a}@{h}" in GOTN
    hd = head(a, h, tm, tv).replace('<span class="tag">', '<span class="tag big">GAME OF THE NIGHT</span><span class="tag">', 1) if g_on else head(a, h, tm, tv)
    ifs = i if isinstance(i, list) else [i]
    li = "".join(f"<li>{x}</li>" for x in ifs + [x for x in (w, n) if x])
    return f"""<div class="card{' gotn' if g_on else ''}"><div class="info">{hd}
      <div class="tm"><span class="tn" style="color:{build.team_ink(a)}">{LG(a,34)}{nm(a)}</span><span class="ts"><span style="color:{build.team_ink(a)}">{sub(a)}</span></span></div>
      <div class="at">at</div>
      <div class="tm"><span class="tn" style="color:{build.team_ink(h)}">{LG(h,34)}{nm(h)}</span><span class="ts"><span style="color:{build.team_ink(h)}">{sub(h)}</span></span></div>
      <ul class="bl">{li}</ul></div>
      <div class="stat-side">{modeled(a, h, hp)}{dots(a, h)}</div></div>"""


def trow(g):
    """Compact two-line row for big slates: time, both teams, modeled winner, then league rank + last-10 arrow for each metric."""
    a, h, tm, tv, hp, i, w, n, s = g
    ca, ch = inks(a, h)
    if hp is None:
        win_cell = '<b>Win chance unavailable</b>'
    else:
        wn, wp = (h, hp) if hp >= 100 - hp else (a, 100 - hp)
        win_cell = f'<b style="color:{dict(zip((a, h), (ca, ch)))[wn]}">{html.escape(teams[wn]["name"])} {wp:.0f}%</b>'
    def cells(t, c):
        out = ""
        for k, label, fmt, low in METRICS:
            cls, arrow = trend(k, t, low)
            out += (f'<span class="tc"><b style="color:{c}">{fmt.format(_ST[t][k][0])}</b>'
                    f'<span class="tr {cls}">{arrow}<i>{fmt.format(_ST[t][k][1])}</i></span></span>')
        return out
    g_on = f"{a}@{h}" in GOTN
    return f"""<div class="trow"><div class="tt"><b>{tm}</b><em>ET</em><span class="tv">{tv}</span></div>
      <div class="tms"><span class="tl"><b style="color:{ca}">{LG(a,28)}{nm(a)}</b><i><span style="color:{build.team_ink(a)}">{sub(a)}</span></i></span><span class="tl"><b style="color:{ch}">{LG(h,28)}{nm(h)}</b><i><span style="color:{build.team_ink(h)}">{sub(h)}</span></i></span></div>
      <div class="twin"><span class="k">MODELED WINNER</span>{win_cell}</div>
      <div class="tcs"><div class="tl2">{cells(a, ca)}</div><div class="tl2">{cells(h, ch)}</div></div></div>"""


def thead():
    return ('<div class="trow thead"><div class="tt"></div><div class="tms"></div><div class="twin"></div><div class="tcs"><div class="tl2">'
            + "".join(f'<span class="tc"><b>{lbl}</b></span>' for lbl in ("GF/GAME", "GA/GAME", "SHOTS/GAME", "PP%", "PK%", "xG SHARE"))
            + '</div></div></div>')


def hero():
    a, h, tm, tv, hp, i, w, n, s = HERO
    return f"""<section class="hero">
      <div class="crow"><span class="tag big">GAME OF THE NIGHT</span><span class="tag">{divs(a, h)}</span>
        <span class="time">{tm} <em>ET</em><span class="tv">{tv}</span></span></div>
      <div class="hm"><div><div class="tn" style="color:{build.team_ink(a)}">{LG(a,48)}{nm(a)}</div><div class="ts"><span style="color:{build.team_ink(a)}">{sub(a)}</span> {DIV[teams[a]['division']].title()}</div></div>
        <div class="at">at</div>
        <div class="r"><div class="tn" style="color:{build.team_ink(h)}">{LG(h,48)}{nm(h)}</div><div class="ts"><span style="color:{build.team_ink(h)}">{sub(h)}</span> {DIV[teams[h]['division']].title()}</div></div></div>
      {bar(a, h, hp)}{bullets(i, w, n, s)}</section>"""


CSS = """
:root{--paper:#F4EFE6;--ink:#1A1612;--mute:#6E655A;--red:#B4361B;--navy:#1F3A5F;--green:#1E7A4C}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1200px;height:1500px;background:var(--paper)}
body{font-family:Inter,sans-serif;color:var(--ink);-webkit-font-smoothing:antialiased;font-variant-numeric:tabular-nums}
.page{width:1200px;height:1500px;padding:16px 46px 10px;display:flex;flex-direction:column}
.lora,h1,.tn,.time,.at,.meta .d,.stat b{font-family:Inter,sans-serif;font-style:normal}
.top{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:3px double var(--ink);padding-bottom:12px}
.kicker{font-size:13px;font-weight:800;letter-spacing:.22em;color:var(--red)}
h1{font-weight:700;font-size:48px;line-height:1.02;margin-top:4px;white-space:nowrap}
h1 em{color:var(--red);font-style:normal}
.meta{text-align:right;white-space:nowrap}.meta .d{font-weight:700;font-size:26px}.meta .s{color:var(--mute);font-size:14px;margin-top:3px}
.stats{display:grid;grid-template-columns:1fr 1fr 1fr;border-bottom:1px solid var(--ink)}
.stat{display:flex;align-items:center;gap:12px;padding:10px 16px 10px 0}
.stat+.stat{border-left:1px solid #1A161230;padding-left:16px}
.stat b{font-weight:700;font-size:44px;line-height:1;color:var(--red)}
.stat span{font-size:13px;line-height:1.3;color:#3B342C}.stat span strong{color:var(--ink)}
.tag{font-size:10px;font-weight:800;letter-spacing:.16em;color:var(--mute);border:1px solid #6E655A66;border-radius:3px;padding:2px 6px}
.tag.big{color:#fff;background:var(--red);border-color:var(--red);font-size:11.5px;padding:3px 8px}
.crow{display:flex;align-items:center;gap:10px}
.time{margin-left:auto;font-weight:700;font-size:16px;display:flex;align-items:baseline;gap:6px}
.time em{font-style:normal;font-size:10px;color:var(--mute);font-weight:700;letter-spacing:.1em}
.tv{font-family:Inter;font-size:10.5px;font-weight:800;letter-spacing:.1em;color:#fff;background:var(--ink);border-radius:3px;padding:2px 6px;margin-left:4px;align-self:center}
.hero{margin-top:12px;border-top:5px solid var(--ink);padding:10px 0 10px;background:linear-gradient(180deg,#B4361B0D,transparent 75%)}
.hm{display:flex;align-items:flex-end;justify-content:space-between;margin-top:6px}
.hm .r{text-align:right}
.hm .tn{font-weight:700;font-style:italic;font-size:52px;line-height:1.15}
.hm .ts{font-size:13.5px;font-weight:700;letter-spacing:.08em;color:var(--mute);margin-top:6px}
.hm .at{font-style:italic;font-size:26px;color:var(--mute);padding-bottom:16px}
.bar{display:flex;height:7px;margin-top:9px;gap:3px}.bar i{display:block;height:100%}
.pct{display:flex;justify-content:space-between;align-items:center;margin-top:3px;font-weight:800;font-size:12px}
.pct .lab{font-size:9px;letter-spacing:.2em;color:var(--mute);font-weight:700}
.nobar{margin-top:9px;border-top:1px dashed #6E655A88;padding-top:3px;font-size:9px;font-weight:700;letter-spacing:.2em;color:var(--mute);text-transform:uppercase;text-align:center}
.xg{display:flex;justify-content:space-between;align-items:center;margin-top:5px;padding:3px 0;border-top:1px solid #1A161218;border-bottom:1px solid #1A161218;font-size:12px}
.xg b{font-weight:800}.xg i{font-style:normal;color:var(--mute)}.xg span{font-weight:600}.xg .lab{font-size:9px;letter-spacing:.2em;color:var(--mute);font-weight:700}
.roomy .xg{font-size:19px;margin-top:10px;padding:6px 0}.roomy .xg .lab{font-size:11px}.roomy .card .pct .lab{font-size:11px}
.bl{list-style:none;margin-top:6px}
.bl li{position:relative;font-size:12.5px;line-height:1.32;padding:2px 0 2px 14px;color:#3B342C}
.bl li::before{content:"";position:absolute;left:0;top:7.5px;width:6px;height:6px;background:var(--red)}
.bl li b{color:var(--ink)}
.k.star{font-size:9px;font-weight:800;letter-spacing:.14em;color:var(--red);margin-right:4px}
.bl li.starline{background:#B4361B10;border-left:2px solid var(--red);margin-top:3px;padding:3px 6px}
.bl li.starline::before{display:none}
.hero .bl li{font-size:14px;padding-left:16px}.hero .bl li::before{top:8.5px;width:7px;height:7px}
.grid{display:grid;grid-template-columns:1fr 1fr;column-gap:30px;flex:1;align-content:space-between;margin-top:4px}
.card{border-top:2px solid var(--ink);padding:7px 0 6px;display:grid;grid-template-columns:44% 1fr;column-gap:26px}
.card.star{border-top-color:var(--red)}
.match{display:flex;align-items:baseline;gap:7px;margin-top:4px;white-space:nowrap}
.match .tn{font-weight:700;font-size:20px;line-height:1.1}
.match .ts{font-size:11px;font-weight:700;letter-spacing:.06em;color:var(--mute)}
.match .at{font-style:italic;font-size:14px;color:var(--mute);margin:0 4px}
/* density: fewer games get more room */
.roomy .grid{grid-template-columns:1fr;margin-top:12px;align-content:space-evenly}.roomy .card{padding:16px 0 14px}
.roomy .bl{margin-top:10px}
.roomy .bl li{font-size:20px;line-height:1.38;padding:4px 0 4px 22px}.roomy .bl li::before{top:13px;width:9px;height:9px}
.roomy .bl li.starline{padding:6px 10px;margin-top:6px}
.roomy .k.star{font-size:11px}
.roomy .match .tn{font-size:50px}.roomy .match .ts{font-size:15px}.roomy .match .at{font-size:26px}
.roomy .card .bar{height:10px;margin-top:12px}.roomy .pct{font-size:16px;margin-top:5px}.roomy .pct .lab{font-size:10.5px}
.roomy .time{font-size:24px}.roomy .tv{font-size:12.5px;padding:3px 8px}
.roomy .tag{font-size:12.5px;padding:4px 9px}
.card.gotn{border-top:5px solid var(--ink);background:linear-gradient(180deg,#B4361B0D,transparent 60%)}
.roomy .card.gotn .tn{font-style:italic;font-size:58px}
.stat b{white-space:nowrap}
/* solo: a one- or two-game night gets poster-size type */
.solo .grid{align-content:center}.solo .card{padding:36px 0 30px}
.solo .match .tn,.solo .card.gotn .tn{font-size:72px}.solo .match .ts{font-size:22px}.solo .match .at{font-size:40px}
.solo .card .bar{height:16px;margin-top:22px}.solo .pct{font-size:24px;margin-top:8px}.solo .pct .lab{font-size:14px}
.solo .bl{margin-top:26px}.solo .bl li{font-size:30px;line-height:1.4;padding:8px 0 8px 34px}.solo .bl li::before{top:24px;width:13px;height:13px}
.solo .time{font-size:36px}.solo .tv{font-size:17px;padding:5px 11px}.solo .tag{font-size:17px;padding:6px 12px}
.compact .card .bar{height:5px;margin-top:6px}
/* snug6: six games in one column */
.snug.snug6 .card{padding:4px 0 3px}.snug.snug6 .bl{margin-top:4px}.snug.snug6 .bl li{font-size:15px;line-height:1.26;padding:1px 0 1px 18px}
.snug.snug6 .match .tn,.snug.snug6 .card.gotn .tn{font-size:34px}.snug.snug6 .card .bar{height:6px;margin-top:6px}.snug.snug6 .pct{font-size:13px}
/* snug: 5-6 games, single column with tighter type so it still fits */
.snug .card{padding:9px 0 8px}.snug .bl{margin-top:6px}
.snug .bl li{font-size:16px;line-height:1.32;padding:2px 0 2px 20px}.snug .bl li::before{top:9px;width:8px;height:8px}
.snug .match .tn{font-size:38px}.snug .roomy .card.gotn .tn,.snug .card.gotn .tn{font-size:42px}
.snug .card .bar{height:8px;margin-top:8px}.snug .pct{font-size:14px}
.snug .time{font-size:20px}.snug .bl li.starline{padding:4px 10px;margin-top:4px}
.compact .bl li{line-height:1.26;padding:1px 0 1px 14px}.compact .bl li::before{top:6px}
.compact .bl{margin-top:4px}.compact .card{padding:5px 0 4px}.compact .bl li.starline{padding:2px 6px;margin-top:2px}
.compact .stat{padding:7px 16px 7px 0}.compact .top{padding-bottom:8px}
/* dense: 13+ games, smaller type and no per-card win-prob label row */
.dense .bl li{font-size:12.5px;line-height:1.22;padding:0 0 0 13px}.dense .bl li::before{top:5px;width:6px;height:6px}
.dense .card{padding:3px 0 3px}.dense .bl{margin-top:3px}.dense .match .tn{font-size:22px}.dense .card.gotn .tn{font-size:24px}
.dense .match .ts{font-size:10.5px}.dense .card .bar{height:4px;margin-top:4px}.dense .pct{font-size:11px;margin-top:1px}
.dense .time{font-size:17px}.dense .tag,.dense .tv{font-size:10px;padding:2px 6px}.dense .noline{font-size:9.5px;margin-top:4px;padding-top:2px}
.dense .stat .n{font-size:44px}.dense .stat{padding:5px 14px 5px 0}.dense .bl li.starline{padding:1px 6px;margin-top:2px;font-size:12px}
.info{min-width:0}.info .tm{display:flex;align-items:baseline;gap:8px;white-space:nowrap}
.card .info .tn,.card .mw .nm{font-size:30px!important;line-height:1.12;font-weight:800;font-style:normal!important}.info .ts{font-size:13px;font-weight:600;color:var(--mute)}
.info .at{font-size:14px;font-weight:600;color:var(--mute);margin:1px 0 1px 2px;line-height:1}
.info .bl{margin-top:8px}.info .bl li{font-size:15px;line-height:1.3;padding:2px 0 2px 16px}.info .bl li::before{top:8px}
.stat-side{border-left:1px solid #1A161230;padding-left:24px;display:flex;flex-direction:column;justify-content:center;gap:8px}
.mw{display:flex;flex-direction:column;gap:1px}.mw .k,.mh .lg{font-size:11px;font-weight:700;letter-spacing:.14em;color:var(--mute)}
.dp{display:flex;flex-direction:column}
.mh{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;font-size:15px;font-weight:800;padding-bottom:4px;border-bottom:1px solid #1A161230}
.mh span:last-child{text-align:right}.mh .lg{font-size:10px;letter-spacing:.1em;padding:0 8px}
.mr{display:grid;grid-template-columns:1fr 128px 1fr;align-items:center;padding:4px 0;border-bottom:1px solid #1A161212}
.ml{text-align:center;font-size:12px;font-weight:700;color:var(--ink)}
.cl{display:flex;align-items:baseline;gap:9px;font-size:15px}.mr .cl:last-child{justify-content:flex-end}
.cl b{font-size:19px;font-weight:800;min-width:50px}.cl .rk{font-size:13px;font-weight:700;color:var(--mute);min-width:30px}
.cl .tr{font-size:13px;font-weight:700}.tr.up{color:var(--green)}.tr.down{color:var(--red)}.tr.flat{color:var(--mute)}
.trows{display:flex;flex-direction:column;flex:1;justify-content:space-between;margin-top:4px}
.trow{display:grid;grid-template-columns:96px 290px 190px 1fr;align-items:center;border-top:1px solid #1A161230;padding:4px 0}
.thead{border-top:none;padding:2px 0 0}.thead .tc b{font-size:10px;letter-spacing:.1em;color:var(--mute)}
.tt{display:flex;align-items:baseline;gap:4px;flex-wrap:wrap}.tt b{font-size:17px;font-weight:800}.tt em{font-style:normal;font-size:10px;color:var(--mute);font-weight:700}
.tms{display:flex;flex-direction:column;gap:2px}.tl{display:flex;align-items:baseline;gap:7px;white-space:nowrap}.tl b{font-size:16px;font-weight:800}.tl i{font-style:normal;font-size:11px;font-weight:600;color:var(--mute)}
.twin{display:flex;flex-direction:column}.twin .k{font-size:9px;letter-spacing:.14em;font-weight:700;color:var(--mute)}.twin b{font-size:16px;font-weight:800;white-space:nowrap}
.tl2{display:grid;grid-template-columns:repeat(6,1fr);line-height:1.5}.tcs{display:flex;flex-direction:column;gap:2px}
.tc{display:flex;align-items:baseline;justify-content:center;gap:4px;font-size:14px;font-weight:700}.tc b{font-weight:800;font-size:15px}
.tc .tr{font-size:11px;font-weight:700;white-space:nowrap}.tc .tr i{font-style:normal;margin-left:1px}
.gotn-big{margin-top:6px}
footer{display:flex;align-items:flex-start;justify-content:space-between;gap:24px;border-top:1px solid var(--ink);padding-top:8px;margin-top:8px;font-size:11px;color:var(--mute);line-height:1.5}
footer b{color:var(--ink)}
"""


def n_full(n):
    """How many games get the full stats card: all of a small slate, fewer as it grows (the rest become rows)."""
    if n <= 4: return n
    return max(1, int((1215 - 16 - 62 * n) / 233))


def tbody():
    n = len(GAMES)
    if n <= 4:
        order = sorted(GAMES, key=lambda g: f"{g[0]}@{g[1]}" not in GOTN)   # Game of the Night first (#68), rest by start time
        return f'<div class="grid">{"".join(card(g) for g in order)}</div>'
    k = n_full(n)
    pts = lambda g: teams[g[0]]["pts"] + teams[g[1]]["pts"]
    pick = sorted(GAMES, key=lambda g: (f"{g[0]}@{g[1]}" not in GOTN, -pts(g)))[:k]   # Game of the Night first, then the strongest matchups
    big = pick; rest = [g for g in GAMES if g not in pick]
    return (f'<div class="gotn-big">{"".join(card(g) for g in big)}</div><div class="trows">{thead()}{"".join(trow(g) for g in rest)}</div>')


def render(out):
    n = len(GAMES) + (1 if HERO else 0)
    density = ("roomy solo" if n <= 2 else "roomy" if n <= 3 else "roomy snug" if n <= 5 else "roomy snug snug6") if n <= 6 else ("standard" if n <= 9 else "compact" if n <= 12 else "compact dense")
    page = f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body><div class="page {density}">
    {build._mh("hockey", size=40, word=24) if n <= 9 else build._mh("hockey", size=30, word=19)}
    <header class="top">
      <div><div class="kicker">TONIGHT · {DATE_LABEL} · {n} GAME{'' if n == 1 else 'S'}</div><h1>{HEADLINE}</h1></div>
      <div class="meta"><div class="d">{DATE_LONG}</div><div class="s">Standings through {THROUGH}</div></div>
    </header>
    <div class="stats">{''.join(f'<div class="stat"><b>{n_}</b><span>{t_}</span></div>' for n_, t_ in STATS)}</div>
    {hero() if HERO else ''}
    {tbody()}
    <footer>
      <div><b>Standings impact</b> comes from every regulation and OT result of tonight's games run through the standings (NHL tiebreaks).
        <b>▲▼</b> last 10 better or worse than year to date. {MODEL_NOTE}</div>
      <div style="text-align:right;white-space:nowrap"><b>TV</b> US national<br>Standings: NHL via Hockey-Reference</div>
    </footer></div></body></html>"""
    h = out.with_suffix(".html"); h.write_text(page)
    subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    "--force-device-scale-factor=2", "--window-size=1200,1500", f"--screenshot={out}", h.as_uri()],
                   check=True, capture_output=True)
    print("wrote", out, density)
    log_model()


LEDGER = ROOT / "data" / "models" / "nhl_pregame_ledger.csv"


def log_model():
    """Record the win chances this card shows (data/models/nhl_pregame_ledger.csv), one row per game, replacing any
    earlier rows for the date. scripts/model_watch.py grades them against results and the market the next morning."""
    import csv, datetime
    date = str(pd_ts(DATE_LONG).date())
    rows = [r for r in (csv.DictReader(open(LEDGER)) if LEDGER.exists() else []) if r["date"] != date]
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for g in GAMES + ([HERO] if HERO else []):
        k = f"{g[0]}@{g[1]}"
        rows.append(dict(date=date, game=k, model=MODEL_V or "none", p_home="" if g[4] is None else f"{g[4] / 100:.4f}",
                         starters=";".join(f"{t}={STARTERS[t]}" for t in (g[0], g[1]) if STARTERS.get(t)) or "projected",
                         logged_utc=now))
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    with open(LEDGER, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "game", "model", "p_home", "starters", "logged_utc"])
        w.writeheader(); w.writerows(sorted(rows, key=lambda r: (r["date"], r["game"])))
    log_news(date, now)


SHADOW = ROOT / "data" / "models" / "nhl_pregame_news_shadow.csv"


def log_news(date, now):
    """The news-aware number next to the posted one (pregame_v3.USE_NEWS off: shadow only), one row per game, for the
    forward comparison in docs/whitepapers/review/nhl-injuries.md. Names come from our own player file; the ESPN
    report itself is not stored in the repo."""
    import csv
    if not NEWS.get("p_home"): return
    by = NEWS.get("teams") or {}
    who = lambda t, k: "|".join(by.get(t, {}).get("names", {}).get(p, str(p)) for p in by.get(t, {}).get(k, []))
    rows = [r for r in (csv.DictReader(open(SHADOW)) if SHADOW.exists() else []) if r["date"] != date]
    for g in GAMES + ([HERO] if HERO else []):
        k = f"{g[0]}@{g[1]}"
        if k not in NEWS["p_home"]: continue
        rows.append(dict(date=date, game=k, p_posted="" if g[4] is None else f"{g[4] / 100:.4f}",
                         p_news=f"{NEWS['p_home'][k]:.4f}", used=int(bool(NEWS.get("used"))),
                         away_out=who(g[0], "out") + ("|G:" + who(g[0], "goalies_out") if by.get(g[0], {}).get("goalies_out") else ""),
                         home_out=who(g[1], "out") + ("|G:" + who(g[1], "goalies_out") if by.get(g[1], {}).get("goalies_out") else ""),
                         away_back=who(g[0], "back"), home_back=who(g[1], "back"), status=NEWS.get("status", ""), logged_utc=now))
    with open(SHADOW, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "game", "p_posted", "p_news", "used", "away_out", "home_out",
                                          "away_back", "home_back", "status", "logged_utc"])
        w.writeheader(); w.writerows(sorted(rows, key=lambda r: (r["date"], r["game"])))


if __name__ == "__main__":
    render(ROOT / "out/tonight_2026-12-19.png")
