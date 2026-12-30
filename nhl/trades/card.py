"""The trade market page for one player: what he is worth, and the ten teams that gain the most from adding him (fit.py). On call only; nothing here posts.

    python3 nhl/trades/card.py nhl/trades/data/kucherov-2026-12-30.json out/kuch/fit.json --out out/kuch
"""
import argparse, csv, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT), str(ROOT / "nhl/players")]
from brand import masthead_html, team_logo   # noqa: E402
from career import CSS, INK, MUTE, RED, shoot   # noqa: E402
import logo_ink   # noqa: E402

ap = argparse.ArgumentParser(); ap.add_argument("facts"); ap.add_argument("fit"); ap.add_argument("--out", default="out"); A = ap.parse_args()
D, F = json.loads(pathlib.Path(A.facts).read_text()), json.loads(pathlib.Path(A.fit).read_text()); T = F["teams"]
rec = {r["team"]: r for r in csv.DictReader(open(ROOT / f"data/official/standings_{D['standings']}.csv"))}
LIMIT = .25   # Cup odds past 25% are outside what the season simulation was tested on, so no number is printed (docs/process/REVIEW-PATH.md)
pc = lambda v: "&lt;0.1%" if v < .0005 else "25%+" if v > LIMIT else f"{100 * v:.1f}%"
shown = lambda d: round(100 * d["after"]["cup"], 1) - round(100 * d["before"]["cup"], 1)   # the printed odds subtracted, so the row adds up for a reader
ten = sorted(T, key=lambda t: -T[t]["cup_gain"])[:10]
assert set(ten) == set(D["notes"]), (ten, list(D["notes"]))
rows = ""
for i, t in enumerate(ten, 1):
    d, r = T[t], rec[t]; c = logo_ink.NHL[t][0]
    rows += (f'<tr><td class="t"><i>{i}</i>{team_logo("nhl", t, 40, tight=True)}<span style="color:{c}">{r["name"]}</span></td><td>{r["w"]}-{r["l"]}-{r["otl"]}</td><td>{pc(d["before"]["cup"])}</td><td>{pc(d["after"]["cup"])}</td>'
             f'<td class="g">{"Most" if d["after"]["cup"] > LIMIT else f"+{shown(d):.1f}"}</td><td class="n">{D["notes"][t]}</td></tr>')
fill = {f"{t}_{k}": v for t, d in T.items() for k, v in dict(b=pc(d["before"]["cup"]), a=pc(d["after"]["cup"]), pa=f"{100 * d['after']['playoffs']:.1f}%", g=f"{shown(d):.1f}").items()}
val = "".join(f'<div class="{"us" if v[3] else ""}"><b>{v[0]}</b><u>{v[1]}</u>{v[2]}</div>' for v in D["value"])
st = "".join(f"<div><b>{h}</b>{x.format(**fill)}</div>" for h, x in D["bottom"])
html = f"""<!doctype html><meta charset=utf-8><style>{CSS}h1{{font-size:62px}}
.val{{display:grid;grid-template-columns:repeat(5,1fr);gap:0 20px;padding:0 0 16px}}.val div{{font:500 17px/1.3 Inter;color:{MUTE}}}.val b{{display:block;font:800 45px/1 Inter;letter-spacing:-.04em;color:{INK}}}.val .us b{{color:{D["color"]}}}.val u{{display:block;text-decoration:none;font:700 19px/1.25 Inter;color:{INK};margin:6px 0 2px}}
.fit{{table-layout:auto}}.fit th{{font:700 16px/1.2 Inter;color:{MUTE};padding:0 8px 8px;vertical-align:bottom}}.fit td,.fit td:first-child{{width:auto;font:600 21px/1.15 Inter;padding:6.5px 8px;white-space:nowrap;height:66px}}.fit td.t{{font-weight:800;font-size:25px;letter-spacing:-.02em;padding-left:0}}.t>*{{vertical-align:middle}}.t img{{margin-right:12px}}.t i{{display:inline-block;width:32px;font:600 18px Inter;color:{MUTE};letter-spacing:0}}
.fit td.g{{font-weight:800;font-size:27px;color:{D["color"]}}}.fit td.n,.fit th.n{{text-align:left;font-weight:500;font-size:18px;line-height:1.22;padding-left:20px;white-space:normal;padding-right:0}}.fit th.n{{font-weight:700;font-size:16px}}.st div{{font-size:20px}}.st b{{font-size:25px}}</style><body>{masthead_html("hockey", center=D["center"])}
<div class="top">{team_logo("nhl", D["team"], 112, tight=True)}<div><h1 style="color:{D["color"]}">{D["title"]}</h1><div class="deck">{D["deck"]}</div></div></div>
<div class="ct">{D["value_title"]}</div><div class="val">{val}</div>
<div class="ct">{D["fit_title"]}</div><table class="fit"><tr><th style="text-align:left;padding-left:0">Team</th><th>Record</th><th>Cup&nbsp;odds<br>without&nbsp;him</th><th>Cup&nbsp;odds<br>with&nbsp;him</th><th>Gain</th><th class="n">Worth knowing</th></tr>{rows}</table>
<div class="st">{st}</div><div class="f">{D["foot"]}</div></body>"""
shoot(html, f"{A.out}/{D['slug']}-trade-market.png")
