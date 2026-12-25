"""One season scorecard per team, plus the all-32 report card (Eric, Dec 24 2026: "Every team should get an image scorecard, design it up").

    python3 nhl/holiday/scorecards.py 2026-12-22 [TBL MTL ...]     # after facts.py, deep.py, season.py -> out/holiday/score_<date>_<TEAM>.png and ..._ALL.png

Order on a card: grade, seven graded subjects (number, league rank, last 10), scoring leaders and the player they need more from, lines, goalies. Eric, Dec 24:
shorter card, no scorers table; the celebrate and wish lines live in the article (deepdive.TREE). 1080 px wide, smallest text 32 px, so it reads on a phone. All numbers come from the three JSON files.
"""
import concurrent.futures as cf, json, pathlib, random, shutil, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "nhl/holiday")]
import art, logo_ink, tree   # noqa: E402
from brand import mark, wordmark_font   # noqa: E402
from paragraphs import FULL   # noqa: E402
from pictures import ball, pine, t   # noqa: E402
from season import SUBJ   # noqa: E402
from visual.cards import BASE_CSS, CHECK_JS, render   # noqa: E402
import wishes as WI   # noqa: E402

SIZE = {"w": 540, "h": 834, "scale": 2, "min_font": 16, "body_font": 17}
INK, MUTE, RED, GREEN, GOLD, SNOW = "#1A1612", "#4A4239", "#B4361B", "#1E7A4C", "#FFC93C", "#FBF7EF"
FMT = dict(rec="{:.0f}% of points", gf="{:.2f} goals a game", xg5="{:.1f}% of 5v5 xG", xga="{:.2f} 5v5 xG against", gsax="{:+.2f} goals a game", pp="{:.1f}%", pk="{:.1f}%")
L10 = dict(rec="{:.0f}%", gf="{:.2f}", xg5="{:.1f}%", xga="{:.2f}", gsax="{:+.2f}", pp="{:.1f}%", pk="{:.1f}%")
# one skater each team needs more from; the numbers on the card make the case (goals against xG, or against last season)
NEED = dict(OTT="F. Zetterlund", FLA="A. Barkov", TBL="B. Point", MTL="C. Caufield", BUF="J. Doan", BOS="P. Zacha", DET="A. DeBrincat", TOR="D. Raddysh", CAR="S. Jarvis", NJD="J. Bratt", NYI="M. Barzal", NYR="P. Dorofeyev",
            WSH="A. Ovechkin", CBJ="A. Fantilli", PHI="T. Zegras", PIT="B. Kindel", MIN="R. Hartman", COL="M. Necas", DAL="J. Hryckowian", NSH="M. Bourque", STL="C. McMichael", UTA="D. Guenther", WPG="G. Vilardi", CHI="R. Donato",
            EDM="R. Nugent-Hopkins", VGK="I. Barbashev", SJS="C. Graf", ANA="L. Carlsson", SEA="C. Stephenson", LAK="Q. Byfield", CGY="M. Backlund", VAN="D. O'Connor")
# where goals are not the story: assists (Byfield, 25 last season), shots (Carlsson, 2.8 a game last season), games (Barkov missed all of last season)
NEED_BY = dict(FLA=lambda p: (p["gp"], "games", "missed last season"), ANA=lambda p: (f'{p["sog"] / p["gp"]:.1f}', "shots", "2.8 a game last yr"), LAK=lambda p: (p["a"], "assists", "25 last season"), CBJ=lambda p: (p["a"], "assists", "35 last season"))
tone = lambda g: {"A": GREEN, "B": "#1F3A5F", "C": "#7A5200"}.get(g[0], RED)
last = lambda n: n.split(". ", 1)[-1].split(".", 1)[-1] if n[1:2] == "." else n

CSS = """.card{position:relative;padding:0}.hd{position:absolute;inset:0 0 auto 0}.bd{position:absolute;left:18px;right:18px;top:136px}
table{width:100%;border-collapse:collapse;font:500 17px/1 Inter;font-variant-numeric:tabular-nums;margin-bottom:13px}td{padding:4px 0;height:26px;border-bottom:1px solid #E3DACB;white-space:nowrap}td.n{text-align:right;font-weight:700;padding-left:8px}td b{font-weight:800}td.m{color:#4A4239}
tr:last-child td{border-bottom:0}.h th{font:600 16px/1 Inter;color:#4A4239;text-align:right;padding:0 0 5px 8px;white-space:nowrap;border-bottom:2px solid #1A1612}.h th:first-child{text-align:left;padding-left:0;font:800 18px/1 Inter;color:#B4361B}.g{text-align:right;font-weight:800;font-size:19px}.long{letter-spacing:-.045em}
.tiles{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-bottom:15px}.tiles div{background:#F0E8DA;border-radius:8px;padding:7px 10px 8px}.tiles h4{margin:0 0 -3px;font:800 18px/1 Inter;color:#B4361B}.tiles p{margin:0;font:500 16px/1.25 Inter;color:#4A4239;white-space:nowrap}.tiles p b{font:800 27px/1 Inter;color:#1A1612}.tiles .who{font-weight:800;color:#1A1612}.tiles .need{background:#FBE0D3}.tiles .need p b{color:#B4361B}
.wm{position:absolute;left:18px;bottom:9px;display:flex;align-items:center;gap:7px;font:700 18px Lora,FinePrintLora,serif}.by{position:absolute;right:18px;bottom:11px;font:500 16px Inter;color:#4A4239}"""


nz = lambda s: s[1:] if s.strip("+-0.%") == "" else s   # no "-0.00"


def names(u, team):
    """Surnames, with an initial when two teammates share one, and (D) when even the initial matches (Vancouver's two E. Petterssons)."""
    out = []
    if [p[0] for p in u] == ["A. Johansson"] * 2: return "Albert Johansson, Anton Johansson"   # Detroit has both
    for p in u:
        same = {q for q in team if last(q[0]) == last(p[0])}
        out.append(p[0] if u.count(p) > 1 else last(p[0]) if len(same) < 2 else f"{last(p[0])} ({p[1]})" if len({q[0] for q in same}) < 2 else p[0])
    return ", ".join(out)


def page(body, h):
    css = BASE_CSS % dict(w=540, h=h, ink=INK, paper=SNOW, red=RED) + CSS
    logo = mark(22, "hockey").replace("<svg ", '<svg class="logo" ', 1)
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>{css}</style>{wordmark_font()}</head><body><div class="card">{body}<div class="wm">{logo}The Fine Print</div></div>'
            + CHECK_JS.replace("if(!t)continue;const el=n.parentElement;", "const el=n.parentElement;if(!t||el.tagName=='SCRIPT')continue;") % dict(min=16, w=540, h=h) + "</body></html>")


def sky(h, art, seed):
    r = random.Random(seed); flakes = "".join(f'<circle cx="{r.uniform(0, 540):.0f}" cy="{r.uniform(3, h - 22):.0f}" r="{r.choice((1, 1.3, 1.7))}" fill="#fff" opacity="{r.choice((.2, .3, .45))}"/>' for _ in range(70))
    return (f'<svg class="hd" width="540" height="{h}" viewBox="0 0 540 {h}"><defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#12264A"/><stop offset="1" stop-color="#2B5480"/></linearGradient></defs>'
            f'<rect width="540" height="{h}" fill="url(#sky)"/>{flakes}{art}<path d="M0,{h - 10} Q135,{h - 24} 270,{h - 11} T540,{h - 14} V{h} H0Z" fill="{SNOW}"/></svg>')


def tag(x, y, g):
    """A gift tag with the season grade."""
    return (f'<g transform="translate({x},{y})"><path d="M-6,-46 q-14,-16 -4,-30 q10,-8 12,6 q2,-14 12,-6 q8,14 -8,30" fill="none" stroke="{GOLD}" stroke-width="3"/><path d="M-26,-50 H26 L46,-30 V48 Q46,54 40,54 H-40 Q-46,54 -46,48 V-30Z" fill="#C8402A" stroke="#fff" stroke-opacity=".35"/>'
            f'<circle cy="-38" r="5" fill="#12264A"/>' + t(0, 20, g, 50, 800) + t(0, 43, "season", 16, 600) + "</g>")


def scorecard(k, T, D, S):
    ink = logo_ink.PAL["nhl"][k][0]; name = FULL[k]; city, nick = (name.rsplit(" ", 1) if not name.endswith(("Maple Leafs", "Red Wings", "Blue Jackets", "Golden Knights")) else name.split(" ", 1)) if k != "VGK" else ("Vegas", "Golden Knights")
    if k == "DET": city, nick = "Detroit", "Red Wings"
    if k in ("TOR", "CBJ"): city, nick = name.split(" ", 1)
    head = sky(138, f'<path d="M62,0 V20" stroke="#F3D88A" stroke-width="1.5"/>' + ball(k, 62, 66, 40) + t(116, 41, city, 20, 600, "#DCE8F3", "start") + t(116, 74, nick, 32, 800, a="start")
               + t(116, 101, f'{rec(T)}, {WI.o(T["place"])} in the {T["division"]}', 16, 600, "#DCE8F3", "start") + f'<g transform="translate(482,73) scale(.94) translate(-482,-73)">{tag(482, 73, S["overall"])}</g>', k)
    rows = ""
    for key, label, low in SUBJ:
        s = S["s"][key]; d = (s["l10"] - s["v"]) * (-1 if low else 1); c = GREEN if d > 0 else RED if d < 0 else MUTE
        rows += f'<tr><td><b>{label}</b></td><td class="m">{FMT[key].format(s["v"])}</td><td class="n">{WI.o(s["r"])}</td><td class="n" style="color:{c}">{nz(L10[key].format(s["l10"]))}</td><td class="g" style="color:{tone(s["g"])}">{s["g"]}</td></tr>'
    grades = f'<table><tr class="h"><th colspan="2">Report card</th><th>NHL</th><th>Last 10</th><th>Grade</th></tr>{rows}</table>'
    P = {p["n"]: p for p in D["players"]}
    crew = {(p["n"], "D" if p["pos"] == "D" else "F") for p in D["players"]} | {(p, kind) for kind in "FD" for u in S[kind] for p in u["p"]}
    top = lambda key: [p for p in D["players"] if p[key] == max(q[key] for q in D["players"])]
    def tile(big, what, who, sub, cls=""): return f'<div class="{cls}"><p><b>{big}</b> {what}</p><p class="who">{who}</p><p>{sub}</p></div>'
    who = lambda ps: ps[0]["n"] if len(ps) == 1 else pair if len(ps) == 2 and len(pair := names([(p["n"], "F") for p in ps], crew)) < 20 else ps[0]["n"] if len(ps) == 2 else f"{len(ps)} tied"
    pts, gls = top("p"), top("g")
    lead = [tile(pts[0]["p"], "points", who(pts), f'in {pts[0]["gp"]} games' if len(pts) == 1 else "team lead"), tile(gls[0]["g"], "goals", who(gls), f'on {gls[0]["xg"]:.1f} xG' if len(gls) == 1 else f'and {gls[1]["n"]}' if len(gls) == 2 and who(gls) == gls[0]["n"] else "team lead")]
    big, what, sub = need_line(k, P[NEED[k]])
    tiles = f'<div class="tiles"><h4 style="grid-column:span 2">Scoring leaders</h4><h4>Need more</h4>{"".join(lead)}{tile(big, what, NEED[k], sub, "need")}</div>'
    def ln(u, kind, also=False):
        c = GREEN if u["net60"] > .005 else RED if u["net60"] < -.005 else MUTE
        return f'<tr><td>{"Also: " if also else ""}<b class="{"long" if len(nm := names([(p, kind) for p in u["p"]], crew)) > (24 if also else 34) else ""}">{nm}</b></td><td class="n" style="font-weight:500">{u["min"]}</td><td class="n" style="font-weight:500">{u["gf"]}-{u["ga"]}</td><td class="n" style="color:{c}">{nz(format(u["net60"], "+.2f"))}</td></tr>'
    lines = f'<table><tr class="h"><th>Lines at 5v5</th><th>Min</th><th>Goals</th><th>Net xG/60</th></tr>{"".join(ln(u, kind) for kind in "FD" for u in S[kind])}{ln(S["also"], "F", True) if S["also"] else ""}</table>'
    gl = "".join(f'<tr><td><b>{g["n"]}</b></td><td class="n" style="font-weight:500">{g["gp"]}</td><td class="n" style="font-weight:500">{100 * g["sv"]:.1f}%</td><td class="n" style="color:{GREEN if g["gsax"] > 0 else RED}">{g["gsax"]:+.1f}</td></tr>' for g in D["goalies"][:2])
    goalies = f'<table><tr class="h"><th>Goalies</th><th>GP</th><th>Save %</th><th>Goals saved vs avg</th></tr>{gl}</table>'
    n = len(S["F"]) + len(S["D"]) + bool(S["also"])
    return page(head + f'<div class="bd">{grades}{tiles}{lines}{goalies}</div><div class="by">Through Dec 22. xG: Fine Print model</div>', 650 + 26 * n), 650 + 26 * n


def need_line(k, p):
    """The number that makes the case for wanting more: goals against chances, else the 84-game pace against last season."""
    if k in NEED_BY: return NEED_BY[k](p)
    if p["xg"] - p["g"] >= 1.25: return p["g"], "goals", f'on {p["xg"]:.1f} xG'
    lg = int(p["last"].split("G ")[0]); pace = round(p["g"] / p["gp"] * 84)
    if pace >= lg - 2: raise SystemExit(f"{k}: nothing on the card says why {p['n']} is the pick")
    return p["g"], "goals", f"{lg} last season"


def report(F, S):
    """All 32 grades, best to worst, two columns."""
    o = sorted(S, key=lambda k: S[k]["orank"]); art = "".join(pine(x, 140, s) for x, s in ((400, .7), (450, 1.0), (505, .8))); b = sky(150, art, 9)
    b += '<div style="position:absolute;left:22px;top:24px;color:#fff"><h1 style="font-size:36px;margin:0;line-height:1.05">NHL report cards</h1><div style="font:500 18px/1.3 Inter;color:#DCE8F3;margin-top:6px;width:350px">A season grade for every team, compared with the rest of the league</div></div>'
    row = lambda k: (f'<div style="display:flex;align-items:center;gap:9px;height:46px;border-bottom:1px solid #E3DACB"><img src="{(ROOT / f"assets/logos_tight/nhl/{k}.svg").as_uri()}" style="width:36px;height:32px;object-fit:contain"><span style="font:700 18px/1.05 Inter">'
                     f'{F[k]["name"]}<br><span style="font:500 16px Inter;color:{MUTE}">{rec(F[k])}</span></span><b style="margin-left:auto;width:42px;flex:none;font:800 25px Inter;color:{tone(S[k]["overall"])}">{S[k]["overall"]}</b></div>')
    b += '<div style="position:absolute;left:20px;right:20px;top:152px;display:grid;grid-template-columns:1fr 1fr;gap:0 26px">' + "".join(f'<div>{"".join(map(row, c))}</div>' for c in (o[:16], o[16:])) + '</div><div class="by">Through Dec 22</div>'
    return page(b, 930)


rec = lambda T: f'{T["record"]} ({T["pts"]} Pts)'   # Eric, Dec 24: points after every record


def cover(d, F, S):
    """One division's lead picture: a real-looking fir with the teams on it in order, eight presents in team colors, and a live shift between two of them (Eric, Dec 24)."""
    ks = [k for k in F if F[k]["division"] == d]; H = 1010; seed = ["Atlantic", "Metropolitan", "Central", "Pacific"].index(d) + 1
    Y = [150 + 62 * i for i in range(8)]; X = [131, 112, 156, 92, 168, 76, 182, 104]; cx, tw, th, ty = 132, 296, 604, 88
    fir = tree.fir(tw, th, seed + 2)
    pic = art.bake({f"presents_{d}": art.pile([art.colors(k) for k in ks], seed, w=1140, h=480, pos=[0, 5.8, 17], at=[0, .8, .6], fov=22), f"game_{d}": art.game(d)})
    body = (f'<svg class="hd" width="540" height="{H}" viewBox="0 0 540 {H}">{art.DEFS}<rect width="540" height="{H}" fill="url(#night)"/>{art.flakes(190, 540, 640, seed, (274, 118, 540, 612))}'
            f'<path d="M0,668 Q150,640 300,656 T540,646 V{H} H0Z" fill="#C6D8E8"/>{art.woods(268, 540, 668, seed, (30, 58))}<path d="M0,676 Q170,654 330,674 T540,664 V{H} H0Z" fill="url(#snowb)"/>'
            f'<ellipse cx="{cx}" cy="664" rx="120" ry="12" fill="#17304F" opacity=".35"/>{art.img(fir, cx - tw / 2, ty, tw, th)}{art.lights(fir, cx - tw / 2, ty, tw, th, 85, seed)}{art.star(cx, ty + 8, 21)}')
    for i, k in enumerate(ks):
        x, y = X[i], Y[i]; r = 25; f = (ROOT / f"assets/logos_tight/nhl/{k}.svg").as_uri(); city = {"NYI": "NY Islanders", "NYR": "NY Rangers"}.get(k, F[k]["name"])
        body += (f'<circle cx="{x + 2}" cy="{y + 4}" r="{r + 1}" fill="#04140E" opacity=".45"/><rect x="{x - 4}" y="{y - r - 6}" width="8" height="8" rx="1.5" fill="#D9A93A"/><circle cx="{x}" cy="{y}" r="{r}" fill="#FDFBF5"/>'
                 f'<image href="{f}" x="{x - r * .76}" y="{y - r * .66}" width="{r * 1.52}" height="{r * 1.32}"/><circle cx="{x}" cy="{y}" r="{r}" fill="url(#pearl)" stroke="#D9A93A" stroke-width="1.6"/><ellipse cx="{x - 9}" cy="{y - 14}" rx="7" ry="3.6" transform="rotate(-35 {x - 9} {y - 14})" fill="#fff" opacity=".5"/>')
        body += t(282, y - 1, city, 24, 800, a="start") + t(282, y + 21, rec(F[k]), 17, 500, "#DCE8F3", "start") + t(474, y + 12, S[k]["overall"], 36, 800, GOLD, "start")
        if i < 7: body += f'<path d="M282,{y + 32} H526" stroke="#fff" stroke-opacity=".16"/>'
    body += art.img(pic[f"presents_{d}"], -14, 612, 312, 131) + art.img(pic[f"game_{d}"], 0, 690, 540, 290) + f'<rect y="979" width="540" height="31" fill="{SNOW}"/>'
    body += t(24, 48, f"{d} Division", 36, 800, a="start") + t(24, 76, "Season grades at Christmas", 20, 500, "#DCE8F3", "start") + "</svg>"
    return page(body + '<div class="by">Through Dec 22</div>', H)


def wishcard(k, n):
    """The small picture over each team's Celebrate and Christmas wish lines: a lit fir, glass balls and presents in the team's colors. No words on it; those are in the article at its own text size."""
    c = art.colors(k); H = 210; sd = n % 4 + 1; tw, th = 150, 206; tx = (60, 200, 320, 120)[n % 4]; fir = tree.fir(tw, th, sd + 6)
    pic = art.bake({f"gift_{k}": wishpile(k, n)})[f"gift_{k}"]
    body = (f'<svg width="540" height="{H}" viewBox="0 0 540 {H}" style="display:block">{art.DEFS}<rect width="540" height="{H}" fill="url(#night)"/>{art.flakes(90, 540, 170, n)}<path d="M0,166 Q140,146 290,160 T540,152 V{H} H0Z" fill="#C6D8E8"/>{art.woods(-10, 545, 168, n, (42, 84))}'
            f'<path d="M0,172 Q170,158 330,174 T540,166 V{H} H0Z" fill="url(#snowb)"/><circle cx="{tx + tw / 2}" cy="104" r="120" fill="url(#halo)" opacity=".5"/>{art.img(fir, tx, -2, tw, th)}{art.lights(fir, tx, -2, tw, th, 38, n, [c[0], c[1]] * 6, 5)}{art.star(tx + tw / 2, 9, 9)}'
            f'{art.img(pic, tx + tw / 2 - 150, 122, 300, 100)}</svg>')
    css = BASE_CSS % dict(w=540, h=H, ink=INK, paper=SNOW, red=RED) + ".card{padding:0}"
    return f'<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head><body><div class="card">{body}</div></body></html>', H


def wishpile(k, n):
    a, b = art.colors(k); return art.pile([(a, b), (b, a), (a, b), (a, b), (b, a)], n + 40, [(-3.6, .6, .5), (-1.7, 1.7, -.6), (1.5, 1.4, .4), (3.4, .3, -.5), (.1, 2.5, .9)], w=900, h=300, pos=[0, 5.2, 17], at=[0, .8, 1], fov=18)


def gifts(F, R):
    """{team: (celebrate, wish)}: the article's own lines where it has them, else the social card's."""
    import deepdive as DD, paragraphs as PG
    W = {w[0]: w[4:] for w in WI.wishes(F, strict=False)}; dot = lambda x: x if x.endswith(".") else x + "."
    return {k: tuple(dot(PG.fill(own, t, R[k]) if own else old) for own, old in zip(DD.TREE[k], W[k])) for k, t in F.items()}


def one(job):
    html, h, dst = job
    with tempfile.TemporaryDirectory() as d: shutil.copy(render([html], f"{d}/x", size={**SIZE, "h": h}, strict="--draft" not in sys.argv)[0], dst)
    return dst


if __name__ == "__main__":
    import deep, facts   # noqa: E402,F401
    day = sys.argv[1]; only = [a for a in sys.argv[2:] if a.isupper()]; O = ROOT / "out/holiday"
    F = facts.facts(day); D = json.loads((O / f"deep_{day}.json").read_text()); S = json.loads((O / f"season_{day}.json").read_text())
    n = {}
    for k, v in F.items(): n[v["division"]] = n.get(v["division"], 0) + 1; v["place"] = n[v["division"]]
    jobs = [(*scorecard(k, F[k], D[k], S[k]), O / f"score_{day}_{k}.png") for k in F if not only or k in only]
    if not only or "WISH" in only:
        art.bake({f"gift_{k}": wishpile(k, n) for n, k in enumerate(F)}); jobs += [(*wishcard(k, n), O / f"wish_{day}_{k}.png") for n, k in enumerate(F)]
    if not only or "ALL" in only: jobs.append((report(F, S), 930, O / f"score_{day}_ALL.png"))
    if not only or "DIV" in only: jobs += [(cover(d, F, S), 1010, O / f"score_{day}_{d}.png") for d in ("Atlantic", "Metropolitan", "Central", "Pacific")]
    with cf.ThreadPoolExecutor(4) as ex: [print(p.name) for p in ex.map(one, jobs)]
