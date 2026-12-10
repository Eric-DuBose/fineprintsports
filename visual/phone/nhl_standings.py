"""NHL 3-2-1 standings, phone-first: 3 cards (3:4, the tallest a feed shows whole) from the same standings CSV.

    python3 -m visual.phone.nhl_standings data/standings_2026-12-09.csv --through 2026-12-09 --out out/visual/nhl_standings_2026-12-10

Card 1 the story: who climbs, who slips, and whose playoff spot flips if regulation wins were worth 3.
Card 2 East, card 3 West: rank, team, record, points, 3-2-1 points and 3-2-1 place, playoff line marked.
Prototype: not wired into posting.
"""
import argparse, datetime as dt, html, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import build   # noqa: E402
build.PANEL_BG = "#F4EFE6"   # team inks are picked for contrast on the paper background, as on the full graphic
from visual.cards import shell, render   # noqa: E402
from visual.platforms import CARD_TALL   # noqa: E402

CSS = """
h1{font-size:34px}
h1.c{font-size:30px;margin:10px 0 0}
.deck{font:500 20px/1.3 Inter;margin:2px 0 12px}
.dv{display:flex;justify-content:space-between;align-items:baseline;margin-top:4px;border-bottom:2px solid #1A1612;padding-bottom:3px}
.dv b{font:800 22px Inter}
.dv span{font:700 16px Inter;color:#4A4239}
table{width:100%;border-collapse:collapse}
td{font:600 18px Inter;padding:2px 0;border-bottom:1px solid #1A161226;text-align:right;white-space:nowrap}
td.r{text-align:left;width:26px;color:#4A4239;font-weight:700}
td.n{text-align:left;font-weight:800}
td.rec{color:#4A4239;font-weight:500;padding-right:6px}
td.p{font-weight:800;width:52px}
td.q{font-weight:800;width:56px;color:#B4361B}
td.mv{width:64px;font-weight:800}
tr.out td{background:#E6DED0}
tr.cut td{border-bottom:2px dashed #1A1612}
.up{color:#1D7A3A}.dn{color:#B4361B}.eq{color:#4A4239}
.ch{display:flex;justify-content:flex-end;gap:0;font:700 16px Inter;color:#4A4239;margin-top:-18px}
.ch span{width:52px;text-align:right}.ch span+span{width:56px}.ch span.w{width:64px}
.lst{margin-top:6px}
.it{display:flex;justify-content:space-between;align-items:baseline;font:600 22px Inter;padding:7px 0;border-bottom:1px solid #1A161226}
.it b{font-weight:800}
.it .mv{font-weight:800}
.sec{font:800 16px Inter;letter-spacing:.08em;text-transform:uppercase;margin-top:16px}
.flip{font:500 20px/1.35 Inter;margin-top:6px}
.flip b{font-weight:800}
"""


def ordinal(r):
    return f"{r}{'th' if 10 <= r % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(r % 10, 'th')}"


def mv(m):
    return (f'<span class="up">▲{m}</span>' if m > 0 else f'<span class="dn">▼{-m}</span>' if m < 0
            else '<span class="eq">–</span>')


def conf_card(name, divs, through):
    body = [f'<h1 class="c">{name}ern Conference</h1>',
            '<div class="ch"><span>PTS</span><span style="color:#B4361B">3-2-1</span><span class="w">PLACE</span></div>']
    for d in build.CONFERENCES[name]:
        ts = divs[d]
        rows = []
        for t in ts:
            cls = "out" if not t["in_off"] else ""
            star = " ★" if t["in_off"] != t["in_321"] else ""
            rows.append(f'<tr class="{cls}"><td class="r">{t["rank"]}</td>'
                        f'<td class="n" style="color:{build.team_ink(t["team"])}">{html.escape(t["name"])}{star}</td>'
                        f'<td class="rec">{t["w"]}-{t["l"]}-{t["otl"]}</td><td class="p">{t["pts"]}</td>'
                        f'<td class="q">{t["p321"]}</td><td class="mv">{t["adj"]} {mv(t["move"])}</td></tr>')
        body.append(f'<div class="dv"><b>{d}</b></div><table>{"".join(rows)}</table>')
    return shell("hockey", "".join(body), eyebrow=f"NHL 3-2-1 · {through}",
                 source="Shaded: out of a playoff spot · ★ flips under 3-2-1",
                 size=CARD_TALL, css=CSS)


def story_card(divs, through, games_through):
    allt = [t for ts in divs.values() for t in ts]
    up = sorted([t for t in allt if t["move"] > 0], key=lambda t: -t["move"])
    dn = sorted([t for t in allt if t["move"] < 0], key=lambda t: t["move"])
    flips = [t for t in allt if t["in_off"] != t["in_321"]]
    it = lambda t: (f'<div class="it"><span><b style="color:{build.team_ink(t["team"])}">{html.escape(t["name"])}</b>'
                    f' <span style="color:#4A4239">{ordinal(t["rank"])} to {ordinal(t["adj"])} in the {t["division"]}</span></span>'
                    f'<span class="mv">{mv(t["move"])}</span></div>')
    inn = [t for t in flips if t["in_321"]]
    outt = [t for t in flips if not t["in_321"]]
    names = lambda ts: ", ".join(f'<b style="color:{build.team_ink(t["team"])}">{html.escape(t["name"])}</b>' for t in ts)
    flip = ""
    if flips:
        flip = (f'<div class="sec">Playoff picture flips</div><div class="flip">{names(inn)} would be in. '
                f'{names(outt)} would be out.</div>')
    body = (f'<h1>What if a regulation win were worth 3?</h1>'
            f'<div class="deck">Regulation win 3 points, overtime or shootout win 2, overtime or shootout loss 1.</div>'
            f'<div class="sec" style="color:#1D7A3A">Biggest climbs</div><div class="lst">{"".join(it(t) for t in up[:3])}</div>'
            f'<div class="sec">Biggest slides</div><div class="lst">{"".join(it(t) for t in dn[:3])}</div>{flip}')
    return shell("hockey", body, eyebrow=f"NHL 3-2-1 · {through}", source="Games through " + games_through,
                 size=CARD_TALL, css=CSS)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--through", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    divs = build.compute(build.load_csv(a.csv))
    d = dt.date.fromisoformat(a.through); pub = d + dt.timedelta(days=1)
    lab, plab = f"{d:%b} {d.day}", f"{pub:%b} {pub.day}"
    pages = [story_card(divs, plab, lab), conf_card("East", divs, plab), conf_card("West", divs, plab)]
    outs = render(pages, pathlib.Path(a.out) / "phone", size=CARD_TALL)
    for o in outs:
        print("wrote", o)
    return outs


if __name__ == "__main__":
    main()
