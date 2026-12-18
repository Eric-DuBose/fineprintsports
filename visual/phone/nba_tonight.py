"""NBA tonight, phone-first: 2 cards from the same slate and model the daily schedule graphic uses.

    python3 -m visual.phone.nba_tonight --date 2026-12-18 --out out/visual/nba_tonight_2026-12-18

Card 1 Game of the Night: why it was picked, the modeled winner as plain text in its color, and four numbers per team
(value, league rank, last-10 trend). Card 2 the whole slate on one screen: the modeled winner's name in its color,
the other team in gray, and the win chance. The full graphic moves to the website.
Prototype: not wired into posting. Reads gotn_<date>.json if the daily run wrote it; never writes it.
"""
import argparse, datetime as dt, html, json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "nba"))
import tonight as TN   # noqa: E402
from teams import team_inks, team_ink   # noqa: E402
from brand import team_logo   # noqa: E402
from visual.cards import shell, render   # noqa: E402
from visual.platforms import CARD, CARD_TALL   # noqa: E402

SITE = "fineprintsports.com"
STATS = [("ortg", "Offense", True, "{:.1f}"), ("drtg", "Defense", False, "{:.1f}"),
         ("fpm", "Shot quality", True, "{:+.1f}"), ("net", "Net rating", True, "{:+.1f}")]
CSS = """
h1{font-size:34px}
.deck{font:500 20px/1.3 Inter;margin:0 0 8px}
.pick{font:700 20px Inter;margin:4px 0 10px}
.mt{display:grid;grid-template-columns:118px 1fr 1fr;column-gap:12px;align-items:baseline}
.mt .hd{font:800 20px Inter;padding-bottom:4px;border-bottom:2px solid #1A1612;white-space:nowrap;overflow:hidden}
.mt .hd img{margin-right:4px}
.mt .lb{font:700 17px Inter;color:#4A4239;padding:8px 0;border-bottom:1px solid #1A161226}
.mt .c{padding:8px 0;border-bottom:1px solid #1A161226;white-space:nowrap}
.mt .v{font:800 24px Inter}
.mt .rk{font:700 16px Inter;color:#4A4239;margin-left:4px}
.mt .tr{font:600 16px Inter;color:#4A4239;display:block}
.up{color:#1D7A3A}.dn{color:#B4361B}.eq{color:#4A4239}
ul.bl{list-style:none;margin-top:10px}
ul.bl li{font:500 19px/1.3 Inter;padding:3px 0}
ul.bl li b{font-weight:800}
.sl{display:grid;grid-template-columns:62px 1fr 56px;align-items:baseline;padding:4px 0;border-bottom:1px solid #1A161226;font:600 20px Inter}
.sl .t{color:#4A4239;font-weight:700;font-size:18px}
.sl .m{white-space:nowrap;overflow:hidden}
.sl .m .lo{color:#7A6F63;font-weight:500}
.sl .p{text-align:right;font-weight:800}
.sl.g{background:#F1E2B8;padding-left:6px;padding-right:6px;margin:0 -6px}
.sh{display:grid;grid-template-columns:62px 1fr 56px;font:700 16px Inter;color:#4A4239;border-bottom:2px solid #1A1612;padding:4px 0 3px}
.sh span:last-child{text-align:right}
"""


def ordinal(n):
    return TN.ordinal(n)


def cell(stat, tabs, code, hi, fmt):
    ytd, l10 = tabs["ytd"][stat], tabs["l10"][stat]
    order = sorted(ytd, key=lambda t: -ytd[t] if hi else ytd[t])
    f = lambda v: (fmt.format(v)).replace("-", "−")
    v = ytd[code]; r = order.index(code) + 1
    tr = ""
    if code in l10:
        d = (l10[code] - v) * (1 if hi else -1)
        arrow = ('<span class="eq">▬</span>' if abs(l10[code] - v) < TN.THRESH[stat] else
                 '<span class="up">▲</span>' if d > 0 else '<span class="dn">▼</span>')
        tr = f'<span class="tr">Last 10: {f(l10[code])} {arrow}</span>'
    return f'<div class="c"><span class="v">{f(v)}</span><span class="rk">{ordinal(r)}</span>{tr}</div>'


def gotn_card(g, A, H, tabs, date, lab):
    pr = g["pred"]; ph = pr["p_home"]
    fav = H if ph >= .5 else A
    pf = max(ph, 1 - ph)
    sf, sd = (pr["score_home"], pr["score_away"]) if fav is H else (pr["score_away"], pr["score_home"])
    ca, ch = team_inks(A["team"], H["team"])
    cf = ch if fav is H else ca
    why = g["why"].replace("two", "Two", 1) if g["why"] else ""
    rows = "".join(f'<div class="lb">{lab_}</div>{cell(k, tabs, A["code"], hi, fmt)}{cell(k, tabs, H["code"], hi, fmt)}'
                   for k, lab_, hi, fmt in STATS)
    notes = []
    for t, inj in ((A, pr["inj_away"]), (H, pr["inj_home"])):
        n = TN.inj_note(t["name"], inj, 0)
        if n:
            notes.append(n)
    notes += TN.situation_notes(g, A, H)
    body = (f'<h1><span style="color:{ca}">{html.escape(A["name"])}</span> at <span style="color:{ch}">{html.escape(H["name"])}</span></h1>'
            f'<div class="deck">{g["time_et"]} ET · {A["w"]}-{A["l"]} vs {H["w"]}-{H["l"]} · {html.escape(why)}.</div>'
            f'<div class="pick"><span style="color:{cf}">Modeled winner: {html.escape(fav["name"])} {pf * 100:.0f}%</span><br>Projected score {sf}-{sd}</div>'
            f'<div class="mt"><div class="hd"></div><div class="hd" style="color:{ca}">{team_logo("nba", A["team"], 22)}{html.escape(A["name"])}</div>'
            f'<div class="hd" style="color:{ch}">{team_logo("nba", H["team"], 22)}{html.escape(H["name"])}</div>{rows}</div>'
            f'<ul class="bl">{"".join(f"<li>{n}</li>" for n in notes[:2])}</ul>')
    return shell("basketball", body, eyebrow=f"Game of the Night · {lab}",
                 source=f"Rank among 30 (1st is best) · Every game, every number: {SITE}", size=CARD_TALL, css=CSS)


def slate_card(games, T, n, lab):
    rows = []
    for g in games:
        A, H = T[g["away"]], T[g["home"]]
        ph = g["pred"]["p_home"]
        fav = H if ph >= .5 else A
        ca, ch = team_inks(A["team"], H["team"])
        nm = lambda t, c: (f'<b style="color:{c}">{html.escape(t["name"])}</b>' if t is fav else
                           f'<span class="lo">{html.escape(t["name"])}</span>')
        rows.append(f'<div class="sl{" g" if g.get("gotn") else ""}"><span class="t">{g["time_et"]}</span>'
                    f'<span class="m">{nm(A, ca)} at {nm(H, ch)}</span><span class="p">{max(ph, 1 - ph) * 100:.0f}%</span></div>')
    body = (f'<h1>{n} games tonight</h1><div class="deck">Team in color is the modeled winner. Gold is the Game of the Night.</div>'
            f'<div class="sh"><span>ET</span><span>Matchup</span><span>Win</span></div>{"".join(rows)}')
    return shell("basketball", body, eyebrow=f"NBA tonight · {lab}",
                 source=f"Model: Fine Print team ratings · Matchup numbers: {SITE}", size=CARD_TALL, css=CSS)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    date = dt.date.fromisoformat(a.date)
    T, rows, games, rk, inj, tabs = TN.prepare(date)
    sc = TN.scenarios(rows, games)
    for g in games:
        g["score"], g["why"] = TN.gotn_score(g, T[g["away"]], T[g["home"]], sc, rk)
    gf = ROOT / "nba" / "data" / f"gotn_{date}.json"
    if gf.exists():
        j = json.load(open(gf))
        best = next((g for g in games if g["away"] == j["away"] and g["home"] == j["home"]), None)
    else:
        best = None
    best = best or max(games, key=lambda g: g["score"])
    best["gotn"] = True
    lab = f"{date:%b} {date.day}"
    pages = [gotn_card(best, T[best["away"]], T[best["home"]], tabs, date, lab), slate_card(games, T, len(games), lab)]
    outs = render(pages, pathlib.Path(a.out) / "phone", size=CARD_TALL)
    for o in outs:
        print("wrote", o)
    return outs


if __name__ == "__main__":
    main()
