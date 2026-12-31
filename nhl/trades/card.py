"""The trade market page for one player: what he is worth, and where he fits: of the teams with the cap space for at least half his cap hit, the ten with the best Cup chances once they add him (fit.py). On call only; nothing here posts.

    python3 nhl/trades/card.py nhl/trades/data/kucherov-2026-12-30.json nhl/trades/data/kucherov-2026-12-30-fit.json --out out/kuch
"""
import argparse, csv, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT), str(ROOT / "nhl/players")]
from brand import masthead_html, team_logo   # noqa: E402
from career import CSS, INK, MUTE, RED, shoot, talk   # noqa: E402
import logo_ink   # noqa: E402

ap = argparse.ArgumentParser(); ap.add_argument("facts"); ap.add_argument("fit"); ap.add_argument("--out", default="out"); A = ap.parse_args()
D, F = json.loads(pathlib.Path(A.facts).read_text()), json.loads(pathlib.Path(A.fit).read_text()); T = F["teams"]
rec = {r["team"]: r for r in csv.DictReader(open(ROOT / f"data/official/standings_{D['standings']}.csv"))}


def space(t, day):
    """The full-season cap hit a team could add on a day, the number his $9.5M is measured against. The cap is charged by the day, so a team that stays under it all season
    can add more each day: projected space x days in the season / days left. A team using long-term injured reserve banks nothing, so its space stays where it is."""
    c = D["cap"]; return c["ltir"][t] if t in c["ltir"] else c["published"][day][t] if day in c["published"] else max(c["projected"][t], 0) * c["days"] / c["days_left"][day]


# teams that can reach half his cap hit by the deadline (the most his old team can keep), then by each one's Cup chance with him on the roster. The odds stay off the page (Eric, Dec 30 2026)
ten = sorted((t for t in T if space(t, "deadline") >= D["cap"]["floor"]), key=lambda t: -T[t]["after"]["cup"])[:10]
assert ten == D["ten"], (ten, D["ten"])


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
money = lambda v: "$0" if v < .05 else f"${int(v * 10 + .5 + 1e-9) / 10:.1f}M"; yes = lambda v: f'<td style="color:{INK if v >= C["hit"] else RED}">{money(v)}</td>'   # black fits, red doesn't
print({t: tuple(round(space(t, k), 2) for k in C["days_left"]) for t in ten})
rows = ""
for i, t in enumerate(ten, 1):
    rows += (f'<tr><td class="t"><i>{i}</i>{team_logo("nhl", t, 40, tight=True)}<span style="color:{logo_ink.NHL[t][0]}">{rec[t]["name"]}</span></td>{''.join(yes(space(t, k)) for k in C["days_left"])}'
             f'<td>{D["firsts"][t]}</td><td>{nth(D["prospects"][t])}</td>' + "".join(f"<td>{v:.2f}<s>{nth(k)}</s></td>" for v, k in R[t][:1]) + f"<td>{PP[t][0]:.1f}%<s>{nth(PP[t][1])}</s></td></tr>")
fill = {}
val = "".join(f'<div class="{"us" if v[3] else ""}"><b>{v[0]}</b><u>{v[1]}</u>{v[2]}</div>' for v in D["value"])
st = "".join(talk(h, x, **fill) for h, x in D["bottom"])
html = f"""<!doctype html><meta charset=utf-8><style>{CSS}h1{{font-size:62px}}
.val{{display:grid;grid-template-columns:repeat({len(D['value'])},1fr);gap:0 20px;padding:0 0 16px}}.val div{{font:500 17px/1.3 Inter;color:{MUTE}}}.val b{{display:block;font:800 45px/1 Inter;letter-spacing:-.04em;color:{INK}}}.val .us b{{color:{D["color"]}}}.val u{{display:block;text-decoration:none;font:700 19px/1.25 Inter;color:{INK};margin:6px 0 2px}}
.fit{{table-layout:auto}}.fit th{{font:700 16px/1.2 Inter;color:{MUTE};padding:0 8px 8px;vertical-align:bottom}}.fit td,.fit td:first-child{{width:auto;font:600 21px/1.15 Inter;padding:4px 8px;white-space:nowrap;height:58px}}.fit td.t{{font-weight:800;font-size:25px;letter-spacing:-.02em;padding-left:0}}.t>*{{vertical-align:middle}}.t img{{margin-right:12px}}.t i{{display:inline-block;width:32px;font:600 18px Inter;color:{MUTE};letter-spacing:0}}
.ct p b{{font-weight:800}}.ct p u{{text-decoration:none;color:{RED}}}.ct p{{font:500 20px/1.3 Inter;color:{INK};margin-top:6px}}.fit s{{text-decoration:none;color:{MUTE};font-weight:500;font-size:18px;display:inline-block;width:46px;text-align:left;margin-left:9px}}.deck b{{font-weight:800;color:{RED}}}.st{{grid-template-columns:1.62fr 1fr 1.1fr}}.st div{{font-size:20px}}.st b{{font-size:25px}}.src{{font:500 16px/1.2 Inter;color:{MUTE};margin-top:10px}}</style><body>{masthead_html("hockey", center=D["center"])}
<div class="top">{team_logo("nhl", D["team"], 112, tight=True)}<div><h1 style="color:{D["color"]}">{D["title"]}</h1><div class="deck">{D["deck"]}</div></div></div>
<div class="ct">{D["value_title"]}</div><div class="val">{val}</div>
<div class="ct">{D["fit_title"]}<p>{D["fit_note"].format(**fill)}</p></div><table class="fit"><tr><th style="text-align:left;padding-left:0">Team</th><th>Relative cap space,<br>January&nbsp;15</th><th>Relative cap space,<br>March&nbsp;1&nbsp;deadline</th><th>Has its<br>2027 first</th><th>Prospect<br>pool&nbsp;rank</th><th>Goals per<br>game, rank</th><th>Power play,<br>rank</th></tr>{rows}</table>
<div class="st">{st}</div><div class="src">{D["source_line"]}</div></body>"""
shoot(html, f"{A.out}/{D['slug']}-trade-market.png")
