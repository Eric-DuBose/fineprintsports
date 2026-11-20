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
DATE_LABEL, DATE_LONG, THROUGH = "TUESDAY, NOV 17", "Nov 17, 2026", "Nov 16"
SNAP = "data/standings_2026-11-16.csv"
HEADLINE = "Who Wants <em>First Place?</em>"
build.PANEL_BG = "#F4EFE6"
teams = {t["team"]: t for ts in build.compute(build.load_csv(ROOT / SNAP)).values() for t in ts}
DIV = {"Atlantic": "ATLANTIC", "Metropolitan": "METROPOLITAN", "Central": "CENTRAL", "Pacific": "PACIFIC"}
ORD = {1: "1st", 2: "2nd", 3: "3rd"}

# away, home, time ET, national TV, home win %, IF, WATCH, NOTE, ★ (or None)
HERO = ("OTT", "WPG", "7:00", "ESPN+", 45.7,
        ["<b>Ottawa win</b> → 1st in the Atlantic, unless Tampa Bay also wins (then 2nd)",
         "<b>Winnipeg regulation win</b> → Ottawa falls to 3rd, 4th or 5th"],
        "<b>San Jose</b> (vs CGY, 10:00): if Ottawa wins in regulation and San Jose wins, Winnipeg drops out of a playoff spot",
        "Winnipeg has won <b>6 straight</b>. Scheifele: 6-game point streak, Jets' all-time points leader (933). "
        "Ullmark leads the NHL in save % (.939) and GAA (1.47). Tyler Boucher expected to make his NHL debut",
        None)
GAMES = [
    ("EDM", "FLA", "7:00", "ESPN+", 52.6,
     "<b>Florida win</b> → climbs from 5th to anywhere from 1st to 4th in the Atlantic",
     "<b>Tampa Bay, Ottawa, Boston</b>: their results decide where Florida lands",
     "<b>Stanley Cup Final rematch.</b> Edmonton rides a 5-game win streak; Florida lost in OT at Dallas on Sunday", None),
    ("LAK", "BOS", "7:00", "ESPN+", 58.6,
     "<b>Boston win</b> → into the Atlantic's top three, as high as 1st",
     "<b>Tampa Bay, Ottawa</b>: their results decide if it's 1st",
     "<b>Boston wants its crown back.</b> It led the Atlantic on 30 of 49 game days, last on Nov 11. Los Angeles has lost 4 straight", None),
    ("CBJ", "NYI", "7:00", "ESPN+", 56.0,
     "<b>Columbus win</b> → out of last place in the Metropolitan",
     "<b>Washington</b>: an Islanders regulation loss plus a Washington win drops New York to 5th",
     "<b>Opposite directions.</b> Columbus has lost 4 straight; the Islanders come home after a 6-2 win at Anaheim", None),
    ("BUF", "PHI", "7:00", "ESPN+", 46.8,
     "<b>Either result</b> → both teams stay 6th in their divisions",
     "No other game tonight can move either team",
     "<b>Free hockey likely.</b> Philadelphia has a league-high 6 OT/SO losses. Buffalo is 4-4-2 in its last 10", None),
    ("WSH", "TBL", "7:30", "ESPN+", 58.9,
     "<b>Tampa Bay win</b> → stays 1st in the Atlantic, no matter what else happens",
     "<b>A regulation loss</b> opens 1st to Ottawa, Boston and Florida. After an OT loss, only Ottawa can pass",
     "<b>Bounce-back spot.</b> Tampa Bay was shut out at home by Detroit on Saturday. Washington has lost 2 straight", None),
    ("TOR", "CHI", "7:30", "TNT", 42.1,
     "<b>Toronto win</b> → out of last place in the Atlantic",
     "No other game tonight can move either team",
     "<b>McKenna vs Bedard, their first NHL meeting</b>, 100 years to the day after Chicago's first game, also against Toronto. "
     "Bedard has a 3-game point streak; Toronto has lost 6 straight", None),
    ("ANA", "STL", "8:00", "ESPN+", 55.5,
     "<b>Anaheim win or OT loss</b> → keeps 3rd in the Pacific",
     "<b>A regulation loss</b> leaves Anaheim's spot up to San Jose and Winnipeg",
     "<b>Anaheim is rolling</b> after a 6-1 rout of Calgary on Sunday. St. Louis hasn't held a playoff spot since Nov 2",
     "A St. Louis regulation win plus a Winnipeg regulation loss puts St. Louis in under 3-2-1"),
    ("NSH", "MIN", "8:00", "ESPN+", 64.0,
     "<b>Nashville win</b> → 2nd in the Central, guaranteed",
     "<b>Dallas</b> (at VGK): if Nashville loses, in regulation or OT, Dallas can pass it",
     "<b>Can anyone beat Minnesota in regulation?</b> Nobody has in 10 games (8-0-2). Nashville is 7-2-1 in its last 10", None),
    ("DAL", "VGK", "10:00", "TNT", 55.0,
     "<b>Dallas win</b> → out of the wild card and into the Central's top three",
     "<b>Nashville</b> (at MIN) decides whether Dallas lands 2nd or 3rd",
     "<b>Wall vs. power play.</b> Oettinger's NHL-leading 4 shutouts face Vegas's 4th-ranked power play (28.8%). "
     "Marner is 1 assist from 600", None),
    ("CGY", "SJS", "10:00", "ESPN+", None,
     "<b>San Jose win</b> → into a playoff spot, but only with help",
     "<b>Ottawa</b> (regulation win at WPG) or <b>St. Louis</b> (regulation win vs ANA) has to deliver",
     "<b>Late-night stakes.</b> San Jose has won 2 straight and hasn't held a playoff spot since Oct 30",
     "If San Jose gets in, it's still out under 3-2-1 (3 regulation wins)"),
]
# catchy 1-2 word tag per matchup (top-left of each card)
BUZZ = {"OTT@WPG": "Double Stakes", "EDM@FLA": "Cup Rematch", "LAK@BOS": "Crown Chase", "CBJ@NYI": "Basement Escape",
        "BUF@PHI": "Gut Check", "WSH@TBL": "Hold the Throne", "TOR@CHI": "Phenom Duel", "ANA@STL": "Bubble Trouble",
        "NSH@MIN": "Seed Swap", "DAL@VGK": "Breakout Bid", "CGY@SJS": "Backdoor Bid"}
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
    return f"""<div class="card{' star' if s else ''}">{head(a, h, tm, tv)}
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
.roomy .grid{grid-template-columns:1fr}.roomy .bl li{font-size:15px}.roomy .match .tn{font-size:28px}
.compact .card .bar{height:5px;margin-top:6px}
footer{display:flex;justify-content:space-between;gap:24px;border-top:1px solid var(--ink);padding-top:8px;margin-top:8px;font-size:11px;color:var(--mute);line-height:1.5}
footer b{color:var(--ink)}
"""


def render(out):
    n = len(GAMES) + 1
    density = "roomy" if n <= 6 else ("standard" if n <= 9 else "compact")
    page = f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body><div class="page {density}">
    <header class="top">
      <div><div class="kicker">TONIGHT · {DATE_LABEL} · {n} GAMES</div><h1>{HEADLINE}</h1></div>
      <div class="meta"><div class="d">{DATE_LONG}</div><div class="s">Standings through {THROUGH}</div></div>
    </header>
    <div class="stats">
      <div class="stat"><b>4</b><span><strong>Atlantic teams</strong> can finish the night in 1st. The top five are separated by one point.</span></div>
      <div class="stat"><b>1</b><span><strong>game played</strong> is all that keeps Winnipeg ahead of Utah for the West's last wild card.</span></div>
      <div class="stat"><b>0</b><span><strong>3-2-1 playoff flips</strong> since Nov 7. San Jose and St. Louis could end that tonight.</span></div>
    </div>
    {hero()}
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
    render(ROOT / "out/tonight_2026-11-17.png")
