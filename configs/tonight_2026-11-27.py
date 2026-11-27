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
DATE_LABEL, DATE_LONG, THROUGH = "FRIDAY, NOV 27", "Nov 27, 2026", "Nov 25"
SNAP = "data/standings_2026-11-25.csv"
HEADLINE = "Black Friday <em>Doorbusters</em>"
build.PANEL_BG = "#F4EFE6"
teams = {t["team"]: t for ts in build.compute(build.load_csv(ROOT / SNAP)).values() for t in ts}
DIV = {"Atlantic": "ATLANTIC", "Metropolitan": "METROPOLITAN", "Central": "CENTRAL", "Pacific": "PACIFIC"}
ORD = {1: "1st", 2: "2nd", 3: "3rd"}

# away, home, time ET, national TV, home win %, IF, WATCH, NOTE, ★ (or None)
HERO = None
GOTN = {"OTT@TBL"}
GAMES = [
    ("TOR", "BOS", "1:00", "ESPN+", 59.3,
     ["<b>Boston win</b> → 3rd in the Atlantic, guaranteed (2nd if Tampa Bay loses in regulation)",
      "<b>Boston regulation loss</b> → drops to the last wild card if Florida earns a point"],
     "<b>Toronto win</b> → out of last in the Atlantic, unless Detroit (at CBJ) also wins",
     "<b>Toronto</b> won Monday for the first time in 10 games", None),
    ("CGY", "NJD", "1:00", "ESPN+", 72.6,
     "<b>Calgary win</b> → 3rd in the Pacific, if Anaheim loses in regulation",
     "<b>Anaheim</b> (vs LAK, 4:00) holds the key. New Jersey stays 2nd in the Metro either way",
     "<b>New Jersey</b> is 7-3-0 in its last 10. Calgary won 6-3 at Pittsburgh Wednesday", None),
    ("UTA", "NSH", "1:00", "ESPN+", 48.9,
     ["<b>Utah win</b> → into the West's last wild card, if Winnipeg and St. Louis both fail to win",
      "<b>Nashville</b> stays in a playoff spot no matter what"],
     "<b>Winnipeg</b> (at NYI) and <b>St. Louis</b> (vs DAL) decide Utah's fate",
     "<b>Utah</b> ended Minnesota's 15-game point streak Wednesday", None),
    ("DAL", "STL", "2:00", "ESPN+", 44.0,
     ["<b>St. Louis win</b> → into the West's last wild card, unless Winnipeg also wins",
      "<b>Dallas win</b> → stays 2nd in the Central, guaranteed"],
     "<b>Winnipeg</b> (at NYI, 7:30) plays last and can take it back",
     "<b>Dallas</b>'s 5-game win streak ended Wednesday. St. Louis has a 5-game point streak", None),
    ("DET", "CBJ", "3:00", "ESPN+", 54.5,
     "<b>Either result</b> → Columbus stays 7th in the Metro; Detroit stays out",
     "<b>Toronto</b> (at BOS): a Detroit loss plus a Toronto win drops Detroit to last in the Atlantic",
     "<b>Detroit</b> beat Vancouver 5-1 Wednesday. Columbus lost in a shootout", None),
    ("VAN", "PHI", "3:00", "ESPN+", 68.7,
     "<b>Philadelphia regulation loss</b> → falls to 6th in the Metro if Washington wins",
     "<b>Washington</b> (vs FLA). Vancouver stays last in the Pacific either way",
     "<b>Vancouver</b> has the NHL's fewest points (13)", None),
    ("FLA", "WSH", "3:00", "ESPN+", 48.6,
     "<b>Florida win</b> → 3rd in the Atlantic if Boston loses (2nd if Tampa Bay also loses in regulation)",
     "<b>Washington win</b> → 5th in the Metro, if Philadelphia loses in regulation",
     "<b>Florida</b> has won 2 straight, including 5-3 over Ottawa", None),
    ("OTT", "TBL", "3:00", "ESPN+", 56.1,
     ["<b>Tampa Bay earns a point</b> → stays 2nd in the Atlantic, guaranteed",
      "<b>Ottawa</b> stays 1st either way"],
     "<b>Boston</b> (vs TOR) and <b>Florida</b> (at WSH) can pass Tampa Bay on a regulation loss",
     "<b>Ottawa</b>'s 9-game point streak ended at Florida. Tampa Bay has lost 2 straight", None),
    ("COL", "MIN", "4:00", "ESPN+", 53.5,
     ["<b>Colorado win</b> → 2nd in the Central, if Dallas loses",
      "<b>Minnesota</b> stays 1st either way"],
     "<b>Dallas</b> (at STL). Nashville and Utah (1:00) set the floor for Colorado",
     "<b>Minnesota</b> is coming off its first regulation loss in 16 games", None),
    ("VGK", "SJS", "4:00", "ESPN+", 34.4,
     ["<b>San Jose win</b> → 3rd in the Pacific, if Anaheim loses in regulation and Calgary doesn't win",
      "<b>Vegas</b> stays 2nd either way"],
     "<b>Anaheim</b> (vs LAK) and <b>Calgary</b> (at NJD)",
     "<b>Vegas</b> has a 4-game point streak. San Jose has been outscored 12-2 in its last 2", None),
    ("LAK", "ANA", "4:00", "ESPN+", None,
     ["<b>Anaheim earns a point</b> → keeps 3rd in the Pacific, guaranteed",
      "<b>Anaheim regulation loss</b> → Calgary, San Jose or Seattle can take 3rd"],
     "<b>Calgary</b> (at NJD), <b>San Jose</b> (vs VGK), <b>Seattle</b> (at EDM, 8:00)",
     "<b>Anaheim</b> won 7-0 Wednesday, snapping a 4-game skid", None),
    ("NYR", "CHI", "5:30", "TNT", None,
     "<b>Rangers win</b> → back to 3rd in the Metro, if the Islanders lose in regulation",
     "<b>Islanders</b> (vs WPG, 7:30) play later and decide it",
     "<b>Chicago</b> has won 3 straight. The Rangers have been outscored 10-3 in their last 2",
     "The Rangers stay 3rd under 3-2-1 unless they lose in regulation and the Islanders win in regulation"),
    ("WPG", "NYI", "7:30", "ESPN+", None,
     ["<b>Islanders earn a point</b> → keep 3rd in the Metro",
      "<b>Winnipeg win</b> → keeps its playoff spot; a loss opens the door"],
     "<b>Rangers</b> (at CHI) need an Islanders regulation loss",
     "<b>Winnipeg</b> is 8-1-1 in its last 10 with a 4-game point streak",
     "An Islanders regulation win puts them in under 3-2-1 too; an OT or shootout result doesn't"),
    ("PIT", "BUF", "8:00", "TNT", None,
     "<b>Either result</b> → Buffalo stays 6th in the Atlantic, Pittsburgh last in the Metro",
     "No other game today can move either team",
     "<b>Pittsburgh</b> has lost 5 straight in regulation. Buffalo has won 2 straight", None),
    ("SEA", "EDM", "8:00", "ESPN+", None,
     "<b>Seattle win</b> → 3rd in the Pacific, if Anaheim loses in regulation and Calgary and San Jose don't win",
     "<b>Edmonton</b> stays 1st either way",
     "<b>Edmonton</b> is 0-3-1 in its last 4. Seattle has 4-5 games in hand on the Pacific pack", None),
]
STATS = [("15", "<strong>Games on Black Friday</strong>, from 1 PM to 8 PM puck drops."),
         ("3", "<strong>Playoff spots can change hands</strong>: Metro 3rd, the West's last wild card, Pacific 3rd."),
         ("5", "<strong>Straight regulation losses</strong> for Pittsburgh, at Buffalo on TNT.")]
BUZZ = {"TOR@BOS": "Matinee", "CGY@NJD": "Pacific Pounce", "UTA@NSH": "Long Shot", "DAL@STL": "Seat Grab",
        "DET@CBJ": "Basement Bout", "VAN@PHI": "Ladder Watch", "FLA@WSH": "Ladder Climb", "OTT@TBL": "Hold the Line",
        "COL@MIN": "Heavyweights", "VGK@SJS": "Long Shot", "LAK@ANA": "Hold the Line", "NYR@CHI": "Seat Chase",
        "WPG@NYI": "Double Stakes", "PIT@BUF": "Skid Stop", "SEA@EDM": "Last Call"}
_t = lambda g: (lambda h, m: ((h + 12) if h < 11 else h, m))(*map(int, g[2].split(":")))  # "12:30" is noon; 1:00-10:59 are PM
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
/* solo: a one- or two-game night gets poster-size type */
.solo .grid{align-content:center}.solo .card{padding:36px 0 30px}
.solo .match .tn,.solo .card.gotn .tn{font-size:96px}.solo .match .ts{font-size:22px}.solo .match .at{font-size:40px}
.solo .card .bar{height:16px;margin-top:22px}.solo .pct{font-size:24px;margin-top:8px}.solo .pct .lab{font-size:14px}
.solo .bl{margin-top:26px}.solo .bl li{font-size:30px;line-height:1.4;padding:8px 0 8px 34px}.solo .bl li::before{top:24px;width:13px;height:13px}
.solo .time{font-size:36px}.solo .tv{font-size:17px;padding:5px 11px}.solo .tag{font-size:17px;padding:6px 12px}
.compact .card .bar{height:5px;margin-top:6px}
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
footer{display:flex;justify-content:space-between;gap:24px;border-top:1px solid var(--ink);padding-top:8px;margin-top:8px;font-size:11px;color:var(--mute);line-height:1.5}
footer b{color:var(--ink)}
"""


def render(out):
    n = len(GAMES) + (1 if HERO else 0)
    density = ("roomy solo" if n <= 2 else "roomy" if n <= 4 else "roomy snug") if n <= 6 else ("standard" if n <= 9 else "compact" if n <= 12 else "compact dense")
    page = f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body><div class="page {density}">
    <header class="top">
      <div><div class="kicker">TONIGHT · {DATE_LABEL} · {n} GAME{'' if n == 1 else 'S'}</div><h1>{HEADLINE}</h1></div>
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
    render(ROOT / "out/tonight_2026-11-27.png")
