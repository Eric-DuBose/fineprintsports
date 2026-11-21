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

ROOT = pathlib.Path(__file__).parent
DATE_LABEL, DATE_LONG, THROUGH = "SATURDAY, NOV 21", "Nov 21, 2026", "Nov 19"
SNAP = "data/standings_2026-11-19.csv"
HEADLINE = "Musical Chairs, <em>14 Games Deep</em>"
build.PANEL_BG = "#F4EFE6"
teams = {t["team"]: t for ts in build.compute(build.load_csv(ROOT / SNAP)).values() for t in ts}
DIV = {"Atlantic": "ATLANTIC", "Metropolitan": "METROPOLITAN", "Central": "CENTRAL", "Pacific": "PACIFIC"}
ORD = {1: "1st", 2: "2nd", 3: "3rd"}

# away, home, time ET, national TV, home win %, IF, WATCH, NOTE, ★ (or None)
HERO = None  # big slate: GOTN marked in place, order stays by start time
GOTN = {"EDM@CAR"}
GAMES = [
    ("EDM", "CAR", "1:00", "NHLN", 62.9,
     "<b>Either result</b> → both stay 1st in their divisions",
     "No other game today can move either team",
     "<b>Matinee of leaders.</b> Carolina has a 5-game point streak; Edmonton's 6-game win streak ended Thursday", None),
    ("CHI", "CGY", "3:30", "ESPN+", 58.7,
     "<b>Calgary win</b> → 5th in the Pacific",
     "Chicago stays last in the Central either way",
     "<b>Calgary needs a reset</b>: 4-5-1 in its last 10. Chicago is 2-6-2", None),
    ("PIT", "NSH", "6:00", "ESPN+", 55.7,
     "<b>Nashville</b> keeps the West's first wild card, whatever happens",
     "<b>Pittsburgh win</b> → out of last in the Metro, unless Columbus (at TOR) wins",
     "<b>Both skidding</b>: two straight regulation losses each",
     "Any Nashville win keeps it in under 3-2-1; a loss can drop it out, depending on Utah, St. Louis and Winnipeg"),
    ("BUF", "FLA", "6:00", "ESPN+", 57.9,
     "<b>Florida earns a point</b> → keeps the East's last wild card",
     "<b>Islanders</b> (at DET): a Florida regulation loss plus an Islanders win takes the spot",
     "<b>Florida</b> lost 5-2 to Edmonton on Tuesday. Buffalo snapped a 5-game winless run Thursday", None),
    ("NYI", "DET", "7:00", "ESPN+", 47.0,
     "<b>Islanders win</b> → into the East's last wild card, if Florida loses in regulation",
     "<b>Florida</b> (vs BUF) decides it. Detroit stays out either way",
     "<b>Islanders</b> are 5-2-3 in their last 10; Detroit is 3-7-0",
     "Islanders win + Florida regulation loss: Islanders in officially, Florida still in under 3-2-1"),
    ("CBJ", "TOR", "7:00", "ESPN+", 51.4,
     "<b>Toronto win</b> → out of last in the Atlantic, unless Detroit also wins",
     "<b>Pittsburgh</b> (at NSH): a Columbus loss plus a Pittsburgh win drops Columbus to last in the Metro",
     "<b>Toronto</b> is 1-8-1 in its last 10 but got a point Thursday", None),
    ("WSH", "BOS", "7:00", "ESPN+", 53.2,
     "<b>Boston win</b> → 3rd in the Atlantic, if Ottawa loses in regulation",
     "<b>Washington win</b> → 5th in the Metro, if Philadelphia loses in regulation",
     "<b>Washington</b> has lost 4 straight, all in regulation", None),
    ("PHI", "MTL", "7:00", "NHLN", 58.8,
     "<b>Montreal win</b> → 1st in the Atlantic, guaranteed",
     "<b>Ottawa</b> (vs LAK): a Montreal loss plus an Ottawa win puts Ottawa 1st",
     "<b>Montreal</b> beat New Jersey and Carolina on back-to-back nights", None),
    ("VGK", "WPG", "7:00", "ESPN+", 45.1,
     "<b>Winnipeg win</b> → into the West's last wild card, if Utah loses",
     "<b>Utah</b> (vs ANA) decides it. Vegas stays 2nd in the Pacific either way",
     "<b>Vegas</b> has gone to OT/shootout in each of its last 2 (both losses). Winnipeg is 7-3-0", None),
    ("LAK", "OTT", "7:00", "ESPN+", 60.9,
     "<b>Ottawa win</b> → 1st in the Atlantic, unless Montreal also wins (then 2nd)",
     "<b>Boston</b> (vs WSH): an Ottawa regulation loss plus a Boston win drops Ottawa to a wild card",
     "<b>Ottawa</b> has a 7-game point streak, its best of the season", None),
    ("NJD", "STL", "7:00", "ESPN+", None,
     "<b>St. Louis win</b> → into the West's last wild card, if Utah and Winnipeg both lose",
     "<b>Utah</b> (vs ANA), <b>Winnipeg</b> (vs VGK). New Jersey stays 2nd in the Metro",
     "<b>St. Louis</b> has won 2 straight, scoring 13 goals",
     "A St. Louis regulation win puts it in under 3-2-1, whatever else happens"),
    ("ANA", "UTA", "9:00", "ESPN+", None,
     ["<b>Utah win</b> → keeps the West's last wild card, guaranteed",
      "<b>Anaheim regulation loss</b> → out of 3rd in the Pacific"],
     "<b>Winnipeg, St. Louis</b> pounce if Utah loses. <b>Seattle/San Jose</b> pounce if Anaheim does",
     "<b>Anaheim</b> has lost 2 straight, outscored 12-6",
     "A Utah regulation win drops Anaheim out officially; it stays 3rd under 3-2-1"),
    ("MIN", "VAN", "10:00", "ESPN+", None,
     "<b>Either result</b> → Minnesota stays 1st in the Central, Vancouver last in the Pacific",
     "No other game tonight can move either team",
     "<b>Streak watch.</b> Minnesota has a 13-game point streak and has won 5 straight", None),
    ("SEA", "SJS", "10:00", "ESPN+", None,
     "<b>Winner</b> → 3rd in the Pacific, if Anaheim loses in regulation",
     "<b>Anaheim</b> (at UTA, 9:00) decides it. <b>Calgary</b> can pass the loser",
     "<b>Seattle</b> has 5 games in hand on San Jose",
     "The winner can take 3rd officially but would still be out under 3-2-1"),
]
STATS = [("14", "<strong>Games today</strong>, from a 1 PM matinee to a pair of 10 PM finishes."),
         ("3", "<strong>Playoff spots can change hands</strong>: the East's last wild card, the West's last, and Pacific 3rd."),
         ("13", "<strong>Minnesota's point streak</strong>, tonight at Vancouver, last in the NHL.")]
BUZZ = {"EDM@CAR": "Matinee", "CHI@CGY": "Reset Button", "PIT@NSH": "Skid Stop", "BUF@FLA": "Hold the Line",
        "NYI@DET": "Wild Card Push", "CBJ@TOR": "Basement Brawl", "WSH@BOS": "Ladder Climb", "PHI@MTL": "Throne Grab",
        "VGK@WPG": "Door Opener", "LAK@OTT": "Throne Grab", "NJD@STL": "Long Shot", "ANA@UTA": "Double Jeopardy",
        "MIN@VAN": "Streak Watch", "SEA@SJS": "Pacific Pounce"}
_t = lambda g: tuple(map(int, g[2].split(":")))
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
            f'<div class="pct"><span style="color:{ca}">{100 - hp:.0f}%</span><span class="lab">WIN PROB</span>'
            f'<span style="color:{ch}">{hp:.0f}%</span></div>')


def bullets(ifs, watch, note, star):
    """Fixed order (outcome, watch, note) with uniform theme markers; no row labels."""
    ifs = ifs if isinstance(ifs, list) else [ifs]
    li = "".join(f"<li>{x}</li>" for x in ifs + [watch, note])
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
    return f"""<div class="card{' star' if s else ''}{' gotn' if g_on else ''}">{hd}
      <div class="match"><span class="tn" style="color:{build.team_ink(a)}">{nm(a)}</span><span class="ts">{sub(a)}</span>
        <span class="at">at</span>
        <span class="tn" style="color:{build.team_ink(h)}">{nm(h)}</span><span class="ts">{sub(h)}</span></div>
      {bar(a, h, hp)}{bullets(i, w, n, s)}</div>"""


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
.page{width:1200px;height:1500px;padding:38px 46px 24px;display:flex;flex-direction:column}
.lora,h1,.tn,.time,.at,.meta .d,.stat b{font-family:Lora,serif;word-spacing:-.14em}
.top{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:3px double var(--ink);padding-bottom:12px}
.kicker{font-size:13px;font-weight:800;letter-spacing:.22em;color:var(--red)}
h1{font-weight:700;font-size:56px;line-height:1.02;margin-top:6px;white-space:nowrap}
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
.bl{list-style:none;margin-top:6px}
.bl li{position:relative;font-size:12.5px;line-height:1.32;padding:2px 0 2px 14px;color:#3B342C}
.bl li::before{content:"";position:absolute;left:0;top:7.5px;width:6px;height:6px;background:var(--red)}
.bl li b{color:var(--ink)}
.k.star{font-size:9px;font-weight:800;letter-spacing:.14em;color:var(--red);margin-right:4px}
.bl li.starline{background:#B4361B10;border-left:2px solid var(--red);margin-top:3px;padding:3px 6px}
.bl li.starline::before{display:none}
.hero .bl li{font-size:14px;padding-left:16px}.hero .bl li::before{top:8.5px;width:7px;height:7px}
.grid{display:grid;grid-template-columns:1fr 1fr;column-gap:30px;flex:1;align-content:space-between;margin-top:4px}
.card{border-top:2px solid var(--ink);padding:7px 0 6px}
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
.compact .card .bar{height:5px;margin-top:6px}
.compact .bl li{line-height:1.26;padding:1px 0 1px 14px}.compact .bl li::before{top:6px}
.compact .bl{margin-top:4px}.compact .card{padding:5px 0 4px}.compact .bl li.starline{padding:2px 6px;margin-top:2px}
.compact .stat{padding:7px 16px 7px 0}.compact .top{padding-bottom:8px}
footer{display:flex;justify-content:space-between;gap:24px;border-top:1px solid var(--ink);padding-top:8px;margin-top:8px;font-size:11px;color:var(--mute);line-height:1.5}
footer b{color:var(--ink)}
"""


def render(out):
    n = len(GAMES) + (1 if HERO else 0)
    density = "roomy" if n <= 6 else ("standard" if n <= 9 else "compact")
    page = f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body><div class="page {density}">
    <header class="top">
      <div><div class="kicker">TONIGHT · {DATE_LABEL} · {n} GAMES</div><h1>{HEADLINE}</h1></div>
      <div class="meta"><div class="d">{DATE_LONG}</div><div class="s">Standings through {THROUGH}</div></div>
    </header>
    <div class="stats">{''.join(f'<div class="stat"><b>{n_}</b><span>{t_}</span></div>' for n_, t_ in STATS)}</div>
    {hero() if HERO else ''}
    <div class="grid">{''.join(card(g) for g in GAMES)}</div>
    <footer>
      <div><b>Standings impact</b> comes from every regulation and OT result of tonight's games run through the standings (NHL tiebreaks).
        <b>★ 3-2-1</b> appears only where a hypothetical playoff flip is possible.</div>
      <div style="text-align:right;white-space:nowrap"><b>Win prob</b> pregame, Sportradar · <b>TV</b> US national<br>Standings: NHL via Hockey-Reference</div>
    </footer></div></body></html>"""
    h = out.with_suffix(".html"); h.write_text(page)
    subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    "--force-device-scale-factor=2", "--window-size=1200,1500", f"--screenshot={out}", h.as_uri()],
                   check=True, capture_output=True)
    print("wrote", out, density)


if __name__ == "__main__":
    render(ROOT / "out/tonight_2026-11-21.png")
