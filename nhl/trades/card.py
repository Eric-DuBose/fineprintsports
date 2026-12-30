"""The trade market page for one player: what he is worth, and the ten teams he would bring closest to the Cup favorite (fit.py). On call only; nothing here posts.

    python3 nhl/trades/card.py nhl/trades/data/kucherov-2026-12-30.json out/kuch/fit.json --out out/kuch
"""
import argparse, csv, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT), str(ROOT / "nhl/players")]
from brand import masthead_html, team_logo   # noqa: E402
from career import CSS, INK, MUTE, RED, shoot, talk   # noqa: E402
import logo_ink   # noqa: E402

ap = argparse.ArgumentParser(); ap.add_argument("facts"); ap.add_argument("fit"); ap.add_argument("--out", default="out"); A = ap.parse_args()
D, F = json.loads(pathlib.Path(A.facts).read_text()), json.loads(pathlib.Path(A.fit).read_text()); T = F["teams"]
rec = {r["team"]: r for r in csv.DictReader(open(ROOT / f"data/official/standings_{D['standings']}.csv"))}
TOP = F["top"]; ten = sorted((t for t in T if t != TOP), key=lambda t: -T[t]["after"]["cup"] / T[t]["top_cup"])[:10]   # how close he brings a team to the Cup favorite: its Cup chance with him over the favorite's in the same runs. The odds stay off the page (Eric, Dec 30 2026)
assert set(ten) == set(D["ten"]) and TOP == D["top"], (TOP, ten, D["ten"])


def room(t):
    """A team's cap room on the trade day in money left to count this season, the unit his own hit is in ($9.5M x days left / days). A team not using long-term injured
    reserve banks unused room, so its projected season room is all there to spend. A team using LTIR banks nothing: only the days left of its room count."""
    c = D["cap"]; v = c["room"][t]; return v * c["days_left"] / c["days"] if t in c["ltir"] else v


def short(t, share=1.):
    """How much more room he needs than the team has that day (share = the part Tampa Bay doesn't keep), from the printed amounts so a reader's subtraction works."""
    return round(D["cap"]["hit"] * share * D["cap"]["days_left"] / D["cap"]["days"], 1) - round(room(t), 1)


def rates():
    """{team: ((goals per game, league rank), (goals allowed per game, league rank))} from every final this season; the goal the league adds for a shootout win is left out."""
    G = {}
    for g in csv.DictReader(open(ROOT / "nhl/game/data/games_20262027.csv")):
        if g["date"] > D["standings"] or g["state"] not in ("OFF", "FINAL"): continue
        h, a = int(g["home_score"]), int(g["away_score"])
        if g["last_period"] == "SO": h, a = min(h, a), min(h, a)
        G.setdefault(g["home"], []).append((h, a)); G.setdefault(g["away"], []).append((a, h))
    assert all(len(v) == int(rec[t]["gp"]) for t, v in G.items()) and len(G) == 32, "game count doesn't match the standings"
    m = {t: [sum(x[k] for x in v) / len(v) for k in (0, 1)] for t, v in G.items()}
    return {t: ((v[0], 1 + sum(w[0] > v[0] for w in m.values())), (v[1], 1 + sum(w[1] < v[1] for w in m.values()))) for t, v in m.items()}


def power():
    """{team: (power play %, league rank)}: the league's goals and chances through a day, plus its box scores for the games after it."""
    P = {t: [100 * a / b, a, b] for t, (a, b) in D["power_play"]["teams"].items()}; assert len(P) == 32
    return {t: (v[0], 1 + sum(w[0] > v[0] for w in P.values())) for t, v in P.items()}


R, PP, C = rates(), power(), D["cap"]; nth = lambda n: f"{n}{'th' if 10 < n % 100 < 14 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
near = lambda v: "Fits" if v < .05 else f"${v:.1f}M"
cash = lambda v: "None" if v < .05 else f"${v:.1f}M"
left = C["days_left"] / C["days"]; print("left on the trade day: cap", round(C["hit"] * left, 2), {t: (round(room(t), 2), round(short(t), 2), round(short(t, .5), 2)) for t in [TOP] + ten})
rows = ""
for i, t in enumerate([TOP] + ten):
    rows += (f'<tr><td class="t"><i>{i or ""}</i>{team_logo("nhl", t, 40, tight=True)}<span style="color:{logo_ink.NHL[t][0]}">{rec[t]["name"]}</span>{"" if i else "<em>Cup favorite</em>"}</td><td>{cash(room(t))}</td><td class="g">{near(short(t))}</td><td>{near(short(t, .5))}</td>'
             f'<td>{D["firsts"][t]}</td><td>{nth(D["prospects"][t])}</td>' + "".join(f"<td>{v:.2f}<s>{nth(k)}</s></td>" for v, k in R[t][:1]) + f"<td>{PP[t][0]:.1f}%<s>{nth(PP[t][1])}</s></td></tr>")
fill = dict(cap=f"{C['hit'] * left:.1f}", half=f"{C['hit'] * left / 2:.1f}")
val = "".join(f'<div class="{"us" if v[3] else ""}"><b>{v[0]}</b><u>{v[1]}</u>{v[2]}</div>' for v in D["value"])
st = "".join(talk(h, x, **fill) for h, x in D["bottom"])
html = f"""<!doctype html><meta charset=utf-8><style>{CSS}h1{{font-size:62px}}
.val{{display:grid;grid-template-columns:repeat({len(D['value'])},1fr);gap:0 20px;padding:0 0 16px}}.val div{{font:500 17px/1.3 Inter;color:{MUTE}}}.val b{{display:block;font:800 45px/1 Inter;letter-spacing:-.04em;color:{INK}}}.val .us b{{color:{D["color"]}}}.val u{{display:block;text-decoration:none;font:700 19px/1.25 Inter;color:{INK};margin:6px 0 2px}}
.fit{{table-layout:auto}}.fit th{{font:700 16px/1.2 Inter;color:{MUTE};padding:0 8px 8px;vertical-align:bottom}}.fit td,.fit td:first-child{{width:auto;font:600 21px/1.15 Inter;padding:4px 8px;white-space:nowrap;height:58px}}.fit td.t{{font-weight:800;font-size:25px;letter-spacing:-.02em;padding-left:0}}.t>*{{vertical-align:middle}}.t img{{margin-right:12px}}.t i{{display:inline-block;width:32px;font:600 18px Inter;color:{MUTE};letter-spacing:0}}
.fit td.g{{font-weight:800;font-size:27px;color:{INK}}}.ct p b{{font-weight:800}}.ct p{{font:500 20px/1.3 Inter;color:{INK};margin-top:6px}}.fit s{{text-decoration:none;color:{MUTE};font-weight:500;font-size:18px;display:inline-block;width:46px;text-align:left;margin-left:9px}}.t em{{font:600 17px Inter;color:{MUTE};letter-spacing:0;margin-left:10px}}.deck b{{font-weight:800;color:{RED}}}.st div{{font-size:20px}}.st b{{font-size:25px}}</style><body>{masthead_html("hockey", center=D["center"])}
<div class="top">{team_logo("nhl", D["team"], 112, tight=True)}<div><h1 style="color:{D["color"]}">{D["title"]}</h1><div class="deck">{D["deck"]}</div></div></div>
<div class="ct">{D["value_title"]}</div><div class="val">{val}</div>
<div class="ct">{D["fit_title"]}<p>{D["fit_note"].format(**fill)}</p></div><table class="fit"><tr><th style="text-align:left;padding-left:0">Team</th><th>Cap room<br>January&nbsp;15</th><th>Short by</th><th>Short by,<br>at&nbsp;half</th><th>Has its<br>2027 first</th><th>Prospect<br>pool&nbsp;rank</th><th>Goals per<br>game, rank</th><th>Power play,<br>rank</th></tr>{rows}</table>
<div class="st">{st}</div></body>"""
shoot(html, f"{A.out}/{D['slug']}-trade-market.png")
