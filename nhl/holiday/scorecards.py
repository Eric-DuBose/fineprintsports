"""One season scorecard per team, plus the all-32 report card (Eric, Dec 24 2026: "Every team should get an image scorecard, design it up").

    python3 nhl/holiday/scorecards.py 2026-12-22 [TBL MTL ...]     # after facts.py, deep.py, season.py -> out/holiday/score_<date>_<TEAM>.png and ..._ALL.png

Order on a card: grade, seven graded subjects (number, league rank, last 10), the line sheet Eric liked from the live cards, scorers, goalies, the celebrate and
wish lines from wishes.py. 1080 px wide, smallest text 32 px, so it reads on a phone. All numbers come from the three JSON files.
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

SIZE = {"w": 540, "h": 1146, "scale": 2, "min_font": 16, "body_font": 17}
INK, MUTE, RED, GREEN, GOLD, SNOW = "#1A1612", "#4A4239", "#B4361B", "#1E7A4C", "#FFC93C", "#FBF7EF"
FMT = dict(rec="{:.0f}% of points", gf="{:.2f} goals a game", xg5="{:.1f}% of 5v5 xG", xga="{:.2f} 5v5 xG against", gsax="{:+.2f} goals a game", pp="{:.1f}%", pk="{:.1f}%")
L10 = dict(rec="{:.0f}%", gf="{:.2f}", xg5="{:.1f}%", xga="{:.2f}", gsax="{:+.2f}", pp="{:.1f}%", pk="{:.1f}%")
# one skater each team needs more from; the numbers on the card make the case (goals against xG, or against last season)
NEED = dict(OTT="F. Zetterlund", FLA="A. Barkov", TBL="B. Point", MTL="C. Caufield", BUF="J. Doan", BOS="P. Zacha", DET="A. DeBrincat", TOR="D. Raddysh", CAR="S. Jarvis", NJD="J. Bratt", NYI="M. Barzal", NYR="P. Dorofeyev",
            WSH="A. Ovechkin", CBJ="A. Fantilli", PHI="T. Zegras", PIT="B. Kindel", MIN="R. Hartman", COL="M. Necas", DAL="J. Hryckowian", NSH="M. Bourque", STL="P. Buchnevich", UTA="D. Guenther", WPG="G. Vilardi", CHI="R. Donato",
            EDM="R. Nugent-Hopkins", VGK="I. Barbashev", SJS="C. Graf", ANA="L. Carlsson", SEA="C. Stephenson", LAK="Q. Byfield", CGY="M. Backlund", VAN="J. DeBrusk")
# the wish as the article tells it, where that differs from the social card's
WISH = dict(COL="A quick recovery for Mackenzie Blackwood", FLA="A full second half from Aleksander Barkov", MTL="A healthy Ivan Demidov by January", TOR="A second line that scores", CAR="More goals from Seth Jarvis, who has 6",
            NJD="A steadier Jake Allen behind Connor Hellebuyck", MIN="A Quinn Hughes contract extension", UTA="League-average goaltending", WPG="Better starts and more scoring depth", VAN="The first pick in the draft", STL="A settled answer in net behind Joel Hofer")
tone = lambda g: {"A": GREEN, "B": "#1F3A5F", "C": "#7A5200"}.get(g[0], RED)
last = lambda n: n.split(". ", 1)[-1].split(".", 1)[-1] if n[1:2] == "." else n

CSS = """.card{position:relative;padding:0}.hd{position:absolute;inset:0 0 auto 0}.bd{position:absolute;left:18px;right:18px;top:152px}
h2{font:800 17px/1 Inter;color:#B4361B;margin:13px 0 3px;padding-bottom:4px;border-bottom:2px solid #1A1612;display:flex;justify-content:space-between;letter-spacing:0}.long{letter-spacing:-.045em}h2 span{font-weight:600;font-size:16px;color:#4A4239}
table{width:100%;border-collapse:collapse;font:500 17px/1 Inter;font-variant-numeric:tabular-nums}td{padding:4.5px 0;border-bottom:1px solid #E3DACB;white-space:nowrap}td.n{text-align:right;font-weight:700;padding-left:8px}td b{font-weight:800}td.m,th{color:#4A4239}
th{font:600 16px/1 Inter;text-align:right;padding:4px 0 3px 8px;white-space:nowrap}th:first-child{text-align:left}.g{text-align:right;font-weight:800;font-size:19px}.need td{background:#FBE9DF}.need td:first-child{padding-left:0}
.w{margin-top:12px;display:grid;gap:7px;font:600 17px/1.22 Inter}.w div{display:grid;grid-template-columns:84px 1fr;gap:8px}.w b{font-weight:800}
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


def scorecard(k, T, D, S, wish):
    ink = logo_ink.PAL["nhl"][k][0]; name = FULL[k]; city, nick = (name.rsplit(" ", 1) if not name.endswith(("Maple Leafs", "Red Wings", "Blue Jackets", "Golden Knights")) else name.split(" ", 1)) if k != "VGK" else ("Vegas", "Golden Knights")
    if k == "DET": city, nick = "Detroit", "Red Wings"
    if k in ("TOR", "CBJ"): city, nick = name.split(" ", 1)
    head = sky(158, f'<path d="M66,0 V26" stroke="#F3D88A" stroke-width="1.5"/>' + ball(k, 66, 76, 44) + t(126, 48, city, 21, 600, "#DCE8F3", "start") + t(126, 82, nick, 33, 800, a="start")
               + t(126, 110, f'{T["record"]}, {WI.o(T["place"])} in the {T["division"]}', 17, 600, "#DCE8F3", "start") + tag(478, 88, S["overall"]), k)
    rows = ""
    for key, label, low in SUBJ:
        s = S["s"][key]; d = (s["l10"] - s["v"]) * (-1 if low else 1); c = GREEN if d > 0 else RED if d < 0 else MUTE
        rows += f'<tr><td><b>{label}</b></td><td class="m">{FMT[key].format(s["v"])}</td><td class="n">{WI.o(s["r"])}</td><td class="n" style="color:{c}">{nz(L10[key].format(s["l10"]))}</td><td class="g" style="color:{tone(s["g"])}">{s["g"]}</td></tr>'
    grades = f'<h2>Report card</h2><table><tr><th></th><th></th><th>NHL</th><th>Last 10</th><th>Grade</th></tr>{rows}</table>'
    crew = {(p["n"], "D" if p["pos"] == "D" else "F") for p in D["players"]} | {(p, kind) for kind in "FD" for u in S[kind] for p in u["p"]}
    def ln(u, kind, also=False):
        c = GREEN if u["net60"] > .005 else RED if u["net60"] < -.005 else MUTE
        return f'<tr><td>{"Also: " if also else ""}<b class="{"long" if len(nm := names([(p, kind) for p in u["p"]], crew)) > (24 if also else 34) else ""}">{nm}</b></td><td class="n" style="font-weight:500">{u["min"]}</td><td class="n" style="font-weight:500">{u["gf"]}-{u["ga"]}</td><td class="n" style="color:{c}">{nz(format(u["net60"], "+.2f"))}</td></tr>'
    lines = f'<h2>Line sheet <span>most-used at 5v5, each player once</span></h2><table><tr><th></th><th>Min</th><th>Goals</th><th>Net xG/60</th></tr>{"".join(ln(u, kind) for kind in "FD" for u in S[kind])}{ln(S["also"], "F", True) if S["also"] else ""}</table>'
    P = {p["n"]: p for p in D["players"]}; need = P[NEED[k]]; top = [p for p in D["players"] if p is not need][:4]
    def pl(p, cls=""):
        z = p["last"].split("G ")[0] if "G " in p["last"] else "-"
        return f'<tr class="{cls}"><td><b>{p["n"]}</b>{" <span style=&quot;color:#B4361B;font-weight:700&quot;>need more</span>".replace("&quot;", chr(34)) if cls else ""}</td>' + "".join(f'<td class="n" style="font-weight:{w}">{v}</td>' for v, w in ((p["gp"], 500), (p["g"], 800), (f'{p["xg"]:.1f}', 500), (p["a"], 500), (p["p"], 800), (z, 500))) + "</tr>"
    players = f'<h2>Scorers</h2><table><tr><th></th><th>GP</th><th>G</th><th>xG</th><th>A</th><th>Pts</th><th>Last yr G</th></tr>{"".join(pl(p) for p in top)}{pl(need, "need")}</table>'
    gl = "".join(f'<tr><td><b>{g["n"]}</b></td><td class="n" style="font-weight:500">{g["gp"]}</td><td class="n" style="font-weight:500">{100 * g["sv"]:.1f}%</td><td class="n" style="color:{GREEN if g["gsax"] > 0 else RED}">{g["gsax"]:+.1f}</td></tr>' for g in D["goalies"][:2])
    goalies = f'<h2>Goalies</h2><table><tr><th></th><th>GP</th><th>Save %</th><th>Goals saved vs average</th></tr>{gl}</table>'
    w = f'<div class="w"><div><b style="color:{GREEN}">Celebrate</b><span>{wish[0]}</span></div><div><b style="color:{RED}">Wish</b><span>{WISH.get(k, wish[1])}</span></div></div>'
    return page(head + f'<div class="bd">{grades}{lines}{players}{goalies}{w}</div><div class="by">Stats through Dec 22. xG: Fine Print model</div>', SIZE["h"])


def report(F, S):
    """All 32 grades, best to worst, two columns."""
    o = sorted(S, key=lambda k: S[k]["orank"]); art = "".join(pine(x, 140, s) for x, s in ((400, .7), (450, 1.0), (505, .8))); b = sky(150, art, 9)
    b += '<div style="position:absolute;left:22px;top:24px;color:#fff"><h1 style="font-size:36px;margin:0;line-height:1.05">NHL report cards</h1><div style="font:500 18px/1.3 Inter;color:#DCE8F3;margin-top:6px;width:350px">A season grade for every team, compared with the rest of the league</div></div>'
    row = lambda k: (f'<div style="display:flex;align-items:center;gap:9px;height:46px;border-bottom:1px solid #E3DACB"><img src="{(ROOT / f"assets/logos_tight/nhl/{k}.svg").as_uri()}" style="width:36px;height:32px;object-fit:contain"><span style="font:700 18px/1.05 Inter">'
                     f'{F[k]["name"]}<br><span style="font:500 16px Inter;color:{MUTE}">{F[k]["record"]}</span></span><b style="margin-left:auto;font:800 25px Inter;color:{tone(S[k]["overall"])}">{S[k]["overall"]}</b></div>')
    b += '<div style="position:absolute;left:20px;right:20px;top:152px;display:grid;grid-template-columns:1fr 1fr;gap:0 26px">' + "".join(f'<div>{"".join(map(row, c))}</div>' for c in (o[:16], o[16:])) + '</div><div class="by">Through Dec 22</div>'
    return page(b, 930)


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
    W = {w[0]: w[4:] for w in WI.wishes(F, strict="--draft" not in sys.argv)}
    jobs = [(scorecard(k, F[k], D[k], S[k], W[k]), SIZE["h"], O / f"score_{day}_{k}.png") for k in F if not only or k in only]
    if not only or "ALL" in only: jobs.append((report(F, S), 930, O / f"score_{day}_ALL.png"))
    with cf.ThreadPoolExecutor(4) as ex: [print(p.name) for p in ex.map(one, jobs)]
