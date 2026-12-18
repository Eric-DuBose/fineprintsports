"""NBA standings, phone-first: 3 cards (3:4) from the same standings CSV the daily graphic uses.

    python3 -m visual.phone.nba_standings nba/data/standings_2026-12-17.csv --through 2026-12-17 --out out/visual/nba_standings_2026-12-18

Card 1 the story: the hottest team with its numbers (value, league rank, last-10 trend), the team whose record is
furthest from its scoring margin, and the closest race at the playoff and play-in lines.
Card 2 East, card 3 West: seed, team, record, games back, last 10, projected final record.
The full graphic (with points, differential and top performances) moves to the website.
Prototype: not wired into posting.
"""
import argparse, datetime as dt, html, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "nba"))
import standings as S   # noqa: E402
from teams import team_ink   # noqa: E402
from brand import team_logo   # noqa: E402
from visual.cards import shell, render   # noqa: E402
from visual.platforms import CARD_TALL   # noqa: E402

SITE = "fineprintsports.com"
CSS = """
h1{font-size:34px}
h1.c{font-size:30px;margin:12px 0 6px}
.deck{font:500 20px/1.3 Inter;margin:0 0 10px}
table{width:100%;border-collapse:collapse}
th{font:700 16px Inter;color:#4A4239;text-align:right;border-bottom:2px solid #1A1612;padding:2px 0 4px}
th.l{text-align:left}
td{font:600 19px Inter;padding:3px 0;border-bottom:1px solid #1A161226;text-align:right;white-space:nowrap}
td.r{text-align:left;width:28px;color:#4A4239;font-weight:700}
td.n{text-align:left;font-weight:800}
td.n img{margin-right:6px}
td.p{font-weight:800;color:#B4361B}
tr.pi td{background:#F1E2B8}
tr.out td{background:#E6DED0}
tr.cut6 td{border-bottom:2px solid #1A1612}
tr.cut10 td{border-bottom:2px dashed #1A1612}
.up{color:#1D7A3A}.dn{color:#B4361B}.eq{color:#4A4239}
.sec{font:800 16px Inter;letter-spacing:.08em;text-transform:uppercase;margin-top:14px;color:#B4361B}
.tiles{display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px;margin-top:6px}
.tile{border-top:2px solid #1A1612;padding-top:4px}
.tile .lb{font:700 16px Inter;color:#4A4239}
.tile .v{font:800 30px Inter;letter-spacing:-.01em}
.tile .rk{font:700 17px Inter;color:#4A4239}
.tile .t{font:600 17px Inter}
.para{font:500 20px/1.35 Inter;margin-top:4px}
.para b{font-weight:800}
.race{display:flex;justify-content:space-between;align-items:baseline;font:600 20px Inter;padding:6px 0;border-bottom:1px solid #1A161226}
.race b{font-weight:800}
"""


def ordinal(r):
    return f"{r}{'th' if 10 <= r % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(r % 10, 'th')}"


def trend(l10, ytd, better_hi, thresh=1.0):
    if abs(l10 - ytd) < thresh:
        return '<span class="eq">▬</span>'
    good = (l10 > ytd) == better_hi
    return '<span class="up">▲</span>' if good else '<span class="dn">▼</span>'


def nm(t, logo=True):
    lg = team_logo("nba", t["team"], 22) + " " if logo else ""
    return f'<b style="color:{team_ink(t["team"])}">{lg}{html.escape(t["name"])}</b>'


def team_tiles(t, through):
    """Number, league rank and last-10 trend for offense, defense and net rating (per 100 possessions)."""
    import predict as P
    from tonight import TO_ESPN
    code = TO_ESPN.get(t["team"], t["team"])
    ytd, l10 = P.profile(str(through + dt.timedelta(days=1))), P.profile(str(through + dt.timedelta(days=1)), 10)
    out = []
    for k, lab, hi, fmt in (("ortg", "Offense", True, "{:.1f}"), ("drtg", "Defense", False, "{:.1f}"),
                            ("net", "Net rating", True, "{:+.1f}")):
        col = ytd[k].sort_values(ascending=not hi)
        rank = list(col.index).index(code) + 1
        f = lambda v: fmt.format(v).replace("-", "−")
        out.append(f'<div class="tile"><div class="lb">{lab}</div><div class="v">{f(ytd[k][code])}</div>'
                   f'<div class="rk">{ordinal(rank)} of 30</div>'
                   f'<div class="t">Last 10: {f(l10[k][code])} {trend(l10[k][code], ytd[k][code], hi)}</div></div>')
    return "".join(out)


def story_card(confs, through, pub_lab):
    allt = [t for c in S.CONFS for t in confs[c]]
    streak = lambda t: int(t["streak"][1:]) * (1 if t["streak"][0] == "W" else -1)
    hot = max(allt, key=lambda t: (streak(t), t["pct"]))
    odd = max(allt, key=lambda t: abs(t["luck"]))
    rec = f'{round(odd["xw"])}-{odd["gp"] - round(odd["xw"])}'
    diff = f'{odd["diff"]:+.1f}'.replace("-", "−")
    if odd["luck"] > 0:
        oddtxt = (f'{nm(odd, False)} is {odd["w"]}-{odd["l"]} with a {diff} point differential. Teams that score and allow '
                  f'points like that usually go about <b>{rec}</b>.')
    else:
        oddtxt = (f'{nm(odd, False)} is {odd["w"]}-{odd["l"]}, but its {diff} point differential usually goes with '
                  f'about <b>{rec}</b>. Better than the record says.')
    races = []
    for c in S.CONFS:
        ts = confs[c]
        for a, b, lab in ((5, 6, "playoff line, 6th vs 7th"), (9, 10, "play-in line, 10th vs 11th")):
            ta, tb = ts[a], ts[b]
            gb = ((ta["w"] - tb["w"]) + (tb["l"] - ta["l"])) / 2
            races.append((gb, c, lab, ta, tb))
    races.sort(key=lambda r: r[0])
    rhtml = "".join(f'<div class="race"><span>{nm(ta, False)} vs {nm(tb, False)}</span>'
                    f'<span>{S.gb_str(gb) if gb else "tied"}{" GB" if gb else ""}</span></div>'
                    f'<div class="mute" style="font:500 16px Inter;margin-top:2px">{c}, {lab}</div>'
                    for gb, c, lab, ta, tb in races[:2])
    w = streak(hot)
    head = f'{html.escape(hot["name"])} has won {w} straight' if w >= 3 else f'{html.escape(hot["name"])} leads the way'
    body = (f'<h1>{head}</h1>'
            f'<div class="deck">{hot["w"]}-{hot["l"]}, {ordinal(hot["seed"])} in the {hot["conf"]}, {hot["l10"]} in the last 10.</div>'
            f'<div class="tiles">{team_tiles(hot, through)}</div>'
            f'<div class="sec">Record vs. reality</div><div class="para">{oddtxt}</div>'
            f'<div class="sec">Tightest races</div>{rhtml}')
    return shell("basketball", body, eyebrow=f"NBA standings · {pub_lab}",
                 source=f"Per 100 possessions · Full table and projections: {SITE}", size=CARD_TALL, css=CSS)


def conf_card(conf, teams, pub_lab):
    rows = []
    for t in teams:
        cls = {"pi": "pi", "out": "out"}.get(t["zone"], "")
        cls += " cut6" if t["seed"] == 6 else " cut10" if t["seed"] == 10 else ""
        l10w = int(t["l10"].split("-")[0])
        lc = "up" if l10w >= 7 else "dn" if l10w <= 3 else ""
        proj = f'{round(t["proj_w"])}-{round(t["proj_l"])}' if "proj_w" in t else t["proj"]
        rows.append(f'<tr class="{cls}"><td class="r">{t["seed"]}</td><td class="n">{nm(t)}</td>'
                    f'<td>{t["w"]}-{t["l"]}</td><td>{t["gb"]}</td><td class="{lc}">{t["l10"]}</td><td class="p">{proj}</td></tr>')
    body = (f'<h1 class="c">{conf}ern Conference</h1><table><tr><th class="l">#</th><th class="l">Team</th><th>W-L</th>'
            f'<th>GB</th><th>L10</th><th style="color:#B4361B">PROJ</th></tr>{"".join(rows)}</table>')
    return shell("basketball", body, eyebrow=f"NBA standings · {pub_lab}",
                 source="Gold: play-in (7-10) · Gray: outside · PROJ: 10,000 simulated seasons",
                 size=CARD_TALL, css=CSS)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--through", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    import season_sim
    rows = S.load_csv(a.csv)
    confs = S.compute(rows)
    thr = dt.date.fromisoformat(a.through); pub = thr + dt.timedelta(days=1)
    R = season_sim.run(pub.isoformat(), {r["team"]: (r["w"], r["l"]) for r in rows})
    for r in rows:
        r.update({k: R[r["team"]][k] for k in ("proj_w", "proj_l")})
    lab = f"{pub:%b} {pub.day}"
    pages = [story_card(confs, thr, lab)] + [conf_card(c, confs[c], lab) for c in S.CONFS]
    outs = render(pages, pathlib.Path(a.out) / "phone", size=CARD_TALL)
    for o in outs:
        print("wrote", o)
    return outs


if __name__ == "__main__":
    main()
