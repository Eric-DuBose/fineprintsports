"""One phone card for a trade: why the house model moved the team, shown as the new player beside the one he replaces.

  python3 nba/trades/card.py nba/trades/2026-12-29-davis.json out/trade     # after evaluate.py wrote the .result.json

Every number is read from nba/data or the model at the trade file's "asof"; swap() also returns them for the caption's facts.
League rank: among players in at least 70% of their team's games, ties share the better rank.
"""
import base64, json, math, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "nba")]
import numpy as np, pandas as pd  # noqa: E402
import availability as AV, models as M, players as PL  # noqa: E402
from visual.cards import shell, render  # noqa: E402

ROWS = [("Minutes", "MIN"), ("Points", "PTS"), ("Rebounds", "REB"), ("Assists", "AST"), ("Blocks", "BLK")]
CSS = """
h1{font:800 34px/1.07 Inter;margin:13px 0 6px}.deck{font:500 18px/1.3 Inter;margin-bottom:10px}
.cp{display:grid;grid-template-columns:100px 1fr 1fr;border-top:1px solid #1A161240}
.cp>div{border-bottom:1px solid #1A161226;padding:5px 0;display:flex;align-items:center}
.cp .nm{gap:9px;font:800 18px/1.15 Inter}.cp .nm img{width:36px;height:36px;object-fit:contain}
.cp .l{font:600 17px Inter}.cp .c{gap:10px}.cp .c b{font:500 25px/1 Inter;width:56px}.cp .c.w b{font-weight:800}
.cp .c span{font:500 16px/1.2 Inter;color:#4A4239}
.k{margin:9px 0 3px}.wy{display:grid;grid-template-columns:62px 1fr;row-gap:4px;font:500 17px/1.28 Inter;align-items:center}
.wy b{font:800 25px/1 Inter;color:var(--c)}
.no{font:500 16px/1.3 Inter;color:#4A4239;margin-top:8px}
"""
half_up = lambda x: math.floor(x * 10 + .5 + 1e-9) / 10


def nth(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def swap(T):
    """Season average, league rank and last-10 average for both players; the model's gap between them per 48 minutes; and
    the minutes the new player takes from everyone else, from the model's own minutes split."""
    asof, new, old, me = T["asof"], T["new"], T["old"], T["moves"][T["new"]]
    g, B, _ = AV.season_tables(); B = B[B.played & (B.date < asof)].copy(); g = g[g.date < asof]
    B["REB"] = B.OREB + B.DREB; keys = [k for _, k in ROWS]
    tg = pd.concat([g.home, g.away]).value_counts(); by = B.groupby("player_id")
    avg = by[keys].mean().map(half_up); q = avg[by.size() >= .7 * by.team.last().map(tg)]
    out = {}
    for p in (new, old):
        l10 = B[B.player_id == p].sort_values("date").tail(10)[keys].mean()
        out[p] = {k: (avg[k][p], int((q[k] > avg[k][p]).sum()) + 1, half_up(l10[k])) for k in keys}
    V, _ = AV.prepared(asof); W = V.copy()
    for p, t in T["moves"].items():
        if p in W.index: W.loc[p, "team"] = t
    def mins(X):
        R = AV.roster(X, me); return pd.Series(PL.allocate(R.mpg.values, np.ones(len(R)))[0][:-1], R.index)
    a, b = mins(V), mins(W); lost = (a.sub(b, fill_value=0)).drop([new, old]).sort_values(ascending=False)
    out["gap"] = half_up(V.val[new] - V.val[old])
    out["from"] = {AV.names()[p]: round(float(x), 1) for p, x in lost.items() if x > .5}
    return out


def logo(t):
    return "data:image/svg+xml;base64," + base64.b64encode((ROOT / f"assets/logos_tight/nba/{t}.svg").read_bytes()).decode()


def body(T, R, S):
    b, a = R["before"][T["team"]], R["after"][T["team"]]
    rec = lambda x: f"{round(x['wins'])}-{82 - round(x['wins'])}"
    cell = lambda p, k, w: f'<div class="c{" w" if w else ""}"><b>{S[p][k][0]:.1f}</b><span>{nth(S[p][k][1])} in NBA<br>last 10: {S[p][k][2]:.1f}</span></div>'
    grid = "<div></div>" + "".join(f'<div class="nm"><img src="{logo(t)}"><span>{n}</span></div>' for n, t in T["names"])
    for l, k in ROWS:
        x, y = S[T["new"]][k][0], S[T["old"]][k][0]
        grid += f'<div class="l">{l}</div>' + cell(T["new"], k, x > y) + cell(T["old"], k, y > x)
    f = dict(was=nth(b["power"]), rank=nth(a["power"]), gap=S["gap"], before=rec(b), after=rec(a), wins=round(a["wins"]) - round(b["wins"]))
    why = "".join(f"<b>{n.format(**f)}</b><span>{t.format(**f)}</span>" for n, t in T["why"])
    return (f'<style>:root{{--c:{T["color"]}}}</style><h1>{T["headline"].format(**f)}</h1><div class="deck">{T["deck"].format(**f)}</div>'
            f'<div class="cp">{grid}</div><div class="k">What our model sees</div><div class="wy">{why}</div><div class="no">{T["note"]}</div>')


if __name__ == "__main__":
    f = pathlib.Path(sys.argv[1]); T = json.loads(f.read_text()); R = json.loads(f.with_suffix(".result.json").read_text()); S = swap(T)
    print(json.dumps(S, indent=1, default=float))
    print(render([shell("basketball", body(T, R, S), eyebrow="NBA · Trade", source=T["source"], css=CSS)], sys.argv[2]))
