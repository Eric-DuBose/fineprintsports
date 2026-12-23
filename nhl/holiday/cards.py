"""NHL Christmas wishes, the Dec 25 post: four equal trees, one per division (the lead card), then one card per division with the wishes.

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


def tree(teams, x0=0, W=122, label="", seed=0):
    """One division's tree, W wide: eight ornaments, top to bottom and left to right in standings order. Every division gets the same tree (Eric, Dec 22 2026)."""
    cx, r, P, y0 = x0 + W / 2, 24.5, 74, 74
    out, orn = [], []
    tiers = [(20, 111, 3, 35), (88, 186, 13, 44), (162, 262, 21, 52), (236, 337, 28, 57), (310, 417, 33, 60)]   # top y, bottom y, half-width at each
    for i, (y1, y2, a, b) in reversed(list(enumerate(tiers))):
        n = 4; sc = "".join(f"Q{cx + b - (j + .5) * 2 * b / n:.1f},{y2 + 11} {cx + b - (j + 1) * 2 * b / n:.1f},{y2}" for j in range(n))
        out.append(f'<path d="M{cx - a},{y1} L{cx + a},{y1} L{cx + b},{y2} {sc}Z" fill="{GREEN if i % 2 == 0 else DEEP}" stroke="{PAPER}" stroke-width="2"/>')
    it = iter(teams)
    for i, k in enumerate((1, 1, 2, 2, 2)):
        y = y0 + i * P; dx = {2: 26, 3: 28, 4: 31}.get(i, 0); xs = [cx] if k == 1 else [cx - dx, cx + dx]
        if k == 2: orn.append(f'<path d="M{xs[0]},{y + 12} Q{cx},{y + 34} {xs[1]},{y + 12}" fill="none" stroke="#E9DDBE" stroke-width="1.4"/><circle cx="{cx}" cy="{y + 23}" r="3.6" fill="{[GOLD, "#E5533A", "#F7F2E6"][(i + seed) % 3]}"/>')
        for x in xs:
            f = (ROOT / f"assets/logos_tight/nhl/{next(it)}.svg").as_uri()
            orn.append(f'<rect x="{x - 4}" y="{y - r - 5}" width="8" height="7" rx="1.5" fill="{GOLD}"/><circle cx="{x}" cy="{y}" r="{r}" fill="#FFFDF8" stroke="{GOLD}" stroke-width="2.2"/>'
                       f'<image href="{f}" x="{x - 18.5}" y="{y - 16}" width="37" height="32" preserveAspectRatio="xMidYMid meet"/>')
    base = 456
    box = lambda x, bw, bh, c, rb: f'<rect x="{x}" y="{base - bh}" width="{bw}" height="{bh}" fill="{c}"/><rect x="{x + bw / 2 - 2.5}" y="{base - bh}" width="5" height="{bh}" fill="{rb}"/><path d="M{x + bw / 2},{base - bh} q-10,-10 -10,-2 q0,3 10,2 q10,-10 10,-2 q0,3 -10,2" fill="none" stroke="{rb}" stroke-width="2.4"/>'
    cs = [(RED, GOLD), ("#1F3A5F", GOLD), (GOLD, RED)]; g = [cs[(seed + j) % 3] for j in (0, 1)]
    return (f'<rect x="{cx - 10}" y="415" width="20" height="{base - 415}" fill="#6B4423"/>' + "".join(out) + "".join(orn) + box(cx - 46, 28, 17, *g[0]) + box(cx + 17, 32, 14, *g[1])
            + f'<g transform="translate({cx},17) scale(1.5)"><path d="{STAR}" fill="{GOLD}" stroke="#8A6210" stroke-width=".8"/></g>'
            + (f'<text x="{cx}" y="{base + 25}" text-anchor="middle" style="font:800 17px Inter;letter-spacing:-.01em" fill="{INK}">{label}</text>' if label else ""))


def grove(by):
    return (f'<svg width="488" height="486" viewBox="0 0 488 486" style="display:block">' + "".join(tree(by[d], i * 122, label=d, seed=i) for i, d in enumerate(DIVS))
            + f'<path d="M0,456 H488" stroke="{INK}" stroke-width="2"/></svg>')


def pages(rows, day):
    D = dt.date.fromisoformat(day)
    by = {d: [r for r in rows if r[2] == d] for d in DIVS}
    lead = (f'<div class="hero"><h1>32 Christmas wishes</h1><div class="deck">One for every NHL team, plus a reason to celebrate.</div></div>'
            f'<div style="margin:auto 0">{grove({d: [r[0] for r in v] for d, v in by.items()})}</div>')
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
