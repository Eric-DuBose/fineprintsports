"""One season scorecard per NBA team and one lead picture per division, in the look Eric approved for the NHL set (Dec 24 and 25 2026).

    python3 nba/holiday/scorecards.py [BOS NYK ...] [DIV]     # after season.py -> out/nbaholiday/score_<TEAM>.png and score_<Division>.png

Card order: season grade, seven graded subjects (number, league rank, last 10), two leaders and the player they need more from, the
regular starting five, the top two scorers off the bench, and starters against bench (Eric, Dec 25: no lineup combinations on NBA cards). 1080 px wide, smallest text 32 px. Every number comes from season.json.
"""
import concurrent.futures as cf, json, pathlib, random, re, shutil, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "nba/holiday")]
import art, tree   # noqa: E402
from brand import mark, wordmark_font   # noqa: E402
from season import SUBJ   # noqa: E402
from visual.cards import BASE_CSS, CHECK_JS, render   # noqa: E402

O = ROOT / "out/nbaholiday"; THRU = "Through Dec 23"
SIZE = {"w": 540, "h": 940, "scale": 2, "min_font": 16, "body_font": 17}
INK, MUTE, RED, GREEN, GOLD, SNOW = "#1A1612", "#4A4239", "#B4361B", "#1E7A4C", "#FFC93C", "#FBF7EF"
DIVS = ["Atlantic", "Central", "Southeast", "Northwest", "Pacific", "Southwest"]
FMT = dict(rec="{:.0f}% of games won", off="{:.1f} per 100 poss.", dfn="{:.1f} per 100 allowed", sq="{:+.1f} points a game", efg="{:.1f}% effective", tov="{:+.1f} a game", reb="{:.1f}% of boards")
L10 = dict(rec="{:.0f}%", off="{:.1f}", dfn="{:.1f}", sq="{:+.1f}", efg="{:.1f}%", tov="{:+.1f}", reb="{:.1f}%")
# the player each team needs more from, and the number that says so (this season against his last one)
NEED = dict(BOS=("Payton Pritchard", "pts"), PHI=("Jaylen Brown", "pts"), NYK=("Josh Hart", "tp"), TOR=("RJ Barrett", "tp"), BKN=("Egor Demin", "tp"), DET=("Isaiah Joe", "tp"), CLE=("Peyton Watson", "tp"), IND=("Andrew Nembhard", "pts"), CHI=("Josh Giddey", "pts"), MIL=("Ryan Rollins", "pts"),
            MIA=("Andrew Wiggins", "pts"), ATL=("Nickeil Alexander-Walker", "tp"), ORL=("Anthony Black", "pts"), CHA=("Brandon Miller", "tp"), WAS=("Bilal Coulibaly", "pts"), MIN=("Rudy Gobert", "ts"), DEN=("Nikola Jokic", "pts"), POR=("Scoot Henderson", "pts"), OKC=("Shai Gilgeous-Alexander", "ts"), UTA=("Lauri Markkanen", "pts"),
            LAL=("Sandro Mamukelashvili", "tp"), GSW=("Draymond Green", "pts"), PHX=("Dejounte Murray", "pts"), LAC=("Aaron Gordon", "pts"), SAC=("Darius Acuff Jr.", "lg"), SAS=("Devin Vassell", "pts"), HOU=("Reed Sheppard", "pts"), MEM=("Zach Edey", "mpg"), DAL=("Zaccharie Risacher", "tp"), NOP=("Jalen Green", "pts"))
KIND = dict(pts=("{:.1f}", "points"), tp=("{:.1f}%", "on threes"), ts=("{:.1f}%", "true shooting"), mpg=("{:.1f}", "minutes"), lg=("{:.1f}%", "true shooting"))   # lg: a rookie, held against the league average
tone = lambda g: {"A": GREEN, "B": "#1F3A5F", "C": "#7A5200"}.get(g[0], RED)
o = lambda n: f"{n}{'th' if 10 < n % 100 < 14 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
nz = lambda s: s[1:] if s.strip("+-0.%") == "" else s   # no "-0.0"
bare = lambda n: re.sub(r"\s+(Jr\.|Sr\.|II|III|IV)$", "", n)


def last(n, team=()):
    """Surname, with an initial when two teammates share it."""
    b = bare(n); s = b.split(" ", 1)[-1]; same = {x for x in team if bare(x).split(" ", 1)[-1] == s}
    return f"{b[0]}. {s}" if len(same) > 1 else s


def t(x, y, s, size=20, w=700, fill="#fff", a="middle"): return f'<text x="{x}" y="{y}" text-anchor="{a}" style="font:{w} {size}px Inter;letter-spacing:-.01em" fill="{fill}">{s}</text>'


def logo(k): return (ROOT / f"assets/logos_tight/nba/{k}.svg").as_uri()


CSS = """.card{position:relative;padding:0}.hd{position:absolute;inset:0 0 auto 0}.bd{position:absolute;left:18px;right:18px;top:136px}
table{width:100%;border-collapse:collapse;font:500 17px/1 Inter;font-variant-numeric:tabular-nums;margin-bottom:13px}td{padding:4px 0;height:26px;border-bottom:1px solid #E3DACB;white-space:nowrap}td.n{text-align:right;font-weight:700;padding-left:12px}td b{font-weight:800}td.m{color:#4A4239}td.u{height:46px;white-space:normal;font:700 16px/1.22 Inter;padding:5px 0 6px;text-wrap:balance}
tr:last-child td{border-bottom:0}.h th{font:600 16px/1 Inter;color:#4A4239;text-align:right;padding:0 0 5px 12px;white-space:nowrap;border-bottom:2px solid #1A1612}.h th:first-child{text-align:left;padding-left:0;font:800 18px/1 Inter;color:#B4361B}.p{table-layout:fixed}.p th:first-child{width:236px}td.q{font-weight:500}.g{text-align:right;font-weight:800;font-size:19px}
.tiles{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-bottom:15px}.tiles div{background:#F0E8DA;border-radius:8px;padding:7px 9px 8px}.tiles h4{margin:0 0 -3px;font:800 18px/1 Inter;color:#B4361B}.tiles p{margin:0;font:500 16px/1.25 Inter;color:#4A4239;white-space:nowrap}.tiles p b{font:800 27px/1 Inter;color:#1A1612;letter-spacing:-.02em}.tiles .who{font-weight:800;color:#1A1612;letter-spacing:-.02em}.tiles .need{background:#FBE0D3}.tiles .need p b{color:#B4361B}
.wm{position:absolute;left:18px;bottom:9px;display:flex;align-items:center;gap:7px;font:700 18px Lora,FinePrintLora,serif}.by{position:absolute;right:18px;bottom:11px;font:500 16px Inter;color:#4A4239}"""


def page(body, h):
    css = BASE_CSS % dict(w=540, h=h, ink=INK, paper=SNOW, red=RED) + CSS; m = mark(22, "basketball").replace("<svg ", '<svg class="logo" ', 1)
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>{css}</style>{wordmark_font()}</head><body><div class="card">{body}<div class="wm">{m}The Fine Print</div></div>'
            + CHECK_JS.replace("if(!t)continue;const el=n.parentElement;", "const el=n.parentElement;if(!t||el.tagName=='SCRIPT')continue;") % dict(min=16, w=540, h=h) + "</body></html>")


def sky(h, inner, seed):
    r = random.Random(seed); fl = "".join(f'<circle cx="{r.uniform(0, 540):.0f}" cy="{r.uniform(3, h - 22):.0f}" r="{r.choice((1, 1.3, 1.7))}" fill="#fff" opacity="{r.choice((.2, .3, .45))}"/>' for _ in range(70))
    return (f'<svg class="hd" width="540" height="{h}" viewBox="0 0 540 {h}"><defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#12264A"/><stop offset="1" stop-color="#2B5480"/></linearGradient></defs>'
            f'<rect width="540" height="{h}" fill="url(#sky)"/>{fl}{inner}<path d="M0,{h - 10} Q135,{h - 24} 270,{h - 11} T540,{h - 14} V{h} H0Z" fill="{SNOW}"/></svg>')


def ball(k, x, y, r):
    return (f'<rect x="{x - 4}" y="{y - r - 5}" width="8" height="7" rx="1.5" fill="{GOLD}"/><circle cx="{x}" cy="{y}" r="{r}" fill="#FFFDF8" stroke="{GOLD}" stroke-width="2.5"/>'
            f'<image href="{logo(k)}" x="{x - r * .74}" y="{y - r * .68}" width="{r * 1.48}" height="{r * 1.36}" preserveAspectRatio="xMidYMid meet"/>')


def tag(x, y, g):
    """A gift tag with the season grade."""
    return (f'<g transform="translate({x},{y}) scale(.94)"><path d="M-6,-46 q-14,-16 -4,-30 q10,-8 12,6 q2,-14 12,-6 q8,14 -8,30" fill="none" stroke="{GOLD}" stroke-width="3"/><path d="M-26,-50 H26 L46,-30 V48 Q46,54 40,54 H-40 Q-46,54 -46,48 V-30Z" fill="#C8402A" stroke="#fff" stroke-opacity=".35"/>'
            f'<circle cy="-38" r="5" fill="#12264A"/>' + t(0, 20, g, 50, 800) + t(0, 43, "season", 17.5, 600) + "</g>")


def league_ts():
    import pandas as pd
    b = pd.read_csv(ROOT / "nba/data/player_box.csv", dtype=str); made = lambda c: pd.to_numeric(b[c].str.split("-").str[1], errors="coerce").sum()
    return 100 * pd.to_numeric(b.PTS, errors="coerce").sum() / 2 / (made("FG") + .44 * made("FT"))


LG_TS = league_ts()


def split(name):
    two = ("Trail Blazers",); nick = next((x for x in two if name.endswith(x)), name.rsplit(" ", 1)[1]); return name[:-len(nick) - 1], nick


def scorecard(k, S):
    city, nick = split(S["name"]); P = [p for p in S["players"]]; names = [p["n"] for p in P]; by = {p["n"]: p for p in P}
    head = sky(138, f'<path d="M62,0 V20" stroke="#F3D88A" stroke-width="1.5"/>' + ball(k, 62, 66, 40) + t(116, 41, city, 20, 600, "#DCE8F3", "start") + t(116, 74, nick, 32, 800, a="start")
               + t(116, 101, f'{S["record"]}, {o(S["place"])} in the {S["division"]}', 16, 600, "#DCE8F3", "start") + tag(482, 73, S["overall"]), k)
    rows = ""
    for key, label, low in SUBJ:
        s = S["s"][key]; d = (s["l10"] - s["v"]) * (-1 if low else 1); c = MUTE if L10[key].format(s["v"]) == L10[key].format(s["l10"]) else GREEN if d > 0 else RED
        rows += f'<tr><td><b>{label}</b></td><td class="m">{nz(FMT[key].format(s["v"]))}</td><td class="n">{o(s["r"])}</td><td class="n" style="color:{c}">{nz(L10[key].format(s["l10"]))}</td><td class="g" style="color:{tone(s["g"])}">{s["g"]}</td></tr>'
    grades = f'<table><tr class="h"><th colspan="2">Report card</th><th>NBA</th><th>Last 10</th><th>Grade</th></tr>{rows}</table>'
    tile = lambda big, what, who, sub, cls="": f'<div class="{cls}"><p><b>{big}</b> {what}</p><p class="who">{who}</p><p>{sub}</p></div>'
    reg = [p for p in P if p["gp"] >= 10]; who, kind = NEED[k]; q = by[who]; fmt, what = KIND[kind]
    now, was, tail = (q["ts"], LG_TS, "NBA average") if kind == "lg" else (q[kind], (q["last"] or {}).get(kind, 0), "last season")
    assert now < was - .5, f"{k}: {who} {kind} does not make the case"
    a = max(reg, key=lambda p: p["pts"]); rest = [("reb", "rebounds", 10), ("ast", "assists", 7)]
    b, bk, bw = max(((max(reg, key=lambda p: p[x]), x, w) for x, w, _ in rest), key=lambda z: z[0][z[1]] / dict(reb=10, ast=7)[z[1]] - .35 * (z[0] is a))
    short = lambda n: dict([("Karl-Anthony Towns", "K.-A. Towns"), ("Wendell Carter Jr.", "Wendell Carter")]).get(n) or (n if len(n) < 17 else f"{n[0]}. {bare(n).split(' ', 1)[1]}" if len(bare(n).split(" ", 1)[1]) < 16 else bare(n).split(" ", 1)[1])
    tiles = (f'<div class="tiles"><h4 style="grid-column:span 2">Leaders, per game</h4><h4>Need more</h4>{tile(f"{a["pts"]:.1f}", "points", short(a["n"]), f"in {a["gp"]} games")}'
             f'{tile(f"{b[bk]:.1f}", bw, short(b["n"]), f"in {b["gp"]} games")}{tile(fmt.format(now), what if kind not in ("ts", "lg") else "shooting*", short(who), f"{fmt.format(was)} {tail}", "need")}</div>')
    ST = S["starters"]; pct = lambda v: f"{v:.1f}%"; row = lambda n, g, pts, ts: f'<tr><td><b>{n}</b></td><td class="n q">{g}</td><td class="n">{pts:.1f}</td><td class="n">{pct(ts)}</td></tr>'
    five = f'<table class="p"><tr class="h"><th>Starting five</th><th>Starts</th><th>Points</th><th>Shooting*</th></tr>{"".join(row(p["n"], f"{p['starts']} of {p['of']}", p["pts"], p["ts"]) for p in ST["five"])}</table>'
    subs = f'<table class="p"><tr class="h"><th>Off the bench</th><th>Games</th><th>Points</th><th>Shooting*</th></tr>{"".join(row(p["n"], p["bench"], p["bpts"], p["bts"]) for p in ST["subs"])}</table>'; vs = ""
    for key, label, f in (("st_pts", "Starters, points", "{:.1f}"), ("bn_pts", "Bench, points", "{:.1f}"), ("st_ts", "Starters, shooting*", "{:.1f}%"), ("bn_ts", "Bench, shooting*", "{:.1f}%")):
        s = ST[key]; v, l = f.format(s["v"]), f.format(s["l10"]); vs += f'<tr><td><b>{label}</b></td><td class="n">{v}</td><td class="n">{o(s["r"])}</td><td class="n" style="color:{MUTE if v == l else GREEN if s["l10"] > s["v"] else RED}">{l}</td></tr>'
    vs = f'<table class="p"><tr class="h"><th>Starters vs. bench</th><th>Season</th><th>NBA</th><th>Last 10</th></tr>{vs}</table>'
    note = '<p style="position:absolute;left:18px;bottom:36px;margin:0;font:500 16px Inter;color:#4A4239">*True shooting: twos, threes and free throws in one number</p>'
    return page(head + f'<div class="bd">{grades}{tiles}{five}{subs}{vs}</div>{note}<div class="by">{THRU}</div>', h := 940), h

def cover(d, S):
    """One division's lead picture: a real-looking fir with the five teams on it in order, a present in each team's colors, and a live 5-on-5 between two of them."""
    ks = sorted((k for k in S if S[k]["division"] == d), key=lambda k: S[k]["place"]); H = 930; seed = DIVS.index(d) + 1
    Y = [160 + 88 * i for i in range(5)]; X = [128, 104, 170, 86, 176] if seed % 2 else [136, 166, 98, 180, 92]; cx, tw, th, ty = 132, 284, 524, 88
    fir = tree.fir(tw, th, seed + 2); pic = art.bake({f"presents_{d}": art.pile([art.colors(k) for k in ks], seed, w=1140, h=480, pos=[0, 5.8, 17], at=[0, .8, .6], fov=22), f"game_{d}": art.game(d)})
    b = (f'<svg class="hd" width="540" height="{H}" viewBox="0 0 540 {H}">{art.DEFS}<rect width="540" height="{H}" fill="url(#night)"/>{art.flakes(170, 540, 560, seed, (274, 118, 540, 540))}'
         f'<path d="M0,592 Q150,564 300,580 T540,570 V{H} H0Z" fill="#C6D8E8"/>{art.woods(268, 540, 592, seed, (18, 34))}<path d="M0,600 Q170,578 330,598 T540,588 V{H} H0Z" fill="url(#snowb)"/>'
         f'<ellipse cx="{cx}" cy="588" rx="116" ry="11" fill="#17304F" opacity=".35"/>{art.img(fir, cx - tw / 2, ty, tw, th)}{art.lights(fir, cx - tw / 2, ty, tw, th, 80, seed)}{art.star(cx, ty + 8, 21)}')
    for i, k in enumerate(ks):
        x, y = X[i], Y[i]; r = 29; s = S[k]; city = split(s["name"])[0].replace("Los Angeles", "LA") if k not in ("LAL", "LAC") else f"LA {split(s['name'])[1]}"
        b += (f'<circle cx="{x + 2}" cy="{y + 4}" r="{r + 1}" fill="#04140E" opacity=".45"/><rect x="{x - 4}" y="{y - r - 6}" width="8" height="8" rx="1.5" fill="#D9A93A"/><circle cx="{x}" cy="{y}" r="{r}" fill="#FDFBF5"/>'
              f'<image href="{logo(k)}" x="{x - r * .74}" y="{y - r * .68}" width="{r * 1.48}" height="{r * 1.36}"/><circle cx="{x}" cy="{y}" r="{r}" fill="url(#pearl)" stroke="#D9A93A" stroke-width="1.6"/><ellipse cx="{x - 10}" cy="{y - 16}" rx="8" ry="4" transform="rotate(-35 {x - 10} {y - 16})" fill="#fff" opacity=".5"/>')
        b += t(286, y - 12, city, 24 if len(city) < 13 else 21, 800, a="start") + t(286, y + 12, f'{s["record"]} ({o(s["seed"])} in {s["conf"]})', 17, 500, "#DCE8F3", "start") + t(286, y + 34, f'{s["l10"]} in the last 10', 17, 500, "#DCE8F3", "start") + t(472, y + 19, s["overall"], 38, 800, GOLD, "start")
        if i < 4: b += f'<path d="M286,{y + 49} H526" stroke="#fff" stroke-opacity=".16"/>'
    b += art.img(pic[f"presents_{d}"], -14, 536, 312, 131) + art.img(pic[f"game_{d}"], 0, 610, 540, 290) + f'<rect y="899" width="540" height="31" fill="{SNOW}"/>'
    b += t(24, 48, f"{d} Division", 36, 800, a="start") + t(24, 76, "Season grades at Christmas", 20, 500, "#DCE8F3", "start") + "</svg>"
    return page(b + f'<div class="by">{THRU}</div>', H), H


def one(job):
    html, h, dst = job
    with tempfile.TemporaryDirectory() as d: shutil.copy(render([html], f"{d}/x", size={**SIZE, "h": h}, strict="--draft" not in sys.argv)[0], dst)
    return dst


if __name__ == "__main__":
    S = json.loads((O / "season.json").read_text()); only = [a for a in sys.argv[1:] if not a.startswith("--")]
    jobs = [(*scorecard(k, S[k]), O / f"score_{k}.png") for k in S if not only or k in only]
    jobs += [(*cover(d, S), O / f"score_{d}.png") for d in DIVS if not only or "DIV" in only or d in only]
    with cf.ThreadPoolExecutor(4) as ex: [print(p.name) for p in ex.map(one, jobs)]
