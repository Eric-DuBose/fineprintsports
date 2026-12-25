"""One season scorecard per team, plus the all-32 report card (Eric, Dec 24 2026: "Every team should get an image scorecard, design it up").

    python3 nhl/holiday/scorecards.py 2026-12-22 [TBL MTL ...]     # after facts.py, deep.py, season.py -> out/holiday/score_<date>_<TEAM>.png and ..._ALL.png

Order on a card: grade, seven graded subjects (number, league rank, last 10), scoring leaders and the player they need more from, lines, goalies. Eric, Dec 24:
shorter card, no scorers table; the celebrate and wish lines live in the article (deepdive.TREE). 1080 px wide, smallest text 32 px, so it reads on a phone. All numbers come from the three JSON files.
"""
import concurrent.futures as cf, json, pathlib, random, shutil, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "nhl/holiday")]
import logo_ink   # noqa: E402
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


def gift(x, y, w, h, c, rb, k=None):
    """A wrapped present sitting on (x, y), the middle of its bottom edge; a team's logo on the front when k is given."""
    logo = ""
    if k: r = h * .34; logo = f'<circle cx="{x}" cy="{y - h / 2 + 1}" r="{r}" fill="#FFFDF8" stroke="{rb}" stroke-width="1.5"/><image href="{(ROOT / f"assets/logos_tight/nhl/{k}.svg").as_uri()}" x="{x - r * .72}" y="{y - h / 2 + 1 - r * .66}" width="{r * 1.44}" height="{r * 1.32}"/>'
    return (f'<rect x="{x - w / 2}" y="{y - h}" width="{w}" height="{h}" rx="2" fill="{c}" stroke="#fff" stroke-opacity=".55"/><rect x="{x - w / 2 - 2}" y="{y - h - 5}" width="{w + 4}" height="7" rx="2" fill="{c}" stroke="#fff" stroke-opacity=".55"/>'
            f'<rect x="{x - 3}" y="{y - h - 5}" width="6" height="{h + 5}" fill="{rb}"/><path d="M{x},{y - h - 5} q-13,-13 -12,-2 q2,4 12,2 q13,-13 12,-2 q-2,4 -12,2" fill="none" stroke="{rb}" stroke-width="3"/>{logo}')


def colors(k):
    """(box, ribbon): the team's primary color, with the logo's own second color or gold on black, else white."""
    c = logo_ink.PAL["nhl"][k][0]; return c, logo_ink.PALE["nhl"].get(k) or ("#FFFFFF" if k not in ("STL", "BUF") else GOLD)


def bigtree(cx, top, bottom, half):
    """A wide fir in four tiers with snow on each hem."""
    out = []; n = 4; step = (bottom - top) / n
    for i in reversed(range(n)):
        y1, y2 = top + i * step - (26 if i else 0), top + (i + 1) * step; a, b = (4 if not i else half * (.2 + .13 * i)), half * (.52 + .16 * i)
        pts = [cx + b - j * 2 * b / 5 for j in range(6)]; sc = "".join(f"Q{(p + q) / 2:.1f},{y2 + 15} {q:.1f},{y2}" for p, q in zip(pts, pts[1:]))
        out.append(f'<path d="M{cx - a},{y1} L{cx + a},{y1} Q{cx + a + (b - a) * .3:.1f},{y1 + (y2 - y1) * .65:.0f} {cx + b},{y2} {sc} Q{cx - a - (b - a) * .3:.1f},{y1 + (y2 - y1) * .65:.0f} {cx - a},{y1}Z" fill="{"#1E5B3E" if i % 2 == 0 else "#17462F"}"/>'
                   f'<path d="M{cx + b},{y2} {sc}" fill="none" stroke="#F4F8FB" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>')
    return "".join(out)


def skater(x, y, k, face=1, pose=0):
    """A cartoon skater in k's colors, feet at (x, y), facing right when face=1."""
    c, rb = colors(k); logo = (ROOT / f"assets/logos_tight/nhl/{k}.svg").as_uri()
    leg = [("M-10,-44 L-22,-22 L-30,-8", "M8,-44 L20,-26 L22,-8", -30, 22), ("M-10,-44 L-16,-24 L-14,-8", "M8,-44 L24,-28 L36,-12", -14, 36)][pose]
    skate = lambda sx, sy: f'<path d="M{sx - 9},{sy - 6} h14 q8,0 8,7 h-22z" fill="#1A1612"/><path d="M{sx - 12},{sy + 5} h30 q3,0 3,-4" fill="none" stroke="#9AA7B5" stroke-width="2.4" stroke-linecap="round"/>'
    g = (f'<ellipse cx="2" cy="7" rx="40" ry="5" fill="#8FB3D4" opacity=".55"/><path d="{leg[0]}" fill="none" stroke="#23211F" stroke-width="12" stroke-linecap="round" stroke-linejoin="round"/><path d="{leg[1]}" fill="none" stroke="#23211F" stroke-width="12" stroke-linecap="round" stroke-linejoin="round"/>'
         f'<path d="{leg[0]}" fill="none" stroke="{c}" stroke-width="12" stroke-dasharray="0 24 9 99" stroke-linejoin="round"/>{skate(leg[2], -6)}{skate(leg[3], -6 if pose == 0 else -12)}'
         f'<path d="M-18,-50 h34 l-3,14 h-28z" fill="#23211F"/>'
         f'<path d="M-20,-92 q18,-10 36,0 l2,46 h-40z" fill="{c}" stroke="#fff" stroke-width="1.5"/><path d="M-21,-57 h39 M-21,-51 h39" stroke="{rb}" stroke-width="3.5"/>'
         f'<path d="M-17,-86 q-16,12 -6,26 q10,8 30,6" fill="none" stroke="{c}" stroke-width="11" stroke-linecap="round"/>'
         f'<path d="M12,-86 q18,10 16,28" fill="none" stroke="{c}" stroke-width="11" stroke-linecap="round"/>'
         f'<path d="M2,-62 L46,0 q4,6 14,4" fill="none" stroke="#B98A4E" stroke-width="4.5" stroke-linecap="round"/><path d="M44,0 q5,6 18,4" fill="none" stroke="#1A1612" stroke-width="5.5" stroke-linecap="round"/>'
         f'<circle cx="8" cy="-54" r="6" fill="{rb}" stroke="#1A1612" stroke-width="1"/><circle cx="28" cy="-56" r="6" fill="{rb}" stroke="#1A1612" stroke-width="1"/>'
         f'<g transform="translate(-1,-75) scale({face},1)"><circle r="12" fill="#FFFDF8"/><image href="{logo}" x="-9" y="-8" width="18" height="16"/></g>'
         f'<circle cx="0" cy="-111" r="18" fill="#F2C9A0"/><path d="M-19,-112 q0,-22 19,-22 t20,20 q-10,-7 -22,-6 t-17,8z" fill="{c}" stroke="#fff" stroke-width="1.5"/>'
         f'<circle cx="4" cy="-108" r="2.4" fill="#1A1612"/><circle cx="14" cy="-108" r="2.4" fill="#1A1612"/><path d="M4,-101 q6,6 12,0" fill="none" stroke="#1A1612" stroke-width="2" stroke-linecap="round"/><circle cx="-1" cy="-102" r="3.5" fill="#E8897A" opacity=".6"/>')
    return f'<g transform="translate({x},{y}) scale({face},1)">{g}</g>'


def rink(y, h, teams):
    x, w = 14, 512
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="54" fill="#DCEBF7" stroke="#B4361B" stroke-width="6"/><rect x="{x + 6}" y="{y + 6}" width="{w - 12}" height="{h - 12}" rx="48" fill="none" stroke="#FFC93C" stroke-width="3"/>'
            f'<path d="M270,{y + 8} V{y + h - 8}" stroke="#C8402A" stroke-width="4"/><path d="M170,{y + 8} V{y + h - 8} M370,{y + 8} V{y + h - 8}" stroke="#2E6FB0" stroke-width="4"/>'
            f'<circle cx="270" cy="{y + h / 2}" r="34" fill="none" stroke="#2E6FB0" stroke-width="3"/>'
            + skater(128, y + h - 20, teams[0], 1, 1) + skater(408, y + h - 26, teams[1], -1, 0)
            + f'<ellipse cx="270" cy="{y + h - 30}" rx="11" ry="4.5" fill="#1A1612"/>')


def cover(d, F, S):
    """One division's lead picture: a wide tree, one team per level, eight presents in team colors and a rink (Eric, Dec 24)."""
    import cards
    ks = [k for k in F if F[k]["division"] == d]; H = 960; seed = cards.DIVS.index(d); g = {k: S[k]["overall"] for k in ks}
    Y = [146 + 62 * i for i in range(8)]; X = [126, 106, 150, 88, 164, 70, 172, 74]; cx = 124
    body = sky(H, "", 25 + seed).replace(f"M0,{H - 10} Q135,{H - 24} 270,{H - 11} T540,{H - 14}", f"M0,690 Q135,664 270,684 T540,672").replace("</svg>", "", 1)
    body += f'<rect x="{cx - 14}" y="620" width="28" height="44" fill="#6B4423"/>' + bigtree(cx, 112, 632, 122)
    body += f'<path d="M{X[0]},{Y[0]} ' + " ".join(f"Q{(X[i] + X[i + 1]) / 2 + (-38 if i % 2 else 38)},{(Y[i] + Y[i + 1]) / 2 + 12} {X[i + 1]},{Y[i + 1]}" for i in range(7)) + '" fill="none" stroke="#F3D88A" stroke-width="2"/>'
    body += f'<g transform="translate({cx},100) scale(2.2)"><path d="{cards.STAR}" fill="#FFC93C" stroke="#8A6210" stroke-width=".6"/></g>'
    for i, k in enumerate(ks):
        x, y = X[i], Y[i]; city = {"NYI": "NY Islanders", "NYR": "NY Rangers"}.get(k, F[k]["name"])
        body += ball(k, x, y, 27) + t(248, y + 1, city, 24, 800, a="start") + t(248, y + 23, rec(F[k]), 17, 500, "#DCE8F3", "start") + t(466, y + 14, g[k], 36, 800, GOLD, "start")
        body += f'<path d="M248,{y + 34} H524" stroke="#fff" stroke-opacity=".14"/>' if i < 7 else ""
    for i, k in enumerate(ks):   # presents under the tree, back row then front, in standings order
        c, rb = colors(k); col, row = i % 4, i // 4
        body += gift(cx - 93 + 62 * col, 698 + 54 * row, 50, 40, c, rb, k)
    R = random.Random(d); pair = R.sample(ks, 2)
    body += rink(778, 140, pair) + t(24, 48, f"{d} Division", 36, 800, a="start") + t(24, 76, "Season grades at Christmas", 20, 500, "#DCE8F3", "start") + "</svg>"
    return page(body + '<div class="by">Through Dec 22</div>', H)


# the picture for each team's wish: what kind of present it is (stocking = get healthy, letter = a signature or a pick, cane = goals, globe = goaltending, bell = the rest)
ICON = dict(OTT="cane", FLA="stocking", TBL="letter", MTL="stocking", BUF="stocking", BOS="stocking", DET="globe", TOR="cane", CAR="cane", NJD="globe", NYI="stocking", NYR="cane", WSH="cane", CBJ="stocking",
            PHI="cane", PIT="globe", MIN="letter", COL="stocking", DAL="stocking", NSH="cane", STL="globe", UTA="globe", WPG="bell", CHI="stocking", EDM="stocking", VGK="bell", SJS="bell", ANA="globe",
            SEA="globe", LAK="globe", CGY="cane", VAN="letter")


def icon(kind):
    """A 64 x 64 Christmas icon."""
    if kind == "stocking": a = f'<path d="M20,8 h22 v26 q0,6 6,10 q10,8 2,16 q-8,6 -18,-2 l-10,-9 q-4,-4 -2,-10z" fill="#C8402A"/><rect x="17" y="4" width="28" height="12" rx="3" fill="#FFFDF8" stroke="#1A1612" stroke-width="1.5"/><path d="M25,30 h10 M30,25 v10" stroke="#fff" stroke-width="4" stroke-linecap="round"/>'
    elif kind == "cane": a = "".join(f'<path d="M20,58 V20 a14,14 0 0 1 28,0 v8" fill="none" stroke="{c}" stroke-width="{w}" stroke-linecap="round"{d}/>' for c, w, d in (("#1A1612", 14, ""), ("#FFFDF8", 11, ""), ("#C8402A", 11, ' stroke-dasharray="6 14"'))) + '<ellipse cx="46" cy="54" rx="13" ry="7" fill="#1A1612"/>'
    elif kind == "globe": a = ('<circle cx="32" cy="28" r="25" fill="#CFE6F7" stroke="#1F3A5F" stroke-width="2.5"/><path d="M14,40 q18,-10 36,0" fill="#fff"/><path d="M20,38 v-18 h24 v18" fill="none" stroke="#C8402A" stroke-width="3.5"/><path d="M26,20 v18 M32,20 v18 M38,20 v18 M20,29 h24" stroke="#9AA7B5" stroke-width="1"/><ellipse cx="32" cy="38" rx="6" ry="3" fill="#1A1612"/>'
                              + "".join(f'<circle cx="{x}" cy="{y}" r="1.8" fill="#fff"/>' for x, y in ((18, 18), (46, 16), (32, 9), (50, 30), (13, 30))) + '<path d="M12,48 h40 l5,12 h-50z" fill="#1E5B3E"/>')
    elif kind == "letter": a = '<rect x="5" y="14" width="54" height="40" rx="3" fill="#FFFDF8" stroke="#1A1612" stroke-width="2"/><path d="M5,16 L32,38 L59,16" fill="none" stroke="#1A1612" stroke-width="2"/><circle cx="32" cy="38" r="9" fill="#C8402A"/><path d="M32,32 l2,4 4.5,.5 -3.4,3 1,4.5 -4.1,-2.4 -4.1,2.4 1,-4.5 -3.4,-3 4.500,-.5z" fill="#FFC93C"/>'
    else: a = '<path d="M32,8 q18,0 18,24 q0,12 8,18 h-52 q8,-6 8,-18 q0,-24 18,-24z" fill="#FFC93C" stroke="#8A6210" stroke-width="2"/><circle cx="32" cy="56" r="6" fill="#8A6210"/><path d="M32,10 q-14,-12 -16,0 q4,7 16,0 q14,-12 16,0 q-4,7 -16,0" fill="#C8402A"/>'
    return f'<svg width="54" height="54" viewBox="0 0 64 64">{a}</svg>'


def wishcard(k, cel, wish):
    """Under the tree: the team's present, what to celebrate and the Christmas wish."""
    c, rb = colors(k); H = 270
    star = f'<svg width="54" height="54" viewBox="-11 -11 22 22"><path d="M0,-10 L2.9,-3.6 9.8,-3 4.6,1.6 6.2,8.4 0,4.8 -6.2,8.4 -4.6,1.6 -9.8,-3 -2.9,-3.6Z" fill="#FFC93C" stroke="#8A6210" stroke-width=".8"/></svg>'
    art = (f'<svg width="164" height="{H}" viewBox="0 0 164 {H}" style="position:absolute;left:0;top:0"><rect width="164" height="{H}" fill="#163258"/>'
           + "".join(f'<circle cx="{x}" cy="{y}" r="1.4" fill="#fff" opacity=".5"/>' for x, y in ((14, 24), (40, 60), (132, 30), (150, 92), (20, 120), (112, 14), (146, 160), (10, 186)))
           + f'<path d="M0,{H - 40} q82,-18 164,0 V{H} H0Z" fill="#F4F8FB"/><rect x="75" y="178" width="14" height="24" fill="#6B4423"/>{bigtree(82, 30, 186, 62)}<g transform="translate(82,28) scale(1.6)"><path d="M0,-10 L2.9,-3.6 9.8,-3 4.6,1.6 6.2,8.4 0,4.8 -6.2,8.4 -4.6,1.6 -9.8,-3 -2.9,-3.6Z" fill="#FFC93C"/></g>'
           + gift(82, H - 16, 84, 60, c, rb, k) + "</svg>")
    row = lambda ic, lab, col, txt: f'<div style="display:flex;gap:12px;align-items:center"><div style="flex:none;width:54px">{ic}</div><div><div style="font:800 17px Inter;color:{col};margin-bottom:2px">{lab}</div><div style="font:600 20px/1.24 Inter">{txt}</div></div></div>'
    body = (art + f'<div style="position:absolute;left:178px;right:14px;top:0;height:{H - 6}px;display:flex;flex-direction:column;justify-content:center;gap:20px">'
            + row(star, "Celebrate", GREEN, cel) + row(icon(ICON[k]), "Christmas wish", RED, wish) + "</div>")
    css = BASE_CSS % dict(w=540, h=H, ink=INK, paper=SNOW, red=RED) + ".card{position:relative;padding:0}"
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head><body><div class="card">{body}</div>'
            + CHECK_JS.replace("if(!t)continue;const el=n.parentElement;", "const el=n.parentElement;if(!t||el.tagName=='SCRIPT')continue;") % dict(min=16, w=540, h=H) + "</body></html>"), H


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
        import paragraphs as PG
        F2, R = PG.load(day); jobs += [(*wishcard(k, *g), O / f"wish_{day}_{k}.png") for k, g in gifts(F2, R).items()]
    if not only or "ALL" in only: jobs.append((report(F, S), 930, O / f"score_{day}_ALL.png"))
    if not only or "DIV" in only: jobs += [(cover(d, F, S), 960, O / f"score_{day}_{d}.png") for d in ("Atlantic", "Metropolitan", "Central", "Pacific")]
    with cf.ThreadPoolExecutor(4) as ex: [print(p.name) for p in ex.map(one, jobs)]
