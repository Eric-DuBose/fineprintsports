"""The NHL's five best and five worst defenses, offenses and special teams: one ranked table per image.

    python3 nhl/rankings/cards.py 2026-12-22 [--out out/rankings]     # reads nhl/rankings/data/<date>.json, draws six PNGs

Layout approved by Eric Dec 25 2026 (the five best defenses): titles once at the top with the NHL average, numbers centered on the left, the score,
then a short write-up on the right; the score's own inputs are shaded; two plain footer lines. The scores are modeled by the Statistician, never hand-weighted.
One date at a time: a recurring version needs a whitepaper and a registry entry first (Model Reviewer, Dec 25 2026). Write-ups are hand-checked for the date, so a new date needs new ones: a missing write-up stops the draw.
On call only: nothing here posts.
"""
import argparse, datetime, json, pathlib, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from brand import masthead_html, team_logo   # noqa: E402
from logo_ink import NHL   # noqa: E402

NAME = dict(ANA="Anaheim Ducks", BOS="Boston Bruins", BUF="Buffalo Sabres", CAR="Carolina Hurricanes", CBJ="Columbus Blue Jackets", CGY="Calgary Flames", CHI="Chicago Blackhawks", COL="Colorado Avalanche",
            DAL="Dallas Stars", DET="Detroit Red Wings", EDM="Edmonton Oilers", FLA="Florida Panthers", LAK="Los Angeles Kings", MIN="Minnesota Wild", MTL="Montreal Canadiens", NJD="New Jersey Devils",
            NSH="Nashville Predators", NYI="New York Islanders", NYR="New York Rangers", OTT="Ottawa Senators", PHI="Philadelphia Flyers", PIT="Pittsburgh Penguins", SEA="Seattle Kraken", SJS="San Jose Sharks",
            STL="St. Louis Blues", TBL="Tampa Bay Lightning", TOR="Toronto Maple Leafs", UTA="Utah Mammoth", VAN="Vancouver Canucks", VGK="Vegas Golden Knights", WPG="Winnipeg Jets", WSH="Washington Capitals")
TWO = {"CBJ", "DET", "TOR", "VGK"}   # nicknames of two words
REL = lambda share: lambda season: abs(season) * share   # a change smaller than this prints a flat mark
ABS = lambda size: lambda season: size
FEW = "Expected goals: what an average team scores on the same shots. High-quality chance: 15% or better to score.<br>Team goals leave out empty nets and shootouts."
LUCK = "It uses the shaded columns, mostly expected goals. Some of any record is luck, so scores sit closer to average."
STEPS = [("1. The shots", 2), ("2. Their value", 2), ("3. The goalies", 1), ("4. The result", 1)]
CARDS = dict(
    defense=dict(best="The NHL's five best defenses", worst="The NHL's five worst defenses", label="Defense score", fmt="{:.2f}", per="Per game", steps=STEPS, foot=FEW,
                 deck="goals a game we'd expect this defense to allow. Lower is better.<br>" + LUCK,
                 cols=[("sog", "Shots allowed", "{:.1f}", REL(.03)), ("hq", "High-quality chances", "{:.1f}", REL(.03)), ("x5", "Expected goals, 5&#8209;on&#8209;5", "{:.2f}", REL(.03)),
                       ("xa", "Expected goals, total", "{:.2f}", REL(.03)), ("gs", "Goals saved vs. expected", "{:+.2f}", ABS(.05)), ("gne", "Goals allowed", "{:.2f}", REL(.03))], shade=("xa", "gs")),
    offense=dict(best="The NHL's five best offenses", worst="The NHL's five worst offenses", label="Offense score", fmt="{:.2f}", per="Per game", foot=FEW,
                 steps=STEPS[:2] + [("3. The finish", 1), STEPS[3]], deck="goals a game we'd expect this offense to score. Higher is better.<br>" + LUCK,
                 cols=[("sog", "Shots", "{:.1f}", REL(.03)), ("hq", "High-quality chances", "{:.1f}", REL(.03)), ("x5", "Expected goals, 5&#8209;on&#8209;5", "{:.2f}", REL(.03)),
                       ("xa", "Expected goals, total", "{:.2f}", REL(.03)), ("fin", "Goals vs. expected", "{:+.2f}", ABS(.05)), ("gne", "Goals scored", "{:.2f}", REL(.03))], shade=("xa", "fin")),
    special=dict(best="The NHL's five best special teams", worst="The NHL's five worst special teams", label="Special teams score", fmt="{:+.0f}", per="Success rate", steps=[("Power play", 3), ("Penalty kill", 3)],
                 deck="goals above or below average over 82 games, if every team got equal special teams time.<br>It uses the shaded columns. Expected rates count most, because hot finishing and hot goalies cool off.",
                 foot="Expected: the rate with average finishing and average goaltending on the same shots, before finishing or saves are added.<br>Shorthanded goals count in the score.",
                 cols=[("xpp", "Expected power play", "{:.1f}%", REL(.03)), ("ppf", "Finishing", "{:+.1f}", ABS(.5)), ("pp", "Power play", "{:.1f}%", REL(.03)),
                       ("xpk", "Expected penalty kill", "{:.1f}%", REL(.01)), ("pks", "Saves", "{:+.1f}", ABS(.5)), ("pk", "Penalty kill", "{:.1f}%", REL(.01))], shade=("xpp", "ppf", "xpk", "pks")))

CSS = """*{box-sizing:border-box;margin:0;padding:0}body{width:1200px;height:1500px;background:#F4EFE6;color:#1A1612;font-family:Inter;font-feature-settings:"tnum" 1;padding:24px 44px 20px;display:flex;flex-direction:column}
h1{font:800 50px/1.05 Inter;letter-spacing:-.025em;margin:4px 0 8px}.deck{font:500 20px/1.35 Inter;margin-bottom:14px}
.g{display:grid;grid-template-columns:128px 62px repeat(6,85px) 118px minmax(0,1fr)}
.c{display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center}.k{background:#1A16120B}
.h{border-top:4px solid #1A1612}.h .c{font:700 16px/1.2 Inter;padding:4px 2px}.band .c{color:#B4361B;padding-top:10px}.two{grid-column:span 2}.av .c{padding-bottom:10px}.av .team{font-weight:500}
section{border-top:2px solid #1A1612;flex:1}
.lg{display:flex;align-items:center;gap:8px;margin-bottom:8px}.n{font:800 34px/1 Inter}.n.wide{font-size:29px;letter-spacing:-.04em}h2{font:800 22px/1.1 Inter;letter-spacing:-.02em}
.v{font:700 26px/1 Inter;letter-spacing:-.02em;margin-bottom:8px}.chip{font:700 16px/1 Inter;padding:5px 9px;border-radius:5px;margin-bottom:16px}.l{font:500 16px/1.35 Inter;color:#4A4239;white-space:nowrap}.l b{color:#1A1612;font-weight:700}.l i{font-style:normal;font-size:14px}
.lab .v,.lab .chip,.lab .l{font-weight:500;font-size:16px;color:#4A4239;letter-spacing:0}.lab .v{line-height:26px}
.pct .c:not(.lab) .v{font-size:22px;line-height:26px}.pct .c:not(.lab) .l b{font-size:15px}
.big{font:700 42px/1 Inter;letter-spacing:-.02em;margin-bottom:12px}.w{padding:0 0 0 8px}p{font:500 18px/1.36 Inter;text-wrap:balance}
.f{border-top:2px solid #1A1612;padding-top:10px;font:500 16px/1.4 Inter;color:#4A4239}"""
JS = """const{chromium}=require('playwright');(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1200,height:1500},deviceScaleFactor:2});const bad=[];
for(let i=2;i<process.argv.length;i+=2){await p.goto('file://'+process.argv[i]);await p.evaluate(()=>document.fonts.ready);await p.waitForTimeout(250);
const e=await p.evaluate(()=>{const o=[];if(document.body.scrollHeight>1500)o.push('page is '+document.body.scrollHeight+' px tall');
document.querySelectorAll('.c,h1,h2,p,.l,.v,.big,.deck,.f').forEach(x=>{if(x.scrollWidth>x.clientWidth+1||x.getBoundingClientRect().right>1157)o.push('too wide: '+x.textContent.slice(0,40))});
document.querySelectorAll('section').forEach(s=>{s.querySelectorAll('p,.team h2').forEach(x=>{const a=x.getBoundingClientRect(),b=s.getBoundingClientRect();if(a.top<b.top+4||a.bottom>b.bottom-2)o.push('too tall: '+x.textContent.slice(0,40))})});
document.querySelectorAll('img').forEach(x=>{if(!x.naturalWidth)o.push('missing logo')});return o});
if(e.length)bad.push(process.argv[i+1]+': '+e.join('; '));await p.screenshot({path:process.argv[i+1]})}
await b.close();if(bad.length){console.error(bad.join('\\n'));process.exit(1)}})()"""


def nth(n):
    return f"{n}{'th' if 10 < n % 100 < 14 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def chip(rank, ink):
    """League rank on the team's color: the better the rank, the deeper the color."""
    a = 1 if rank <= 5 else .8 if rank <= 10 else .45 if rank <= 16 else .22
    bg = [round(a * int(ink[i:i + 2], 16) + (1 - a) * p) for i, p in zip((1, 3, 5), (244, 239, 230))]
    return f'<span class="chip" style="background:rgb{tuple(bg)};color:{"#fff" if a >= .8 else "#1A1612"}">{nth(rank)}</span>'


def trend(season, last, high_good, flat):
    d = (last - season) * (1 if high_good else -1)
    color, mark = ("#6E655A", "&#9644;") if abs(last - season) < flat(season) else ("#1E7A4C", "&#9650;") if d > 0 else ("#B4361B", "&#9660;")
    return f'<i style="color:{color}">{mark}</i>'


def zero(s):
    return s.lstrip("+-") if s.strip("+-0.%") == "" else s


def page(kind, end, D, day):
    C, S = CARDS[kind], D["scores"][kind]
    T = S["teams"]; order = sorted(T, key=lambda t: T[t]["rank"]); teams = order[:5] if end == "best" else order[:-6:-1]
    put = lambda f, v: zero(f.format(v)); shade = lambda k: " k" if k in C["shade"] else ""
    rows = ""
    for t in teams:
        r, ink = T[t], NHL[t][0]; city, nick = NAME[t].rsplit(" ", 2 if t in TWO else 1)[0], " ".join(NAME[t].split(" ")[-2 if t in TWO else -1:])
        if not r.get("why"): raise SystemExit(f"{kind}: no write-up for {t}")
        cells = "".join(f'<div class="c{shade(k)}"><div class="v">{put(f, r["cols"][k]["value"])}</div>{chip(r["cols"][k]["rank"], ink)}<div class="l"><b>{put(f, r["cols"][k]["last10"])}</b> '
                        f'{trend(r["cols"][k]["value"], r["cols"][k]["last10"], S["higher"][k], flat)}<br>{nth(r["cols"][k]["last10_rank"])}</div></div>' for k, _, f, flat in C["cols"])
        rows += (f'<section class="g"><div class="c team"><div class="lg"><span class="n{" wide" if r["rank"] > 9 else ""}">{r["rank"]}</span>{team_logo("nhl", t, 54 if r["rank"] < 10 else 50, tight=True)}</div>'
                 f'<h2 style="color:{ink}">{city}<br>{nick}</h2></div><div class="c lab"><div class="v">Season</div><span class="chip">Rank</span><div class="l">Last 10<br>Rank</div></div>{cells}'
                 f'<div class="c"><div class="big" style="color:{ink}">{put(C["fmt"], r["score"])}</div><div class="l">95% range<br><b>{put(C["fmt"], r["lo"])} to {put(C["fmt"], r["hi"])}</b></div></div>'
                 f'<div class="c w"><p>{r["why"].replace("5-on-", "5&#8209;on&#8209;")}</p></div></section>')
    band, i = "", 0
    for name, n in C["steps"]:   # the band repeats the shading of the columns under it
        ks = [k for k, *_ in C["cols"]][i:i + n]; i += n; stops = ",".join(f'{"#1A16120B" if k in C["shade"] else "transparent"} {j * 100 / n:.3f}% {(j + 1) * 100 / n:.3f}%' for j, k in enumerate(ks))
        band += f'<div class="c" style="grid-column:span {n};background:linear-gradient(90deg,{stops})">{name}</div>'
    head = "".join(f'<div class="c{shade(k)}">{n}</div>' for k, n, *_ in C["cols"]); avg = "".join(f'<div class="c{shade(k)}">{put(f, S["average"][k])}</div>' for k, _, f, _ in C["cols"])
    d = datetime.date.fromisoformat(day)
    return f"""<!doctype html><meta charset=utf-8><style>{CSS}</style><body class="{"pct" if kind == "special" else ""}">{masthead_html("hockey", center=f"Games through {d:%B} {d.day}, {d.year}")}
<h1>{C[end]}</h1><div class="deck"><b>{C["label"]}</b>: {C["deck"]}</div>
<div class="h"><div class="g band"><div class="two"></div>{band}<div></div><div></div></div>
<div class="g"><div class="c team two">{C["per"]}</div>{head}<div class="c">{C["label"]}</div><div class="c w">Why</div></div>
<div class="g av"><div class="c team two">NHL average</div>{avg}<div class="c">{put(C["fmt"], S["score_average"])}</div><div></div></div></div>
{rows}<div class="f">{C["foot"]} {S["close"][end == "worst"]} Data: NHL.</div></body>"""


def main():
    a = argparse.ArgumentParser(); a.add_argument("date"); a.add_argument("--out", default=str(ROOT / "out/rankings")); a = a.parse_args()
    D = json.loads((ROOT / f"nhl/rankings/data/{a.date}.json").read_text()); out = pathlib.Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True); args = []
    with tempfile.TemporaryDirectory() as tmp:
        for kind in CARDS:
            for end in ("best", "worst"):
                h = pathlib.Path(tmp) / f"{kind}_{end}.html"; h.write_text(page(kind, end, D, a.date), encoding="utf-8"); args += [str(h), str(out / f"nhl-five-{end}-{kind}-{a.date}.png")]
        js = pathlib.Path(tmp) / "shot.js"; js.write_text(JS); r = subprocess.run(["node", str(js), *args], capture_output=True, text=True)
    if r.returncode: raise SystemExit("Layout check failed:\n" + r.stderr)
    print("\n".join(args[1::2]))


if __name__ == "__main__":
    main()
