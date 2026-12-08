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
sys.path.insert(0, str(pathlib.Path(__file__).parent / "nhl" / "game"))
import pregame

ROOT = pathlib.Path(__file__).parent
DATE_LABEL, DATE_LONG, THROUGH = "MONDAY, DEC 7", "Dec 7, 2026", "Dec 6"
SNAP = "data/standings_2026-12-06.csv"
HEADLINE = "Seven and <em>Counting</em>"
build.PANEL_BG = "#F4EFE6"
teams = {t["team"]: t for ts in build.compute(build.load_csv(ROOT / SNAP)).values() for t in ts}
DIV = {"Atlantic": "ATLANTIC", "Metropolitan": "METROPOLITAN", "Central": "CENTRAL", "Pacific": "PACIFIC"}
ORD = {1: "1st", 2: "2nd", 3: "3rd"}

# away, home, time ET, national TV, home win %, IF, WATCH, NOTE, ★ (or None)
HERO = None
GOTN = {"COL@NYI"}
GAMES = [
    ("COL", "NYI", "1:00", "ESPN+", 41.4,
     ["<b>Islanders</b> keep 3rd in the Metro with a win",
      "<b>Colorado</b> stays 2nd in the Central no matter what"],
     "<b>Rangers</b> (vs NJD, 7:00) can pass the Islanders if they lose",
     "<b>Cross-conference.</b> Colorado has won 7 straight. The Islanders have lost 2 of 3",
     "Any Islanders point keeps them in under 3-2-1; a regulation loss puts them out"),
    ("CBJ", "TBL", "7:00", "ESPN+", 57.2,
     "<b>Either result</b> → Tampa Bay stays 3rd in the Atlantic; Columbus stays 7th in the Metro",
     None,
     "<b>Columbus</b> has won 3 straight. Tampa Bay was shut out 4-0 in Ottawa Saturday", None),
    ("NJD", "NYR", "7:00", "ESPN+", 41.5,
     ["<b>Rangers win</b> → past the Islanders into 3rd in the Metro if the Islanders lose",
      "<b>New Jersey</b> stays 2nd in the Metro no matter what"],
     "<b>Islanders</b> play at 1:00, so the Rangers will know the stakes",
     "<b>New Jersey</b> has won 7 straight and beat the Rangers 7-1 on Oct 15",
     "Rangers are in under 3-2-1 no matter what"),
    ("WSH", "VAN", "9:00", "ESPN+", 30.1,
     "<b>Either result</b> → Washington stays 5th in the Metro; Vancouver stays last in the Pacific",
     None,
     "<b>Washington</b> scored 10 in Calgary Saturday. Vancouver has lost 6 straight", None),
]
STATS = [("4", "<strong>Games today</strong>, starting at 1:00 PM."),
         ("7", "<strong>Straight wins</strong> for Colorado and New Jersey, both in New York today."),
         ("1", "<strong>Playoff position could change hands</strong>: 3rd in the Metro.")]
BUZZ = {"COL@NYI": "Matinee", "CBJ@TBL": "Hot Hand", "NJD@NYR": "Rivals", "WSH@VAN": "Late Shift"}
_t = lambda g: (lambda h, m: ((h + 12) if h < 11 else h, m))(*map(int, g[2].split(":")))  # "12:30" is noon; 1:00-10:59 are PM
try:   # our own pregame model: 5v5 xG share (season + last 10) -> win chance; replaces outside odds
    _ST, _LG = pregame.team_stats(); _T = pregame.table(); _R = pregame.ratings(_T); _LR, _N = pregame.fit(_T)
    MODEL = {}
    for _i, g in enumerate(GAMES):
        a, h = g[0], g[1]; ia, ih = [k for k, v in pregame.ID.items() if v == a][0], [k for k, v in pregame.ID.items() if v == h][0]
        MODEL[f"{a}@{h}"] = (round(100 * pregame.win_prob(_LR, _R, ih, ia), 1), _R[ia], _R[ih])
        GAMES[_i] = g[:4] + (MODEL[f"{a}@{h}"][0],) + g[5:]
except Exception as e:  # keep the card renderable if the data is missing
    print("model unavailable:", e); MODEL = {}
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
        return '<div class="nobar">No line posted</div>'
    ca, ch = build.team_ink(a), build.team_ink(h)
    return (f'<div class="bar"><i style="width:{100 - hp}%;background:{ca}"></i><i style="width:{hp}%;background:{ch}"></i></div>'
            f'<div class="pct"><span style="color:{ca}">{100 - hp:.0f}%</span><span class="lab">FINE PRINT WIN CHANCE</span>'
            f'<span style="color:{ch}">{hp:.0f}%</span></div>')


METRICS = [("gf", "Goals for / game", "{:.2f}", False), ("ga", "Goals against / game", "{:.2f}", True),
           ("sf", "Shots / game", "{:.1f}", False), ("pp", "Power play %", "{:.1f}", False),
           ("pk", "Penalty kill %", "{:.1f}", False), ("xg", "xG share (5v5)", "{:.1f}", False)]


def inks(a, h):
    """(away, home) colors; if the two inks are close (e.g. two navies), lighten the away team so they read apart."""
    c = lambda t: tuple(int(build.team_ink(t).lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    ca, ch = c(a), c(h)
    if sum((x - y) ** 2 for x, y in zip(ca, ch)) ** .5 < 90:
        return "#" + "".join(f"{int(x + (255 - x) * .55):02x}" for x in ca), build.team_ink(h)
    return build.team_ink(a), build.team_ink(h)


def donut(a, h, hp):
    """Modeled winner as a ring split by win chance (the winner's color starts at the top)."""
    ap = 100 - hp; IC = dict(zip((a, h), inks(a, h)))
    (w, wp), (l, lp) = ((h, hp), (a, ap)) if hp >= ap else ((a, ap), (h, hp))
    C = 2 * 3.14159 * 34
    return (f'<div class="mw"><svg viewBox="0 0 90 90" width="76" height="76"><circle cx="45" cy="45" r="34" fill="none" stroke="{IC[l]}" stroke-width="13"/>'
            f'<circle cx="45" cy="45" r="34" fill="none" stroke="{IC[w]}" stroke-width="13" stroke-dasharray="{C * wp / 100:.1f} {C:.1f}" transform="rotate(-90 45 45)"/>'
            f'<circle cx="45" cy="45" r="27.5" fill="none" stroke="#F4EFE6" stroke-width="2"/></svg>'
            f'<div class="mt"><span class="k">MODELED WINNER</span>'
            f'<span class="w" style="color:{IC[w]}">{html.escape(teams[w]["name"])} <b>{wp:.1f}%</b></span>'
            f'<span class="l" style="color:{IC[l]}">{html.escape(teams[l]["name"])} {lp:.1f}%</span></div></div>')


def dots(a, h):
    """Six-metric dot plot. Filled dot = year to date, ring = last 10, on a league-range axis; better is always to the right."""
    ca, ch = inks(a, h)
    rows = []
    for k, label, fmt, low in METRICS:
        lo, hi = _LG[k]; pad = (hi - lo) * .08; lo -= pad; hi += pad
        pos = lambda v: min(max((v - lo) / (hi - lo), 0), 1) * 100
        if low: pos = (lambda f: (lambda v: 100 - f(v)))(pos)
        def dot(t, c, i):
            v = _ST[t][k][i]; x = pos(v)
            st = f"background:{c}" if i == 0 else f"background:#F4EFE6;border:2.5px solid {c}"
            return f'<i class="dt {"y" if i == 0 else "l"}" style="left:{x:.1f}%;{st}"></i>'
        nums = lambda t, c: (f'<span class="nv" style="color:{c}"><b>{fmt.format(_ST[t][k][0])}</b>'
                             f'<em>{fmt.format(_ST[t][k][1])}</em></span>')
        rows.append(f'<div class="mr">{nums(a, ca)}<div class="mc"><span class="ml">{label}</span><div class="ax">'
                    f'{dot(a, ca, 0)}{dot(h, ch, 0)}{dot(a, ca, 1)}{dot(h, ch, 1)}</div></div>{nums(h, ch)}</div>')
    head_ = f'<div class="mh"><span style="color:{ca}">{html.escape(teams[a]["name"])}</span><span class="lg"><i class="dt y" style="background:#6E655A"></i>YTD <i class="dt l" style="border:2.5px solid #6E655A"></i>LAST 10 <em>· better →</em></span><span style="color:{ch}">{html.escape(teams[h]["name"])}</span></div>'
    return f'<div class="dp">{head_}{"".join(rows)}</div>'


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
      <div class="tm"><span class="tn" style="color:{build.team_ink(a)}">{nm(a)}</span><span class="ts">{sub(a)}</span></div>
      <div class="at">at</div>
      <div class="tm"><span class="tn" style="color:{build.team_ink(h)}">{nm(h)}</span><span class="ts">{sub(h)}</span></div>
      <ul class="bl">{li}</ul></div>
      <div class="stat-side">{donut(a, h, hp)}{dots(a, h)}</div></div>"""


def hero():
    a, h, tm, tv, hp, i, w, n, s = HERO
    return f"""<section class="hero">
      <div class="crow"><span class="tag big">GAME OF THE NIGHT</span><span class="tag">{divs(a, h)}</span>
        <span class="time">{tm} <em>ET</em><span class="tv">{tv}</span></span></div>
      <div class="hm"><div><div class="tn" style="color:{build.team_ink(a)}">{nm(a)}</div><div class="ts">{sub(a)} {DIV[teams[a]['division']].title()}</div></div>
        <div class="at">at</div>
        <div class="r"><div class="tn" style="color:{build.team_ink(h)}">{nm(h)}</div><div class="ts">{sub(h)} {DIV[teams[h]['division']].title()}</div></div></div>
      {bar(a, h, hp)}{bullets(i, w, n, s)}</section>"""


CSS = """
:root{--paper:#F4EFE6;--ink:#1A1612;--mute:#6E655A;--red:#B4361B;--navy:#1F3A5F;--green:#1E7A4C}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1200px;height:1500px;background:var(--paper)}
body{font-family:Inter,sans-serif;color:var(--ink);-webkit-font-smoothing:antialiased;font-variant-numeric:tabular-nums}
.page{width:1200px;height:1500px;padding:16px 46px 10px;display:flex;flex-direction:column}
.lora,h1,.tn,.time,.at,.meta .d,.stat b{font-family:Lora,serif;word-spacing:-.14em}
.top{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:3px double var(--ink);padding-bottom:12px}
.kicker{font-size:13px;font-weight:800;letter-spacing:.22em;color:var(--red)}
h1{font-weight:700;font-size:48px;line-height:1.02;margin-top:4px;white-space:nowrap}
h1 em{color:var(--red)}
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
.time em{font-family:Inter;font-style:normal;font-size:10px;color:var(--mute);font-weight:700;letter-spacing:.1em}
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
.info .tn{font-size:34px;line-height:1.12}.info .ts{font-size:12px;font-weight:700;letter-spacing:.06em;color:var(--mute)}
.info .at{font-style:italic;font-size:18px;color:var(--mute);margin:0 0 0 2px;line-height:1}
.info .bl{margin-top:8px}.info .bl li{font-size:14.5px;line-height:1.3;padding:2px 0 2px 16px}.info .bl li::before{top:8px}
.stat-side{border-left:1px solid #1A161230;padding-left:24px;display:flex;flex-direction:column;justify-content:center;gap:6px}
.mw{display:flex;align-items:center;gap:14px;margin-bottom:2px}.mt{display:flex;flex-direction:column;gap:1px}
.mt .k{font-size:10px;font-weight:800;letter-spacing:.2em;color:var(--mute)}
.mt .w{font-family:Lora,serif;font-weight:700;font-size:26px;line-height:1.1}.mt .w b{font-family:Inter;font-weight:800}
.mt .l{font-size:15px;font-weight:700}
.dp{display:flex;flex-direction:column;gap:3px}
.mh{display:flex;justify-content:space-between;align-items:center;font-size:12px;font-weight:800;padding-bottom:3px;border-bottom:1px solid #1A161230}
.mh .lg{font-size:9.5px;letter-spacing:.14em;color:var(--mute);font-weight:700;display:flex;align-items:center;gap:5px}.mh .lg em{font-style:normal;letter-spacing:.06em}
.mr{display:grid;grid-template-columns:84px 1fr 84px;align-items:center;column-gap:8px}
.nv{display:flex;align-items:baseline;gap:5px;line-height:1.1;font-variant-numeric:tabular-nums}.nv b{font-size:16px;font-weight:800}.nv em{font-style:normal;font-size:11.5px;font-weight:700;opacity:.8}
.mr .nv:last-child{flex-direction:row-reverse}.mr .nv:first-child{text-align:left}
.mc{display:flex;flex-direction:column;gap:3px}.ml{text-align:center;font-size:10px;font-weight:700;letter-spacing:.12em;color:var(--mute);text-transform:uppercase}
.ax{position:relative;height:15px;margin:0 7px}.ax::before{content:"";position:absolute;left:-7px;right:-7px;top:6.5px;height:2px;background:#6E655A40}
.dt{display:inline-block;width:13px;height:13px;border-radius:50%}.ax .dt{position:absolute;top:0;margin-left:-7px;width:14px;height:14px}
.mh .lg .dt{width:9px;height:9px;position:static}
footer{display:flex;justify-content:space-between;gap:24px;border-top:1px solid var(--ink);padding-top:8px;margin-top:8px;font-size:11px;color:var(--mute);line-height:1.5}
footer b{color:var(--ink)}
"""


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
    <div class="grid">{''.join(card(g) for g in GAMES)}</div>
    <footer>
      <div><b>Standings impact</b> comes from every regulation and OT result of tonight's games run through the standings (NHL tiebreaks).
        </div>
      <div style="text-align:right;white-space:nowrap"><b>Win chance</b> our model: 5v5 FP-xG share, 60% season / 40% last 10, plus home ice · <b>TV</b> US national<br>Standings: NHL via Hockey-Reference</div>
    </footer></div></body></html>"""
    h = out.with_suffix(".html"); h.write_text(page)
    subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    "--force-device-scale-factor=2", "--window-size=1200,1500", f"--screenshot={out}", h.as_uri()],
                   check=True, capture_output=True)
    print("wrote", out, density)


if __name__ == "__main__":
    render(ROOT / "out/tonight_2026-12-07.png")
