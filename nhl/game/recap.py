"""NHL post-game recap, built from real play-by-play and The Fine Print's house models (nhl/game/SPEC.md, item 2).

python3 nhl/game/recap.py GAME_ID   ->  nhl/game/drafts/recap_GAME_ID.png
Data: NHL play-by-play (nhl/game/fetch_pbp.py). xG: FP-xG v1 (nhl/game/xg.py). Not for posting until approved.
Copy lines (fine print, callouts, verdict, star notes) live in COPY below and are checked against the facts printed by gamedata.py.
"""
import json, math, pathlib, subprocess, sys

HERE = pathlib.Path(__file__).parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(HERE))
import build  # noqa: E402
import gamedata  # noqa: E402

GAME_ID = int(next((x for x in sys.argv[1:] if x.isdigit()), 2026020470))
F = gamedata.build(GAME_ID)
FINAL_TAG = {"OT": "OT", "SO": "SO"}.get(F["outcome"], "")   # shown after the score
OUT = HERE / "drafts" / f"recap_{GAME_ID}.png"
hid, aid = F["hid"], F["aid"]
A, H = F["ab"][aid], F["ab"][hid]
AN, HN = F["A"]["commonName"]["default"], F["H"]["commonName"]["default"]
AP, HP = F["A"]["placeName"]["default"], F["H"]["placeName"]["default"]
if AP == HP: AP, HP = AN, HN   # Rangers vs. Islanders: both "New York"
build.PANEL_BG = "#F4EFE6"   # recap is on paper: keep brand colours, only darken for contrast (was tuned for a dark panel = neon blues)
AC, HC = build.team_inks(A, H)   # close primaries (CBJ/TBL) switch one team to an alternate brand colour
INK = {A: AC, H: HC}
END = F["end_m"]
TMAX = 65 if F["ot"] else 60
GOALS = [(g["m"], A if g["team"] == aid else H) for g in F["goals"]]
SCORERS = [F["last"](g["scorer"]) + g["tag"] for g in F["goals"]]
PPS = [(s, A if t == aid else H, e) for s, t, e in F["pps"]]
BIG = [(m, A if t == aid else H, txt) for m, t, txt in F["big"]]
SA = [(t, d, a, x) for t, d, a, x, st, g in F["SA"]]
SH = [(t, d, a, x) for t, d, a, x, st, g in F["SH"]]
_STR = {(A, s[0]): s[4] for s in F["SA"]} | {(H, s[0]): s[4] for s in F["SH"]}
GOAL_SHOT = {A: [g[0] for g in GOALS if g[1] == A], H: [g[0] for g in GOALS if g[1] == H]}
XGA, XGH = sum(s[3] for s in SA), sum(s[3] for s in SH)
DTW_A = round((1 - F["dtw_home"]) * 100, 1)
import datetime as _dt, brand  # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402
_start = _dt.datetime.fromisoformat(F["start_utc"].replace("Z", "+00:00")).astimezone(ZoneInfo("America/New_York"))   # EST or EDT
START_ET = _start.strftime("%-I:%M %p ET")
DATELINE = _start.strftime("%A, %B %-d, %Y").upper()
OZ_A = F["oz"][aid] / (F["oz"][aid] + F["oz"][hid]) * 100
FO_IMP_A = -F["fo_impact_home"] * 100   # win-chance points the away team gained from chances off won draws (net)
wp_at = F["wp_at"]
FOP_A = F["fo_wins"][aid] / (F["fo_wins"][aid] + F["fo_wins"][hid]) * 100
FO_DOTS = [(x, y, v[0], v[1], v[2], v[3]) for (x, y), v in F["fo_dots"].items()]
DECIDER = F["decider"]


def state(t, team):
    return _STR.get((team, t), "5v5")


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
            p = wp_at(m + 0.02)
        else:  # non-goal swing (penalty, major, disallowed goal...): shown only when it moves win chance 4+ points
            p = wp_at(m + 0.02)
            if abs(p - prev) < .04: continue   # a penalty on a goal's own clock time borrowed the goal's jump
        rows.append((clock(m), who if kind == "G" else f'<span class="pen">{who}</span>', f"{ga}-{gh}", p, tm, (p - prev) * 100))
        prev = p
    if F["outcome"] == "SO":   # a shootout winner is not a goal in the list: close the chart with the result
        win_home = F["H"]["score"] > F["A"]["score"]
        rows.append(("Shootout", f'{(HP if win_home else AP)} wins', f"{F['A']['score']}-{F['H']['score']}" if False else f"{ga}-{gh}", 1.0 if win_home else 0.0, H if win_home else A, None))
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
    X = lambda m: pl + (w - pl - pr) * m / TMAX
    top = max(XGA, XGH) * 1.08
    Y = lambda v: pt + (h - pt - pb) * (1 - v / top)
    out, labels = "", []
    for sh, c, team in ((SA, AC, A), (SH, HC, H)):
        for mode in ("all", "5v5"):
            acc, pts = 0, [(0, 0)]
            for t, *_, xg in sh:
                if mode == "5v5" and state(t, team) != "5v5": continue
                pts.append((t, acc)); acc += xg; pts.append((t, acc))
            pts.append((END, acc))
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
        out += f'<text x="{X(END)+8}" y="{y+4}" font-size="13" font-weight="{800 if mode == "all" else 700}" fill="{c}">{t}</text>'
    pp = "".join(f'<rect x="{X(m)}" y="{pt}" width="{X(e)-X(m)}" height="{h-pt-pb}" fill="{HC if t==H else AC}" fill-opacity=".10"/>' for m, t, e in PPS)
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
            f'<div class="mlab"><span style="color:{AC}">{AN} <b>{pct_a:.1f}%</b></span><span style="color:{HC}"><b>{100-pct_a:.1f}%</b> {HN}</span></div></div>')


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def ridge(g, c, w=210, h=40, lo=-4.0, hi=4.0):
    """League distribution of single-start GSAx (gray), the goalie's own starts (dots), tonight (line)."""
    import numpy as np
    L = np.clip(np.array(F["league_gsax"]), lo, hi)
    xs = np.linspace(lo, hi, 120); bw = 0.45
    dens = np.exp(-0.5 * ((xs[:, None] - L[None, :]) / bw) ** 2).sum(1); dens /= dens.max()
    X = lambda v: 4 + (min(max(v, lo), hi) - lo) / (hi - lo) * (w - 8)
    base = h - 9
    path = f"M{X(lo)},{base} " + " ".join(f"L{X(x):.1f},{base - d * (base - 4):.1f}" for x, d in zip(xs, dens)) + f" L{X(hi)},{base} Z"
    s = f'<path d="{path}" fill="#1A1612" fill-opacity=".13" stroke="#1A1612" stroke-opacity=".35" stroke-width="1"/>'
    s += f'<line x1="{X(0)}" x2="{X(0)}" y1="3" y2="{base}" stroke="#1A1612" stroke-opacity=".35" stroke-dasharray="2 2"/>'
    s += "".join(f'<circle cx="{X(v):.1f}" cy="{base + 4}" r="3" fill="{c}" fill-opacity=".45"/>' for v in g["mine"])
    tx = X(g["gsax"])
    s += f'<line x1="{tx:.1f}" x2="{tx:.1f}" y1="2" y2="{base + 6}" stroke="{c}" stroke-width="2.5"/><circle cx="{tx:.1f}" cy="{base + 4}" r="4.5" fill="{c}" stroke="#F4EFE6" stroke-width="1.5"/>'
    s += (f'<text x="4" y="{h}" font-size="9" font-weight="700" fill="#3B342C">{lo:+.0f}</text>'
          f'<text x="{w-4}" y="{h}" font-size="9" font-weight="700" fill="#3B342C" text-anchor="end">{hi:+.0f}</text>')
    return f'<svg width="{w}" height="{h+2}" viewBox="0 0 {w} {h+2}">{s}</svg>'


STAR = ('<svg width="46" height="46" viewBox="0 0 24 24"><path fill="{c}" d="M12 1.2l3.2 6.9 7.5.9-5.5 5.2 1.5 7.4L12 17.9l-6.7 3.7 1.5-7.4L1.3 9l7.5-.9z"/>'
        '<text x="12" y="15.6" text-anchor="middle" font-family="Lora,serif" font-weight="700" font-size="8.5" fill="#FBF8F2">{n}</text></svg>')


def bar(v, c):  # percentile bar 0-100
    return f'<span class="pbar"><i style="width:{v}%;background:{c}"></i></span><b class="pv">{v}</b>'


CSS = """
:root{--paper:#F4EFE6;--ink:#1A1612;--mute:#4A4238;--red:#B4361B}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1200px;background:var(--paper)}
body{font-family:Inter,sans-serif;color:var(--ink);-webkit-font-smoothing:antialiased;font-variant-numeric:tabular-nums}
.page{width:1200px;min-height:1640px;padding:14px 44px 10px;display:flex;flex-direction:column;position:relative}
.mock{background:var(--red);color:#fff;font-weight:800;font-size:11px;letter-spacing:.14em;padding:3px 8px;border-radius:3px;margin-left:10px}
h1,.lora,.ls td.t,.cn{font-family:Lora,serif}
.mast{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;padding-bottom:8px;margin-bottom:10px;border-bottom:2px solid var(--ink)}
.mast>div:last-child{justify-self:end}
.dateline{font-size:12.5px;font-weight:800;letter-spacing:.24em;color:var(--ink)}
.recs{display:flex;gap:22px;font-size:15px;font-weight:700;margin-top:6px}.recs span b{font-family:Lora,serif;font-size:17px}.recs em{font-style:normal;font-weight:600}
.top{display:flex;justify-content:space-between;align-items:center;border-bottom:3px double var(--ink);padding-bottom:10px;margin-top:4px}
.kicker{font-size:13px;font-weight:800;letter-spacing:.22em;color:var(--red)}
h1{font-weight:700;font-size:var(--h1,50px);line-height:1.04;margin-top:4px;white-space:nowrap}
h1 .v{color:var(--ink)}
h1 .ot{display:inline-flex;flex-direction:column;align-items:center;justify-content:center;vertical-align:middle;margin-left:18px;padding:5px 12px 4px;border:3px solid var(--red);border-radius:4px;color:var(--red);font-family:Inter,sans-serif;line-height:1;transform:rotate(-4deg) translateY(-2px);box-shadow:inset 0 0 0 1.5px var(--paper),inset 0 0 0 3px var(--red)}
h1 .ot i{font-style:normal;font-weight:800;font-size:11px;letter-spacing:.28em;margin-right:-.28em}
h1 .ot b{font-weight:900;font-size:30px;letter-spacing:.04em;margin-top:2px}
.sub{font-size:14.5px;font-weight:600;margin-top:4px;color:#2A241E}
.ls{border-collapse:collapse;font-size:18px;font-weight:700}
.ls th{font-size:12.5px;letter-spacing:.14em;color:var(--mute);padding:0 9px 3px;text-align:center}
.ls td{padding:5px 10px;text-align:center;border-top:1px solid #1A161230}.ls td.t{text-align:left;font-size:21px}
.ls td.f{font-size:25px;font-weight:800}.ls th small{display:block;font-size:9px;letter-spacing:.1em;margin-top:1px}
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
.stars{flex:1;display:flex;flex-direction:column}.star{flex:1;display:grid;grid-template-columns:50px 1fr auto;align-items:center;align-content:center;gap:3px 12px;padding:10px 0;border-bottom:1px solid #1A161230}
.star .n{grid-row:1/4}.star .more{grid-column:2/4;font-size:13px;font-weight:600;color:#3B342C}
.star .n{font-family:Lora,serif;font-size:26px;font-weight:700;color:var(--red)}
.star .cn{font-size:20px;font-weight:700}.star .gs{font-family:Lora,serif;font-size:26px;font-weight:700}
.star .why{grid-column:2/4;font-size:14.5px;font-weight:600}
.pbar{display:inline-block;width:90px;height:9px;background:#1A161214;vertical-align:middle;margin-right:6px}.pbar i{display:block;height:100%}
.pv{font-size:13px}
.st td{padding:6px 6px;font-size:15px;font-weight:600;border-bottom:1px solid #1A161230;vertical-align:middle}
.st td small{display:block;font-size:12px;font-weight:600;color:#3B342C;margin-top:2px}
.st td.gx{font-family:Lora,serif;font-size:24px;font-weight:700}.st td.gp{font-family:Lora,serif;font-size:22px;font-weight:700;text-align:center}
.gnote{font-size:11px;line-height:1.35;font-weight:600;color:#3B342C;margin-top:5px}.st{border-collapse:collapse;width:100%}
.st th{font-size:11px;letter-spacing:.12em;color:var(--mute);text-align:left;padding:0 6px 3px}
.fp{background:#1A1612;color:#F4EFE6;padding:12px 16px;margin-top:10px}
.fp h3{font-size:12px;letter-spacing:.2em;font-weight:800;color:#F2B8A8}.fp p{font-family:Lora,serif;font-size:18px;line-height:1.35;margin-top:5px}
.sw-axis{display:grid;grid-template-columns:1fr auto 1fr;font-size:11px;font-weight:800;letter-spacing:.12em;margin:2px 0 4px 320px}
.sw-axis span{white-space:nowrap}.sw-axis span:nth-child(3){text-align:right}.sw-axis span:nth-child(2){color:#3B342C}
.sw-row{display:grid;grid-template-columns:78px 196px 40px 1fr 40px;align-items:center;min-height:31px;flex:1;border-bottom:1px solid #1A16121F;font-size:14px;font-weight:600}
.sw-t{font-size:12.5px;font-weight:700;color:#3B342C}.sw-s{font-family:Lora,serif;font-weight:700;font-size:17px;text-align:center}
.sw-bar{position:relative;height:16px;margin:0 6px}.sw-bar i{position:absolute;top:0;height:100%}.sw-bar i.mid{left:50%;width:1.5px;background:#1A1612;top:-9px;height:34px}
.sw-p{position:absolute;top:-1px;font-size:13.5px;font-weight:800}
.sw-d{font-size:13px;font-weight:800;text-align:right}.sw-d em{font-style:normal}
.zone{font-size:13px;font-weight:600;line-height:1.45;margin-top:4px;text-align:left;padding:0 4px}.zone b{font-weight:800}
.ssplit{display:grid;grid-template-columns:auto 1fr 1fr 1fr 1fr 1fr;gap:2px 14px;font-size:13.5px;font-weight:600;margin-top:4px}
.ssplit .h{font-size:11px;font-weight:800;letter-spacing:.12em;color:#3B342C}.ssplit b{font-weight:800}.ssplit span{font-weight:500}.ssplit .lead{font-weight:900}
.fpband{border-bottom:1px solid #1A1612;padding:10px 0 10px;margin:0;display:flex;gap:18px;align-items:baseline}
.fpband h3{font-size:12px;letter-spacing:.2em;font-weight:800;color:#B4361B;white-space:nowrap}.fpband p{font-family:Lora,serif;font-size:19px;line-height:1.35;color:#1A1612}
.calls{margin-top:10px}
.pen{font-style:italic;font-weight:700;color:#1A1612;display:block;font-size:12.5px;line-height:1.12;padding:2px 0}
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
.fo-bottom{display:flex;gap:12px;align-items:center;border-top:1px solid var(--ink);margin-top:6px;padding-top:7px;font-size:13px;line-height:1.35;font-weight:600}
.fo-bottom>b{font-size:11px;letter-spacing:.16em;color:var(--red);white-space:nowrap}.fo-bottom b{font-weight:800}
.fo-score{font-family:Lora,serif;font-size:30px;font-weight:700;line-height:1}
.fo-note{font-size:13.5px;line-height:1.4;font-weight:600;margin-top:7px}.fo-note b{font-weight:800}
footer{display:flex;justify-content:space-between;gap:24px;border-top:1px solid var(--ink);padding-top:7px;margin-top:auto;font-size:11px;color:#3B342C;line-height:1.5}
footer b{color:var(--ink)}
"""


def fo_story(imp, an, hn, a_score, h_score, dtw_a, dtw_a_nofo):
    """Plain-words faceoff bottom line. imp = win-chance points the AWAY team gained from chances off won draws
    (negative = home gained). Returns (headline, sentence). Says whether draws helped the winner or the loser,
    how much it moved the chance to win, and what the Deserve to Win would be without them."""
    away_led = imp >= 0
    lead, other = (an, hn) if away_led else (hn, an)
    m = abs(imp)
    dtw, dtw0 = (dtw_a, dtw_a_nofo) if away_led else (100 - dtw_a, 100 - dtw_a_nofo)
    winner = an if a_score > h_score else hn
    pts = f"{m:.1f} points"
    poss = lead + ("'" if lead.endswith("s") else "'s")
    drop = f"Without them, {poss} Deserve to Win would be {dtw0:.1f}%, not {dtw:.1f}%."
    if m < 2:
        return ("Faceoffs didn't matter much.",
                f"Neither team got much from the draws. They moved {poss} chance to win by only {m:.1f} points, too little to change the story.")
    if lead == winner:
        if m < 5:
            return (f"Faceoffs helped {lead} a little.",
                    f"Chances off won draws added {pts} to {poss} chance to win and cost {other} the same. {drop}")
        return (f"Faceoffs helped {lead} and hurt {other}.",
                f"Chances off won draws added {pts} to {poss} chance to win and cost {other} the same. {drop}")
    if m < 5:
        return (f"Faceoffs helped {lead}, who still lost.",
                f"The draws added {pts} to {poss} chance to win, but not enough. {drop}")
    return (f"Faceoffs favored {lead}, but {winner} won anyway.",
            f"The draws added {pts} to {poss} chance to win, but it wasn't enough. {drop}")


# sample faceoffs by dot: (x ft, y ft, CAR wins, TBL wins, CAR xG within 20s of its wins, TBL xG ...). Carolina attacks right.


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
         + f'<text x="{P(-57,0)[0]}" y="{top+rh+14}" text-anchor="middle" font-size="10.5" font-weight="800" letter-spacing="1" fill="{HC}">{H} O-ZONE</text>'
         + f'<text x="{P(57,0)[0]}" y="{top+rh+14}" text-anchor="middle" font-size="10.5" font-weight="800" letter-spacing="1" fill="{AC}">{A} O-ZONE</text>')
    for x, y, cw, tw, cx_, tx_ in FO_DOTS:
        X, Y = P(x, y); n = cw + tw
        r = 5 + 2.4 * math.sqrt(n)
        if abs(x) > 50:
            s += f'<circle cx="{X}" cy="{Y}" r="{15*k}" fill="none" stroke="#B4361B" stroke-opacity=".45"/>'
        if n == 0:
            s += f'<circle cx="{X}" cy="{Y}" r="3" fill="#B4361B" fill-opacity=".6"/>'
            continue
        a = 2 * math.pi * cw / n
        x1, y1 = X + r * math.sin(a), Y - r * math.cos(a)
        large = 1 if cw / n > .5 else 0
        wedge = (f'<circle cx="{X}" cy="{Y}" r="{r:.1f}" fill="{AC}"/>' if cw == n else "" if cw == 0 else
                 f'<path d="M{X},{Y} L{X},{Y-r} A{r},{r} 0 {large} 1 {x1:.1f},{y1:.1f} Z" fill="{AC}"/>')
        s += (f'<circle cx="{X}" cy="{Y}" r="{r:.1f}" fill="{HC}"/>{wedge}'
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
            f'<div class="fo-note">{AN if d > 0 else HN} won {abs(d)} more draws, an edge worth about <b>{abs(d)/gamedata.FO_WINS_PER_GOAL:.2f} goals</b>.{DECIDER}</div></div>')
    imp = FO_IMP_A
    dtw_nofo = (1 - F["dtw_home_nofo"]) * 100
    head, body = fo_story(imp, AN, HN, F["A"]["score"], F["H"]["score"], DTW_A, dtw_nofo)
    bottom = (f'<div class="fo-bottom"><b>BOTTOM LINE</b><span class="fo-score" style="color:{AC if imp >= 0 else HC}">{abs(imp):.1f}</span>'
              f'<span><b>{head}</b> {body}</span></div>')
    return f'<div class="fo-wrap"><svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">{s}</svg>{side}</div>{bottom}'


def zone_line(sh, team):
    n = len(sh); tot = sum(x for *_, x in sh)
    slot = sum(x for t, d, a, x in sh if zone_of(d * math.sin(math.radians(a)), d * math.cos(math.radians(a))) in ("Inner slot", "High slot"))
    return (f'<b>{n}</b> unblocked shots · <b>{tot/n:.3f}</b> xG per shot<br>'
            f'From the slot: <b>{slot:.2f}</b> xG (<b>{slot/tot*100:.0f}%</b>)')




def _records():
    """{team: (w, l, otl, points)} after this game. The NHL standings feed can lag the final by an hour, so its row only
    counts when it shows one more game than yesterday's snapshot; otherwise this result is added to that snapshot."""
    import csv, datetime as dt
    f = HERE / "data" / "target" / f"{GAME_ID}_standings.json"   # written by live.py right after the final
    feed = {t["teamAbbrev"]["default"]: t for t in json.loads(f.read_text()).get("standings", [])} if f.exists() else {}
    row = lambda p: {r["team"]: r for r in csv.DictReader(open(p))} if p.exists() else {}
    before = row(ROOT / f"data/standings_{dt.date.fromisoformat(str(F['date'])) - dt.timedelta(days=1)}.csv")
    after = row(ROOT / f"data/standings_{F['date']}.csv")
    out = {}
    for me, other in ((F["A"], F["H"]), (F["H"], F["A"])):
        t = A if me is F["A"] else H
        if t in feed and (t not in before or feed[t]["gamesPlayed"] == int(before[t]["gp"]) + 1):
            w, l, o = (feed[t][k] for k in ("wins", "losses", "otLosses"))
        elif t in before:
            w, l, o = (int(before[t][k]) for k in ("w", "l", "otl"))
            if me["score"] > other["score"]: w += 1
            elif F["outcome"] in ("OT", "SO"): o += 1
            else: l += 1
        elif t in after:
            w, l, o = (int(after[t][k]) for k in ("w", "l", "otl"))
        else: continue
        out[t] = (w, l, o, 2 * w + o)
    return out


def record(abbr):
    r = _records().get(abbr)
    return "{}-{}-{}".format(*r[:3]) if r else ""


def points(abbr):
    r = _records().get(abbr)
    return r[3] if r else ""


def hd(sh):  # inner-slot unblocked shots
    return sum(1 for t, d, a, x in sh if zone_of(d * math.sin(math.radians(a)), d * math.cos(math.radians(a))) == "Inner slot")


# ---------- copy (Reporter) ----------
# Automatic copy below is built only from numbers in F. nhl/game/stories/<game_id>.json (Claude, via write_story.py,
# or a hand edit) overrides any field: fine_print, calls [[big, text] x4], vt, kicker, post, alt.
WIN_HOME = F["H"]["score"] > F["A"]["score"]
WT, LT = (H, A) if WIN_HOME else (A, H)                     # abbreviations
WP_, LP_ = (HP, AP) if WIN_HOME else (AP, HP)               # places
WN_, LN_ = (HN, AN) if WIN_HOME else (AN, HN)               # nicknames
XGW, XGL = (XGH, XGA) if WIN_HOME else (XGA, XGH)
GW, GL = (F["H"]["score"], F["A"]["score"]) if WIN_HOME else (F["A"]["score"], F["H"]["score"])
SOGW, SOGL = (F["H"]["sog"], F["A"]["sog"]) if WIN_HOME else (F["A"]["sog"], F["H"]["sog"])
_lw = (lambda m: 1 - wp_at(m)) if WIN_HOME else wp_at      # loser's win chance
# the loser's best moment in the game: from the first goal on, since before it the chart only carries the pregame
# chance (a favorite that lost was "at its peak" at puck drop, which is no story); no goals, no peak
_first = -int(-GOALS[0][0] * 10 // 1) if GOALS else None   # first tenth of a minute at or after the first goal
peak_m, peak = (max(((m / 10, _lw(m / 10)) for m in range(_first, max(_first + 1, int(min(END, 65) * 10) - 1))), key=lambda q: q[1])
                if GOALS else (0.0, 0.0))
PRE_L = _lw(0)   # the loser's chance at puck drop
NUM = {0: "zero", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine"}
GSTAR = F["stars"][0]
WHEN = {"OT": " in overtime", "SO": " in a shootout"}.get(F["outcome"], "")


def left_txt(m):
    if m >= 60: return f"{int(m - 60)}:{round((m - 60) % 1 * 60):02d} into overtime"
    r = (20 - m % 20); per = ["first", "second", "third"][int(m // 20)]
    return f"{int(r)}:{round(r % 1 * 60):02d} left in the {per}" if per != "third" else f"{int(r)}:{round(r % 1 * 60):02d} left"


def auto_copy():
    xg_lead = WP_ if XGW >= XGL else LP_
    s1 = (f"{WP_} beat {LP_} {GW}-{GL}{WHEN}" + (f" and won the expected-goals battle {XGW:.2f} to {XGL:.2f}." if XGW >= XGL
          else f", even though {LP_} won the expected-goals battle {XGL:.2f} to {XGW:.2f}."))
    fin = []
    for pl, g, x in ((WP_, GW, XGW), (LP_, GL, XGL)):
        if g - x >= 1.0: fin.append(f"{pl} turned {x:.2f} expected goals into {NUM.get(g, g)}")
    s2 = (" and ".join(fin) + ". ") if fin else ""
    # a loser who never got past two-in-three has no comeback story; one who stood higher at puck drop has no "best" to claim
    peak_story = peak >= .65 and peak > PRE_L
    gk = max((g for t in F["goalies"] for g in F["goalies"][t]), key=lambda g: abs(g["gsax"]))
    gk_story = abs(gk["gsax"]) >= 1.5
    s3 = (f"{LP_}'s win chance peaked at {peak * 100:.0f}% with {left_txt(peak_m)}." if peak_story else
          (f"{gk['name']} saved {gk['saves']} of {gk['sa']}, {abs(gk['gsax']):.1f} goals {'better' if gk['gsax'] > 0 else 'worse'} than expected." if gk_story else ""))
    slot_w, slot_l = hd(SA if not WIN_HOME else SH), hd(SH if not WIN_HOME else SA)
    cands = []
    if peak_story: cands.append((f"{peak * 100:.0f}%", f"{LP_}'s best win chance, with {left_txt(peak_m)}"))
    cands.append((f"{max(SOGW, SOGL)}-{min(SOGW, SOGL)}", f"Shots on goal for {WP_ if SOGW >= SOGL else LP_}"))
    cands.append((f"{max(XGW, XGL):.2f}", f"Expected goals for {xg_lead}, to {min(XGW, XGL):.2f}"))
    if gk_story: cands.append((f"{gk['gsax']:+.1f}", f"Goals saved above expected by {gk['name']} ({gk['saves']} of {gk['sa']})"))
    if max(slot_w, slot_l) >= 1.5 * max(1, min(slot_w, slot_l)):
        cands.append((f"{max(slot_w, slot_l)}-{min(slot_w, slot_l)}", f"Inner-slot chances, {WP_ if slot_w >= slot_l else LP_} on top"))
    cands.append((f"{GSTAR['gs']:.2f}", f"Game Score for {GSTAR['name']}, the first star"))
    cands.append((f"{max(OZ_A, 100 - OZ_A):.0f}%", f"Estimated offensive-zone time for {AP if OZ_A >= 50 else HP}"))
    calls = cands[:4]
    lucky = max(((pl, g, x) for pl, g, x in ((WP_, GW, XGW), (LP_, GL, XGL))), key=lambda t: t[1] - t[2])
    vt = f"Replaying every shot at league-average goaltending, {AP} wins {DTW_A:.1f}% of the time."
    if lucky[1] - lucky[2] >= 0.75:
        vt += f" {lucky[0]}'s finishing made the difference: {NUM.get(lucky[1], lucky[1])} goals on {lucky[2]:.2f} expected."
    return dict(fine_print=(s1 + " " + s2 + s3).strip(), calls=calls, vt=vt)


def verdict_line():
    lead, p = (AP, DTW_A) if DTW_A >= 50 else (HP, 100 - DTW_A)
    if p >= 70: return f"{lead} carried the play."
    if p >= 57: return f"{lead} had the better of it."
    return "A coin flip on the shots."


import json as _json  # noqa: E402
STORY_F = HERE / "stories" / f"{GAME_ID}.json"
STORY = _json.loads(STORY_F.read_text()) if STORY_F.exists() else {}
COPY = {**auto_copy(), "verdict": verdict_line(), **{k: v for k, v in STORY.items() if k in ("fine_print", "calls", "vt", "verdict")}}
GOTN = "--gotn" in sys.argv
KICKER = STORY.get("kicker") or ("GAME OF THE NIGHT" if GOTN else "")


def star_note(s):
    if s["goalie"]:
        return f'{s["saves"]} saves on {s["sa"]} shots, {s["gsax"]:+.1f} goals saved above expected'
    bits = []
    if s["g"]: bits.append(f'{s["g"]} goal{"s" if s["g"] > 1 else ""}')
    if s["a"]: bits.append(f'{s["a"]} assist{"s" if s["a"] > 1 else ""}')
    bits.append(f'{s["ixg"]:.2f} individual xG')
    bits.append(f'{s["sog"]} shot{"s" if s["sog"] != 1 else ""}')
    return ", ".join(bits)


def star_more(s):
    if s["goalie"]:
        ga_ = s["sa"] - s["saves"]
        return f'{ga_} goal{"" if ga_ == 1 else "s"} allowed · {s["saves"] / max(s["sa"], 1):.3f} save percentage'
    pos = {"C": "Center", "L": "Left wing", "R": "Right wing", "D": "Defense"}.get(s.get("pos", ""), "")
    bits = [pos, f'{s["toi"]} TOI', (f'{s["pm"]:+d} on ice' if s['pm'] else 'even on ice'), f'{s["hits"]} hit{"s" if s["hits"] != 1 else ""}',
            f'{s["blk"]} block{"s" if s["blk"] != 1 else ""}']
    if s.get("tk"): bits.append(f'{s["tk"]} takeaway{"s" if s["tk"] != 1 else ""}')
    if s.get("goal_times"): bits.append("goal" + ("s" if len(s["goal_times"]) > 1 else "") + " " + " & ".join(clock(m) for m in s["goal_times"]))
    return " · ".join(b for b in bits if b)


def page():
    top3 = F["stars"][:3]
    stars_html = "".join(f'<div class="star"><span class="n">{STAR.format(c=INK[F["ab"][s["team"]]], n=i + 1)}</span><span class="cn" style="color:{INK[F["ab"][s["team"]]]}">{s["name"]}</span>'
                         f'<span class="gs">{s["gs"]:.2f}</span><span class="why">{star_note(s)}</span><span class="more">{star_more(s)}</span></div>' for i, s in enumerate(top3))
    def per(sh):
        b = [0.0] * 4
        for t, *_, x in sh: b[min(3, int(t // 20))] += x
        return b
    pa, ph_ = per(SA), per(SH)
    cell = lambda v, o: f'<span class="{"lead" if v > o else ""}">{v:.2f}</span>'
    ssplit = (f'<div class="ssplit"><span class="h">XG BY PERIOD</span><span class="h">1ST</span><span class="h">2ND</span><span class="h">3RD</span><span class="h">OT</span><span class="h">TOTAL</span>'
              f'<span style="color:{AC}"><b>{A}</b></span>' + "".join(cell(v, o) for v, o in zip(pa, ph_)) + f'<b>{XGA:.2f}</b>'
              f'<span style="color:{HC}"><b>{H}</b></span>' + "".join(cell(v, o) for v, o in zip(ph_, pa)) + f'<b>{XGH:.2f}</b></div>')
    ls = F["linescore"]
    a5 = sum(s[3] for s in F["SA"] if s[4] == "5v5"); h5 = sum(s[3] for s in F["SH"] if s[4] == "5v5")
    gl = lambda t, c: "".join(f'<tr><td style="color:{c}"><b>{g["name"]}</b><small>{g["saves"]} saves on {g["sa"]}</small></td>'
                              f'<td class="gx" style="color:{c}">{(g["gsax"] if abs(g["gsax"]) >= .05 else 0):+.1f}</td><td>{ridge(g, c)}</td>'
                              f'<td class="gp" style="color:{c}">{ordinal(g["pct"]) if g["pct"] is not None else "–"}</td><td class="gp" style="color:{c}">{ordinal(g["own_pct"]) if g["own_pct"] is not None and len(g["mine"]) >= 4 else "–"}</td></tr>' for g in F["goalies"][t])
    winner_home = F["H"]["score"] > F["A"]["score"]
    W, L = ((HN, HC, F["H"]["score"], H), (AN, AC, F["A"]["score"], A)) if winner_home else ((AN, AC, F["A"]["score"], A), (HN, HC, F["H"]["score"], H))
    _n = len(f"{W[0]} {W[2]}, {L[0]} {L[2]}" + (f" ({FINAL_TAG})" if FINAL_TAG else "")) + 7   # +7 chars of room for the two headline logos
    H1_PX = max(32, min(46, int(535 / (0.465 * _n))))   # one line, never wrapping into the scorebug
    calls = "".join(f'<div class="call"><b>{n}</b><span>{t}</span></div>' for n, t in COPY["calls"])
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body><div class="page">
  <div class="mast">{brand.brand_html(40, "hockey", tagline=True, word=24)}<div class="dateline">{DATELINE}</div>{brand.handles_html()}</div>
  <header class="top">
    <div>{f'<div class="kicker">{KICKER}</div>' if KICKER else ''}
      <h1 style="--h1:{H1_PX}px"><span style="color:{W[1]}">{brand.team_logo_em("nhl", W[3])}{W[0]} {W[2]}</span><span class="v">,</span> <span style="color:{L[1]}">{brand.team_logo_em("nhl", L[3])}{L[0]} {L[2]}</span>{f' <span style="color:{L[1]}">({FINAL_TAG})</span>' if FINAL_TAG else ''}</h1>
      <div class="recs"><span style="color:{AC}">{AP} <b>{record(A)}</b> <em>· {points(A)} pts</em></span><span style="color:{HC}">{HP} <b>{record(H)}</b> <em>· {points(H)} pts</em></span></div>
      <div class="sub">{F["H"]["placeName"]["default"]} · {START_ET}</div></div>
    <table class="ls"><tr><th></th><th>1</th><th>2</th><th>3</th>{"<th>OT</th>" if F["ot"] else ""}<th>F</th><th>SOG</th><th>FO%</th><th>xG<small>ALL</small></th><th>xG<small>5v5</small></th></tr>
      <tr><td class="t" style="color:{AC}">{A}</td>{"".join(f"<td>{v}</td>" for v in ls[aid][:4 if F["ot"] else 3])}<td class="f">{F["A"]["score"]}</td><td>{F["A"]["sog"]}</td><td>{FOP_A:.0f}%</td><td>{XGA:.2f}</td><td>{a5:.2f}</td></tr>
      <tr><td class="t" style="color:{HC}">{H}</td>{"".join(f"<td>{v}</td>" for v in ls[hid][:4 if F["ot"] else 3])}<td class="f">{F["H"]["score"]}</td><td>{F["H"]["sog"]}</td><td>{100-FOP_A:.0f}%</td><td>{XGH:.2f}</td><td>{h5:.2f}</td></tr></table>
  </header>
  <div class="fpband"><h3>THE FINE PRINT</h3><p>{COPY["fine_print"]}</p></div>
  <div class="calls">{calls}</div>
  <div class="row">
    <div class="panel" style="flex:0 0 700px;display:flex;flex-direction:column"><div class="ph"><h2>HOW IT SWUNG</h2><em>Win chance after every goal and big moment</em></div>{swing_html()}</div>
    <div class="panel" style="flex:1"><div class="ph"><h2>DESERVE TO WIN</h2><em>Every shot replayed</em></div>
      {meter(DTW_A)}
      <div class="verdict">{COPY["verdict"]}</div>
      <div class="vt">{COPY["vt"]}</div>
      <div class="kv"><span class="h"></span><span class="h" style="color:{AC}">{A}</span><span class="h" style="color:{HC}">{H}</span>
        <span>5-on-5 xG share</span><b>{a5/(a5+h5)*100:.0f}%</b><b>{h5/(a5+h5)*100:.0f}%</b><span>Offensive-zone time<sup>*</sup></span><b>{OZ_A:.0f}%</b><b>{100-OZ_A:.0f}%</b><span>Inner-slot chances</span><b>{hd(SA)}</b><b>{hd(SH)}</b>
        <span>Power plays (goals)</span><b>{F["ppo"][aid]} ({F["ppg"][aid]})</b><b>{F["ppo"][hid]} ({F["ppg"][hid]})</b></div>
    </div>
  </div>
  <div class="row">
    <div style="flex:0 0 520px;display:flex;flex-direction:column">
      <div class="panel"><div class="ph"><h2>TILTING THE ICE</h2><em>Cumulative xG · dashed = 5v5 · shaded = power plays</em></div>{xg_svg()}{ssplit}</div>
      <div class="panel stars" style="margin-top:14px"><div class="ph"><h2>FINE PRINT THREE STARS</h2><em>By Game Score</em></div>{stars_html}</div>
    </div>
    <div style="flex:1">
      <div class="panel"><div class="ph"><h2>WHERE THEY CAME FROM</h2><em>Heat = xG · each zone: total xG, shots, xG per shot</em></div>
        <div class="rinks"><div><div class="cap" style="color:{AC}">{AP.upper()}</div>{rink_svg(SA, A, AC)}<div class="zone">{zone_line(SA, A)}</div></div>
        <div><div class="cap" style="color:{HC}">{HN.upper()}</div>{rink_svg(SH, H, HC)}<div class="zone">{zone_line(SH, H)}</div></div></div></div>
      <div class="panel" style="margin-top:14px"><div class="ph"><h2>IN GOAL: GOALS SAVED ABOVE EXPECTED</h2><em>Percentile of tonight's start</em></div>
        <table class="st"><tr><th>Goalie</th><th>GSAx</th><th>Tonight vs. this season</th><th>vs. NHL</th><th>vs. own</th></tr>{gl(hid, HC)}{gl(aid, AC)}</table>
        <div class="gnote">GSAx = goals saved above expected: the FP-xG of shots faced minus goals allowed. Gray: every NHL start this season (15+ shots; no percentile under 15). Dots: his own starts. Line: tonight.</div></div>
      <div class="panel" style="margin-top:14px"><div class="ph"><h2>FACEOFFS: DID THE DRAW DRIVE IT?</h2><em>Dot = draws won · xG within 20 sec</em></div>{faceoffs()}</div>
    </div>
  </div>
  <footer><div><b>Expected goals (xG)</b>: chance an unblocked shot scores, from FP-xG v1, The Fine Print's own shot model (trained on the last three seasons and this season to date, validated on seasons it never saw). <b>Deserve to win</b>: each team's chance to win if every shot were replayed at average goaltending.
    <b>*Offensive-zone time</b>: estimated from the gaps between play-by-play events, credited to the zone of the earlier event. <b>Game Score</b>: published weights (Luszczyszyn), on-ice goals via +/-; goalies by saves and goals against.</div>
    <div style="text-align:right;white-space:nowrap"><b>Data</b>: NHL play-by-play<br>Models: The Fine Print</div></footer>
</div></body></html>"""


# pregame home chance as the swing chart prints it at puck drop (within a point of even it reads 50%)
_pre_h = 50 if abs(F["pre_home"] - .5) * 100 < 1 else round(100 * F["pre_home"])


def facts():
    """Everything the copy writer may use, in plain units."""
    return {"game_id": GAME_ID, "final": f"{AN} {F['A']['score']}, {HN} {F['H']['score']}" + (f" ({FINAL_TAG})" if FINAL_TAG else ""),
            "winner": WP_, "loser": LP_, "home": HP, "away": AP, "game_of_the_night": GOTN,
            "records_after": {AP: f"{record(A)}, {points(A)} pts", HP: f"{record(H)}, {points(H)} pts"},
            "goals": [{"time": clock(m), "team": F["ab"][g["team"]], "scorer": F["full"](g["scorer"]), "tag": g["tag"].strip()}
                      for (m, _), g in zip(GOALS, F["goals"])],
            "shots_on_goal": {AP: F["A"]["sog"], HP: F["H"]["sog"]}, "unblocked_shots": {AP: len(SA), HP: len(SH)},
            "xg_all": {AP: round(XGA, 2), HP: round(XGH, 2)},
            "xg_5v5": {AP: round(sum(x[3] for x in F["SA"] if x[4] == "5v5"), 2), HP: round(sum(x[3] for x in F["SH"] if x[4] == "5v5"), 2)},
            "deserve_to_win_pct": {AP: DTW_A, HP: round(100 - DTW_A, 1)},
            "pregame_win_chance_pct": {AP: 100 - _pre_h, HP: _pre_h},   # as printed on the chart's puck-drop row
            # only a true high for the whole game, puck drop included, is called a peak
            **({"loser_peak_win_chance": {"pct": round(peak * 100), "when": left_txt(peak_m)}} if peak > PRE_L else
               {"loser_never_topped_its_pregame_win_chance_pct": round(PRE_L * 100)}),
            "win_chance_after_each_goal_home_pct": [round(wp_at(m + .02) * 100) for m, _ in GOALS],
            "offensive_zone_time_pct": {AP: round(OZ_A), HP: round(100 - OZ_A)},
            "faceoffs_won": {AP: F["fo_wins"][aid], HP: F["fo_wins"][hid]},
            "faceoff_impact_win_chance_points_to_away": round(FO_IMP_A, 1),
            "power_plays_goals": {AP: f"{F['ppo'][aid]} ({F['ppg'][aid]})", HP: f"{F['ppo'][hid]} ({F['ppg'][hid]})"},
            "goalies": {F["ab"][t]: [{"name": g["name"], "saves": g["saves"], "shots": g["sa"], "gsax": round(g["gsax"], 2),
                                       "pctile_vs_nhl_starts": g["pct"]} for g in F["goalies"][t]] for t in F["goalies"]},
            "three_stars_by_game_score": [{"name": s_["name"], "team": F["ab"][s_["team"]], "game_score": round(s_["gs"], 2),
                                           "line": star_note(s_)} for s_ in F["stars"][:3]],
            "automatic_copy": {k: COPY[k] for k in ("fine_print", "calls", "vt", "verdict")}}


if __name__ == "__main__":
    if "--facts" in sys.argv:
        print(json.dumps(facts(), ensure_ascii=False, default=str)); sys.exit()
    OUT.parent.mkdir(exist_ok=True)
    h = OUT.with_suffix(".html"); h.write_text(page())
    subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    "--force-device-scale-factor=2", "--window-size=1200,2200", f"--screenshot={OUT}", h.as_uri()],
                   check=True, capture_output=True)
    # the page grows with its content; trim the empty paper below the footer (always at least 1640 css px tall)
    from PIL import Image, ImageChops
    im = Image.open(OUT).convert("RGB")
    bbox = ImageChops.difference(im, Image.new("RGB", im.size, (0xF4, 0xEF, 0xE6))).getbbox()
    im.crop((0, 0, im.width, min(im.height, max(3280, (bbox[3] + 22) if bbox else 3280)))).save(OUT)
    print("wrote", OUT)
