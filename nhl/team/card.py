"""Team card: the Fine Print recap of one team (house style: paper, ink, one font (Inter), no bars/dots/rings).

python3 nhl/team/card.py CAR NJD --out DIR        (needs data/team_stats.json from stats.py, lines.json from lines.py)
Top: record, power rank in the conference, goal difference. Middle: each row shows the number, league rank and the
last-10 value with a trend arrow (house stat rule). Bottom: forward lines and defense pairs, 5v5 time together with
expected goals for and against per 60 minutes while that unit was on the ice. Small samples are labelled as such."""
import argparse, asyncio, json, pathlib, sys
import pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
import brand, build
from playwright.async_api import async_playwright

D = pathlib.Path(__file__).parent / "data"
PAPER, INK, MUTE, RULE = "#F4EFE6", "#1A1612", "#5A5148", "#CFC6B8"
GOOD, BAD = "#1E7A46", "#B4361B"
EAST = "CAR NJD OTT FLA TBL MTL BOS NYR BUF NYI WSH PHI TOR PIT CBJ DET".split()
ROWS = [("ptsp", "Points percentage", "pct", "Wins and overtime points, the standings"),
        ("gd", "Goal difference per game", "sgn2", "Goals scored minus allowed"),
        ("xgf", "Offense, 5v5 xG for per game", "n2", "Shot quality created at even strength"),
        ("xga", "Defense, 5v5 xG against per game", "n2", "Shot quality allowed (lower is better)"),
        ("ppf", "Power play xG per game", "n2", "Chances created a man up"),
        ("pka", "Penalty kill xG against per game", "n2", "Chances allowed a man down (lower is better)"),
        ("fin", "Finishing, goals above xG per game", "sgn2", "Goals scored minus the chances were worth"),
        ("gsax", "Goaltending, goals saved above expected per game", "sgn2", "Expected goals against minus actual"),
        ("sos", "Schedule strength", "pct", "Opponents' points percentage")]
LOWER = {"xga", "pka"}


def fmt(k, v, kind):
    if kind == "pct": return f"{v:.3f}".lstrip("0") if k == "ptsp" else f"{v:.3f}".lstrip("0")
    if kind == "sgn2": return f"{v:+.2f}"
    return f"{v:.2f}"


def power(stats):
    cols = ["ptsp", "gd", "xgf", "xga", "gsax", "sos"]
    df = pd.DataFrame({t: {k: stats[t][k]["v"] for k in cols} for t in stats}).T; df["xga"] = -df.xga
    z = (df - df.mean()) / df.std(); sc = z.mean(axis=1)
    e = sc[EAST].sort_values(ascending=False)
    return {t: i + 1 for i, t in enumerate(e.index)}, sc


def logo(t, h=96):
    import base64
    f = ROOT / "assets/logos/nhl" / f"{t}.svg"
    if not f.exists(): return ""
    return f'<img src="data:image/svg+xml;base64,{base64.b64encode(f.read_bytes()).decode()}" style="height:{h}px;width:{int(h*1.5)}px;object-fit:contain">'


def ordn(n): n = int(n); return f"{n}{'th' if 10 <= n % 100 <= 20 else {1:'st',2:'nd',3:'rd'}.get(n % 10,'th')}"


def tint(net):  # net xG per 60: red when the other side wins the minutes, green when this unit does, team-neutral
    a = min(abs(net) / 1.2, 1.0) * 0.55
    return f"background:rgba({'30,122,70' if net > 0 else '180,54,27'},{a:.2f})"


def units(rows, title, n_games, total):
    body = ""
    for u in rows:
        net = u["xgf60"] - u["xga60"]; nm = " · ".join(x.split(" ", 1)[-1] for x in u["players"])
        body += (f'<tr><td class="who">{nm}</td><td>{int(u["toi"] // 1)}:{int(round(u["toi"] % 1 * 60)):02d}</td><td>{u["xgf60"]:.2f}</td>'
                 f'<td>{u["xga60"]:.2f}</td><td class="net" style="{tint(net)}">{net:+.2f}</td></tr>')
    return (f'<table class="lines"><tr><th class="who">{title}</th><th>TOI together</th><th>xG for / 60</th><th>xG against / 60</th><th>Net / 60</th></tr>{body}</table>')


def matrix(ln):
    if not ln.get("matrix"): return ""
    head = "".join(f'<th>{" · ".join(x.split(" ", 1)[-1] for x in u["players"])}</th>' for u in ln["D"])
    body = ""
    for fu, row in zip(ln["F"], ln["matrix"]):
        cells = ""
        for c in row:
            if c["net60"] is None: cells += f'<td class="m none">{c["toi"]:.0f} min<br><span>too little</span></td>'
            else:
                dash = "border:2px dashed #8A8277;" if c["toi"] < 10 else ""
                cells += f'<td class="m" style="{tint(c["net60"])};{dash}"><b>{c["net60"]:+.2f}</b><br><span>{int(c["toi"])}:{int(round(c["toi"] % 1 * 60)):02d} together</span></td>'
        body += f'<tr><td class="who">{" · ".join(x.split(" ", 1)[-1] for x in fu["players"])}</td>{cells}</tr>'
    return (f'<h2>Who plays with whom, 5 on 5</h2><table class="lines mx"><tr><th class="who">Forward line  /  Defense pair</th>{head}</tr>{body}</table>'
            f'<div style="font-size:13px;color:{MUTE};margin-top:8px;line-height:1.5">Each cell is xG for minus xG against per 60 minutes while that line and that pair were on the ice together. Dashed means under 10 minutes together.</div>')


def card(t, stats, lines, rk, rec):
    s = stats[t]; C = build.COLORS.get(t, ("#002868",))[0]; name = rec["name"]
    rows = ""
    for k, lab, kind, tip in ROWS:
        r = s[k]; rank = r["rank"]
        if k == "sos": rankt = f"{ordn(rank)} toughest"
        else: rankt = ordn(rank)
        good = rank <= 10 if k != "sos" else None
        col = (GOOD if rank <= 10 else BAD if rank >= 23 else INK) if k != "sos" else INK
        better = (r["l10"] < r["v"]) if k in LOWER else (r["l10"] > r["v"])
        flat = abs(r["l10"] - r["v"]) < (0.01 if kind == "pct" else 0.03)
        arrow = "→" if flat else ("▲" if better else "▼"); acol = MUTE if flat else (GOOD if better else BAD)
        if k == "sos": arrow, acol = "", MUTE
        rows += (f'<div class="row"><div class="lab">{lab}<div class="tip">{tip}</div></div><div class="val">{fmt(k, r["v"], kind)}</div>'
                 f'<div class="rk" style="color:{col}">{rankt}</div><div class="l10"><span style="color:{acol}">{arrow}</span> {fmt(k, r["l10"], kind)}'
                 f'<span class="l10s">last 10</span></div></div>')
    ln = lines.get(t, {}); g = ln.get("games", 0)
    ranked = sorted(((k, stats[t][k]["rank"]) for k in ("xgf", "xga", "ppf", "pka", "gsax", "fin")), key=lambda x: x[1])
    lab = {"xgf": "offense", "xga": "defense", "ppf": "power play", "pka": "penalty kill", "gsax": "goaltending", "fin": "finishing"}
    best, worst = ranked[0], ranked[-1]
    css = f"""<style>
    .hd{{display:flex;align-items:center;gap:20px;margin-top:6px}} .hd .nm{{font-weight:800;font-size:54px;letter-spacing:-.02em;line-height:1}}
    .hd .div{{margin-left:auto;text-align:right;font-weight:700;font-size:15px;letter-spacing:.12em;text-transform:uppercase;color:{MUTE};line-height:1.6}}
    .tiles{{display:flex;gap:14px;margin-top:18px}} .tile{{flex:1;border:2px solid {INK};padding:14px 18px}} .tile.c{{background:{C};border-color:{C};color:#fff}}
    .tile .k{{font-weight:800;font-size:13px;letter-spacing:.14em;text-transform:uppercase;opacity:.85}} .tile .v{{font-weight:800;font-size:46px;line-height:1.1;margin-top:4px}}
    .tile .s{{font-size:14px;font-weight:600;opacity:.85;margin-top:2px}}
    .sum{{margin-top:16px;font-size:21px;font-weight:600;line-height:1.35;padding:12px 0;border-top:3px solid {INK};border-bottom:1px solid {RULE}}}
    h2{{font-weight:800;font-size:17px;letter-spacing:.14em;text-transform:uppercase;margin:22px 0 6px}}
    .row{{display:flex;align-items:center;padding:9px 0;border-bottom:1px solid {RULE}}} .lab{{flex:1;font-weight:700;font-size:20px}} .tip{{font-size:13px;font-weight:500;color:{MUTE};margin-top:1px}}
    .val{{width:130px;text-align:right;font-weight:800;font-size:30px}} .rk{{width:190px;text-align:right;font-weight:800;font-size:20px}}
    .l10{{width:210px;text-align:right;font-weight:700;font-size:20px}} .l10s{{display:block;font-size:12px;font-weight:600;color:{MUTE};letter-spacing:.08em;text-transform:uppercase}}
    .colh{{display:flex;font-size:12px;font-weight:800;letter-spacing:.12em;text-transform:uppercase;color:{MUTE};padding-bottom:4px;border-bottom:2px solid {INK}}}
    .lines{{width:100%;border-collapse:collapse;margin-top:8px}} .lines th{{font-size:12px;font-weight:800;letter-spacing:.1em;text-transform:uppercase;color:{MUTE};text-align:right;padding:6px 10px;border-bottom:2px solid {INK}}}
    .lines td{{text-align:right;padding:9px 10px;border-bottom:1px solid {RULE};font-weight:700;font-size:20px}} .lines .who{{text-align:left}} .lines td.who{{font-weight:800}}
    .lines td.net{{font-weight:800;width:110px}} .mx td.m{{text-align:center;font-size:22px;font-weight:800;line-height:1.2}} .mx td.m span{{font-size:12px;font-weight:600;color:{MUTE}}} .mx th{{text-align:center}} .mx th.who{{text-align:left}} .mx td.none{{color:{MUTE};font-weight:600;font-size:15px}}
    </style>"""
    gp = s["gp"]
    html = (css +
        f'<div class="hd">{logo(t)}<div class="nm">{name}</div><div class="div">{"Eastern" if t in EAST else "Western"} Conference<br>{rec["division"]} Division</div></div>'
        f'<div class="tiles"><div class="tile c"><div class="k">Season record</div><div class="v">{rec["w"]}-{rec["l"]}-{rec["otl"]}</div><div class="s">{gp} games played · {rec["pts"]} points</div></div>'
        f'<div class="tile"><div class="k">Fine Print power rank</div><div class="v">{ordn(rk[t]) if t in rk else "-"} of 16</div><div class="s">in the East, six inputs, equal weight</div></div>'
        f'<div class="tile"><div class="k">Goal difference</div><div class="v">{s["gd"]["v"]*gp:+.0f}</div><div class="s">{ordn(s["gd"]["rank"])} in the NHL · last 10 {s["gd"]["l10"]:+.2f} a game</div></div></div>'
        f'<div class="sum">Highest rank: {lab[best[0]]} ({ordn(best[1])} in the NHL). Lowest rank: {lab[worst[0]]} ({ordn(worst[1])}).</div>'
        f'<h2>Team performance</h2><div class="colh"><div style="flex:1">Season to date</div><div style="width:130px;text-align:right">Number</div><div style="width:190px;text-align:right">League rank</div><div style="width:210px;text-align:right">Trend</div></div>{rows}'
        f'<h2>Lines and pairs, 5 on 5</h2>'
        + units(ln.get("F", []), "Forward lines", g, gp) + units(ln.get("D", []), "Defense pairs", g, gp) + matrix(ln) +
        f'<div style="font-size:13px;color:{MUTE};margin-top:8px;line-height:1.5">Time together counts only 5v5 shifts of the same three forwards (or two defensemen). Net is xG for minus xG against per 60 minutes. '
        f'Shift data covers {g} of {gp} games, so small samples describe what happened and do not rate the players.</div>')
    note = "Rank is among all 32 teams (1st is best; schedule strength 1st is toughest). Trend arrow compares the last 10 games with the season. xG: house model."
    return (CSS_BASE + brand.masthead_html("hockey") + html + f'<div class="foot"><div>{note}</div><div style="text-align:right;white-space:nowrap"><b>The Fine Print</b><br>Data: NHL. xG: house model</div></div></div></body></html>')


CSS_BASE = f"""<!doctype html><html><head><meta charset="utf-8"><style>*{{margin:0;padding:0;box-sizing:border-box}}
body{{background:{PAPER};font-family:Inter,sans-serif;color:{INK};-webkit-font-smoothing:antialiased;font-variant-numeric:tabular-nums}}
.card{{width:1200px;padding:36px 48px 26px}}
.foot{{display:flex;justify-content:space-between;gap:24px;border-top:2px solid {INK};margin-top:18px;padding-top:10px;font-size:14px;color:{MUTE};line-height:1.5}} .foot b{{color:{INK}}}
</style></head><body><div class="card">"""


async def shoot(pages, out):
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/opt/pw-browsers/chromium" if pathlib.Path("/opt/pw-browsers/chromium").is_file() else None)
        pg = await b.new_page(viewport={"width": 1200, "height": 800}, device_scale_factor=2)
        for name, html in pages.items():
            await pg.set_content(html); await pg.wait_for_timeout(300); await pg.locator(".card").screenshot(path=str(out / name))
        await b.close()


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("teams", nargs="+"); ap.add_argument("--out", required=True); a = ap.parse_args()
    stats = json.load(open(D / "team_stats.json")); lines = json.load(open(D / "lines.json")); rk, _ = power(stats)
    st = pd.read_csv(sorted((ROOT / "data").glob("standings_2026-*.csv"))[-1]).set_index("team")
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    asyncio.run(shoot({f"{t}.png": card(t, stats, lines, rk, st.loc[t]) for t in a.teams}, out))


if __name__ == "__main__":
    main()
