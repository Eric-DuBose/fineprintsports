"""Career in review: one 4:5 page on a player's whole career, season by season. On call only; nothing here posts.

    python3 nhl/players/career.py nhl/players/data/career_8476453.json --out out/career    # facts typed in the JSON are checked against careers.csv

First made for Eric on Dec 30 2026 (Kucherov, the day Tampa Bay suspended him). Regular season totals for finished seasons must match
nhl/players/data/careers.csv or it stops. The table leaves out expected goals: our model starts in 2021-22
and Eric wants a stat only when it covers the whole career (Dec 30 2026). {xg}, {gne} and {above} still work in a talking point.
"""
import argparse, base64, csv, json, pathlib, subprocess, sys
from datetime import date
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT), str(ROOT / "nhl/players")]
from brand import masthead_html, team_logo   # noqa: E402

INK, MUTE, RED = "#1A1612", "#4A4239", "#B4361B"


def facts(f):
    D = json.loads(pathlib.Path(f).read_text()); S = D["seasons"]
    on = {r["season"]: r for r in csv.DictReader(open(ROOT / "nhl/players/data/careers.csv")) if r["player_id"] == str(D["id"])}
    import card_facts as C
    L_all = C.league()[0]; L = L_all[L_all.player_id == D["id"]]; now = max(on)
    x = L.groupby("season").agg(gp=("game_id", "count"), g=("goals", "sum"), a=("assists", "sum"), xg=("ixg", "sum"), gne=("gne", "sum"))
    for s in S:
        k = int(s["season"][:4]) * 10000 + int(s["season"][:4]) + 1
        if s["gp"] == 0: assert str(k) not in on; continue
        want = [s["gp"], s["g"], s["a"]]
        if k in x.index: assert want == [int(x[c][k]) for c in ("gp", "g", "a")], (k, want); s["xg"] = float(x.xg[k])
        if str(k) != now: assert want == [int(on[str(k)][c]) for c in ("gp", "goals", "assists")], (k, want)
    T = {c: sum(s[c] for s in S) for c in ("gp", "g", "a")}; T["p"] = T["g"] + T["a"]
    PO = {c: sum(s["po"][i] for s in S if s.get("po")) for i, c in enumerate(("gp", "g", "a"))}; PO["p"] = PO["g"] + PO["a"]
    assert T == D["check_total"] and PO == D["check_playoffs"], (T, PO)
    xg, gne = float(x.xg.sum()), int(x.gne.sum()); last = L.tail(10)
    if D.get("since"):   # the typed league rank in points over a run of seasons
        r = L_all[L_all.season.between(*D["since"]["seasons"])].groupby("player_id").p.sum(); me = int(r[D["id"]]); assert (int((r > me).sum()) + 1, me) == (D["since"]["rank"], D["since"]["points"]), (int((r > me).sum()) + 1, me)
    print("total", T, "playoffs", PO, "xg", round(xg, 1), "goals with a goalie in net", gne, "last 10:", int(last.p.sum()), "points through", L.date.max())
    return D, S, T, PO, xg, gne


def trophy(which, cx, base, h=43):
    """The photo of a trophy (background already cut out) standing on y = base; nothing when the photo isn't there. The photos aren't ours, so they stay out of this public repo: copy them from the project files, brand/trophies. Eric, Dec 30 2026: real photos, never a drawing."""
    f = ROOT / f"nhl/players/data/trophies/{which}.png"
    if not f.exists(): print("no photo for", which); return ""
    return f'<image href="data:image/png;base64,{base64.b64encode(f.read_bytes()).decode()}" x="{cx - 36}" y="{base - h}" width="72" height="{h}" preserveAspectRatio="xMidYMax meet"/>'


def chart(S, col, W=1112, H=426, L=152):
    cw = (W - L) / len(S); x = lambda i: L + cw * (i + .5); top, bot = 112, H - 8; y = lambda v: bot - (bot - top) * v / 150
    s = f'<svg width="{W}" height="{H}" style="display:block">'
    for v in (0, 50, 100): s += f'<line x1="{L}" x2="{W}" y1="{y(v)}" y2="{y(v)}" stroke="{INK}" stroke-opacity="{.5 if v == 0 else .15}"/><text x="{L - 12}" y="{y(v) + 6 - 6 * (v == 0)}" text-anchor="end" font-size="17" font-weight="600" fill="{MUTE}">{v}</text>'
    runs, run = [], []
    for i, q in enumerate(S):
        if q["gp"]: run.append((x(i), y(q["g"] + q["a"])))
        else: runs.append(run); run = []
    runs.append(run)
    a, b = runs[-1][-2:]; runs[-1] = runs[-1][:-1]                                       # the season under way is a dotted line: it isn't over
    s += f'<line x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}" stroke="{col}" stroke-width="4" stroke-dasharray="2 10" stroke-linecap="round"/>'
    for r in runs: s += f'<polyline points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in r)}" fill="none" stroke="{col}" stroke-width="5" stroke-linejoin="round"/>'
    for i, q in enumerate(S):
        if not q["gp"]:
            for j, t in enumerate(q["note"].split("|")): s += f'<text x="{x(i)}" y="{y(97) + 18 * j}" text-anchor="middle" font-size="15.5" font-weight="600" fill="{MUTE}">{t}</text>'
        else:
            p = q["g"] + q["a"]; now = i == len(S) - 1; near = lambda j: S[j]["g"] + S[j]["a"] if 0 <= j < len(S) and S[j]["gp"] else None
            lt, rt = near(i - 1), near(i + 1); up = rt is not None and rt > p + 5; fall = lt is not None and lt > p + 5; dx = -14 if up and not fall else 16 if fall and not up else 0
            s += f'<circle cx="{x(i)}" cy="{y(p)}" r="8" fill="{"#F4EFE6" if now else col}" stroke="{col}" stroke-width="4"/><text x="{x(i) + dx}" y="{y(p) + (38 if up and fall else -18)}" text-anchor="middle" font-size="26" font-weight="800" fill="{col}">{p}</text>'
            if now: s += f'<text x="{x(i)}" y="{y(p) + 32}" text-anchor="middle" font-size="16" font-weight="600" fill="{MUTE}">so far</text>'
        if q.get("final"):
            ph = trophy("stanley-cup" if q["final"] == "won" else "prince-of-wales", x(i), bot - 3); up = 70 if ph else 26   # the trophy for a trip to the Final stands on the season it belongs to
            s += ph + "".join(f'<text x="{x(i)}" y="{bot - up + 18 * j}" text-anchor="middle" font-size="15.5" font-weight="700" fill="{INK}">{t}</text>' for j, t in enumerate(("Won", "Cup") if q["final"] == "won" else ("Lost", "Final")))
        for j, t in enumerate(q.get("won", [])):
            s += f'<text x="{x(i)}" y="{18 + 21 * j}" text-anchor="middle" font-size="14" font-weight="800" fill="{RED}">{t}</text>'
    return s + "</svg>"


CSS = f"""*{{box-sizing:border-box;margin:0;padding:0}}body{{width:1200px;height:1500px;background:#F4EFE6;color:{INK};font-family:Inter;font-feature-settings:"tnum" 1;padding:26px 44px 20px;display:flex;flex-direction:column}}
svg text{{font-family:Inter}}svg{{flex-shrink:0}}.top{{display:flex;align-items:center;gap:24px;margin:4px 0 14px}}h1{{font:800 66px/1 Inter;letter-spacing:-.04em}}.deck{{font:500 23px/1.34 Inter;margin-top:9px}}
.big{{display:grid;border-top:4px solid {INK};padding:14px 0 16px}}.big div{{font:600 18px/1.25 Inter;color:{MUTE}}}.big b{{display:block;font:800 62px/1 Inter;letter-spacing:-.04em;margin-bottom:5px}}
.ct{{border-top:4px solid {INK};padding:11px 0 14px;font:800 23px/1.2 Inter}}.ct span{{font-weight:500;color:{MUTE}}}
table{{width:100%;border-collapse:collapse;table-layout:fixed}}td{{border-top:1.5px solid #1A161230;text-align:center;font:500 17px/1 Inter;padding:7px 0}}td:first-child{{text-align:left;width:152px;font-size:18px;font-weight:600}}tr.y td{{font-weight:800;border-top:2.5px solid {INK}}}tr.gap td{{border:0;padding:0;height:3px;background:{INK}}}tr.gap+tr td{{border-top:0}}
.st{{display:grid;grid-template-columns:repeat(3,1fr);gap:16px 34px;border-top:4px solid {INK};margin-top:16px;padding-top:15px;flex:1;align-content:space-between}}.st div{{font:500 21px/1.34 Inter}}.st b{{display:block;font:800 27px/1.2 Inter;letter-spacing:-.02em;margin-bottom:3px}}
.st ul{{list-style:none}}.st li{{padding-left:19px;text-indent:-19px}}.st li:before{{content:"\\2022";display:inline-block;width:19px;text-indent:0;font-weight:800}}"""
JS = """const{chromium}=require('playwright');(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1200,height:1500},deviceScaleFactor:2});await p.goto('file://'+process.argv[2]);await p.evaluate(()=>document.fonts.ready);await p.waitForTimeout(250);
const e=await p.evaluate(()=>{const o=[];if(document.body.scrollHeight>1500)o.push('page is '+document.body.scrollHeight+' px tall');document.querySelectorAll('h1,td,th,.big div,.st div,svg text').forEach(x=>{const r=x.getBoundingClientRect();if(r.right>1162||r.left<38||r.bottom>1490)o.push('outside: '+x.textContent.slice(0,40))});
const t=[...document.querySelectorAll('svg text')].map(x=>[x.getBoundingClientRect(),x.textContent]);t.forEach(([a,m],i)=>t.slice(i+1).forEach(([c,n])=>{if(a.left<c.right-1&&c.left<a.right-1&&a.top+5<c.bottom-5&&c.top+5<a.bottom-5)o.push('overlap: '+m+' / '+n)}));
document.querySelectorAll('img').forEach(x=>{if(!x.naturalWidth)o.push('missing logo')});return o});await p.screenshot({path:process.argv[3]});await b.close();if(e.length){console.error(e.join('\\n'));process.exit(1)}})()"""


def talk(h, x, **fill):
    """One talking point: a heading and either a sentence or a list of bullets."""
    return f"<div><b>{h.format(**fill)}</b>" + (x.format(**fill) if isinstance(x, str) else "<ul>" + "".join(f"<li>{t.format(**fill)}</li>" for t in x) + "</ul>") + "</div>"


def shoot(html, png):
    h = pathlib.Path(png).with_suffix(".html").resolve(); h.parent.mkdir(parents=True, exist_ok=True); h.write_text(html); j = h.with_suffix(".cjs"); j.write_text(JS)
    r = subprocess.run(["node", str(j), str(h), str(pathlib.Path(png).resolve())], capture_output=True, text=True); j.unlink()
    print(png, r.stderr.strip() or "ok")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("facts"); ap.add_argument("--out", default="out/career"); A = ap.parse_args()
    D, S, T, PO, xg, gne = facts(A.facts); col = D["color"]
    fill = dict(xg=f"{xg:.1f}", gne=gne, en=sum(s['g'] for s in S if 'xg' in s) - gne, above=f"{gne - xg:+.1f}", pog=PO["g"], poa=PO["a"], pop=PO["p"], pogp=PO["gp"])
    big = [(f"{T['g']}", "goals"), (f"{T['a']}", "assists"), (f"{T['p']:,}", "points"), (f"{T['gp']}", "games")]
    B = "".join(f'<div><b style="color:{col}">{v}</b>{k}<br>{n}</div>' for (v, k), n in zip(big, D["big_notes"])) + "".join(f'<div><b style="color:{col}">{v}</b>{n}</div>' for v, n in D["big_extra"])
    row = lambda n, f: f"<tr><td>{n}</td>" + "".join(f"<td>{f(s)}</td>" for s in S) + "</tr>"; g = lambda k: (lambda s: s[k] if s["gp"] else "–")
    born = next(date.fromisoformat(r["birth_date"]) for r in csv.DictReader(open(ROOT / "nhl/players/data/bios.csv")) if r["player_id"] == str(D["id"]))
    run = 0
    for s in S: run += s["g"] + s["a"]; s["run"], s["age"] = run, int(s["season"][:4]) - born.year + ((born.month, born.day) <= (1, 31))   # age on January 31 of the season, the usual hockey convention
    gap = f'<tr class="gap"><td colspan="{len(S) + 1}"></td></tr>'
    tab = ('<table><tr class="y"><td>Season</td>' + "".join(f"<td>{s['season'][2:]}</td>" for s in S) + "</tr>" + row("Age", lambda s: s["age"]) + gap
           + row("Games", g("gp")) + row("Goals", g("g")) + row("Assists", g("a")) + row("Points", lambda s: s["g"] + s["a"] if s["gp"] else "–")
           + row("Points per game", lambda s: f"{(s['g'] + s['a']) / s['gp']:.2f}" if s["gp"] else "–") + gap
           + row("Playoff points", lambda s: s["po"][1] + s["po"][2] if s.get("po") else "–") + row("Career points", lambda s: f"{s['run']:,}") + "</table>")
    st = "".join(talk(h, t, **fill) for h, t in D["standouts"])
    html = f"""<!doctype html><meta charset=utf-8><style>{CSS}.big{{grid-template-columns:{D["big_cols"]}}}</style><body>{masthead_html("hockey", center=D["center"])}
<div class="top">{team_logo("nhl", D["team"], 124, tight=True)}<div><h1 style="color:{col}">{D["name"]}</h1><div class="deck">{D["deck"]}</div></div></div>
<div class="big">{B}</div><div class="ct">{D["chart_title"]}</div>{chart(S, col)}{tab}<div class="st">{st}</div></body>"""
    shoot(html, f"{A.out}/{D['slug']}-career.png")
