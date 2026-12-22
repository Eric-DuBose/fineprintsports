"""NHL Christmas wishes, the Dec 25 post: a tree with all 32 teams (the lead card), then one card per division with the wishes.

    python3 nhl/holiday/cards.py 2026-12-22      # numbers through that date -> out/holiday/nhl_wishes_<date>_1..5.png + .json

Teams run by division in standings order, never ranked. Words and their tests are in wishes.py.
"""
import datetime as dt, html, json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(pathlib.Path(__file__).resolve().parent)]
import build, facts, logo_ink, wishes as WI   # noqa: E402
import tonight_page as TP   # noqa: E402
from visual.cards import shell, render   # noqa: E402
from visual.platforms import CARD_TALL   # noqa: E402

GREEN, DEEP, RED, GOLD, INK, PAPER = "#1E5B3E", "#17462F", "#B4361B", "#E0A526", "#1A1612", "#F4EFE6"
DIVS = ["Atlantic", "Metropolitan", "Central", "Pacific"]
STAR = "M0,-10 L2.9,-3.6 9.8,-3 4.6,1.6 6.2,8.4 0,4.8 -6.2,8.4 -4.6,1.6 -9.8,-3 -2.9,-3.6Z"
star = f'<svg width="18" height="18" viewBox="-11 -11 22 22"><path d="{STAR}" fill="{GOLD}" stroke="#8A6210" stroke-width="1"/></svg>'
gift = (f'<svg width="18" height="18" viewBox="0 0 22 22"><rect x="2" y="9" width="18" height="12" fill="{RED}"/><rect x="1" y="6" width="20" height="4.5" fill="{RED}"/>'
        f'<path d="M11 6V21" stroke="{PAPER}" stroke-width="2.6"/><path d="M11 6C6 6 5 1.2 8 1.2S11 6 11 6 11 1.2 14 1.2 16 6 11 6" fill="none" stroke="{RED}" stroke-width="2"/></svg>')
CSS = f"""
.card{{padding:18px 26px 12px}}
.lgd{{display:flex;gap:20px;font:600 17px Inter;margin:2px 0 4px;align-items:center}}.lgd span{{display:flex;gap:6px;align-items:center}}
.row{{flex:1;display:grid;grid-template-columns:52px 1fr;column-gap:12px;align-items:center;border-top:1px solid #1A161230}}
.row .n{{font:800 18px/1.2 Inter}}.row .n i{{font:600 16px Inter;color:#4A4239;margin-left:7px}}
.row p{{display:flex;gap:6px;align-items:center;font:500 16px/1.28 Inter;letter-spacing:-.012em;white-space:nowrap}}.row>div{{min-width:0;overflow:hidden}}.row svg{{flex:none;width:15px;height:15px}}
.hero h1{{font-size:49px;line-height:1;letter-spacing:-.03em;margin:12px 0 5px}}.hero .deck{{font-size:19px;margin:0}}
"""


def tree(teams):
    """Four tiers, one per division from the top: eight ornaments each, left to right in standings order."""
    w, cx, r, P = 488, 250, 20.5, 44.5
    tiers = [((1, 3, 4), 16, 122), ((3, 5), 84, 158), ((3, 5), 100, 190), ((3, 5), 116, 226)]
    y, back, front = 42, [], []
    label = lambda s, yy: f'<text x="0" y="{yy}" style="font:800 17px Inter" fill="{INK}">{s}</text>'
    for d, (rows, a, b) in zip(DIVS, tiers):
        h = P * len(rows) + 6; y1 = y + h; n = 6 if b < 150 else 8
        scal = "".join(f"Q{cx + b - (i + .5) * 2 * b / n:.1f},{y1 + 13} {cx + b - (i + 1) * 2 * b / n:.1f},{y1}" for i in range(n))
        back.insert(0, f'<path d="M{cx - a},{y - (24 if len(rows) == 3 else 10)} L{cx + a},{y - (24 if len(rows) == 3 else 10)} L{cx + b},{y1} {scal}Z" fill="{GREEN if DIVS.index(d) % 2 == 0 else DEEP}" stroke="{PAPER}" stroke-width="2.5"/>')
        front.append(label(d, y + (62 if len(rows) == 3 else 20)))
        it = iter(teams[d])
        for i, k in enumerate(rows):
            yy = y + 25 + i * P; step = {1: 0, 3: 60, 4: 56, 5: {158: 57, 190: 68, 226: 80}.get(b, 56)}[k]
            if k == 3 and len(rows) == 2: step = {158: 58, 190: 68, 226: 80}[b]
            xs = [cx + (j - (k - 1) / 2) * step for j in range(k)]
            if k > 1:   # a string of lights sagging behind the ornaments
                for j in range(k - 1):
                    m = (xs[j] + xs[j + 1]) / 2
                    front.append(f'<path d="M{xs[j]},{yy + 8} Q{m},{yy + 26} {xs[j + 1]},{yy + 8}" fill="none" stroke="#E9DDBE" stroke-width="1.4"/><circle cx="{m}" cy="{yy + 18}" r="3.4" fill="{[GOLD, "#E5533A", "#F7F2E6"][(i + j) % 3]}"/>')
            for x in xs:
                t = next(it); f = (ROOT / f"assets/logos_tight/nhl/{t}.svg").as_uri()
                front.append(f'<rect x="{x - 4}" y="{yy - r - 5}" width="8" height="7" rx="1.5" fill="{GOLD}"/><circle cx="{x}" cy="{yy}" r="{r}" fill="#FFFDF8" stroke="{GOLD}" stroke-width="2.2"/>'
                             f'<image href="{f}" x="{x - 15.5}" y="{yy - 13.5}" width="31" height="27" preserveAspectRatio="xMidYMid meet"/>')
        y = y1 + 6
    base = y + 30
    box = lambda x, bw, bh, c, rb: f'<rect x="{x}" y="{base - bh}" width="{bw}" height="{bh}" fill="{c}"/><rect x="{x + bw / 2 - 3}" y="{base - bh}" width="6" height="{bh}" fill="{rb}"/><path d="M{x + bw / 2},{base - bh} q-13,-13 -13,-3 q0,4 13,3 q13,-13 13,-3 q0,4 -13,3" fill="none" stroke="{rb}" stroke-width="3"/>'
    stem = f'<rect x="{cx - 20}" y="{y - 14}" width="40" height="44" fill="#6B4423"/>'
    gifts = box(96, 46, 20, RED, GOLD) + box(148, 34, 15, "#1F3A5F", GOLD) + box(306, 40, 18, GOLD, RED) + box(352, 52, 22, "#1F3A5F", GOLD)
    top = f'<g transform="translate({cx},20) scale(1.9)"><path d="{STAR}" fill="{GOLD}" stroke="#8A6210" stroke-width=".8"/></g>'
    return f'<svg width="{w}" height="{base + 2}" viewBox="0 0 {w} {base + 2}" style="display:block">{stem}{"".join(back)}{"".join(front)}{gifts}{top}<path d="M0,{base} H{w}" stroke="{INK}" stroke-width="2"/></svg>'


def pages(rows, day):
    D = dt.date.fromisoformat(day)
    by = {d: [r for r in rows if r[2] == d] for d in DIVS}
    lead = (f'<div class="hero"><h1>32 Christmas wishes</h1><div class="deck">One for every NHL team, plus a reason to celebrate.</div></div>'
            f'<div style="margin-top:4px">{tree({d: [r[0] for r in v] for d, v in by.items()})}</div>')
    out = [shell("hockey", lead, eyebrow="NHL · Dec 25", css=CSS, size=CARD_TALL)]
    for d in DIVS:
        b = "".join(f'<div class="row">{TP.logo("nhl", t, 52, 42)}<div><div class="n" style="color:{logo_ink.PAL["nhl"][t][0]}">{n}<i>{rec}</i></div>'
                    f'<p>{star}{html.escape(c, quote=False)}</p><p>{gift}{html.escape(w, quote=False)}</p></div></div>' for t, n, _, rec, c, w in by[d])
        note = f"Stats through {D:%b} {D.day}." + (" Goalie rank: 400 or more shots faced" if any("NHL-best" in r[4] for r in by[d]) else "")
        out.append(shell("hockey", f'<h1 style="font-size:30px;margin:9px 0 2px">{d} Division</h1><div class="lgd"><span>{star}Worth celebrating</span><span>{gift}On the wish list</span></div>'
                         f'<div style="flex:1;display:flex;flex-direction:column">{b}</div>', eyebrow="Christmas wishes", css=CSS, size=CARD_TALL, source=note))
    return out


if __name__ == "__main__":
    day = sys.argv[1]; rows = WI.wishes(facts.facts(day), strict="--draft" not in sys.argv)
    stem = ROOT / f"out/holiday/nhl_wishes_{day}"
    for p in render(pages(rows, day), stem, size=CARD_TALL, strict="--draft" not in sys.argv): print(p)
    pathlib.Path(f"{stem}.json").write_text(json.dumps([dict(zip(("team", "name", "division", "record", "celebrate", "wish"), r)) for r in rows], indent=1, ensure_ascii=False))
