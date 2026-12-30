"""The trade market page for one player: what he is worth, and the ten teams that gain the most from adding him (fit.py). On call only; nothing here posts.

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
ten = sorted(T, key=lambda t: -T[t]["cup_gain"])[:10]   # picked by Cup odds gained; the odds stay off the page (Eric, Dec 30 2026)
assert set(ten) == set(D["ten"]), (ten, D["ten"])


def cap_out(t, share=1.):
    """The full-season cap hit a team has to send out to fit his (share = the part Tampa Bay doesn't keep) on the trade day. The cap is charged by the day: a team not using
    long-term injured reserve banks its unused room, so its projected season room is worth days / days left on the trade day. A team using LTIR banks nothing."""
    c = D["cap"]; v = c["room"][t]; can_add = v * c["days"] / c["days_left"] if t not in c["ltir"] else v
    return c["hit"] * share - can_add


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
    P = {t: [round(100 * a / b, 1), a, b] for t, (a, b) in D["power_play"]["teams"].items()}; assert len(P) == 32
    return {t: (v[0], 1 + sum(w[0] > v[0] for w in P.values())) for t, v in P.items()}


R, PP, C = rates(), power(), D["cap"]; nth = lambda n: f"{n}{'th' if 10 < n % 100 < 14 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
near = lambda v: "Fits" if v <= 0 else f"${round(2 * v) / 2:g}M"   # to the nearest half million: the cap sites differ by more than a decimal
left = C["days_left"] / C["days"]; print("left on the trade day: cap", round(C["hit"] * left, 2), "cash", round(C["salary"] * left, 2), {t: (round(cap_out(t), 2), round(cap_out(t, .5), 2)) for t in ten})
rows = ""
for t in sorted(ten, key=cap_out):   # closest to fitting under the cap first
    rows += (f'<tr><td class="t">{team_logo("nhl", t, 40, tight=True)}<span style="color:{logo_ink.NHL[t][0]}">{rec[t]["name"]}</span></td><td class="g">{near(cap_out(t))}</td><td>{near(cap_out(t, .5))}</td>'
             f'<td>{D["firsts"][t]}</td><td>{nth(D["prospects"][t])}</td>' + "".join(f"<td>{v:.2f}<s>{nth(k)}</s></td>" for v, k in R[t]) + f"<td>{PP[t][0]:.1f}%<s>{nth(PP[t][1])}</s></td></tr>")
fill = dict(cap=f"{C['hit'] * left:.1f}", cash=f"{C['salary'] * left:.1f}", hcap=f"{C['hit'] * left / 2:.1f}", hcash=f"{C['salary'] * left / 2:.1f}")
cash = "".join(f"<div><b>{a.format(**fill)}</b><u>{b}</u>{c.format(**fill)}</div>" for a, b, c in D["cash"])
val = "".join(f'<div class="{"us" if v[3] else ""}"><b>{v[0]}</b><u>{v[1]}</u>{v[2]}</div>' for v in D["value"])
st = "".join(talk(h, x, **fill) for h, x in D["bottom"])
html = f"""<!doctype html><meta charset=utf-8><style>{CSS}h1{{font-size:62px}}
.val{{display:grid;grid-template-columns:repeat(5,1fr);gap:0 20px;padding:0 0 16px}}.val div{{font:500 17px/1.3 Inter;color:{MUTE}}}.val b{{display:block;font:800 45px/1 Inter;letter-spacing:-.04em;color:{INK}}}.val .us b{{color:{D["color"]}}}.val u{{display:block;text-decoration:none;font:700 19px/1.25 Inter;color:{INK};margin:6px 0 2px}}
.fit{{table-layout:auto}}.fit th{{font:700 16px/1.2 Inter;color:{MUTE};padding:0 8px 8px;vertical-align:bottom}}.fit td,.fit td:first-child{{width:auto;font:600 21px/1.15 Inter;padding:4px 8px;white-space:nowrap;height:52px}}.fit td.t{{font-weight:800;font-size:25px;letter-spacing:-.02em;padding-left:0}}.t>*{{vertical-align:middle}}.t img{{margin-right:12px}}.t i{{display:inline-block;width:32px;font:600 18px Inter;color:{MUTE};letter-spacing:0}}
.fit td.g{{font-weight:800;font-size:27px;color:{INK}}}.ct p b{{font-weight:800}}.ct p{{font:500 20px/1.3 Inter;color:{INK};margin-top:6px}}.fit s{{text-decoration:none;color:{MUTE};font-weight:500;font-size:18px;display:inline-block;width:46px;text-align:left;margin-left:9px}}.cash{{grid-template-columns:repeat(4,1fr)}}.deck b{{font-weight:800;color:{RED}}}.st div{{font-size:20px}}.st b{{font-size:25px}}</style><body>{masthead_html("hockey", center=D["center"])}
<div class="top">{team_logo("nhl", D["team"], 112, tight=True)}<div><h1 style="color:{D["color"]}">{D["title"]}</h1><div class="deck">{D["deck"]}</div></div></div>
<div class="ct">{D["value_title"]}</div><div class="val">{val}</div>
<div class="ct">{D["cash_title"]}</div><div class="val cash">{cash}</div>
<div class="ct">{D["fit_title"]}<p>{D["fit_note"]}</p></div><table class="fit"><tr><th style="text-align:left;padding-left:0">Team</th><th>Cap to<br>clear</th><th>If Tampa Bay<br>keeps half</th><th>Has its<br>2027 first</th><th>Prospect<br>pool rank</th><th>Goals per<br>game, rank</th><th>Goals allowed<br>per game, rank</th><th>Power play,<br>rank</th></tr>{rows}</table>
<div class="st">{st}</div></body>"""
shoot(html, f"{A.out}/{D['slug']}-trade-market.png")
