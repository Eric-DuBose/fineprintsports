"""The four phone cards of an NHL game preview post, picked by Eric Dec 22 2026, in his order: the pick, the little things, where they
rank, the goalies. nhl/game/preview_thread.py renders them. Titles and lines come from copy.json (nhl/game/write_thread.py), every
number and all alt text from facts.json.
"""
import pathlib, sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "nhl" / "game")]
from tonight_notes import NICK   # noqa: E402
from visual.cards import shell   # noqa: E402
from visual.phone import nhl_preview_v2 as v2, nhl_preview_xg as x   # noqa: E402
from visual.phone.nhl_preview import P, ordinal, esc, ARROW, MUTE   # noqa: E402
from visual.phone.nhl_preview_charts import Plot, W, PAPER, INK, GRID   # noqa: E402

ORDER = ("pick", "little", "ladder", "goalies")
MIN_STARTS = 3   # a goalie with fewer starts has no line to draw: the card is left out and the post goes with three
CSS = v2.CSS2 + """
h1{text-wrap:balance}
.when{font:700 17px Inter;color:#B4361B;white-space:nowrap;margin:2px 0 6px}
.side{flex:1;padding-left:10px}.side .v{font:800 23px/1.2 Inter;white-space:nowrap}
.side .n{font:500 17px/1.3 Inter;color:#4A4239;margin-top:4px}
.fl{display:flex;justify-content:space-between;align-items:center;margin:0 0 5px -4px;white-space:nowrap;font:800 17px/1.2 Inter}.fl span{padding:2px 4px}.fl b{font-weight:800}
.t{width:100%;border-collapse:collapse;flex:1}.t th{font:800 18px Inter;text-align:right;padding:2px 0 4px 14px;border-bottom:2px solid #1A1612}
.t td{font:600 18px/1.25 Inter;border-bottom:1px solid #1A161226;text-align:right;white-space:nowrap;padding-left:14px}.t td:first-child{text-align:left;padding-left:0}.t i{font:600 16px Inter;color:#4A4239}
"""


def tint(c, w):
    """Team color mixed toward the paper; w 1 = full color."""
    f = lambda s: [int(s[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(a * w + b * (1 - w)):02x}" for a, b in zip(f(c), f(PAPER)))


def arrow(m):
    if m["trend"] == "flat":
        return "▬", ARROW["flat"][1]
    return ("▲" if m["last10"] > m["season"] else "▼"), ARROW[m["trend"]][1]


# The three most likely finals (Eric, Dec 27): 1 boxed and shaded, 2 dotted box, 3 a lighter shade with no box. Every mark is in
# the color of the team that wins that score, so a card never shows a color neither team has. SHADE = strength of that color.
SHADE = (.21, None, .10)
EDGE = ("solid", "dotted", None)


def finals(p):
    """[(home goals, away goals, percent)], most likely first."""
    return [(f["home"], f["away"], f["pct"]) for f in p.S["top_finals"]]


def mark_of(p, r, h, a):
    """(fill, edge color, edge style) for the r-th most likely final."""
    ink = p.ink[p.h if h > a else p.a]
    return tint(ink, SHADE[r]) if SHADE[r] else "none", ink if EDGE[r] else "transparent", EDGE[r] or "solid"


def grid(p, G, cell=34):
    """Every final as a plain number out of 100 in the winner's color, darker = more often, like the NFL preview. Only the
    three most likely finals are marked."""
    M, n, gx, gy = 7, p.S["n"], 58, 28
    rank = {(h, a): r for r, (h, a, _) in enumerate(finals(p))}
    pct = {(i, j): 100 * G.get(j, {}).get(i, 0) / n for i in range(M + 1) for j in range(M + 1) if i != j}
    mx, el = max(pct.values()), []
    for i in range(M + 1):
        y = gy + (M - i) * cell
        el.append(f'<text x="{gx - 12}" y="{y + cell / 2 + 6}" text-anchor="end" font-size="16" font-weight="600" fill="{MUTE}">{i}</text>')
        el.append(f'<line x1="{gx}" x2="{gx + 8 * cell}" y1="{y + cell}" y2="{y + cell}" stroke="{GRID}"/>')
        for j in range(M + 1):
            v, r = pct.get((i, j), 0), rank.get((i, j))
            if r is not None:
                fill, edge, style = mark_of(p, r, i, j)
                dots = ' stroke-dasharray="0.1 4.9" stroke-linecap="round"' if style == "dotted" else ""
                el.append(f'<rect x="{gx + j * cell + 2}" y="{y + 2}" width="{cell - 4}" height="{cell - 4}" fill="{fill}" stroke="{edge}" stroke-width="2.5"{dots}/>')
            if v >= .5:
                w = 1 if r is not None else .6 + .4 * v / mx
                el.append(f'<text x="{gx + (j + .5) * cell}" y="{y + cell / 2 + 6}" text-anchor="middle" font-size="18" font-weight="800" fill="{tint(p.ink[p.h if i > j else p.a], w)}">{v:.0f}</text>')
    el.append(f'<line x1="{gx}" x2="{gx + 8 * cell}" y1="{gy}" y2="{gy}" stroke="{INK}" stroke-width="2"/>')
    for j in range(M + 1):
        el.append(f'<text x="{gx + (j + .5) * cell}" y="{gy - 9}" text-anchor="middle" font-size="16" font-weight="600" fill="{MUTE}">{j}</text>')
    wd, ht = gx + 8 * cell + 2, gy + 8 * cell + 24
    el.append(f'<text x="{gx + 4 * cell}" y="{ht - 4}" text-anchor="middle" font-size="16" font-weight="800" fill="{p.ink[p.a]}">{p.nm(p.a)} goals</text>')
    el.append(f'<text transform="translate(15,{gy + 4 * cell}) rotate(-90)" text-anchor="middle" font-size="16" font-weight="800" fill="{p.ink[p.h]}">{p.nm(p.h)} goals</text>')
    return f'<svg style="flex-shrink:0" width="{wd}" height="{ht}" viewBox="0 0 {wd} {ht}">{"".join(el)}</svg>'


def finals_list(p):
    """The three most likely finals with their chances. Each score wears the same mark as its square on the grid."""
    out = []
    for r, (h, a, pc) in enumerate(finals(p)):
        w = p.h if h > a else p.a
        fill, edge, style = mark_of(p, r, h, a)
        out.append(f'<div class="fl"><span style="background:{fill};border:2.5px {style} {edge};background-clip:padding-box;color:{p.ink[w]}">{w} {max(h, a)}-{min(h, a)}</span><b>{pc:.1f}%</b></div>')
    return '<div class="k" style="margin:16px 0 4px">Most likely<br>finals</div>' + "".join(out)


def fit(size, *lines):
    """Largest size up to `size` that keeps the longest line inside the column beside the grid; never under 16 px."""
    return max(16, min(size, int(122 / (.555 * max(map(len, lines))))))


def pick_card(p, C, G, eb):
    when = C["when"].split(" · ")[1] if " · " in C["when"] else C["when"]
    even = round(p.wp) == 50
    if even:
        side = '<div class="k">Our pick</div><div class="v">Too close<br>to call</div><div class="n">50-50 in 10,000 simulated games</div>'
    else:
        side = (f'<div class="k">Modeled winner</div><div style="margin:4px 0 0 -8px">{x.logo(p.w, 44)}</div><div class="v" style="font-size:{fit(18, p.nm(p.w), NICK[p.w])}px">{p.col(p.w, f"{p.nm(p.w)}<br>{NICK[p.w]}")}</div><div class="v">{p.col(p.w, f"{p.wp:.1f}%")}</div>'
                "")
    body = (f'<h1 style="font-size:29px;margin-top:10px">{C["headline_card"]}</h1>'
            f'<div class="when">{p.nm(p.a)} {p.T[p.a]["record"]} at {p.nm(p.h)} {p.T[p.h]["record"]} · {esc(when)}</div>'
            f'<div class="deck" style="font-size:18px;line-height:1.25">{C["v2_pick_line"]}</div>'
            f'<div style="display:flex;align-items:center;margin-top:4px">{grid(p, G)}<div class="side">{side}{finals_list(p)}</div></div>')
    return shell("hockey", body, eyebrow=eb, css=CSS, source="Each final per 100 simulated games · Data: NHL")


LADDER = [("ff5", "Shots", "%"), ("xg5", "Chances", "%"), ("hq5", "Best chances", "%"), ("gf5", "Goals", "%"),
          ("pp", "Power play", "%"), ("pk", "Penalty kill", "%"), ("gsax", "Goals saved", "")]


def ladder_card(p, C, eb):
    """Rank line per stat as before, plus the number and its last-10 arrow. The first four are 5-on-5 shares."""
    a, h, T, ink = p.a, p.h, p.T, p.ink
    lx, rx, top, rh = 132, 296, 34, 45
    X = lambda r: lx + (r - 1) / 31 * (rx - lx)
    c1, c2 = W - 92, W
    el = [f'<text x="{lx - 6}" y="16" font-size="16" font-weight="700" fill="{MUTE}">1st</text>',
          f'<text x="{rx + 6}" y="16" text-anchor="end" font-size="16" font-weight="700" fill="{MUTE}">32nd</text>',
          f'<text x="{c1 - 22}" y="16" text-anchor="end" font-size="17" font-weight="800" fill="{ink[a]}">{a}</text>',
          f'<text x="{c2 - 22}" y="16" text-anchor="end" font-size="17" font-weight="800" fill="{ink[h]}">{h}</text>']
    for i, (k, lbl, sfx) in enumerate(LADDER):
        y = top + i * rh + 20; ma, mh = T[a]["metrics"][k], T[h]["metrics"][k]; ra, rb = ma["rank"], mh["rank"]
        el += [f'<text x="0" y="{y + 6}" font-size="18" font-weight="700" fill="{INK}">{lbl}</text>',
               f'<line x1="{lx}" x2="{rx}" y1="{y}" y2="{y}" stroke="{GRID}"/>',
               f'<line x1="{X(ra)}" x2="{X(rb)}" y1="{y}" y2="{y}" stroke="{MUTE}" stroke-width="2"/>']
        close = abs(ra - rb) < 5
        for r, c, o in ((ra, ink[a], rb), (rb, ink[h], ra)):
            left = r < o or (r == o and c == ink[a])
            dx, anc = (0, "middle") if not close else (-2, "end") if left else (2, "start")
            el += [f'<circle cx="{X(r)}" cy="{y}" r="7.5" fill="{c}" stroke="{PAPER}" stroke-width="2.5"/>',
                   f'<text x="{X(r) + dx}" y="{y - 12}" text-anchor="{anc}" font-size="16" font-weight="800" fill="{c}">{r}</text>']
        for m, x0, c in ((ma, c1, ink[a]), (mh, c2, ink[h])):
            ar, col = arrow(m)
            if m.get("arrow"): ar = m["arrow"]
            v = f'{m["season"]:+.1f}' if k == "gsax" else f'{m["season"]:.1f}%'
            el += [f'<text x="{x0 - 22}" y="{y + 6}" text-anchor="end" font-size="18" font-weight="700" fill="{c}">{v}</text>',
                   f'<text x="{x0}" y="{y + 5}" text-anchor="end" font-size="16" font-weight="700" fill="{col}">{ar}</text>']
    ht = top + len(LADDER) * rh
    body = (f'<h1 style="font-size:29px">{C["v2_ladder_title"]}</h1><div class="deck" style="font-size:18px;line-height:1.25">{C["v2_ladder_line"]}</div>'
            f'<svg style="flex-shrink:0" width="{W}" height="{ht}" viewBox="0 0 {W} {ht}">{"".join(el)}</svg>')
    return shell("hockey", body, eyebrow=eb, css=CSS,
                 source="First four: share of the total at 5-on-5. Best chances: 15%+ to score. Goals saved: vs. expected. ▲▼ last 10 · Data: NHL")


def goalies_card(p, C, D, eb):
    """Goals saved against an average goalie, start by start, then four season numbers. None when a goalie has too few starts."""
    gk, S = p.G, D["goalies"]; ts = (p.a, p.h)
    if not all(gk.get(t) and len(S.get(t, [])) >= MIN_STARTS for t in ts): return None
    n = max(len(S[t]) for t in ts); vals = [v for t in ts for v in S[t]] + [0]; last = {t: esc(gk[t]["name"].split(" ", 1)[-1]) for t in ts}
    lo, hi = np.floor(min(vals) / 5) * 5, max(5, np.ceil(max(vals) / 5) * 5); step = 5 if hi - lo <= 25 else 10
    q = Plot(W, 205, 1, n, lo, hi, pad=(10, 185, 26, 42)); q.hgrid([v for v in range(int(lo), int(hi) + 1, 5) if v % step == 0], "{:+g}", ref=0)
    for t in ts:
        q.line(list(range(1, len(S[t]) + 1)), S[t], p.ink[t], 3.5); q.dot(len(S[t]), S[t][-1], p.ink[t])
    # both labels sit right of the longer line, so a goalie with fewer starts never has his name printed across the other's line
    v2.end_labels(q, [(n, S[t][-1], f"{last[t]} {S[t][-1]:+.1f}", p.ink[t]) for t in ts])
    q.xlabel(1, "Start 1", "start"); q.xlabel(n, f"Start {n}", "end")
    row = lambda lab, f: f"<tr><td>{lab}</td>" + "".join(f"<td>{f(gk[t])}</td>" for t in ts) + "</tr>"
    body = (f'<h1 style="font-size:30px">{C["v2_goalies_title"]}</h1><div class="deck" style="font-size:18px;line-height:1.28">Goals saved compared with an average goalie facing the same shots, start by start.</div>'
            + q.svg() + '<table class="t"><tr><th></th>' + "".join(f'<th style="color:{p.ink[t]}">{last[t]}</th>' for t in ts) + "</tr>"
            + row("Save percentage", lambda g: f'{g["sv"]:.3f}'.lstrip("0")) + row("Goals saved vs. expected", lambda g: f'{g["gsax"]:+.1f}' + (f' <i>{ordinal(g["rank"])}</i>' if g["rank"] else ""))
            + row("Last 10 games", lambda g: f'{g["last10_gsax"]:+.1f}') + row("Goals allowed, games", lambda g: f'{g["ga"]} in {g["gp"]}') + "</table>")
    return shell("hockey", body, eyebrow=eb, css=CSS, source=f"{starters(p)} Rank of {gk[p.a]['of']}. Data: NHL")


def starters(p):
    """Eric, Dec 12: an expected starter is fine when the card says so."""
    c = [bool(p.G[t].get("confirmed")) for t in (p.a, p.h)]
    if all(c): return "Confirmed starters."
    if not any(c): return "Expected starters, not confirmed."
    return f'{esc(p.G[p.a if c[0] else p.h]["name"].split(" ", 1)[-1])} confirmed, {esc(p.G[p.h if c[0] else p.a]["name"].split(" ", 1)[-1])} expected.'


def little_card(p, C, eb):
    return x.little_card(p, C, eb).replace("Record in OT and shootouts", "Record in OT, shootouts").replace("League rank beside each number · records are W-L-OTL · Data: NHL", "Rank of 32 beside each number · W-L-OTL · Data: NHL")


def alts(p, C):
    """Alt text written from the facts, so it always says what the card shows."""
    a, h = p.a, p.h; name = lambda t: p.T[t]["name"]; M = {t: p.T[t]["metrics"] for t in (a, h)}
    rk = lambda r: f" ({ordinal(r)})" if r else ""
    pick = "Too close to call, 50-50" if round(p.wp) == 50 else f"Modeled winner: {name(p.w)}, {p.wp:.1f}%"
    likely = ", ".join(f"{name(h if x_ > y_ else a)} {max(x_, y_)}-{min(x_, y_)} ({pc:.1f}%)" for x_, y_, pc in finals(p))
    num = lambda k, m: f'{m["season"]:+.1f}' if k == "gsax" else f'{m["season"]:.1f}%'
    out = {"pick": f'{name(a)} {p.T[a]["record"]} at {name(h)} {p.T[h]["record"]}. {pick}. Most likely finals: {likely}. Grid of every final score per 100 simulated games.',
           "little": f"This season, {name(a)} then {name(h)}, with league rank. " + "; ".join(
               f'{x.LITTLE_LABELS.get(k, p.T[a]["little"][k]["label"])}: ' + ", ".join(p.T[t]["little"][k]["disp"] + rk(p.T[t]["little"][k]["rank"]) for t in (a, h)) for k in C["little_keys"]) + ".",
           "ladder": f"League rank of 32, {name(a)} then {name(h)}. " + "; ".join(f"{lab}: " + ", ".join(num(k, M[t][k]) + rk(M[t][k]["rank"]) for t in (a, h)) for k, lab, _ in LADDER) + "."}
    if all(p.G.get(t) for t in (a, h)):
        out["goalies"] = f"The goalies. {starters(p)} " + " ".join(
            f'{g["name"]}, {name(t)}: save percentage {g["sv"]:.3f}, {g["gsax"]:+.1f} goals saved vs. expected ({ordinal(g["rank"]) + " of " + str(g["of"]) if g["rank"] else "too few games to rank"}), {g["last10_gsax"]:+.1f} over the last 10 games.' for t, g in ((t, p.G[t]) for t in (a, h)))
    return {k: v[:1000] for k, v in out.items()}


def cards(folder, C):
    """[(key, page, alt)] in posting order, for a folder holding facts.json."""
    D = v2.series(pathlib.Path(folder)); F = D["F"]
    if "gsax" not in F["teams"][F["away"]]["metrics"]: x.add_team_gsax(F)   # facts built before preview.py carried it
    p = P(F, C); eb = x.eyebrow(p, C); A = alts(p, C)
    pages = {"pick": pick_card(p, C, D["grid"], eb), "little": little_card(p, C, eb), "ladder": ladder_card(p, C, eb), "goalies": goalies_card(p, C, D, eb)}
    if F.get("no_win_chance"): pages["pick"] = None   # the injury report could not be read in time (preview_thread.py)
    return [(k, pages[k], A[k]) for k in ORDER if pages[k]]
