"""Pictures for inside the article, square and phone-first (Eric, Dec 24 2026: "pictures are more attractive than a wall of text").

    python3 nhl/holiday/pictures.py 2026-12-22     # after facts.py and deep.py -> out/holiday/pic_<date>_1..11.png

Same snowy night as the approved tree card. Smallest text is 17 px on a 540 px card, about 12 pt on a phone.
Rows and order come from the data; check() stops the render if a headline is no longer true.
"""
import json, pathlib, random, re, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "nhl/holiday"), str(ROOT / "nhl/game")]
import facts   # noqa: E402
from brand import mark, wordmark_font   # noqa: E402
from cards import STAR   # noqa: E402
from visual.cards import BASE_CSS, CHECK_JS, render   # noqa: E402

SQ = {"w": 540, "h": 540, "scale": 2, "min_font": 17, "body_font": 20}
GOLD, RED, SNOW, GREEN, INK, ICE = "#FFC93C", "#C8402A", "#F4F8FB", "#1E5B3E", "#1A1612", "#BFD6EC"
NAMES = ["droughts", "missing", "owed", "goalies", "chances", "blues", "race", "mcdavid", "gauthier", "hot", "avs"]
TEAM = dict(DET="Detroit", CGY="Calgary", NYR="Rangers", UTA="Utah", TBL="Tampa Bay", SEA="Seattle", EDM="Edmonton", ANA="Anaheim", NJD="New Jersey", COL="Colorado",
            CAR="Carolina", WSH="Washington", MIN="Minnesota", OTT="Ottawa", NYI="Islanders", STL="St. Louis", DAL="Dallas", NSH="Nashville", WPG="Winnipeg", BOS="Boston", MTL="Montreal")
MISSING = [("C. Caufield", "MTL", "Cole Caufield"), ("P. Dorofeyev", "NYR", "Pavel Dorofeyev"), ("S. Jarvis", "CAR", "Seth Jarvis"), ("T. Konecny", "PHI", "Travis Konecny"), ("T. Zegras", "PHI", "Trevor Zegras")]


def t(x, y, s, size=20, w=700, fill="#fff", a="middle"): return f'<text x="{x}" y="{y}" text-anchor="{a}" style="font:{w} {size}px Inter;letter-spacing:-.01em" fill="{fill}">{s}</text>'


def ball(tm, x, y, r=24, ring=GOLD):
    f = (ROOT / f"assets/logos_tight/nhl/{tm}.svg").as_uri(); w, h = r * 1.52, r * 1.32
    return (f'<rect x="{x - 4}" y="{y - r - 5}" width="8" height="7" rx="1.5" fill="{ring}"/><circle cx="{x}" cy="{y}" r="{r}" fill="#FFFDF8" stroke="{ring}" stroke-width="2.5"/>'
            f'<image href="{f}" x="{x - w / 2}" y="{y - h / 2}" width="{w}" height="{h}" preserveAspectRatio="xMidYMid meet"/>')


def pine(x, y, s, c=GREEN):
    return f'<g transform="translate({x},{y}) scale({s})"><rect x="-4" y="-8" width="8" height="12" fill="#5B3A20"/>' + "".join(f'<path d="M0,{-90 + 22 * i} L{16 + 7 * i},{-46 + 19 * i} H{-16 - 7 * i}Z" fill="{c}"/><path d="M{16 + 7 * i},{-46 + 19 * i} H{-16 - 7 * i}" stroke="{SNOW}" stroke-width="3" stroke-linecap="round"/>' for i in (2, 1, 0)) + "</g>"


def scene(title, deck, art, ground=70, seed=1, source=""):
    """The night sky with a headline, the art (an SVG string on a 540 x 540 canvas) and a snow bank that holds the credit line."""
    r = random.Random(seed); g = 540 - ground
    snow = "".join(f'<circle cx="{q[0]:.0f}" cy="{q[1]:.0f}" r="{r.choice((1, 1.4, 1.9))}" fill="#fff" opacity="{r.choice((.25, .4, .6))}"/>' for _ in range(150) for q in [(r.uniform(0, 540), r.uniform(4, g))] if q[0] < 20 or q[0] > 526 or q[1] > g - 34)
    body = (f'<svg width="540" height="540" viewBox="0 0 540 540" style="position:absolute;inset:0"><defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#12264A"/><stop offset="1" stop-color="#2B5480"/></linearGradient></defs>'
            f'<rect width="540" height="540" fill="url(#sky)"/>{snow}<path d="M0,{g + 8} Q135,{g - 14} 270,{g + 4} T540,{g} V540 H0Z" fill="{SNOW}"/>{art}'
            f'{t(520, 524, source, 17, 500, "#3B4A5A", "end")}</svg>'
            f'<div class="top"><h1>{title}</h1><div class="deck">{deck}</div></div>'
            f'<div class="wm">{mark(22, "hockey").replace("<svg ", chr(60) + "svg class=" + chr(34) + "logo" + chr(34) + " ", 1)}The Fine Print</div>')
    css = BASE_CSS % dict(w=540, h=540, ink=INK, paper=SNOW, red=RED) + """.card{position:relative;padding:0}.top{position:absolute;left:24px;right:20px;top:20px;color:#fff}
h1{font-size:36px;margin:0 0 5px;line-height:1.04}.deck{font-size:19px;line-height:1.28;margin:0;color:#DCE8F3}.wm{position:absolute;left:20px;bottom:10px;display:flex;align-items:center;gap:7px;font:700 18px Lora,FinePrintLora,serif;color:#1A1612}"""
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>{css}</style>{wordmark_font()}</head><body><div class="card">{body}</div>' + CHECK_JS.replace("if(!t)continue;const el=n.parentElement;", "const el=n.parentElement;if(!t||el.tagName=='SCRIPT')continue;") % dict(min=17, w=540, h=540) + "</body></html>")


def rows(items, y0=140, step=65):
    """items: team, main line, second line, big number. Ornaments down the left on a string of lights."""
    out = [f'<path d="M50,{y0 - 30} V{y0 + step * (len(items) - 1)}" stroke="#F3D88A" stroke-width="1.5"/>']
    for i, (tm, a, b, n) in enumerate(items):
        y = y0 + i * step
        out.append((f'<path d="M92,{y + step / 2 + 1} H520" stroke="#fff" stroke-opacity=".18"/>' if i < len(items) - 1 else "") + ball(tm, 50, y, 25) + t(92, y - 2, a, 22, 800, a="start") + t(92, y + 20, b, 17, 500, "#DCE8F3", "start") + t(520, y + 13, n, 38, 800, GOLD, "end"))
    return "".join(out)


def stocking(tm, x, n):
    return (f'<g transform="translate({x},168)"><path d="M0,-18 V-2" stroke="#F3D88A" stroke-width="2"/><path d="M-27,14 H27 V108 Q28,122 43,128 Q62,137 52,155 Q46,164 28,162 L-6,154 Q-27,148 -27,124Z" fill="{RED}"/>'
            f'<rect x="-33" y="-4" width="66" height="26" rx="8" fill="{SNOW}"/></g>' + ball(tm, x, 228, 23, SNOW) + t(x + 2, 304, n, 34, 800) + t(x + 2, 366, TEAM[tm], 17, 700))


def present(tm, x, n, h, c, rb):
    y = 452 - h
    return (f'<rect x="{x - 44}" y="{y}" width="88" height="{h}" rx="3" fill="{c}"/><rect x="{x - 6}" y="{y}" width="12" height="{h}" fill="{rb}"/><rect x="{x - 48}" y="{y - 4}" width="96" height="16" rx="3" fill="{c}" stroke="#00000022"/><rect x="{x - 6}" y="{y - 4}" width="12" height="16" fill="{rb}"/>'
            f'<path d="M{x},{y - 5} q-26,-26 -26,-6 q0,8 26,6 q26,-26 26,-6 q0,8 -26,6" fill="none" stroke="{rb}" stroke-width="5"/>' + ball(tm, x, y + h / 2 + 7, 31, SNOW) + t(x, y - 36, n, 44, 800, GOLD) + t(x, 478, TEAM[tm], 17, 700, INK))


def puck(x, y): return f'<g transform="translate({x},{y})"><path d="M-10,-4 V4 A10,4.5 0 0 0 10,4 V-4Z" fill="#0B0B0D"/><ellipse cy="-4" rx="10" ry="4.5" fill="#4A4E57"/></g>'


def net(x, y, pucks, w=190, h=112):
    mesh = "".join(f'<path d="M{x - w / 2 + 10 + i * 17},{y} V{y + h}" />' for i in range(1, 10)) + "".join(f'<path d="M{x - w / 2 + 5},{y + 12 + j * 17} H{x + w / 2 - 5}"/>' for j in range(6))
    p = "".join(puck(x - 72 + (i % 7) * 24, y + h - 12 - (i // 7) * 22) for i in range(pucks))
    return f'<g stroke="#fff" stroke-opacity=".35" stroke-width="1.2" fill="none">{mesh}</g>{p}<path d="M{x - w / 2},{y + h} V{y} H{x + w / 2} V{y + h}" fill="none" stroke="{RED}" stroke-width="8" stroke-linejoin="round" stroke-linecap="round"/>'


def goal_spots(day, name="C. Gauthier", tm="ANA"):
    """Every goal by one player: x = feet from the goal line, y = feet across, on the power play or not."""
    import pandas as pd, xg
    G = facts.games(facts.S, day); s = xg.features(xg.load()); s = s[s.game_id.isin(set(G.game_id)) & (s.period_type != "SO")]
    L = pd.read_csv(facts.D / f"lineups_{facts.S}.csv.gz"); pid = L[(L.name == name)].player_id.mode()[0]
    g = s[(s.p1 == pid) & s.goal.astype(bool)].copy(); g["pp"] = (g.own_sk > g.opp_sk) & ~g.own_pulled.astype(bool); return g


def droughts(day, name):
    """Shots a game before, during and since a player's longest run without a goal, its length, and his goals."""
    import pandas as pd
    G = facts.games(facts.S, day); L = pd.read_csv(facts.D / f"lineups_{facts.S}.csv.gz"); L = L[L.game_id.isin(set(G.game_id)) & (L.name == name)].sort_values("game_id")
    best, run = (0, 0), 0
    for i, g in enumerate(L.goals): run = 0 if g else run + 1; best = max(best, (run, i + 1))
    n, end = best; s = L.sog; return s.iloc[:end - n].mean(), s.iloc[end - n:end].mean(), s.iloc[end:].mean(), n, int(L.goals.sum())


def data(day):
    return facts.facts(day), json.load(open(ROOT / f"out/holiday/deep_{day}.json"))


def pages(day):
    F, R = data(day); by = "Stats through Dec 22"
    pl = lambda n, tm: next(p for p in R[tm]["players"] if p["n"] == n)
    last = lambda p: int(re.match(r"(\d+)G", p["last"])[1])
    # 1 scorers who have gone quiet, all five named in the article
    z = sorted(((last(pl(n, tm)), pl(n, tm)["g"], pl(n, tm)["gp"], tm, full) for n, tm, full in MISSING), key=lambda v: -v[0])
    assert all(a > 2.5 * b for a, b, *_ in z)
    # 0 two 14-game droughts, side by side: shots on goal a game before, during and since
    D = [("TBL", "B. Point", "Brayden Point", droughts(day, "B. Point")), ("MTL", "C. Caufield", "Cole Caufield", droughts(day, "C. Caufield"))]; assert all(v[3][3] == 14 for v in D)
    a = '<path d="M270,142 V452" stroke="#fff" stroke-opacity=".25"/>'
    for x, (tm, _, full, (b, m_, z_, _n, g_)) in zip((140, 400), D):
        a += ball(tm, x, 164, 32) + t(x, 226, full, 24, 800) + "".join(t(x - 8, y, f"{v:.1f}", 44, 800, GOLD, "end") + t(x + 4, y - 5, lab, 19, 700, a="start") for y, v, lab in ((284, b, "before"), (344, m_, "during"), (404, z_, "since"))) + t(x, 446, f"{g_} goals this season", 18, 500, "#DCE8F3")
    out0 = scene("Same drought, different problem", "Both went 14 games without a goal. Shots on goal per game before, during and since.", a, 62, 10, by).replace("h1{font-size:36px", "h1{font-size:31px")
    out = [out0, scene("Missing: a few good scorers", "Goals so far this season. Santa, please send the rest.", rows([(tm, full, f"{a} last season. {gp} games this year.", b) for a, b, gp, tm, full in z], 146, 66), 56, 1, by)]
    # 2 and 9: goals against what the chances were worth
    fin = sorted(R, key=lambda k: R[k]["finish"]); cold, hot = fin[:5], fin[::-1][:5]
    assert cold[0] == "DET" and hot[0] == "SEA"
    out.append(scene("Santa owes them goals", "How many fewer they've scored than their chances were worth. The five biggest gaps in the NHL.",
                     '<path d="M0,148 H540" stroke="#8A5A34" stroke-width="7"/>' + "".join(stocking(k, x, round(-R[k]["finish"])) for k, x in zip(cold, (52, 157, 262, 367, 472))) + pine(80, 488, .75) + pine(462, 492, .85) + pine(270, 490, .6, "#17462F"), 66, 2, by))
    # 3 goalies
    g = sorted(((q["gsax"], q["n"], tm, q["gp"], q["sv"]) for tm in R for q in R[tm]["goalies"]), reverse=True)[:5]
    first = dict(Hofer="Joel", Sorokin="Ilya", Oettinger="Jake", Ullmark="Linus", Kochetkov="Pyotr")
    out.append(scene("The goalies on the nice list", "Goals saved compared with an average goalie facing the same shots.", rows([(tm, f'{first[n.split(". ")[1]]} {n.split(". ")[1]}', f"{gp} games, stopping {100 * sv:.1f}% of shots", round(v)) for v, n, tm, gp, sv in g], 146, 66), 56, 3, by))
    # 4 five-on-five chances
    c = sorted(R, key=lambda k: -R[k]["xg5"])[:5]; assert [k for k in c[:3] if not F[k]["in_now"]] == ["WSH", "UTA"]
    out.append(scene("Two of the NHL's best three aren't in", "Share of expected goals at five-on-five", rows([(k, TEAM[k], F[k]["record"] + (", in a playoff spot" if F[k]["in_now"] else ", outside the playoffs"), f'{R[k]["xg5"]:.1f}%') for k in c], 146, 66), 56, 4, by).replace("h1{font-size:36px", "h1{font-size:28px"))
    # 5 St. Louis: one puck per goal
    ho, bi = (next(q for q in R["STL"]["goalies"] if n in q["n"]) for n in ("Hofer", "Binnington")); G = sum(len(R[k]["goalies"]) for k in R)
    assert ho["r"] == 1 and bi["r"] == G
    a = f'<rect x="38" y="362" width="208" height="50" rx="8" fill="#CFE2F2"/>' + "".join(puck(52 + i % 9 * 22.4, 376 + i // 9 * 22) for i in range(round(ho["gsax"]))) + "".join(net(x, 236, 0 if q is ho else abs(round(q["gsax"]))) + t(x, 156, n, 23, 800) + t(x, 180, f'{q["gp"]} games, {100 * q["sv"]:.1f}%', 17, 500, "#DCE8F3") + t(x, 222, abs(round(q["gsax"])), 42, 800, GOLD) + t(x, 437, w1, 19, 800) + t(x, 459, w2, 17, 500, "#DCE8F3")
                for x, q, n, w1, w2 in ((142, ho, "Joel Hofer", "goals kept out", f"best of {G} goalies"), (398, bi, "Jordan Binnington", "extra goals allowed", f"worst of {G} goalies")))
    out.append(scene("The Blues have both ends of the list", "One puck per goal, compared with an average goalie", a, 62, 5, by).replace("h1{font-size:36px", "h1{font-size:29px"))
    # 6 the Central race, on sleds
    r = [k for k in F if F[k]["division"] == "Central"][2:7]; P = [F[k]["pts"] for k in r]; assert max(P) - min(P) == 3 and [F[k]["in_now"] for k in r] == [True] * 3 + [False] * 2
    hill = lambda x: 238 + (x / 540) ** 1.25 * 178
    a = f'<path d="M0,238 ' + " ".join(f"L{x},{hill(x):.0f}" for x in range(0, 541, 20)) + f' V540 H0Z" fill="{SNOW}"/>' + pine(40, 520 - 40, .9) + pine(118, 486, .65, "#17462F") + pine(196, 492, .8)
    for i, (k, x) in enumerate(zip(r, (58, 156, 254, 378, 478))):
        y = hill(x); d = 14 + 5 * x / 540
        a += (f'<g transform="translate({x},{y - 4:.0f}) rotate({d:.0f})"><path d="M-36,0 H34 q12,0 10,-13" fill="none" stroke="{RED}" stroke-width="5" stroke-linecap="round"/><path d="M-32,-10 H28" stroke="#8A5A34" stroke-width="6" stroke-linecap="round"/><path d="M-20,-9 V0 M18,-9 V0" stroke="#8A5A34" stroke-width="4"/></g>'
              + ball(k, x + 5, y - 44, 26) + t(x + 5, y - 85, P[i], 32, 800, GOLD))
    a += f'<path d="M318,120 V{hill(318) + 8:.0f}" stroke="#fff" stroke-width="2.5" stroke-dasharray="7 6"/>' + t(306, 134, "In the playoffs", 18, 800, "#fff", "end") + t(330, 134, "Outside looking in", 18, 800, "#fff", "start")
    out.append(scene("Five teams, three points", "The Central from third to seventh, by points", a, 60, 6, by))
    # 7 McDavid
    m = pl("C. McDavid", "EDM"); left = 84 - m["gp"]; need = 200 - m["p"]; pace = round(m["p"] / m["gp"] * 84)
    a = (ball("EDM", 70, 170, 38) + t(126, 192, m["p"], 78, 800, GOLD, "start") + t(238, 166, f'points in {m["gp"]} games', 23, 800, a="start") + t(238, 192, f'{m["p"] / m["gp"]:.2f} a game, a {pace}-point pace', 18, 500, "#DCE8F3", "start")
         + '<path d="M24,226 H516" stroke="#fff" stroke-opacity=".25"/>' + f'<g transform="translate(70,286) scale(4)"><path d="{STAR}" fill="{GOLD}"/></g>' + t(126, 308, need, 78, 800, GOLD, "start") + t(262, 282, "more to reach 200", 23, 800, a="start") + t(262, 308, f"{need / left:.2f} a game over the last {left}", 18, 500, "#DCE8F3", "start")
         + '<path d="M24,342 H516" stroke="#fff" stroke-opacity=".25"/>' + t(270, 384, "Only Wayne Gretzky has ever done it.", 24, 800) + pine(60, 494, .8) + pine(480, 498, .95) + pine(420, 490, .6, "#17462F"))
    out.append(scene("One wish: 200 points", "What Connor McDavid needs from the second half", a, 66, 7, by))
    # 8 Gauthier's goals on the ice
    gs = goal_spots(day); ga = pl("C. Gauthier", "ANA"); pp = int(gs.pp.sum()); assert len(gs) == ga["g"] and pp == ga["ppg"], (len(gs), ga["g"], pp, ga["ppg"])
    S = 6.0; X = lambda y: 270 + y * S; Y = lambda d: 158 + d * S   # the net at the top, 42 ft either side
    dots = ""
    for q in gs.sort_values("pp").itertuples():
        x, y = float(q.x), float(q.y); d = 89 - abs(x); y = y if x > 0 else -y; on = q.pp
        assert -5 < d < 66 and abs(y) < 43, (d, y)
        dots += f'<g transform="translate({X(y):.1f},{Y(d):.1f})"><rect x="-3" y="-14" width="6" height="5" fill="#8A6210"/><circle r="10" fill="{GOLD if on else RED}" stroke="{INK}" stroke-width="1.4"/><circle cx="-3" cy="-3.5" r="2.4" fill="#fff" opacity=".7"/></g>'
    rink = (f'<path d="M{X(-42.5)},480 V190 Q{X(-42.5)},128 {X(-24)},120 H{X(24)} Q{X(42.5)},128 {X(42.5)},190 V480Z" fill="#EAF3FA"/><path d="M{X(-41.6)},158 H{X(41.6)}" stroke="{RED}" stroke-width="2.5"/><path d="M{X(-4)},158 V{Y(4)} A{4 * S},{3 * S} 0 0 0 {X(4)},{Y(4)} V158Z" fill="#A9CDEB" stroke="{RED}" stroke-width="2"/>'
            f'<rect x="{X(-3)}" y="142" width="{6 * S}" height="16" fill="#fff" stroke="{RED}" stroke-width="3"/>' + "".join(f'<circle cx="{X(sx * 22)}" cy="{Y(20)}" r="{15 * S}" fill="none" stroke="{RED}" stroke-opacity=".4" stroke-width="2"/><circle cx="{X(sx * 22)}" cy="{Y(20)}" r="4" fill="{RED}" opacity=".5"/>' for sx in (-1, 1)))
    return out, rink, dots, (ga, pp), gs


def finish(day):
    F, R = data(day); out, rink, dots, (ga, pp), gs = pages(day); by = "Stats through Dec 22"
    key = f'<circle cx="34" cy="100" r="9" fill="{GOLD}"/>' + t(50, 106, f"{pp} on the power play, most in the NHL", 18, 700, a="start") + f'<circle cx="410" cy="100" r="9" fill="{RED}" stroke="#fff"/>' + t(426, 106, f'{ga["g"] - pp} others', 18, 700, a="start")
    assert all(p["ppg"] <= pp for k in R for p in R[k]["players"])
    out.append(scene(f'Cutter Gauthier\'s {ga["g"]} goals', "Each ornament is where he shot from.", rink + dots + key, 60, 8, by))
    hot = sorted(R, key=lambda k: -R[k]["finish"])[:5]; v = [R[k]["finish"] for k in hot]
    cs = [(RED, GOLD), ("#2E6FB0", SNOW), (GREEN, GOLD), ("#8C2F6B", SNOW), ("#B98514", RED)]
    out.append(scene("They already opened theirs", "How many more goals they've scored than their chances were worth. The five biggest gifts in the NHL.", "".join(present(k, x, round(n), 190, *c) for i, (k, x, n, c) in enumerate(zip(hot, (58, 164, 270, 376, 482), v, cs))), 90, 9, by))
    # Colorado's seven scorers on a string of lights
    av = sorted((p for p in R["COL"]["players"] if p["g"] >= 10), key=lambda p: -p["g"]); assert len(av) == 7 and all(R[k]["ten_goal"] < 7 for k in R if k != "COL")
    a = ""
    for yy, xs, q in ((196, (72, 204, 336, 468), av[:4]), (358, (138, 270, 402), av[4:])):
        a += f'<path d="M0,{yy - 52} Q270,{yy - 30} 540,{yy - 52}" fill="none" stroke="#F3D88A" stroke-width="2"/>'
        for i, (x, p) in enumerate(zip(xs, q)):
            c = ["#8C2F45", "#2E6FB0", GREEN, RED][i % 4]; top = yy - 52 + 22 * 2 * (x / 540) * (1 - x / 540)
            a += f'<path d="M{x},{top:.0f} V{yy - 36}" stroke="#F3D88A" stroke-width="1.5"/><rect x="{x - 6}" y="{yy - 44}" width="12" height="9" rx="2" fill="{GOLD}"/><circle cx="{x}" cy="{yy}" r="37" fill="{c}" stroke="{GOLD}" stroke-width="2.5"/>' + t(x, yy + 12, p["g"], 34, 800) + t(x, yy + 62, p["n"].split(". ")[1], 19, 700)
    out.append(scene("Seven Avs have 10 goals or more", "No other NHL team has more than six players there." if max(R[k]["ten_goal"] for k in R if k != "COL") == 6 else "The most players with 10 or more goals in the NHL", a, 62, 11, by).replace("h1{font-size:36px", "h1{font-size:31px"))
    return out


if __name__ == "__main__":
    day = sys.argv[1]
    for n, p in zip(NAMES, render(finish(day), ROOT / f"out/holiday/pic_{day}", size=SQ, strict="--draft" not in sys.argv)): print(n, p)
