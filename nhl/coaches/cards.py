"""One-sheets on a coaching change: points above or below the preseason betting line, game by game.

    python3 nhl/coaches/cards.py 2026-12-28 [--out out/coaches]    # reads nhl/coaches/data/<date>.json, draws hiller.png and gallant.png

Expected points = the preseason season-point line, spread evenly over the season (82 games, 84 in 2026-27). Same rule for every coach.
On call only: nothing here posts. Asked for by Eric, Dec 27 2026.
"""
import argparse, csv, json, pathlib, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from brand import masthead_html, team_logo   # noqa: E402

INK, RED, BLUE, SKY, GRAY = "#1A1612", "#B4361B", "#00205B", "#3E7CB8", "#6E655A"


def games(team, season, through, n=None):
    """(goals for, against, went past regulation) for each finished game, in order."""
    rows = csv.DictReader(open(ROOT / f"nhl/game/data/games_{season}.csv"))
    rows = sorted((r for r in rows if team in (r["home"], r["away"]) and r["state"] in ("OFF", "FINAL") and r["date"] <= through), key=lambda r: r["date"])
    return [(int(r["home_score"]), int(r["away_score"]), r["last_period"] != "REG") if r["home"] == team else (int(r["away_score"]), int(r["home_score"]), r["last_period"] != "REG") for r in rows][:n]


def typed(s):
    return [(*map(int, g.rstrip("O").split("-")), g.endswith("O")) for g in s.split()]


def pts(g):
    return 2 if g[0] > g[1] else int(g[2])


def tally(G):
    w = sum(g[0] > g[1] for g in G); o = sum(g[0] < g[1] and g[2] for g in G)
    return f"{w}-{len(G) - w - o}-{o}"


def run(points, line, season):
    """Points above (+) or below (-) the expected pace after each game, from 0."""
    out, t = [0], 0
    for i, p in enumerate(points, 1): t += p; out.append(t - line * i / season)
    return out


def sg(v):
    return f"{'+' if v > 0 else '&minus;'}{abs(v):.1f}"


def chart(lines, lo, hi, n, step, fill=None, notes=(), W=1112, H=560, right=250):
    """lines: (values, color, width, name, sub). A zero line is what was expected."""
    L, T, B = 54, 16, 40
    x = lambda g: L + (W - L - right) * g / n
    y = lambda v: T + (H - T - B) * (hi - v) / (hi - lo)
    s = f'<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" style="display:block">'
    for v in range(int(lo // step + 1) * step, int(hi) + 1, step):
        if v: s += f'<line x1="{L}" x2="{x(n)}" y1="{y(v)}" y2="{y(v)}" stroke="{INK}" stroke-opacity=".12"/>'
        s += f'<text x="{L - 10}" y="{y(v) + 6}" text-anchor="end" font-size="17" font-weight="600" fill="#4A4239">{"+" if v > 0 else "−" if v < 0 else ""}{abs(v)}</text>'
    if fill is not None:
        v = lines[fill][0]; d = " ".join(f"{x(i):.1f},{y(k):.1f}" for i, k in enumerate(v))
        s += f'<polygon points="{x(0)},{y(0)} {d} {x(n)},{y(0)}" fill="{lines[fill][1]}" fill-opacity=".13"/>'
    s += f'<line x1="{L}" x2="{x(n)}" y1="{y(0)}" y2="{y(0)}" stroke="{INK}" stroke-width="2.5"/>'
    for g in range(10, n + 1, 10): s += f'<text x="{x(g)}" y="{H - 10}" text-anchor="middle" font-size="17" font-weight="600" fill="#4A4239">Game {g}</text>'
    for v, c, w, name, sub, dy in lines:
        s += f'<polyline points="{" ".join(f"{x(i):.1f},{y(k):.1f}" for i, k in enumerate(v))}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"/>'
        s += f'<circle cx="{x(n)}" cy="{y(v[-1])}" r="{w + 1}" fill="{c}"/>'
        ty = y(v[-1]) + dy
        s += (f'<text x="{x(n) + 18}" y="{ty}" font-size="27" font-weight="800" fill="{c}">{name} {sg(v[-1]).replace("&minus;", "−")}</text>'
              f'<text x="{x(n) + 18}" y="{ty + 23}" font-size="17" font-weight="600" fill="#4A4239">{sub}</text>')
    for g, v, text, anchor, color in notes:
        for i, t in enumerate(text.split("|")):
            s += f'<text x="{x(g)}" y="{y(v) + 23 * i}" text-anchor="{anchor}" font-size="18" font-weight="700" fill="{color}">{t}</text>'
    return s + "</svg>"


CSS = f"""*{{box-sizing:border-box;margin:0;padding:0}}body{{width:1200px;height:1500px;background:#F4EFE6;color:{INK};font-family:Inter;font-feature-settings:"tnum" 1;padding:26px 44px 22px;display:flex;flex-direction:column}}
svg text{{font-family:Inter}}.top{{display:flex;align-items:center;gap:26px;margin:8px 0 6px}}h1{{font:800 62px/1.02 Inter;letter-spacing:-.035em}}.deck{{font:500 25px/1.36 Inter;margin:8px 0 18px;text-wrap:pretty}}
.ct{{border-top:4px solid {INK};padding:12px 0 8px;font:800 22px/1.2 Inter}}.ct span{{font-weight:500;color:#4A4239}}
table{{width:100%;border-collapse:collapse;border-top:4px solid {INK};margin-top:14px;flex:1}}th{{font:700 17px/1.2 Inter;color:#4A4239;text-align:center;padding:10px 6px 8px;vertical-align:bottom}}td{{border-top:1.5px solid #1A161240;text-align:center;font:700 29px/1.1 Inter;letter-spacing:-.02em;padding:6px;white-space:nowrap}}
th:first-child,td:first-child{{text-align:left;padding-left:0}}td small{{display:block;font:500 17px/1.3 Inter;letter-spacing:0;color:#4A4239;margin-top:3px}}td.n{{font-weight:800}}td.o{{font:600 20px/1.3 Inter;letter-spacing:0;text-align:left}}th.o{{text-align:left}}
.facts{{display:grid;grid-template-columns:repeat(3,1fr);border-top:4px solid {INK};padding:14px 0 14px}}.facts div{{font:500 19px/1.35 Inter;padding-right:22px}}.facts b{{display:block;font:800 25px/1.25 Inter;letter-spacing:-.02em}}
.f{{border-top:2px solid {INK};padding-top:10px;font:500 16px/1.42 Inter;color:#4A4239}}"""
JS = """const{chromium}=require('playwright');(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1200,height:1500},deviceScaleFactor:2});const bad=[];
for(let i=2;i<process.argv.length;i+=2){await p.goto('file://'+process.argv[i]);await p.evaluate(()=>document.fonts.ready);await p.waitForTimeout(250);
const e=await p.evaluate(()=>{const o=[];if(document.body.scrollHeight>1500)o.push('page is '+document.body.scrollHeight+' px tall');
document.querySelectorAll('h1,td,th,svg text,.deck,.f,.pl,.go,.rt').forEach(x=>{const r=x.getBoundingClientRect();if(r.right>1160||r.left<40||x.scrollWidth>x.clientWidth+1&&x.clientWidth)o.push('too wide: '+x.textContent.slice(0,40))});
const t=[...document.querySelectorAll('svg text')].filter(x=>x.closest('svg').getAttribute('width')=='1112').map(x=>[x.getBoundingClientRect(),x.textContent]);
t.forEach(([a,m],i)=>t.slice(i+1).forEach(([c,n])=>{if(a.left<c.right&&c.left<a.right&&a.top+4<c.bottom-4&&c.top+4<a.bottom-4)o.push('overlap: '+m+' / '+n)}));
document.querySelectorAll('img').forEach(x=>{if(!x.naturalWidth)o.push('missing logo')});return o});
if(e.length)bad.push(process.argv[i+1]+': '+e.join('; '));await p.screenshot({path:process.argv[i+1]})}
await b.close();if(bad.length){console.error(bad.join('\\n'));process.exit(1)}})()"""


def page(center, body):
    return f'<!doctype html><meta charset=utf-8><style>{CSS}</style><body>{masthead_html("hockey", center=center)}{body}</body>'


def hiller(D, through):
    H = games("TOR", "20262027", through); n = len(H)
    coaches = [("Hiller", "2026-27", H, 95.5, 84, RED), ("Berube", "2024-25", games("TOR", "20242025", "2025-12-31", n), 102.5, 82, BLUE), ("Keefe", "2019-20", typed(D["keefe"])[:n], 101.5, 82, SKY)]
    assert all(len(c[2]) == n for c in coaches)
    R = {c[0]: run([pts(g) for g in c[2]], c[3], c[4]) for c in coaches}
    rows, F = "", {}
    for name, yr, G, line, gp, col in coaches:
        p = sum(map(pts, G)); gf, ga = sum(g[0] for g in G), sum(g[1] for g in G); F[name] = (tally(G), p, line * n / gp, R[name][-1], gf - ga)
        rows += (f'<tr><td class="n" style="color:{col}">{ {"Hiller": "Jim Hiller", "Berube": "Craig Berube", "Keefe": "Sheldon Keefe"}[name]}<small>{yr}</small></td><td>{tally(G)}</td><td>{p}</td><td>{line * n / gp:.1f}</td>'
                 f'<td class="n" style="color:{col}">{sg(R[name][-1])}</td><td>{sg(gf - ga)[:-2]}<small>{gf} for, {ga} against</small></td></tr>')
    print(F, {k: (round(min(v), 1), v.index(min(v)), round(max(v), 1), v.index(max(v))) for k, v in R.items()})
    lines = [(R["Hiller"], RED, 8, "Hiller", F["Hiller"][0], -2), (R["Berube"], BLUE, 5, "Berube", F["Berube"][0], -26), (R["Keefe"], SKY, 5, "Keefe", F["Keefe"][0], 28)]
    ch = chart(lines, -17, 8, n, 5, fill=0, notes=[(18.2, -5.6, "Nine straight losses,|games 17 to 25", "end", RED), (34.6, -12.6, "Seven straight losses|to end his tenure", "end", RED)], H=575)
    return page("Games through December 26, 2026", f"""<div class="top"><span style="margin:0 -8px 0 -28px">{team_logo("nhl", "TOR", 124, tight=True)}</span><h1>Jim Hiller is out<br>after {n} games</h1></div>
<div class="deck">Oddsmakers expected about {F["Hiller"][2]:.0f} points from Toronto by now. Hiller's team has {F["Hiller"][1]}.<br>The last two Leafs coaches were both at or above pace after {n}.</div>
<div class="ct">Points above or below expected <span>in each coach's first {n} games with Toronto</span></div>{ch}
<table><tr><th>First {n} games</th><th>Record</th><th>Points</th><th>Expected<br>points</th><th>Versus<br>expected</th><th>Goal<br>difference</th></tr>{rows}</table>
<div class="f">Expected points: the preseason betting line for season points (95.5 for Hiller, 102.5 for Berube, 101.5 for Keefe), spread evenly over the season.<br>Keefe took over 23 games into 2019-20, so his line was set under Mike Babcock. Data: NHL. Gamble responsibly. 21+.</div>""")


def rosters(R):
    """The top five scorers and the goaltending he was given on each team, beside the Leafs now."""
    head = body = foot = ""; mean = {}
    for t, name in (("VGK", "Vegas"), ("NYR", "Rangers"), ("TOR", "Leafs now")):
        col = {"VGK": "#333F48", "NYR": "#0033A0", "TOR": BLUE}[t]; r = R[t]; pace = [82 * p / g for _, g, p in r["players"]]; mean[t] = sum(pace) / 5
        g, sv, lg = r["goalie"]
        head += (f'<div class="col"><div class="rt" style="color:{col}">{team_logo("nhl", t, 44, tight=True)}<div>{name}<small>{r["season"]}</small></div></div>'
                 + "".join(f'<div class="pl"><span>{n}</span><b>{v:.0f}</b></div>' for (n, *_), v in zip(r["players"], pace))
                 + f'<div class="pl av" style="color:{col}"><span>Average</span><b>{mean[t]:.0f}</b></div>'
                 f'<div class="go">{g}<br><b>{sv:.3f}'.replace(">0.", ">.") + f'</b> save percentage, league {f"{lg:.3f}"[1:]}</div></div>')
    print({k: round(v, 2) for k, v in mean.items()})
    return f'<div class="ros">{head}</div>', mean


def gallant(D, through):
    n = 40; NAVY, RB = "#333F48", "#0033A0"; cum = [2 * int(r.split("-")[0]) + int(r.split("-")[2]) for r in D["vegas_records"].split()]
    V = run([b - a for a, b in zip([0] + cum, cum)], 68.5, 82); G = games("NYR", "20212022", "2022-06-01", n); N = run([pts(g) for g in G], 95.5, 82)
    H = run([pts(g) for g in games("TOR", "20262027", through, n)], 95.5, 84); ros, m = rosters(D["rosters"])
    rows = ""
    for t, yr, rec, gp, line, end in D["gallant_seasons"]:
        w, l, o = map(int, rec.split("-")); assert w + l + o == gp; p, e = 2 * w + o, line * gp / 82
        rows += (f'<tr><td class="n"><span style="display:flex;align-items:center;gap:10px">{team_logo("nhl", t, 30, tight=True)}<span style="color:{NAVY if t == "VGK" else RB}">{yr}</span></span></td><td>{rec}</td><td>{p}</td>'
                 f'<td class="n" style="color:{"#1E7A4C" if p > e else RED}">{sg(p - e)}</td><td class="o">{end}</td></tr>')
    ch = chart([(V, NAVY, 6, "Vegas", "2017-18, 28-10-2", -2), (N, RB, 6, "Rangers", f"2021-22, {tally(G)}", -2), (H, GRAY, 4, "Hiller", "Toronto, 2026-27", -2)], -18, 28, n, 10, H=330, right=270)
    return page("Vegas 2017-20, Rangers 2021-23", f"""<style>h1{{font-size:50px}}.deck{{font-size:22px;margin:4px 0 12px}}.ct{{padding:9px 0 4px;font-size:21px}}td{{font-size:22px;padding:3px 6px}}td.o{{font-size:18px}}th{{padding:7px 6px 5px;font-size:16px}}table{{margin-top:10px}}
.ros{{display:grid;grid-template-columns:repeat(3,1fr);gap:0 44px}}.rt{{display:flex;align-items:center;gap:8px;font:800 25px/1.1 Inter;letter-spacing:-.02em;margin:2px 0 5px}}.rt small{{display:block;font:500 16px/1.25 Inter;letter-spacing:0;color:#4A4239}}
.pl{{display:flex;justify-content:space-between;font:600 20px/1.2 Inter;border-top:1.5px solid #1A161230;padding:4px 0}}.pl b{{font-weight:700}}.av{{font-weight:800;border-top:2.5px solid {INK};font-size:23px}}.av b{{font-weight:800}}.go{{font:500 17px/1.35 Inter;border-top:1.5px solid #1A161230;padding:6px 0 0;white-space:nowrap}}.go b{{font-weight:800}}</style>
<h1>Gerard Gallant starts fast.<br>It hasn't lasted.</h1>
<div class="deck">Vegas made the Stanley Cup Final in his first season and fired him in his third.<br>The Rangers made the East final in his first season, and he was gone after his second.</div>
<div class="ct">Points above or below expected <span>in the first {n} games of each job</span></div>{ch}
<table><tr><th>Season</th><th>Record</th><th>Points</th><th>Versus expected</th><th class="o">How it ended</th></tr>{rows}</table>
<div class="ct" style="margin-top:8px">The roster he was given <span>top five scorers, points per 82 games</span></div>{ros}<div style="height:10px"></div>
<div class="f">Vegas and Rangers scorers: the season before he arrived. Expected points: the preseason betting line, spread evenly over the season.<br>The 2019-20 row covers his 49 games. Data: NHL. Gamble responsibly. 21+.</div>""")


def main():
    a = argparse.ArgumentParser(); a.add_argument("date"); a.add_argument("--out", default=str(ROOT / "out/coaches")); a = a.parse_args()
    D = json.loads((ROOT / f"nhl/coaches/data/{a.date}.json").read_text()); out = pathlib.Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True); args = []
    with tempfile.TemporaryDirectory() as tmp:
        for name, make in (("hiller", hiller), ("gallant", gallant)):
            h = pathlib.Path(tmp) / f"{name}.html"; h.write_text(make(D, a.date), encoding="utf-8"); args += [str(h), str(out / f"{name}-{a.date}.png")]
        js = pathlib.Path(tmp) / "shot.js"; js.write_text(JS); r = subprocess.run(["node", str(js), *args], capture_output=True, text=True)
    print("\n".join(args[1::2]))
    if r.returncode: raise SystemExit("Layout check failed:\n" + r.stderr)


if __name__ == "__main__":
    main()
