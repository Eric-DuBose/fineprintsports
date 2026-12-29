"""One phone card for a trade: who goes where, the house model's West ranking after it, and what changed.

  python3 nba/trades/card.py nba/trades/2026-12-29-davis.json out/trade     # after evaluate.py wrote the .result.json
"""
import base64, json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "nba")]
from visual.cards import shell, render  # noqa: E402
from teams import TEAMS  # noqa: E402

CSS = """
h1{font:800 35px/1.06 Inter;margin:13px 0 5px}
.deck{font:500 18px/1.3 Inter;margin-bottom:11px}
.tr{display:grid;grid-template-columns:172px 1fr;border-top:1px solid #1A161240;border-bottom:1px solid #1A161240;padding:9px 0 10px;gap:10px}
.tr>div{display:flex;gap:7px;align-items:center}.tr img{width:38px;height:38px;object-fit:contain}
.tr small{display:block;font:700 16px/1.2 Inter;color:#4A4239}.tr b{font:700 16px/1.3 Inter;display:block;white-space:nowrap}
.st{display:grid;grid-template-columns:1.32fr 1fr 1fr 1fr;padding:9px 0 9px;border-bottom:1px solid #1A161240;align-items:end;row-gap:1px;font:500 16px/1.3 Inter}
.st b{font:800 19px/1.2 Inter}.st .h{font-weight:700;color:#4A4239}
.k{margin:10px 0 4px}
.wl{display:grid;grid-template-columns:1fr 1fr;grid-template-rows:repeat(5,26px);grid-auto-flow:column;column-gap:18px}
.wl div{display:flex;align-items:center;gap:8px;font:600 17px Inter;white-space:nowrap}
.wl i{font-style:normal;width:22px;text-align:right;font-weight:700}.wl img{width:23px;height:23px;object-fit:contain}
.wl .me{font-weight:800;color:var(--c)}.wl .me span{font-weight:600;color:#1A1612;margin-left:auto}
.ch{display:grid;grid-template-columns:1fr 92px 92px;margin-top:8px;border-top:1px solid #1A161240;padding-top:7px;font:500 17px/1.42 Inter}
.ch .h{font:700 16px/1.4 Inter;color:#4A4239}.ch .r{text-align:right}.ch b{font-weight:800}
.ft{font-size:16px;line-height:1.25}
"""


def logo(t):
    return "data:image/svg+xml;base64," + base64.b64encode((ROOT / f"assets/logos_tight/nba/{t}.svg").read_bytes()).decode()


def nth(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def body(T, R):
    me, b, a = T["team"], R["before"][T["team"]], R["after"][T["team"]]
    rec = lambda x: f"{round(x['wins'])}-{82 - round(x['wins'])}"
    pct = lambda p: f"{round(100 * p)}%"
    top = sorted((t for t in R["after"] if t != "_all"), key=lambda t: R["after"][t]["power"])[:10]
    rows = "".join(f'<div class="{"me" if t == me else ""}"><i>{k}</i><img src="{logo(t)}">{TEAMS[t][2].replace(TEAMS[t][0], "").strip() if t not in ("LAL", "LAC") else TEAMS[t][2].split()[-1]}'
                   + (f"<span>was {nth(b['power'])}</span>" if t == me else "") + "</div>" for k, t in enumerate(top, 1))
    side = lambda t, w, x: f'<div><img src="{logo(t)}"><p><small>{w}</small>' + "".join(f"<b>{i}</b>" for i in x) + "</p></div>"
    s = T["stats"]
    st = (f'<span class="h">{T["stats_label"]}</span>' + "".join(f'<b class="v">{x[1]} {x[0]}</b>' for x in s)
          + '<span>NBA rank</span>' + "".join(f"<span>{x[2]}</span>" for x in s)
          + '<span>Last 10 games</span>' + "".join(f"<span>{x[3]}</span>" for x in s))
    ch = ('<span class="h">What the trade changes</span><span class="h r">Before</span><span class="h r">After</span>'
          + "".join(f'<span>{l}</span><span class="r">{x}</span><b class="r">{y}</b>' for l, x, y in (
              ("Projected record", rec(b), rec(a)),
              ("Chance at a top-six seed", pct(b["top6"]), pct(a["top6"])))))
    return (f'<style>:root{{--c:{T["color"]}}}</style><h1>{T["headline"].format(rank=nth(a["power"]))}</h1>'
            f'<div class="deck">{T["deck"].format(was=nth(b["power"]))}</div><div class="tr">'
            + "".join(side(*x) for x in T["sides"]) + f'</div><div class="st">{st}</div>'
            f'<div class="k">West by team strength, when healthy</div><div class="wl">{rows}</div><div class="ch">{ch}</div>')


if __name__ == "__main__":
    f = pathlib.Path(sys.argv[1]); T = json.loads(f.read_text()); R = json.loads(f.with_suffix(".result.json").read_text())
    print(render([shell("basketball", body(T, R), eyebrow="NBA · Trade", source=T["source"], css=CSS)], sys.argv[2]))
