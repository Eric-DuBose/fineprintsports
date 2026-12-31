"""The trade board, day two: what a team loses without a player, and how much each possible new team's playoff chances move with him. On call only; nothing here posts.

    python3 nhl/trades/board.py nhl/trades/data/kucherov-2026-12-31.json nhl/trades/data/kucherov-2026-12-31-fit.json --out out/kuch

The fit file is the average of several fit.py runs (`--mean out.json run1.json run2.json ...` writes it). Ranked by the gain in playoff chance, in the whole points that are printed.
"""
import argparse, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT), str(ROOT / "nhl/players")]


def mean(out, runs):
    J = [json.loads(pathlib.Path(f).read_text()) for f in runs]; assert len({(j["asof"], j["n"], tuple(j["teams"])) for j in J}) == 1
    avg = lambda ds: {k: round(sum(d[k] for d in ds) / len(ds), 5) for k in ds[0]}
    R = dict(player=J[0]["player"], asof=J[0]["asof"], n=J[0]["n"] * len(J), runs=len(J), worth_through=J[0]["worth_through"], old=dict(team=J[0]["old"]["team"], **{k: avg([j["old"][k] for j in J]) for k in ("with_him", "without")}),
             teams={t: {k: avg([j["teams"][t][k] for j in J]) for k in ("before", "after")} for t in J[0]["teams"]})
    pathlib.Path(out).write_text(json.dumps(R, indent=1) + "\n")


def pct(v):
    """A chance in whole points. Never 100% or 0% while there are games left (Eric, Dec 29 2026)."""
    return ">99%" if v >= .995 else "<1%" if v < .005 else f"{int(v * 100 + .5)}%"


def points(v): return min(99, max(1, int(v * 100 + .5)))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("facts"); ap.add_argument("fit"); ap.add_argument("--out", default="out"); A = ap.parse_args()
    from brand import masthead_html, team_logo
    from career import CSS, INK, MUTE, RED, shoot
    import logo_ink
    D, F = (json.loads(pathlib.Path(f).read_text()) for f in (A.facts, A.fit)); T, C, O = F["teams"], D["cap"], F["old"]
    assert set(T) == set(D["teams"]) and F["n"] == D["n"], "the fit and the facts don't match"
    gain = {t: points(d["after"]["playoffs"]) - points(d["before"]["playoffs"]) for t, d in T.items()}
    order = sorted(T, key=lambda t: (-gain[t], -(T[t]["after"]["playoffs"] - T[t]["before"]["playoffs"])))
    rows = ""
    for i, t in enumerate(order, 1):
        b, a, s = T[t]["before"]["playoffs"], T[t]["after"]["playoffs"], C["deadline"][t]
        rows += (f'<tr><td class="t"><i>{i}</i>{team_logo("nhl", t, 40, tight=True)}<span style="color:{logo_ink.NHL[t][0]}">{D["teams"][t]}</span></td><td>{pct(b)}</td><td>{pct(a)}</td>'
                 f'<td>{"+" + str(gain[t]) if gain[t] else "0"}</td><td style="color:{INK if s >= C["hit"] else RED}">${int(s * 10 + .5 + 1e-9) / 10:.1f}M</td></tr>')
        print(i, t, pct(b), pct(a), gain[t], s)
    w, o = O["with_him"], O["without"]; print("old team", pct(w["playoffs"]), pct(o["playoffs"]), round(w["pts"]), round(o["pts"]))
    big = "".join(f'<div><b style="color:{c}">{v}</b><u>{h}</u>{x}</div>' for v, h, x, c in ((pct(w["playoffs"]), "With Kucherov", f"average finish: {round(w['pts'])} points", D["color"]), (pct(o["playoffs"]), "Without him", f"average finish: {round(o['pts'])} points", RED)))
    st = "".join(f"<div><b>{h}</b>{x}</div>" for h, x in D["bottom"])
    html = f"""<!doctype html><meta charset=utf-8><style>{CSS}h1{{font-size:62px}}
.only{{color:#fff;font:500 22px/1.32 Inter;padding:13px 20px 14px;margin-bottom:16px}}.only b{{display:block;font:800 28px/1.2 Inter;letter-spacing:-.02em;margin-bottom:3px}}
.two{{display:grid;grid-template-columns:1fr 1fr 1.25fr;gap:0 26px;padding:2px 0 18px}}.two div{{font:500 20px/1.3 Inter;color:{MUTE}}}.two b{{display:block;font:800 74px/1 Inter;letter-spacing:-.045em}}.two u{{display:block;text-decoration:none;font:700 23px/1.25 Inter;color:{INK};margin:6px 0 1px}}
.two .n{{font:500 21px/1.36 Inter;color:{INK};border-left:1.5px solid #1A161240;padding-left:24px}}.two .n strong{{font-weight:800;display:block;font-size:23px;margin-bottom:3px}}
.fit{{table-layout:auto}}.fit th{{font:700 18px/1.2 Inter;color:{MUTE};padding:0 8px 8px;vertical-align:bottom}}.fit td,.fit td:first-child{{width:auto;font:600 25px/1.1 Inter;padding:1px 8px;white-space:nowrap;height:49px}}.fit td.t{{font-weight:800;font-size:27px;letter-spacing:-.02em;padding-left:0}}.t>*{{vertical-align:middle}}.t img{{margin-right:14px}}.t i{{display:inline-block;width:36px;font:600 20px Inter;color:{MUTE};letter-spacing:0}}
.ct p{{font:500 20px/1.32 Inter;color:{INK};margin-top:5px}}.ct p u{{text-decoration:none;color:{RED}}}.deck b{{font-weight:800;color:{RED}}}.st{{grid-template-columns:repeat({len(D["bottom"])},1fr);flex:none}}.st div{{font-size:20px}}.st b{{font-size:24px}}.src{{font:500 16px/1.2 Inter;color:{MUTE};margin-top:auto}}</style><body>{masthead_html("hockey", center=D["center"])}
<div class="top">{team_logo("nhl", O["team"], 112, tight=True)}<div><h1 style="color:{D["color"]}">{D["title"]}</h1><div class="deck">{D["deck"]}</div></div></div>
<div class="only" style="background:{D["color"]}"><b>{D["only"][0]}</b>{D["only"][1]}</div>
<div class="ct">{D["old_title"]}</div><div class="two">{big}<div class="n">{D["news"]}</div></div>
<div class="ct">{D["fit_title"]}<p>{D["fit_note"]}</p></div><table class="fit"><tr><th style="text-align:left;padding-left:0">Team</th><th>Playoff chance<br>today</th><th>Playoff chance<br>with him added</th><th>Gain</th><th>Relative cap space,<br>March&nbsp;1&nbsp;deadline</th></tr>{rows}</table>
<div class="st">{st}</div><div class="src">{D["source_line"]}</div></body>"""
    shoot(html, f"{A.out}/{D['slug']}-trade-board.png")


if __name__ == "__main__":
    if sys.argv[1] == "--mean": mean(sys.argv[2], sys.argv[3:])
    else: main()
