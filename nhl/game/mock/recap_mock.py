"""LAYOUT MOCK of the NHL post-game recap (nhl/game/SPEC.md, item 2). Every number below is SAMPLE DATA.

Not for posting. It exists so Eric can react to the layout before any model is built.
Run from the repo root:  python3 nhl/game/mock/recap_mock.py
"""
import math, pathlib, random, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import build  # noqa: E402

OUT = pathlib.Path(__file__).parent / "recap_mock.png"
A, H = "CAR", "TBL"
AN, HN = "Hurricanes", "Lightning"
AC, HC = build.team_ink(A), build.team_ink(H)

# ---------- SAMPLE game ----------
# goals: (minute of game, team)
GOALS = [(8.2, A), (19.1, A), (27.5, H), (41.0, A), (48.3, H), (54.0, H), (62.4, H)]
SCORERS = ["Aho", "Svechnikov", "Kucherov", "Aho", "Point (PP)", "Guentzel", "Point"]
PPS = [(14.0, H), (33.0, A), (47.5, H)]  # power-play starts (team on the PP)
BIG = [(47.5, H, "Slavin trips, TBL power play")]  # non-goal moments that moved win chance 4+ pts (team helped)
random.seed(7)


def shots(team, n, bias):
    out = []
    for _ in range(n):
        t = random.uniform(0, 63)
        d = abs(random.gauss(0, 1)) * 28 + 6           # distance from net, ft
        ang = random.gauss(0, 32)
        xg = max(0.012, min(0.42, 0.55 * math.exp(-d / 13) * bias * (1 - abs(ang) / 120)))
        out.append((t, d, ang, xg))
    return sorted(out)


SA, SH = shots(A, 38, 1.3), shots(H, 21, 0.75)
for _m, _tm in PPS:  # sample power-play pressure: a few closer shots for the team with the extra skater
    for k in range(3 if _tm == A else 4):
        _d = 12 + 5 * k
        (SA if _tm == A else SH).append((_m + 0.3 + 0.45 * k, _d, (-1) ** k * 15, round(0.55 * math.exp(-_d / 13) * 1.1, 3)))
SA.sort(); SH.sort()


def state(t, team):
    for m, tm in PPS:
        if m <= t < m + 2:
            return "PP" if tm == team else "PK"
    return "5v5"


def split(sh, team):
    d = {"5v5": 0.0, "PP": 0.0, "PK": 0.0}
    for t, *_, xg in sh: d[state(t, team)] += xg
    return d
GOAL_SHOT = {A: [8.2, 19.1, 41.0], H: [27.5, 48.3, 54.0, 62.4]}
XGA, XGH = sum(s[3] for s in SA), sum(s[3] for s in SH)
DTW_A = 71  # deserve-to-win %, away (sample)



def wp_series():
    """Sample live win-prob line for the home team, minute 0-62.4."""
    pts, ga, gh = [], 0, 0
    for i in range(0, 625):
        m = i / 10
        for gm, tm in GOALS:
            if abs(gm - m) < 0.05:
                ga += tm == A; gh += tm == H
        diff = gh - ga
        left = max(1.0, 60 - m)
        p = 1 / (1 + math.exp(-(0.15 + diff * 0.55 / math.sqrt(left / 60))))
        if m > 60: p = 0.54 if diff == 0 else (1.0 if diff > 0 else 0.0)
        pts.append((m, p))
    return pts


LOW = min(p for m, p in wp_series()) * 100


# ---------- SVG pieces ----------

def wp_at(m):
    s = wp_series()
    return min(s, key=lambda q: abs(q[0] - m))[1]


def clock(m):
    if m >= 60: return f"OT {int(m-60)}:{int((m-60)%1*60):02d}"
    per = ["1st", "2nd", "3rd"][int(m // 20)]
    r = m % 20
    return f"{per} {int(r)}:{int(r%1*60):02d}"


def swing_html():
    """Goal-by-goal win chance: one row per goal, a bar that leans toward the favored team."""
    rows, ga, gh, prev = [], 0, 0, wp_at(0)
    rows.append(("Puck drop", "", "0-0", prev, None, None))
    events = [(gm, "G", tm, who) for (gm, tm), who in zip(GOALS, SCORERS)] + [(m, "P", tm, txt) for m, tm, txt in BIG]
    for m, kind, tm, who in sorted(events):
        if kind == "G":
            ga += tm == A; gh += tm == H
            p = wp_at(m + 0.15) if m < 62 else 1.0
        else:  # non-goal swing (penalty, major, disallowed goal...): shown only when it moves win chance 4+ points
            p = prev + (0.05 if tm == H else -0.05)
        rows.append((clock(m), who if kind == "G" else f'<span class="pen">{who}</span>', f"{ga}-{gh}", p, tm, (p - prev) * 100))
        prev = p
    out = (f'<div class="sw-axis"><span style="color:{AC}">◀ {AN.upper()} FAVORED</span><span>EVEN</span>'
           f'<span style="color:{HC}">{HN.upper()} FAVORED ▶</span></div>')
    for when, who, sc, p, tm, d in rows:
        lean = (p - .5) * 100            # + = home favored
        c = HC if lean >= 0 else AC
        fav = max(p, 1 - p) * 100
        w = abs(lean)
        left = 50 if lean >= 0 else 50 - w
        who_c = HC if tm == H else AC if tm == A else "#1A1612"
        chg = "" if d is None else f'<em style="color:{who_c}">{"+" if (d > 0) == (tm == H) else "+"}{abs(d):.0f}</em>'
        lab = f'{fav:.0f}%' if w >= 1 else "50%"
        if w > 38:
            pos = f"right:calc({50 - w}% + 6px)" if lean >= 0 else f"left:calc({50 - w}% + 6px)"
            pc = "#fff"
        else:
            pos = f"left:calc({50 + w}% + 6px)" if lean >= 0 else f"right:calc({50 + w}% + 6px)"
            pc = c
        out += (f'<div class="sw-row"><span class="sw-t">{when}</span>'
                f'<span class="sw-e"><b style="color:{who_c}">{who}</b></span>'
                f'<span class="sw-s">{sc}</span>'
                f'<span class="sw-bar"><i class="mid"></i><i style="left:{left}%;width:{max(w,.6)}%;background:{c}"></i>'
                f'<span class="sw-p" style="{pos};color:{pc}">{lab}</span></span>'
                f'<span class="sw-d">{chg}</span></div>')
    return out


def xg_svg(w=520, h=350):
    pl, pr, pt, pb = 34, 118, 12, 26
    X = lambda m: pl + (w - pl - pr) * m / 63
    top = max(XGA, XGH) * 1.08
    Y = lambda v: pt + (h - pt - pb) * (1 - v / top)
    out, labels = "", []
    for sh, c, team in ((SA, AC, A), (SH, HC, H)):
        for mode in ("all", "5v5"):
            acc, pts = 0, [(0, 0)]
            for t, *_, xg in sh:
                if mode == "5v5" and state(t, team) != "5v5": continue
                pts.append((t, acc)); acc += xg; pts.append((t, acc))
            pts.append((62.4, acc))
            dash = "" if mode == "all" else ' stroke-dasharray="6 4"'
            out += f'<polyline points="{" ".join(f"{X(m):.1f},{Y(v):.1f}" for m, v in pts)}" fill="none" stroke="{c}" stroke-width="{3 if mode == "all" else 2}"{dash}/>'
            if mode == "all":
                for g in GOAL_SHOT[team]:
                    v = max(v for m, v in pts if m <= g + .01)
                    out += f'<circle cx="{X(g)}" cy="{Y(v)}" r="5.5" fill="{c}" stroke="#F4EFE6" stroke-width="2"/>'
            labels.append((Y(acc), c, f'{acc:.2f} {"all" if mode == "all" else "5v5"}', mode))
    labels.sort()
    last = -99
    for y, c, t, mode in labels:
        y = max(y, last + 16); last = y
        out += f'<text x="{X(62.4)+8}" y="{y+4}" font-size="13" font-weight="{800 if mode == "all" else 700}" fill="{c}">{t}</text>'
    pp = "".join(f'<rect x="{X(m)}" y="{pt}" width="{X(m+2)-X(m)}" height="{h-pt-pb}" fill="{HC if t==H else AC}" fill-opacity=".10"/>' for m, t in PPS)
    grid = "".join(f'<line x1="{X(m)}" x2="{X(m)}" y1="{pt}" y2="{h-pb}" stroke="#1A1612" stroke-opacity=".25" stroke-dasharray="3 3"/>'
                   f'<text x="{X(m)}" y="{h-8}" font-size="12" font-weight="700" text-anchor="middle" fill="#3B342C">{lab}</text>'
                   for m, lab in ((0, "1st"), (20, "2nd"), (40, "3rd"), (60, "OT")))
    yax = "".join(f'<text x="{pl-6}" y="{Y(v)+4}" font-size="11.5" font-weight="700" text-anchor="end" fill="#3B342C">{v}</text>'
                  f'<line x1="{pl}" x2="{w-pr}" y1="{Y(v)}" y2="{Y(v)}" stroke="#1A1612" stroke-opacity=".12"/>' for v in (0, 1, 2, 3, 4) if v < top)
    return f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">{pp}{yax}{grid}{out}</svg>'


ZONES = [  # (name, label anchor ft (x, y), test(x_ft, y_ft)) — y = feet out from the goal line, x = feet from center
    ("Inner slot", (0, 13), lambda x, y: y < 20 and abs(x) < 9 + y * 0.1),
    ("High slot", (0, 29), lambda x, y: 20 <= y < 38 and abs(x) < 14),
    ("Left circle", (-27, 17), lambda x, y: y < 38 and x < 0),
    ("Right circle", (27, 17), lambda x, y: y < 38 and x >= 0),
    ("Point", (0, 52), lambda x, y: True),
]


def zone_of(x, y):
    return next(n for n, _, f in ZONES if f(x, y))


def rink_svg(sh, team, c, w=276, h=240):
    """Offensive half: blurred xG heat, five zones shaded by xG per shot, each labeled with total xG and shots."""
    k, cx, gy = 3.2, w / 2, 22                    # 3 px per foot, goal line at y=22
    P = lambda x, y: (cx + x * k, gy + y * k)
    pts = [(d * math.sin(math.radians(a)), d * math.cos(math.radians(a)), xg) for t, d, a, xg in sh]
    pts = [(max(-41, min(41, x)), max(0, min(62, y)), xg) for x, y, xg in pts]
    agg = {n: [0, 0.0] for n, *_ in ZONES}
    for x, y, xg in pts:
        z = agg[zone_of(x, y)]; z[0] += 1; z[1] += xg
    tot = sum(v[1] for v in agg.values()) or 1
    fid, cid = f"blur{team}", f"clip{team}"
    shapes = {
        "Inner slot": f"M{P(-9,0)[0]},{P(-9,0)[1]} L{P(9,0)[0]},{P(9,0)[1]} L{P(11,20)[0]},{P(11,20)[1]} L{P(-11,20)[0]},{P(-11,20)[1]} Z",
        "High slot": f"M{P(-11,20)[0]},{P(-11,20)[1]} L{P(11,20)[0]},{P(11,20)[1]} L{P(14,38)[0]},{P(14,38)[1]} L{P(-14,38)[0]},{P(-14,38)[1]} Z",
        "Left circle": f"M{P(-42.5,0)[0]},{P(-42.5,0)[1]} L{P(-9,0)[0]},{P(-9,0)[1]} L{P(-11,20)[0]},{P(-11,20)[1]} L{P(-14,38)[0]},{P(-14,38)[1]} L{P(-42.5,38)[0]},{P(-42.5,38)[1]} Z",
        "Right circle": f"M{P(42.5,0)[0]},{P(42.5,0)[1]} L{P(9,0)[0]},{P(9,0)[1]} L{P(11,20)[0]},{P(11,20)[1]} L{P(14,38)[0]},{P(14,38)[1]} L{P(42.5,38)[0]},{P(42.5,38)[1]} Z",
        "Point": f"M{P(-42.5,38)[0]},{P(-42.5,38)[1]} L{P(42.5,38)[0]},{P(42.5,38)[1]} L{P(42.5,64)[0]},{P(42.5,64)[1]} L{P(-42.5,64)[0]},{P(-42.5,64)[1]} Z",
    }
    s = (f'<defs><filter id="{fid}" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="9"/></filter>'
         f'<clipPath id="{cid}"><rect x="2" y="2" width="{w-4}" height="{h-4}" rx="40"/></clipPath></defs>'
         f'<rect x="2" y="2" width="{w-4}" height="{h-4}" rx="40" fill="#FBF8F2"/>')
    # zone fill: share of the team's xG from that zone
    s += f'<g clip-path="url(#{cid})">'
    for n, poly in shapes.items():
        share = agg[n][1] / tot
        s += f'<path d="{poly}" fill="{c}" fill-opacity="{0.06 + share * 0.55:.2f}"/>'
    # heat: blurred dots weighted by xG
    s += f'<g filter="url(#{fid})">' + "".join(
        f'<circle cx="{P(x, y)[0]:.1f}" cy="{P(x, y)[1]:.1f}" r="{6 + 40 * xg:.1f}" fill="{c}" fill-opacity="{min(.9, .25 + xg * 2.2):.2f}"/>' for x, y, xg in pts) + '</g>'
    for n, poly in shapes.items():
        s += f'<path d="{poly}" fill="none" stroke="#1A1612" stroke-width="1.1" stroke-dasharray="4 3" stroke-opacity=".55"/>'
    s += (f'<line x1="2" x2="{w-2}" y1="{gy}" y2="{gy}" stroke="#B4361B" stroke-width="1.5"/>'
          f'<path d="M{cx-18},{gy} A18 18 0 0 0 {cx+18},{gy}" fill="#9CC3F5" fill-opacity=".5" stroke="#B4361B" stroke-width="1.2"/>'
          f'<rect x="{cx-9}" y="{gy-8}" width="18" height="8" fill="none" stroke="#1A1612" stroke-width="1.5"/>'
          f'<line x1="2" x2="{w-2}" y1="{P(0,64)[1]}" y2="{P(0,64)[1]}" stroke="#7FA6D9" stroke-width="3"/></g>')
    s += f'<rect x="2" y="2" width="{w-4}" height="{h-4}" rx="40" fill="none" stroke="#1A1612" stroke-width="2.5"/>'
    # labels: total xG big, shots and per-shot small
    top_zone = max(agg, key=lambda n: agg[n][1])
    for n, (lx, ly), _ in ZONES:
        cnt, xg = agg[n]
        if not cnt: continue
        X, Y = P(lx, ly)
        big = 19 if n == top_zone else 15
        s += (f'<text x="{X}" y="{Y}" text-anchor="middle" font-family="Lora,serif" font-weight="700" font-size="{big}" fill="#1A1612" '
              f'paint-order="stroke" stroke="#FBF8F2" stroke-width="4">{xg:.2f}</text>'
              f'<text x="{X}" y="{Y+13}" text-anchor="middle" font-size="10.5" font-weight="800" fill="#1A1612" '
              f'paint-order="stroke" stroke="#FBF8F2" stroke-width="3">{cnt} shot{"s" if cnt != 1 else ""}</text>'
              f'<text x="{X}" y="{Y+25}" text-anchor="middle" font-size="10.5" font-weight="800" fill="#1A1612" '
              f'paint-order="stroke" stroke="#FBF8F2" stroke-width="3">{xg/cnt:.2f} per shot</text>')
    return f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">{s}</svg>'


def meter(pct_a):
    return (f'<div class="meter"><div class="mbar"><i style="width:{pct_a}%;background:{AC}"></i><i style="width:{100-pct_a}%;background:{HC}"></i></div>'
            f'<div class="mlab"><span style="color:{AC}">{AN} <b>{pct_a}%</b></span><span style="color:{HC}"><b>{100-pct_a}%</b> {HN}</span></div></div>')


def bar(v, c):  # percentile bar 0-100
    return f'<span class="pbar"><i style="width:{v}%;background:{c}"></i></span><b class="pv">{v}</b>'


CSS = """
:root{--paper:#F4EFE6;--ink:#1A1612;--mute:#4A4238;--red:#B4361B}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1200px;height:1500px;background:var(--paper)}
body{font-family:Inter,sans-serif;color:var(--ink);-webkit-font-smoothing:antialiased;font-variant-numeric:tabular-nums}
.page{width:1200px;height:1500px;padding:14px 44px 10px;display:flex;flex-direction:column;position:relative}
.mock{background:var(--red);color:#fff;font-weight:800;font-size:11px;letter-spacing:.14em;padding:3px 8px;border-radius:3px;margin-left:10px}
h1,.lora,.ls td.t,.cn{font-family:Lora,serif}
.top{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:3px double var(--ink);padding-bottom:10px;margin-top:4px}
.kicker{font-size:13px;font-weight:800;letter-spacing:.22em;color:var(--red)}
h1{font-weight:700;font-size:50px;line-height:1.04;margin-top:4px}
h1 .v{font-style:italic;color:var(--mute);font-weight:400;font-size:36px}
.sub{font-size:14.5px;font-weight:600;margin-top:4px;color:#2A241E}
.ls{border-collapse:collapse;font-size:15px;font-weight:700}
.ls th{font-size:11px;letter-spacing:.14em;color:var(--mute);padding:0 9px 3px;text-align:center}
.ls td{padding:3px 9px;text-align:center;border-top:1px solid #1A161230}.ls td.t{text-align:left;font-size:17px}
.ls td.f{font-size:20px;font-weight:800}
.deck{font-family:Lora,serif;font-size:19px;line-height:1.35;padding:10px 0 8px}
.calls{display:grid;grid-template-columns:repeat(4,1fr);border-top:4px solid var(--ink);border-bottom:1px solid var(--ink)}
.call{padding:9px 14px 10px 0}.call+.call{border-left:1px solid #1A161230;padding-left:14px}
.call b{display:block;font-family:Lora,serif;font-size:34px;line-height:1;color:var(--red)}
.call span{font-size:13px;line-height:1.3;font-weight:600;display:block;margin-top:4px}
.row{display:flex;gap:26px;margin-top:12px}
.panel{border-top:4px solid var(--ink);padding-top:6px}
.ph{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:4px}
.ph h2{font-size:12.5px;font-weight:800;letter-spacing:.18em}.ph em{font-style:normal;font-size:12.5px;font-weight:700;color:var(--mute)}
.meter{margin-top:6px}.mbar{display:flex;height:22px;gap:3px}.mbar i{display:block;height:100%}
.mlab{display:flex;justify-content:space-between;font-size:14px;font-weight:700;margin-top:5px}.mlab b{font-size:22px;font-family:Lora,serif}
.verdict{font-family:Lora,serif;font-size:21px;font-weight:700;line-height:1.25;margin-top:12px}
.vt{font-size:13.5px;line-height:1.4;margin-top:8px;font-weight:500}
.kv{display:grid;grid-template-columns:1fr auto auto;gap:4px 14px;font-size:14px;margin-top:10px;font-weight:600}
.kv .h{font-size:11px;font-weight:800;letter-spacing:.12em;color:var(--mute)}
.kv b{font-weight:800;text-align:right}
.rinks{display:flex;gap:14px}.rinks .cap{font-size:12.5px;font-weight:800;letter-spacing:.1em;text-align:center;margin:0 0 3px}
.star{display:grid;grid-template-columns:30px 1fr auto;align-items:center;gap:3px 10px;padding:13px 0;border-bottom:1px solid #1A161230}
.star .n{font-family:Lora,serif;font-size:26px;font-weight:700;color:var(--red)}
.star .cn{font-size:20px;font-weight:700}.star .gs{font-family:Lora,serif;font-size:26px;font-weight:700}
.star .why{grid-column:2/4;font-size:14.5px;font-weight:600}
.pbar{display:inline-block;width:90px;height:9px;background:#1A161214;vertical-align:middle;margin-right:6px}.pbar i{display:block;height:100%}
.pv{font-size:13px}
.st td{padding:8px 6px;font-size:15px;font-weight:600;border-bottom:1px solid #1A161230}.st{border-collapse:collapse;width:100%}
.st th{font-size:11px;letter-spacing:.12em;color:var(--mute);text-align:left;padding:0 6px 3px}
.fp{background:#1A1612;color:#F4EFE6;padding:12px 16px;margin-top:10px}
.fp h3{font-size:12px;letter-spacing:.2em;font-weight:800;color:#F2B8A8}.fp p{font-family:Lora,serif;font-size:18px;line-height:1.35;margin-top:5px}
.sw-axis{display:grid;grid-template-columns:1fr auto 1fr;font-size:11px;font-weight:800;letter-spacing:.12em;margin:2px 0 4px 320px}
.sw-axis span:nth-child(3){text-align:right}.sw-axis span:nth-child(2){color:#3B342C}
.sw-row{display:grid;grid-template-columns:78px 196px 40px 1fr 40px;align-items:center;height:31px;border-bottom:1px solid #1A16121F;font-size:14px;font-weight:600}
.sw-t{font-size:12.5px;font-weight:700;color:#3B342C}.sw-s{font-family:Lora,serif;font-weight:700;font-size:17px;text-align:center}
.sw-bar{position:relative;height:16px;margin:0 6px}.sw-bar i{position:absolute;top:0;height:100%}.sw-bar i.mid{left:50%;width:1.5px;background:#1A1612;top:-9px;height:34px}
.sw-p{position:absolute;top:-1px;font-size:13.5px;font-weight:800}
.sw-d{font-size:13px;font-weight:800;text-align:right}.sw-d em{font-style:normal}
.zone{font-size:13px;font-weight:600;line-height:1.45;margin-top:4px;text-align:left;padding:0 4px}.zone b{font-weight:800}
.ssplit{display:grid;grid-template-columns:auto 1fr 1fr 1fr 1fr 1fr;gap:2px 14px;font-size:13.5px;font-weight:600;margin-top:4px}
.ssplit .h{font-size:11px;font-weight:800;letter-spacing:.12em;color:#3B342C}.ssplit b{font-weight:800}.ssplit .lead{font-weight:800;text-decoration:underline;text-underline-offset:3px}
.fpband{border-bottom:1px solid #1A1612;padding:10px 0 10px;margin:0;display:flex;gap:18px;align-items:baseline}
.fpband h3{font-size:12px;letter-spacing:.2em;font-weight:800;color:#B4361B;white-space:nowrap}.fpband p{font-family:Lora,serif;font-size:19px;line-height:1.35;color:#1A1612}
.calls{margin-top:10px}
.pen{font-style:italic;font-weight:700;color:#1A1612}
.fo{display:grid;grid-template-columns:1fr;gap:3px;padding:6px 0;border-bottom:1px solid #1A161226}
.fo-t{font-size:13.5px;font-weight:600}.fo-t b{font-weight:800}
.fo-bar{display:flex;height:12px;background:#1A161210}.fo-bar i{display:block;height:100%}
.fo-v{font-size:13px;font-weight:600}.fo-v b{font-weight:800}
.fo-wrap{display:flex;gap:14px;align-items:center;margin-top:2px}
.fo-side{flex:1}.fo-big,.fo-big2{font-family:Lora,serif;font-weight:700;font-size:30px;line-height:1;display:flex;gap:6px;align-items:baseline}
.fo-big2{font-size:24px;margin-top:8px}.fo-big span,.fo-big2 span{color:#1A1612;font-size:.7em}
.fo-lab{font-size:11.5px;font-weight:700;line-height:1.3;margin-top:2px}
.fo-side .fo-note{font-size:12.5px;margin-top:8px}
.fo-head{display:flex;justify-content:space-between;font-size:13px;font-weight:600;margin:2px 0 0}.fo-head b{font-weight:800}
.fo-note{font-size:13.5px;line-height:1.4;font-weight:600;margin-top:7px}.fo-note b{font-weight:800}
footer{display:flex;justify-content:space-between;gap:24px;border-top:1px solid var(--ink);padding-top:7px;margin-top:auto;font-size:11px;color:#3B342C;line-height:1.5}
footer b{color:var(--ink)}
"""


# sample faceoffs by dot: (x ft, y ft, CAR wins, TBL wins, CAR xG within 20s of its wins, TBL xG ...). Carolina attacks right.
DECIDER = ""  # filled only when a won draw led directly to a deciding goal, e.g. ' The OT winner came 6 seconds after a won draw.'
FO_DOTS = [(69, -22, 7, 3, .21, .00), (69, 22, 5, 4, .14, .01), (-69, -22, 4, 6, .02, .11), (-69, 22, 3, 5, .00, .08),
           (20, -22, 3, 2, .04, .01), (20, 22, 3, 2, .03, .01), (-20, -22, 2, 2, .02, .01), (-20, 22, 2, 1, .02, .01),
           (0, 0, 5, 2, .04, .01)]


def faceoffs(w=392, h=188):
    k = (w - 8) / 200
    rh = 85 * k
    top = 3
    P = lambda x, y: (w / 2 + x * k, top + rh / 2 + y * k)
    s = (f'<clipPath id="forink"><rect x="4" y="{top}" width="{w-8}" height="{rh}" rx="{28*k}"/></clipPath>'
         f'<rect x="4" y="{top}" width="{w-8}" height="{rh}" rx="{28*k}" fill="#FBF8F2"/><g clip-path="url(#forink)">'
         + "".join(f'<line x1="{P(x,0)[0]}" x2="{P(x,0)[0]}" y1="{top}" y2="{top+rh}" stroke="{col}" stroke-width="{sw}"/>'
                   for x, col, sw in ((-89, "#B4361B", 1.2), (89, "#B4361B", 1.2), (-25, "#7FA6D9", 3), (25, "#7FA6D9", 3), (0, "#B4361B", 2.5)))
         + f'</g><rect x="4" y="{top}" width="{w-8}" height="{rh}" rx="{28*k}" fill="none" stroke="#1A1612" stroke-width="2.5"/>'
         + f'<text x="{P(-57,0)[0]}" y="{top+rh+14}" text-anchor="middle" font-size="10.5" font-weight="800" letter-spacing="1" fill="{HC}">TBL O-ZONE</text>'
         + f'<text x="{P(57,0)[0]}" y="{top+rh+14}" text-anchor="middle" font-size="10.5" font-weight="800" letter-spacing="1" fill="{AC}">CAR O-ZONE</text>')
    for x, y, cw, tw, cx_, tx_ in FO_DOTS:
        X, Y = P(x, y); n = cw + tw
        r = 5 + 2.4 * math.sqrt(n)
        if abs(x) > 50:
            s += f'<circle cx="{X}" cy="{Y}" r="{15*k}" fill="none" stroke="#B4361B" stroke-opacity=".45"/>'
        a = 2 * math.pi * cw / n
        x1, y1 = X + r * math.sin(a), Y - r * math.cos(a)
        large = 1 if cw / n > .5 else 0
        s += (f'<circle cx="{X}" cy="{Y}" r="{r:.1f}" fill="{HC}"/>'
              f'<path d="M{X},{Y} L{X},{Y-r} A{r},{r} 0 {large} 1 {x1:.1f},{y1:.1f} Z" fill="{AC}"/>'
              f'<circle cx="{X}" cy="{Y}" r="{r:.1f}" fill="none" stroke="#FBF8F2" stroke-width="1.5"/>')
        lab_y = Y + r + 11 if y >= 0 else Y - r - 4
        s += (f'<text x="{X}" y="{lab_y}" text-anchor="middle" font-size="10.5" font-weight="800" paint-order="stroke" stroke="#FBF8F2" stroke-width="3">'
              f'<tspan fill="{AC}">{cw}</tspan><tspan fill="#1A1612">-</tspan><tspan fill="{HC}">{tw}</tspan></text>')
        big = max(cx_, tx_)
        if big >= .08:
            team_c = AC if cx_ >= tx_ else HC
            s += (f'<text x="{X + (r + 6) * (-1 if x > 0 else 1)}" y="{Y+4}" text-anchor="{"end" if x > 0 else "start"}" font-family="Lora,serif" font-size="12" font-weight="700" '
                  f'fill="{team_c}" paint-order="stroke" stroke="#FBF8F2" stroke-width="3">{big:.2f} xG</text>')
    cw_, tw_ = sum(d[2] for d in FO_DOTS), sum(d[3] for d in FO_DOTS)
    cx_t, tx_t = sum(d[4] for d in FO_DOTS), sum(d[5] for d in FO_DOTS)
    d = cw_ - tw_
    side = (f'<div class="fo-side"><div class="fo-big"><b style="color:{AC}">{cw_}</b><span>–</span><b style="color:{HC}">{tw_}</b></div>'
            f'<div class="fo-lab">draws won</div>'
            f'<div class="fo-big2"><b style="color:{AC}">{cx_t:.2f}</b><span>–</span><b style="color:{HC}">{tx_t:.2f}</b></div>'
            f'<div class="fo-lab">xG off won draws ({cx_t/XGA*100:.0f}% and {tx_t/XGH*100:.0f}% of each team\'s total)</div>'
            f'<div class="fo-note">Carolina won {d} more draws, an edge worth about <b>{d/75:.2f} goals</b>.{DECIDER}</div></div>')
    return f'<div class="fo-wrap"><svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">{s}</svg>{side}</div>'


def zone_line(sh, team):
    n = len(sh); tot = sum(x for *_, x in sh)
    slot = sum(x for t, d, a, x in sh if zone_of(d * math.sin(math.radians(a)), d * math.cos(math.radians(a))) in ("Inner slot", "High slot"))
    return (f'<b>{n}</b> shots · <b>{tot/n:.3f}</b> xG per shot<br>'
            f'From the slot: <b>{slot:.2f}</b> xG (<b>{slot/tot*100:.0f}%</b>)')


def page():
    stars = [("1", "Andrei Vasilevskiy", H, "3.41", "41 saves, 2.6 goals saved above expected"),
             ("2", "Sebastian Aho", A, "2.18", "2 goals, 1.4 individual xG, 7 shots"),
             ("3", "Brayden Point", H, "1.97", "OT winner, PP goal, 0.9 individual xG")]
    stars_html = "".join(f'<div class="star"><span class="n">{n}</span><span class="cn" style="color:{build.team_ink(t)}">{nm}</span>'
                         f'<span class="gs">{gs}</span><span class="why">{why}</span></div>' for n, nm, t, gs, why in stars)
    sa, shh = split(SA, A), split(SH, H)
    def per(sh):
        b = [0.0] * 4
        for t, *_, x in sh: b[min(3, int(t // 20))] += x
        return b
    pa, ph_ = per(SA), per(SH)
    cell = lambda v, o: f'<span class="{"lead" if v > o else ""}">{v:.2f}</span>'
    ssplit = (f'<div class="ssplit"><span class="h">XG BY PERIOD</span><span class="h">1ST</span><span class="h">2ND</span><span class="h">3RD</span><span class="h">OT</span><span class="h">TOTAL</span>'
              f'<span style="color:{AC}"><b>CAR</b></span>' + "".join(cell(v, o) for v, o in zip(pa, ph_)) + f'<b>{XGA:.2f}</b>'
              f'<span style="color:{HC}"><b>TBL</b></span>' + "".join(cell(v, o) for v, o in zip(ph_, pa)) + f'<b>{XGH:.2f}</b></div>')
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body><div class="page">
  {build._mh("hockey", size=40, word=24)}
  <header class="top">
    <div><div class="kicker">THE SCORE VS. THE SHOTS <span class="mock">LAYOUT MOCK · SAMPLE NUMBERS</span></div>
      <h1><span style="color:{HC}">{HN} 4</span> <span class="v">over</span> <span style="color:{AC}">{AN} 3</span></h1>
      <div class="sub">Overtime · Tampa · Game of the Night · Tampa Bay 17-9-2 · Carolina 20-6-3</div></div>
    <table class="ls"><tr><th></th><th>1</th><th>2</th><th>3</th><th>OT</th><th>F</th><th>SOG</th><th>xG</th></tr>
      <tr><td class="t" style="color:{AC}">CAR</td><td>2</td><td>0</td><td>1</td><td>0</td><td class="f">3</td><td>{len(SA)}</td><td>{XGA:.2f}</td></tr>
      <tr><td class="t" style="color:{HC}">TBL</td><td>0</td><td>1</td><td>2</td><td>1</td><td class="f">4</td><td>{len(SH)}</td><td>{XGH:.2f}</td></tr></table>
  </header>
  <div class="fpband"><h3>THE FINE PRINT</h3><p>Carolina built its 3-1 lead on {sum(x for t,*_,x in SA if t<=41):.2f} expected goals.
    Tampa Bay came all the way back on just {sum(x for t,*_,x in SH if t>41):.2f}, because Vasilevskiy stopped 2.6 more than an average goalie would.
    Point ended it 2:23 into overtime.</p></div>
  <div class="calls">
    <div class="call"><b>{LOW:.0f}%</b><span>Tampa Bay's win chance at its low point, down two with 12:00 left</span></div>
    <div class="call"><b>+2.6</b><span>Goals Vasilevskiy saved above expected, his best night this season</span></div>
    <div class="call"><b>41-29</b><span>Shots for Carolina. Tampa Bay won anyway</span></div>
    <div class="call"><b>3rd</b><span>Comeback from two down for Tampa Bay this season</span></div>
  </div>
  <div class="row">
    <div class="panel" style="flex:0 0 700px"><div class="ph"><h2>HOW IT SWUNG</h2><em>Win chance after every goal and big moment</em></div>{swing_html()}</div>
    <div class="panel" style="flex:1"><div class="ph"><h2>DESERVE TO WIN</h2><em>10,000 replays</em></div>
      {meter(DTW_A)}
      <div class="verdict">On these shots, Carolina wins about 7 times in 10.</div>
      <div class="vt">Replaying every shot at league-average goaltending, Carolina wins 71% of the time. Tampa Bay found the other 29%, and most of it was in goal.</div>
      <div class="kv"><span class="h"></span><span class="h" style="color:{AC}">CAR</span><span class="h" style="color:{HC}">TBL</span>
        <span>5-on-5 xG share</span><b>{sa["5v5"]/(sa["5v5"]+shh["5v5"])*100:.0f}%</b><b>{shh["5v5"]/(sa["5v5"]+shh["5v5"])*100:.0f}%</b><span>High-danger chances</span><b>14</b><b>8</b>
        <span>Power plays (goals)</span><b>1 (0)</b><b>2 (1)</b></div>
    </div>
  </div>
  <div class="row">
    <div style="flex:0 0 520px">
      <div class="panel"><div class="ph"><h2>THE SHOTS SAID</h2><em>Cumulative xG · dashed = 5v5 · shaded = power plays</em></div>{xg_svg()}{ssplit}</div>
      <div class="panel" style="margin-top:14px"><div class="ph"><h2>FINE PRINT THREE STARS</h2></div>{stars_html}</div>
    </div>
    <div style="flex:1">
      <div class="panel"><div class="ph"><h2>WHERE THEY CAME FROM</h2><em>Heat = xG · each zone: total xG, shots, xG per shot</em></div>
        <div class="rinks"><div><div class="cap" style="color:{AC}">CAROLINA</div>{rink_svg(SA, A, AC)}<div class="zone">{zone_line(SA, A)}</div></div>
        <div><div class="cap" style="color:{HC}">TAMPA BAY</div>{rink_svg(SH, H, HC)}<div class="zone">{zone_line(SH, H)}</div></div></div></div>
      <div class="panel" style="margin-top:14px"><div class="ph"><h2>IN GOAL</h2><em>Percentile vs. all starts this season</em></div>
        <table class="st"><tr><th>Goalie</th><th>Saves</th><th>GSAx</th><th>Percentile</th></tr>
          <tr><td style="color:{HC}"><b>Vasilevskiy</b></td><td>38/41</td><td><b>+2.6</b></td><td>{bar(97, HC)}</td></tr>
          <tr><td style="color:{AC}"><b>Andersen</b></td><td>25/29</td><td><b>−0.9</b></td><td>{bar(24, AC)}</td></tr></table></div>
      <div class="panel" style="margin-top:14px"><div class="ph"><h2>FACEOFFS: DID THE DRAW DRIVE IT?</h2><em>Dot = draws won · xG within 20 sec</em></div>{faceoffs()}</div>
    </div>
  </div>
  <footer><div><b>Expected goals (xG)</b>: chance a shot scores, from The Fine Print's own shot model. <b>Deserve to win</b>: every shot replayed 10,000 times at average goaltending.
    <b>Game Score</b>: box score plus individual xG; goalies by goals saved above expected.</div>
    <div style="text-align:right;white-space:nowrap"><b>SAMPLE DATA</b> · layout mock<br>Play-by-play: TBD</div></footer>
</div></body></html>"""

if __name__ == "__main__":
    h = OUT.with_suffix(".html"); h.write_text(page())
    subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    "--force-device-scale-factor=2", "--window-size=1200,1500", f"--screenshot={OUT}", h.as_uri()],
                   check=True, capture_output=True)
    print("wrote", OUT)
