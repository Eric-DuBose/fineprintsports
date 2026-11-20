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
DATE_LABEL, DATE_LONG, THROUGH = "THURSDAY, NOV 19", "Nov 19, 2026", "Nov 18"
SNAP = "data/standings_2026-11-18.csv"
HEADLINE = "Three Teams, <em>One Throne</em>"
build.PANEL_BG = "#F4EFE6"
teams = {t["team"]: t for ts in build.compute(build.load_csv(ROOT / SNAP)).values() for t in ts}
DIV = {"Atlantic": "ATLANTIC", "Metropolitan": "METROPOLITAN", "Central": "CENTRAL", "Pacific": "PACIFIC"}
ORD = {1: "1st", 2: "2nd", 3: "3rd"}

# away, home, time ET, national TV, home win %, IF, WATCH, NOTE, ★ (or None)
HERO = None  # small slates: no separate hero; the GOTN card is marked in place, order stays by start time
GOTN = {"EDM@TBL"}
GAMES = [
    ("LAK", "TOR", "7:00", "ESPN+", 50.4,
     "<b>Toronto win</b> → out of last place in the Atlantic",
     "No other game tonight can move either team",
     "<b>Skid on the line.</b> Toronto has lost 7 straight, all in regulation. Los Angeles shut out Boston on Tuesday", None),
    ("PHI", "OTT", "7:00", "ESPN+", 61.7,
     "<b>Ottawa win</b> → 1st in the Atlantic, unless Tampa Bay also wins (then 2nd)",
     "<b>Tampa Bay</b> (vs EDM) and <b>Montreal</b> (at CAR): a Philadelphia win lets them decide where Ottawa lands",
     "<b>Ottawa is hot</b>: a 6-game point streak, and Tyler Boucher scored the winner in his NHL debut Tuesday", None),
    ("NYI", "WPG", "7:00", "ESPN+", 50.5,
     "<b>Islanders win</b> → within 1 point of Florida for the East's last wild card, with 2 games in hand",
     "<b>St. Louis</b> (at PIT): a Winnipeg loss lets St. Louis pass it for 6th in the Central",
     "<b>Islanders rolling</b>: 3 straight wins, 5 straight games with a point. Winnipeg lost its 6-game win streak Tuesday", None),
    ("STL", "PIT", "7:00", "ESPN+", 49.5,
     "<b>St. Louis win</b> → passes Winnipeg for 6th in the Central, if Winnipeg loses",
     "<b>Winnipeg</b> (vs NYI) decides whether St. Louis climbs",
     "<b>Coming off a track meet.</b> St. Louis outlasted Anaheim 8-6 on Tuesday",
     "A St. Louis regulation win puts it in under 3-2-1, ahead of Utah, no matter what else happens"),
    ("MTL", "CAR", "7:00", "ESPN+", 72.4,
     "<b>Montreal win</b> → as high as 1st in the Atlantic",
     "<b>Ottawa, Tampa Bay</b>: their results decide where Montreal lands. Carolina stays 1st in the Metro either way",
     "<b>Toughest test in the East.</b> Carolina has won 4 straight and is 7-1-1 at home. Montreal is 8-2-1 on the road", None),
    ("BUF", "WSH", "7:00", "ESPN+", 55.2,
     "<b>Washington win</b> → keeps 5th in the Metropolitan",
     "<b>Philadelphia</b> (at OTT): a Washington loss plus a Philadelphia win drops Washington to 6th",
     "<b>Somebody's slump ends.</b> Buffalo is winless in 5; Washington has lost 3 straight", None),
    ("EDM", "TBL", "7:30", "ESPN+ · HULU", 56.2,
     ["<b>Tampa Bay win</b> → keeps 1st in the Atlantic, guaranteed",
      "<b>Tampa Bay loss</b> → can fall as far as 3rd"],
     "<b>Ottawa</b> (vs PHI) and <b>Montreal</b> (at CAR) are waiting. Edmonton stays 1st in the Pacific either way",
     "<b>Road kings vs. home kings.</b> Edmonton is 10-0-1 on the road and has won 6 straight. Tampa Bay is 9-1-0 at home", None),
    ("CBJ", "CHI", "8:00", "ESPN+", 41.2,
     "<b>Columbus win</b> → out of last place in the Metropolitan, if Pittsburgh loses in regulation",
     "<b>Pittsburgh</b> (vs STL) has to lose in regulation",
     "<b>Road woes collide.</b> Columbus has lost 5 straight and is 1-6-0 on the road. Chicago is 6-5-1 at home", None),
    ("MIN", "CGY", "8:00", "ESPN+", 34.0,
     "<b>Calgary win</b> → 4th in the Pacific",
     "<b>Seattle</b> (vs VAN): if Calgary loses in regulation, Seattle can pass it",
     "<b>Streak watch.</b> Minnesota has a 12-game point streak (8-0-2 in its last 10) and has won 4 straight", None),
    ("ANA", "COL", "9:00", "ESPN+", 54.8,
     ["<b>Anaheim regulation win</b> → Colorado drops into a wild-card spot",
      "<b>Colorado win</b> → back to 2nd in the Central, if Dallas loses in regulation"],
     "<b>Dallas</b> (at VGK, 10:00) decides 2nd. Anaheim stays 3rd in the Pacific either way",
     "<b>Bounce-back night.</b> Anaheim lost 8-6 at St. Louis; Colorado lost 4-1 at Utah. Colorado is 7-1-2 at home", None),
    ("VAN", "SEA", "9:40", "ESPN+", None,
     "<b>Seattle win</b> → 5th in the Pacific, if Calgary loses in regulation",
     "<b>Calgary</b> (vs MIN) decides it",
     "<b>Vancouver is feisty</b>: road wins at Vegas and Utah in its last 2. Seattle has lost 3 straight", None),
    ("DAL", "VGK", "10:00", "ESPN+ · HULU", None,
     "<b>Dallas earns a point</b> → stays 2nd in the Central",
     "<b>Colorado</b> (vs ANA): a Dallas regulation loss plus a Colorado win drops Dallas to 3rd",
     "<b>Instant rematch</b>, two nights after Dallas won 4-3 in OT in Vegas. Dallas has won 3 straight; Vegas is winless in 3", None),
]
STATS = [("3", "<strong>Atlantic teams</strong> share 1st at 30 points. All three play tonight."),
         ("10-0-1", "<strong>Edmonton on the road</strong>, tonight at Tampa Bay, which is 9-1-0 at home."),
         ("★", "<strong>One 3-2-1 flip in play</strong>: a St. Louis regulation win in Pittsburgh.")]
BUZZ = {"LAK@TOR": "Skid Watch", "PHI@OTT": "Throne Grab", "NYI@WPG": "Wild Card Push", "STL@PIT": "Flip Switch",
        "MTL@CAR": "Upset Alert", "BUF@WSH": "Slump Buster", "EDM@TBL": "Fortress Test", "CBJ@CHI": "Road Woes",
        "MIN@CGY": "Streak Watch", "ANA@COL": "Bounce Back", "VAN@SEA": "Pacific Scrap", "DAL@VGK": "Instant Rematch"}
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
    render(ROOT / "out/tonight_2026-11-19.png")
