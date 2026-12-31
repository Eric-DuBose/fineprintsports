"""Career milestone tribute: one 4:5 page, the climb to a round number coloured by team. On call only; nothing here posts.

    python3 nhl/players/milestone.py nhl/players/data/milestone_8478550.json --out out/milestone

First made for Eric on Dec 31 2026 (Panarin's 1,000th point). Same look as career.py, which holds his rules for these pages.
Every season is checked against careers.csv and the team totals, big numbers and table are all added up from the seasons.
"stat": "gp" makes it a climb to a number of games instead of points (Hedman and Carlson's 1,200th, same day). "today" is a game
careers.csv doesn't have yet: it is taken off this season before the check, so drop it once careers.csv has caught up.
A season can carry "final" (won or lost) for the trophy photo and "won" for awards, as in career.py.
"""
import argparse, csv, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT), str(ROOT / "nhl/players")]
from brand import masthead_html, team_logo   # noqa: E402
from career import CSS, INK, MUTE, shoot, talk, trophy   # noqa: E402


def facts(f):
    D = json.loads(pathlib.Path(f).read_text()); S = D["seasons"]
    on = {r["season"]: r for r in csv.DictReader(open(ROOT / "nhl/players/data/careers.csv")) if r["player_id"] == str(D["id"])}
    assert len(on) == len(S)
    T = {}
    for s in S:
        for c in ("gp", "g", "a"): s[c] = sum(p[c] for p in s["parts"])
        t = D.get("today", {}) if s is S[-1] else {}
        y = int(s["season"][:4]); r = on[f"{y}{y + 1}"]
        assert [s[c] - t.get(c, 0) for c in ("gp", "g", "a")] == [int(r[c]) for c in ("gp", "goals", "assists")], s["season"]
        for p in s["parts"]:
            t = T.setdefault(p["team"], dict(gp=0, p=0)); t["gp"] += p["gp"]; t["p"] += p["g"] + p["a"]
    tot = {c: sum(s[c] for s in S) for c in ("gp", "g", "a")}; tot["p"] = tot["g"] + tot["a"]
    assert tot == D["check_total"], tot
    for q in D["ranks"]:   # league ranks typed in the talking points: total points from a season on, among players still active
        n = {}
        for r in csv.DictReader(open(ROOT / "nhl/players/data/careers.csv")):
            if int(r["season"]) >= q["since"]: n[r["player_id"]] = n.get(r["player_id"], 0) + int(r["points"])
        me = n[str(D["id"])]; assert (me, 1 + sum(v > me for v in n.values())) == (q["points"], q["rank"]), q
    return D, S, T, tot


def chart(D, S, T, W=1112, H=585):
    games = D.get("stat") == "gp"; long = len(S) > 14; L = 128 if long else 152; fs = 18 if long else 22
    cw = (W - L) / len(S); top, bot = 64, H - 6; goal = D["goal"]; y = lambda v: bot - (bot - top) * v / goal; xc = lambda i: L + cw * (i + .5)
    o = f'<svg width="{W}" height="{H}" style="display:block">'
    pts, x0, run = {}, L, 0; last = (L, y(0)); order = []; dots = []
    for i, s in enumerate(S):
        done = 0
        for p in s["parts"]:   # a season split by a trade changes colour part of the way along, by games played
            done += p["gp"]; run += p["gp"] if games else p["g"] + p["a"]; here = (x0 + (xc(i) - x0) * done / s["gp"], y(run))
            if p["team"] not in pts: pts[p["team"]] = [last]; order.append(p["team"])
            pts[p["team"]].append(here); last = here
        x0 = xc(i); dots.append((xc(i), y(run), run, s["parts"][-1]["team"]))
    for t in order:
        q = pts[t]; o += f'<polygon points="{q[0][0]:.1f},{bot} ' + " ".join(f"{a:.1f},{b:.1f}" for a, b in q) + f' {q[-1][0]:.1f},{bot}" fill="{D["teams"][t]["color"]}" fill-opacity=".13"/>'
    for v in range(0, goal + 1, goal // 4): o += f'<line x1="{L}" x2="{W}" y1="{y(v)}" y2="{y(v)}" stroke="{INK}" stroke-opacity="{.5 if v == 0 else .15}"/><text x="{L - 12}" y="{y(v) + 6 - 6 * (v == 0)}" text-anchor="end" font-size="18" font-weight="600" fill="{MUTE}">{v:,}</text>'
    for t in order: o += f'<polyline points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in pts[t])}" fill="none" stroke="{D["teams"][t]["color"]}" stroke-width="7" stroke-linejoin="round"/>'
    for i, (a, b, v, t) in enumerate(dots):
        c = D["teams"][t]["color"]
        if i == len(dots) - 1: o += f'<circle cx="{a}" cy="{b}" r="13" fill="#F4EFE6" stroke="{c}" stroke-width="6"/><text x="{W}" y="{b - 26}" text-anchor="end" font-size="40" font-weight="800" fill="{c}">{v:,}</text>'
        else: o += f'<circle cx="{a}" cy="{b}" r="8" fill="{c}"/><text x="{a - 10}" y="{b - 16}" text-anchor="middle" font-size="{fs}" stroke-linejoin="round" font-weight="800" fill="{c}" stroke="#F4EFE6" stroke-width="7" paint-order="stroke">{v:,}</text>'
    for i, s in enumerate(S):   # what he won stands on the season he won it, under the line
        up = 8
        if s.get("final"): o += trophy("stanley-cup" if s["final"] == "won" else "prince-of-wales", xc(i), bot - 4, 74); up = 84
        words = (["Won", "Cup"] if s.get("final") == "won" else ["Lost", "Final"] if s.get("final") else []) + s.get("won", [])
        for j, t in enumerate(reversed(words)): o += f'<text x="{xc(i)}" y="{bot - up - 18 * j}" text-anchor="middle" font-size="15.5" font-weight="700" fill="{INK}">{t}</text>'
    o += "</svg>"
    for t in order:
        q = D["teams"][t]; cx = L + cw * q["at"][0]
        o += f'<div class="tm" style="left:{cx - 90:.0f}px;top:{q["at"][1]}px;color:{q["color"]}">{team_logo("nhl", t, q["logo"], tight=True)}' + (f'<b>{q["label"][0]}</b><span>{q["label"][1]}</span>' if q.get("label") else f'<b>{T[t]["gp"]:,} games</b><span>{T[t]["p"]} points</span>' if games else f'<b>{T[t]["p"]} points</b><span>{T[t]["gp"]} games</span>') + '</div>'
    return f'<div style="position:relative;height:{H}px;flex-shrink:0">{o}</div>'


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("facts"); ap.add_argument("--out", default="out/milestone"); A = ap.parse_args()
    D, S, T, tot = facts(A.facts); col = D["color"]; print(T, tot)
    big = [(f"{tot['p']:,}", "points"), (f"{tot['g']}", "goals"), (f"{tot['a']}", "assists"), (f"{tot['gp']:,}", "games"), (f"{tot['p'] / tot['gp']:.2f}", "points per game")]
    if D.get("stat") == "gp": big = [big[3], *big[:3], big[4]]
    B = "".join(f'<div><b style="color:{col}">{v}</b>{k}</div>' for v, k in big)
    row = lambda n, f, c="": f"<tr{c}><td>{n}</td>" + "".join(f"<td>{f(s)}</td>" for s in S) + "</tr>"
    tab = "<table>" + row("Season", lambda s: s["season"][2:], ' class="y"') + row("Games", lambda s: s["gp"]) + row("Goals", lambda s: s["g"]) + row("Assists", lambda s: s["a"]) + row("Points", lambda s: s["g"] + s["a"], ' class="p"') + "</table>"
    css = CSS + """.big{grid-template-columns:270px 200px 200px 200px 1fr}.big div{font-size:20px}.tm{position:absolute;width:180px;text-align:center;font:500 18px/1.25 Inter}.tm img,.tm svg{display:block;margin:0 auto 6px}.tm b{display:block;font:800 23px/1.15 Inter}.tm span{color:#4A4239}
tr.p td{font-weight:800}td{font-size:18px}"""
    html = f"""<!doctype html><meta charset=utf-8><style>{css}</style><body>{masthead_html("hockey", center=D["center"])}
<div class="top">{team_logo("nhl", D["team"], 124, tight=True)}<div><h1 style="color:{col}">{D["name"]}</h1><div class="deck">{D["deck"]}</div></div></div>
<div class="big">{B}</div><div class="ct">{D["chart_title"]}</div>{chart(D, S, T)}{tab}<div class="st">{"".join(talk(h, t) for h, t in D["standouts"])}</div></body>"""
    if len(S) > 14: html = html.replace("</style>", "td{font-size:16px}tr.y td{font-size:16.5px}td:first-child{width:128px;font-size:16.5px}</style>", 1)
    shoot(html, f"{A.out}/{D['slug']}-{D['goal']}.png")
