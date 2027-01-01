"""Team cards for the 2026 division reviews, in the approved season scorecard layout (nhl/holiday/scorecards.py) without the Christmas art.

    python3 nhl/yearreview/cards.py Metropolitan [CAR ...]     # after year.py -> out/yearreview/<TEAM>.png, <division>.png and players_<division>.png

Columns: calendar 2026, its league rank, Jan 1 to the end of last season, this season through Dec 31, last 10 games. Words live in words_<division>.py.
"""
from decimal import Decimal, ROUND_HALF_UP
import concurrent.futures as cf, importlib, json, pathlib, shutil, sys, tempfile
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT), str(ROOT / "nhl/holiday"), str(ROOT / "nhl/yearreview")]
import logo_ink, scorecards as SC   # noqa: E402
from visual.cards import render   # noqa: E402
from wishes import o   # noqa: E402

OUT = ROOT / "out/yearreview"; GREEN, RED, MUTE = SC.GREEN, SC.RED, SC.MUTE
ROWS = [("pct", "Points won", 0), ("gf", "Goals a game", 0), ("ga", "Goals against", 1), ("xg5", "5v5 xG share", 0), ("gsax", "Goals saved", 0), ("pp", "Power play", 0), ("pk", "Penalty kill", 0)]
up = lambda v, n: Decimal(str(round(v, 8))).quantize(Decimal(1).scaleb(-n), ROUND_HALF_UP)   # 2.175 prints 2.18; Python's own rounding gave 2.17
F = dict(pct=lambda v: f"{up(100 * v, 0)}%", gf=lambda v: f"{up(v, 2)}", ga=lambda v: f"{up(v, 2)}", xg5=lambda v: f"{up(v, 1)}%", gsax=lambda v: SC.nz(f"{v:+.1f}"), pp=lambda v: f"{up(v, 1)}%", pk=lambda v: f"{up(v, 1)}%")
CSS = ("<style>.hd2{position:absolute;inset:0 0 auto 0;height:128px;color:#fff;display:flex;align-items:center;gap:16px;padding:0 20px}.hd2 i{flex:none;width:84px;height:84px;border-radius:50%;background:#FFFDF8;display:flex;align-items:center;justify-content:center}"
       ".hd2 img{width:62px;height:54px;object-fit:contain}.hd2 h1{font:800 31px/1.05 Inter;letter-spacing:-.02em;margin:0 0 6px}.hd2 p{margin:0;font:600 17px/1.3 Inter;color:#F1ECE4}.y td{font-size:17px}.y td.v{text-align:right;font-weight:500;padding-left:8px}.y td.b{text-align:right;font-weight:800}"
       ".tl td{white-space:normal;height:auto;padding:6px 0;line-height:1.25;font-size:16.5px}.tl td:first-child{white-space:nowrap;font-weight:800;width:66px;vertical-align:top}.tiles p{white-space:nowrap}</style>")
rec = lambda c: f"{c['w']}-{c['l']}-{c['o']}"


def head(k, title, sub):
    c = logo_ink.PAL["nhl"][k][0] if k else "#12264A"
    img = f'<i><img src="{(ROOT / f"assets/logos_tight/nhl/{k}.svg").as_uri()}"></i>' if k else ""
    return f'{CSS}<div class="hd2" style="background:{c}">{img}<div><h1>{title}</h1><p>{sub}</p></div></div>'


def team(k, r, W):
    c = r["cal"]; tr = ""
    for key, label, low in ROWS:
        a, b = r["late"][key], r["now"][key]; fa, fb = F[key](a), F[key](b); d = 0 if fa == fb else (b - a) * (-1 if low else 1)
        tr += f'<tr><td><b>{label}</b></td><td class="b">{F[key](c[key])}</td><td class="n">{o(c["rank"][key])}</td><td class="v">{fa}</td><td class="n" style="color:{GREEN if d > 0 else RED if d < 0 else MUTE}">{fb}</td><td class="v">{F[key](r["l10"][key])}</td></tr>'
    table = f'<table class="y"><tr class="h"><th>The numbers</th><th>2026</th><th>NHL</th><th>Jan-Apr</th><th>Now</th><th>Last 10</th></tr>{tr}</table>'
    sk = r["skaters"]; p = max(sk, key=lambda s: (s["cal"]["p"], s["cal"]["g"])); g = max(sk, key=lambda s: (s["cal"]["g"], s["cal"]["p"])); q = max(r["goalies"], key=lambda s: s["cal"]["gp"])
    tile = lambda big, what, who, sub: f'<div><p><b>{big}</b> {what}</p><p class="who">{who}</p><p>{sub}</p></div>'
    tiles = (f'<div class="tiles"><h4 style="grid-column:span 2">Leaders in 2026</h4><h4>Most starts</h4>' + tile(p["cal"]["p"], "points", p["n"], f'in {p["cal"]["gp"]} games') + tile(g["cal"]["g"], "goals", g["n"], f'on {g["cal"]["xg"]:.1f} xG')
             + tile(SC.nz(f'{q["cal"]["gsax"]:+.1f}'), "saved", q["n"], f'in {q["cal"]["gp"]} games') + "</div>")
    line = "".join(f"<tr><td>{d}</td><td>{x}</td></tr>" for d, x in W.YEAR[k])
    year = f'<table class="tl"><tr class="h"><th colspan="2">How the year went</th></tr>{line}</table>'
    h = 128 + 14 + 223 + 125 + 46 + sum(34 if len(x) <= W.WRAP else 55 for _, x in W.YEAR[k]) + 66
    return SC.page(head(k, SC.FULL[k], f"{rec(c)} in 2026, {c['pts']} points, {o(c['rank']['pct'])} in the NHL") + f'<div class="bd" style="top:142px">{table}{tiles}{year}</div><div class="by">Data: NHL. xG: Fine Print</div>', h), h


def cover(d, R, W):
    tr = "".join(f'<tr style="height:58px"><td style="width:46px"><img src="{(ROOT / f"assets/logos_tight/nhl/{k}.svg").as_uri()}" style="width:38px;height:34px;object-fit:contain;display:block"></td><td><b>{W.SHORT[k]}</b></td><td class="v">{rec(R[k]["cal"])}</td><td class="b">{R[k]["cal"]["pts"]}</td>'
                 f'<td class="v">{F["pct"](R[k]["cal"]["pct"])}</td><td class="n">{o(R[k]["cal"]["rank"]["pct"])}</td></tr>' for k in W.ORDER)
    return SC.page(head("", f"{d}: the 2026 standings", W.COVER) + f'<div class="bd" style="top:146px"><table class="y"><tr class="h"><th></th><th style="color:#4A4239;font:600 16px/1 Inter;text-align:left">Team</th><th>Record</th><th>Pts</th><th>Pts won</th><th>NHL</th></tr>{tr}</table></div><div class="by">Jan 1 to Dec 31, 2026. Data: NHL</div>', 700), 700


def players(d, R, W):
    tr = "".join(f'<tr style="height:64px"><td style="width:46px"><img src="{(ROOT / f"assets/logos_tight/nhl/{k}.svg").as_uri()}" style="width:36px;height:32px;object-fit:contain;display:block"></td><td style="padding-left:10px"><b>{n}</b><br><span style="font:500 16px Inter;color:{MUTE}">{what}</span></td><td class="n" style="font-weight:600;line-height:1.25">{a}</td><td class="n" style="line-height:1.25;color:{dict(up=GREEN, down=RED, flat="#2A241C")[t]}">{b}</td></tr>' for k, (n, what, a, b, t) in W.players(R).items())
    return SC.page(head("", "One player per team", "The second half of last season against this one") + f'<div class="bd" style="top:146px"><table class="y"><tr class="h"><th></th><th></th><th>Jan-Apr</th><th>Now</th></tr>{tr}</table></div><div class="by">Through Dec 31, 2026. Data: NHL</div>', 770), 770


if __name__ == "__main__":
    d = sys.argv[1]; W = importlib.import_module(f"words_{d.lower()}"); R = json.loads((OUT / "year.json").read_text()); only = sys.argv[2:]
    jobs = [(*team(k, R[k], W), OUT / f"{k}.png") for k in W.ORDER if not only or k in only]
    if not only: jobs += [(*cover(d, R, W), OUT / f"{d}.png"), (*players(d, R, W), OUT / f"players_{d}.png")]
    with cf.ThreadPoolExecutor(4) as ex: print(*ex.map(SC.one, jobs), sep="\n")
