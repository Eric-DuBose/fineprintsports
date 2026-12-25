"""NHL Christmas wishes, the Dec 25 post: four equal trees, one per division (the lead card), then one card per division with the wishes.

    python3 nhl/holiday/cards.py 2026-12-22      # numbers through that date -> out/holiday/nhl_wishes_<date>_1..5.png + .json

Teams run by division in standings order, never ranked. Words and their tests are in wishes.py.
"""
import datetime as dt, html, json, pathlib, random, sys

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


ROWS = [(98, 0, 24)] + [(152 + 46.5 * i, (-1) ** i * dx, 20) for i, dx in enumerate((8, 12, 16, 20, 23, 25, 27))]   # y, offset from the trunk, radius: 1st to 8th


def tree(teams, cx, label, seed=0):
    """One division's tree. One team per level, so the order reads straight down: the leader under the star, then 2nd to 8th on a winding string of lights."""
    out, orn = [], []
    tiers = [(46, 172, 2, 41), (140, 265, 19, 47), (234, 358, 27, 51), (328, 462, 34, 55)]   # snow lines fall between the numbers; top y, bottom y, half-width at each
    for i, (y1, y2, a, b) in reversed(list(enumerate(tiers))):
        pts = [(cx + b - j * 2 * b / 4, y2) for j in range(5)]
        sc = "".join(f"Q{(p[0] + q[0]) / 2:.1f},{y2 + 13} {q[0]:.1f},{y2}" for p, q in zip(pts, pts[1:]))
        out.append(f'<path d="M{cx - a},{y1} L{cx + a},{y1} Q{cx + a + (b - a) * .35:.1f},{y1 + (y2 - y1) * .6:.0f} {cx + b},{y2} {sc} Q{cx - a - (b - a) * .35:.1f},{y1 + (y2 - y1) * .6:.0f} {cx - a},{y1}Z" fill="{GREEN if i % 2 == 0 else DEEP}"/>'
                   f'<path d="M{pts[0][0]},{y2} {sc}" fill="none" stroke="#F4F8FB" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>')
    for i, ((y, dx, r), (y2, dx2, _)) in enumerate(zip(ROWS, ROWS[1:])):
        x, x2 = cx + dx, cx + dx2; side = 1 if dx2 >= dx else -1; w = 30 + 2.6 * i   # the string swings out to the tree's edge between two ornaments
        orn.append(f'<path d="M{x},{y + r - 4} C{x - side * w * .5:.1f},{y + 40} {x2 - side * w:.1f},{y2 - 16} {x2},{y2}" fill="none" stroke="#F3D88A" stroke-width="1.5"/>')
        orn.append(f'<circle cx="{(x + 3 * (x - side * w * .5) + 3 * (x2 - side * w) + x2) / 8:.1f}" cy="{(y + r - 4 + 3 * (y + 40) + 3 * (y2 - 16) + y2) / 8:.1f}" r="3.6" fill="{["#FFC93C", "#FF6B57", "#8FD3FF"][(i + seed) % 3]}"/>')
    for i, (t, (y, dx, r)) in enumerate(zip(teams, ROWS)):
        x = cx + dx; f = (ROOT / f"assets/logos_tight/nhl/{t}.svg").as_uri(); lw, lh = r * 1.52, r * 1.32
        orn.append(f'<rect x="{x - 4}" y="{y - r - 5}" width="8" height="7" rx="1.5" fill="{GOLD}"/><circle cx="{x}" cy="{y}" r="{r}" fill="#FFFDF8" stroke="{GOLD}" stroke-width="{3 if i == 0 else 2}"/>'
                   f'<image href="{f}" x="{x - lw / 2}" y="{y - lh / 2}" width="{lw}" height="{lh}" preserveAspectRatio="xMidYMid meet"/>')
        if i: orn.append(f'<text x="{x + (1 if dx < 0 else -1) * (r + 10)}" y="{y + 7}" text-anchor="middle" style="font:800 18px Inter" fill="#FFFFFF">{i + 1}</text>')
    box = lambda x, bw, bh, c, rb: f'<rect x="{x}" y="{488 - bh}" width="{bw}" height="{bh}" fill="{c}"/><rect x="{x + bw / 2 - 2.5}" y="{488 - bh}" width="5" height="{bh}" fill="{rb}"/><path d="M{x + bw / 2},{488 - bh} q-9,-9 -9,-2 q0,3 9,2 q9,-9 9,-2 q0,3 -9,2" fill="none" stroke="{rb}" stroke-width="2.2"/>'
    cs = [(RED, GOLD), ("#2E6FB0", GOLD), (GOLD, RED)]
    return (f'<ellipse cx="{cx}" cy="488" rx="50" ry="6" fill="#C9D8E6"/><rect x="{cx - 9}" y="455" width="18" height="33" fill="#6B4423"/>' + "".join(out) + "".join(orn)
            + box(cx - 44, 25, 16, *cs[seed % 3]) + box(cx + 17, 28, 13, *cs[(seed + 1) % 3])
            + f'<circle cx="{cx}" cy="44" r="30" fill="url(#glow)"/><g transform="translate({cx},45) scale(2.35)"><path d="{STAR}" fill="#FFC93C" stroke="#8A6210" stroke-width=".6"/></g><text x="{cx}" y="52" text-anchor="middle" style="font:800 18px Inter" fill="{INK}">1</text>'
            + f'<text x="{cx}" y="517" text-anchor="middle" style="font:800 18px Inter;letter-spacing:-.015em" fill="{INK}">{label}</text>')


def grove(by, H=532):
    """A snowy night, edge to edge, with the four trees evenly spaced on level ground."""
    rnd = random.Random(25); C = [69, 203, 337, 471]
    snow = "".join(f'<circle cx="{rnd.uniform(0, 540):.0f}" cy="{rnd.uniform(4, 440):.0f}" r="{rnd.choice((1.1, 1.5, 2.1))}" fill="#fff" opacity="{rnd.choice((.45, .7, .9))}"/>' for _ in range(130))
    return (f'<svg width="540" height="{H}" viewBox="0 0 540 {H}" style="display:block;margin:0 -26px"><defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#12264A"/><stop offset="1" stop-color="#34608F"/></linearGradient>'
            f'<radialGradient id="glow"><stop offset="0" stop-color="#FFE9A8" stop-opacity=".75"/><stop offset="1" stop-color="#FFE9A8" stop-opacity="0"/></radialGradient></defs><rect width="540" height="{H}" fill="url(#sky)"/>{snow}'
            f'<path d="M0,440 Q90,405 200,436 T400,428 T540,438 V{H} H0Z" fill="#A9C2DA"/><path d="M0,470 Q135,452 270,466 T540,462 V{H} H0Z" fill="#F4F8FB"/>'
            + "".join(tree(by[d], c, d, i) for i, (d, c) in enumerate(zip(DIVS, C))) + '</svg>')


def pages(rows, day):
    D = dt.date.fromisoformat(day)
    by = {d: [r for r in rows if r[2] == d] for d in DIVS}
    lead = (f'<div class="hero"><h1>32 Christmas wishes</h1><div class="deck">Every NHL team gets one, in order of the standings.</div></div>'
            f'<div style="margin-top:11px">{grove({d: [r[0] for r in v] for d, v in by.items()})}</div>')
    out = [shell("hockey", lead, eyebrow="NHL · Dec 25", css=CSS + ".src{display:none}.ft{margin-top:auto;border-top:0}", size=CARD_TALL)]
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
