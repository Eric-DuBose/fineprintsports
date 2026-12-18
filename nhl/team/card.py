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


FONT = ROOT / "assets/fonts/barlow"
def fontface():
    import base64
    return "".join(f'@font-face{{font-family:BC;font-weight:{w};src:url(data:font/ttf;base64,{base64.b64encode((FONT / f"BarlowCondensed-{n}.ttf").read_bytes()).decode()})}}'
                   for n, w in (("Medium", 500), ("SemiBold", 600), ("Bold", 700), ("ExtraBold", 800)))

BG, PANEL, DARK, SUBT = "#DCE4EB", "#EEF2F6", "#14181D", "#5B6670"
GROUPS = [("5v5 performance", [("xgf", "Offense"), ("xga", "Defense")]),
          ("Special teams", [("ppf", "Power play"), ("pka", "Penalty kill")]),
          ("Finishing and goaltending", [("fin", "Finishing"), ("gsax", "Goaltending")]),
          ("Schedule", [("sos", "Schedule strength")])]
FMT = {"_": ""}
FMT0 = {"xgf": "{:.2f}", "xga": "{:.2f}", "ppf": "{:.2f}", "pka": "{:.2f}", "fin": "{:+.2f}", "gsax": "{:+.2f}", "sos": "{:.3f}"}
class _F(dict):
    def __getitem__(self, k):
        f = FMT0[k]
        class S(str):
            def format(self, v): return f.format(0.0 if abs(v) < 0.005 else v)
        return S(f)
FMT = _F()
SUM = {"xgf": "5v5 offense", "xga": "5v5 defense", "ppf": "the power play", "pka": "the penalty kill", "fin": "finishing", "gsax": "goaltending"}


def ladder(k, t, stats, C):
    """Rank ladder: 32 slots, best on the right. Filled marker = season rank, ring = rank over the last 10 games."""
    r = stats[t][k]["rank"]; vals10 = {x: stats[x][k]["l10"] for x in stats}
    r10 = 1 + sum(1 for x, v in vals10.items() if (v < vals10[t] if k in LOWER else v > vals10[t]))
    if k == "sos": r10 = 1 + sum(1 for x, v in vals10.items() if v > vals10[t])
    W, x0, x1 = 500, 14, 486; X = lambda rk: x1 - (rk - 1) / 31 * (x1 - x0)
    el = [f'<rect x="{X(8.5):.1f}" y="6" width="{x1 - X(8.5) + 6:.1f}" height="24" rx="5" fill="{GOOD}" fill-opacity=".12"/>',
          f'<rect x="{x0 - 6}" y="6" width="{X(24.5) - x0 + 6:.1f}" height="24" rx="5" fill="{BAD}" fill-opacity=".10"/>']
    el += [f'<line x1="{X(q):.1f}" x2="{X(q):.1f}" y1="{12 if q % 8 else 9}" y2="{24 if q % 8 else 27}" stroke="#9AA6B1" stroke-width="{2 if q in (1, 16, 32) else 1.2}"/>' for q in range(1, 33)]
    if r10 != r:
        a, b = X(r), X(r10); d = 1 if b > a else -1
        el.append(f'<line x1="{a + d * 13:.1f}" x2="{b - d * 11:.1f}" y1="18" y2="18" stroke="{DARK}" stroke-width="2.5" stroke-dasharray="4 3"/>')
    el.append(f'<circle cx="{X(r10):.1f}" cy="18" r="9" fill="{PANEL}" stroke="{DARK}" stroke-width="2.5"/>')
    el.append(f'<circle cx="{X(r):.1f}" cy="18" r="13" fill="{C}" stroke="{PANEL}" stroke-width="2"/>'
              f'<text x="{X(r):.1f}" y="24" text-anchor="middle" font-size="16" font-weight="800" fill="#fff">{r}</text>')
    return f'<svg width="{W}" height="36">{"".join(el)}</svg>', r10


def tide(games, C):
    """Season tide: running 5v5 xG difference (the chances) vs running goal difference (the scoreboard), game by game,
    with a result chip per game underneath. The shaded gap is finishing plus goaltending."""
    import itertools
    n = len(games); W, H = 1000, 430; L, R, T, B = 56, 140, 30, 120
    cx = list(itertools.accumulate(g["net"] for g in games)); cg = list(itertools.accumulate(g["g5"] for g in games))
    lo, hi = min(0, *cx, *cg), max(0, *cx, *cg); pad = (hi - lo) * 0.08 + 1; lo -= pad; hi += pad
    X = lambda i: L + i * (W - L - R) / max(n - 1, 1); Y = lambda v: T + (hi - v) / (hi - lo) * (H - T - B)
    el = []
    step = 10 if hi - lo > 40 else 5
    for v in range(int(lo // step) * step, int(hi) + 1, step):
        if lo <= v <= hi:
            el.append(f'<line x1="{L}" x2="{W - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{"#5B6670" if v == 0 else "#C9D2DA"}" stroke-width="{1.6 if v == 0 else 1}"/>'
                      f'<text x="{L - 10}" y="{Y(v) + 6:.1f}" text-anchor="end" font-size="17" font-weight="600" fill="{SUBT}">{v:+d}</text>')
    poly = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(cg)) + " " + " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in reversed(list(enumerate(cx))))
    el.append(f'<polygon points="{poly}" fill="{C}" fill-opacity=".13"/>')
    el.append(f'<polyline points="{" ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(cx))}" fill="none" stroke="{SUBT}" stroke-width="3" stroke-dasharray="7 5"/>')
    el.append(f'<polyline points="{" ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(cg))}" fill="none" stroke="{C}" stroke-width="4"/>')
    el.append(f'<circle cx="{X(n - 1):.1f}" cy="{Y(cg[-1]):.1f}" r="6" fill="{C}"/><circle cx="{X(n - 1):.1f}" cy="{Y(cx[-1]):.1f}" r="5" fill="{SUBT}"/>')
    yA, yB = Y(cg[-1]), Y(cx[-1])
    if abs(yA - yB) < 44: m = (yA + yB) / 2; yA, yB = (m - 22, m + 22) if cg[-1] >= cx[-1] else (m + 22, m - 22)
    el.append(f'<text x="{X(n - 1) + 14:.1f}" y="{yA + 7:.1f}" font-size="21" font-weight="800" fill="{C}">Goals {cg[-1]:+d}</text>')
    el.append(f'<text x="{X(n - 1) + 14:.1f}" y="{yB + 7:.1f}" font-size="21" font-weight="800" fill="{SUBT}">Chances {cx[-1]:+.1f}</text>')
    cy = H - B + 34; cw = min(26, (W - L - R) / n - 3)
    for i, g in enumerate(games):
        col = {"W": GOOD, "L": BAD, "OTL": "#C08A2B"}[g["res"]]
        el.append(f'<rect x="{X(i) - cw / 2:.1f}" y="{cy}" width="{cw:.1f}" height="26" rx="4" fill="{col}"/>'
                  f'<text x="{X(i):.1f}" y="{cy + 19}" text-anchor="middle" font-size="14" font-weight="800" fill="#fff">{"OT" if g["res"] == "OTL" else g["res"]}</text>')
        if i % 2 == 0 or n <= 20:
            el.append(f'<text x="{X(i):.1f}" y="{cy + 50}" text-anchor="middle" font-size="13" font-weight="700" fill="{SUBT}">{g["opp"]}</text>')
    months = {}
    for i, g in enumerate(games): months.setdefault(g["date"][:7], i)
    for m, i in months.items():
        el.append(f'<text x="{X(i):.1f}" y="{cy + 74}" font-size="15" font-weight="800" fill="{DARK}">{pd.Timestamp(m + "-01").strftime("%B").upper()}</text>')
    return f'<svg width="{W}" height="{H}">{"".join(el)}</svg>'


def card(t, stats, lines, rk, rec):
    s = stats[t]; C = build.COLORS.get(t, ("#002868",))[0]; city = rec["name"]; gp = s["gp"]
    nick = NICK.get(t, "")
    good = [k for k in ("xgf", "xga", "ppf", "pka", "fin", "gsax") if s[k]["rank"] <= 8]
    bad = [k for k in ("xgf", "xga", "ppf", "pka", "fin", "gsax") if s[k]["rank"] >= 22]
    good = sorted(good, key=lambda k: s[k]["rank"])[:2]; bad = sorted(bad, key=lambda k: -s[k]["rank"])[:1]
    if good and bad: summ = f"{city} is strong at {' and '.join(SUM[k] for k in good)}, but {SUM[bad[0]]} lags."
    elif good: summ = f"{city} is strong at {' and '.join(SUM[k] for k in good)}, with no glaring weakness."
    elif bad: summ = f"{city} has no top-eight strength, and {SUM[bad[0]]} lags."
    else: summ = f"{city} is middle of the pack nearly everywhere."
    rows = ""
    for gname, items in GROUPS:
        rows += f'<div class="grp">{gname}</div>'
        for k, lab in items:
            r = s[k]; rkk = r["rank"]; col = GOOD if rkk <= 8 else (BAD if rkk >= 25 else DARK)
            rkt = f"{ordn(rkk)}" if k != "sos" else f"{ordn(rkk)}<span style=\"font-size:15px;font-weight:600\"> hardest</span>"
            if k == "sos": col = DARK
            better = (r["l10"] < r["v"]) if k in LOWER else (r["l10"] > r["v"]); flat = abs(r["l10"] - r["v"]) < (0.005 if k == "sos" else 0.03)
            ar, ac = ("→", SUBT) if flat else (("▲", GOOD) if better else ("▼", BAD))
            lad, r10 = ladder(k, t, stats, C)
            rows += (f'<div class="pr"><div class="pl">{lab}</div><div class="ps">{lad}</div><div class="pv">{FMT[k].format(r["v"])}</div>'
                     f'<div class="pk" style="color:{col}">{rkt}</div><div class="pt"><span style="color:{ac}">{ar}</span> {FMT[k].format(r["l10"])}<span class="r10">{ordn(r10)} last 10</span></div></div>')
    ln = lines.get(t, {})
    def unit_rows(us):
        out = ""
        for u in us:
            net = u["xgf60"] - u["xga60"]; nm = " · ".join(x.split(" ", 1)[-1] for x in u["players"])
            out += (f'<tr><td class="who">{nm}</td><td>{int(u["toi"])}:{int(round(u["toi"] % 1 * 60)):02d}</td><td>{u["xgf60"]:.2f}</td><td>{u["xga60"]:.2f}</td>'
                    f'<td class="net" style="{tint(net)}">{net:+.2f}</td></tr>')
        return out
    lt = (f'<table class="ut"><tr><th class="who">Forward lines</th><th>TOI</th><th>xGF/60</th><th>xGA/60</th><th>Net</th></tr>{unit_rows(ln.get("F", []))}'
          f'<tr><th class="who">Defense pairs</th><th>TOI</th><th>xGF/60</th><th>xGA/60</th><th>Net</th></tr>{unit_rows(ln.get("D", []))}</table>')
    mx = ""
    if ln.get("matrix"):
        head = "".join(f'<th>{" · ".join(x.split(" ", 1)[-1] for x in u["players"])}</th>' for u in ln["D"])
        body = ""
        for fu, row in zip(ln["F"], ln["matrix"]):
            cells = ""
            for c in row:
                if c["net60"] is None or c["toi"] < 5:
                    cells += f'<td><div class="cell none"><span>{int(c["toi"])}:{int(round(c["toi"] % 1 * 60)):02d} TOI</span>too little time</div></td>'
                else:
                    dash = " dash" if c["toi"] < 10 else ""
                    cells += (f'<td><div class="cell{dash}" style="{tint(c["net60"] * min(1, c["toi"] / 15))}"><span>{int(c["toi"])}:{int(round(c["toi"] % 1 * 60)):02d} TOI</span>'
                              f'<b>{c["net60"]:+.2f}</b><span>{c["xgf"]:.2f} - {c["xga"]:.2f}</span></div></td>')
            body += f'<tr><td class="who">{" · ".join(x.split(" ", 1)[-1] for x in fu["players"])}</td>{cells}</tr>'
        mx = (f'<div class="panel"><div class="ph"><h2>Lines with pairs</h2><div class="pnote">5v5 xG for minus against per 60 · time together</div></div>'
              f'<table class="mx"><tr><th class="who"></th>{head}</tr>{body}</table>'
              f'<div class="fine">Cells: time together, net xG per 60, then xG for - against. Dashed = under 10 minutes, color faded below 15. Under 5 minutes is left blank. Shift data covers {ln.get("games", 0)} of {gp} games: a description, not a player rating.</div></div>')
    g = s["games"]; d0, d1 = g[0]["date"], g[-1]["date"]
    fmtd = lambda x: pd.Timestamp(x).strftime("%b %-d")
    css = f"""<style>{fontface()}
    *{{margin:0;padding:0;box-sizing:border-box}} body{{background:{BG};font-family:BC,sans-serif;color:{DARK};font-variant-numeric:tabular-nums}}
    .card{{width:1100px;padding:28px 30px 22px;background:{BG}}}
    .mast{{display:flex;justify-content:space-between;align-items:flex-end;font-weight:700;font-size:17px;letter-spacing:.12em;text-transform:uppercase;color:{SUBT};padding-bottom:10px;border-bottom:2px solid {DARK};margin-bottom:16px}}
    .mast b{{color:{DARK};font-weight:800;font-size:24px;letter-spacing:.02em;text-transform:none}}
    .hd{{display:flex;align-items:center;gap:18px}} .city{{font-weight:700;font-size:22px;letter-spacing:.12em;text-transform:uppercase;color:{SUBT}}}
    .nick{{font-weight:800;font-size:64px;line-height:.95;text-transform:none}} .conf{{margin-left:auto;text-align:right;font-weight:700;font-size:19px;letter-spacing:.1em;text-transform:uppercase;color:{SUBT};line-height:1.45}}
    .tiles{{display:flex;gap:14px;margin-top:18px}} .tile{{flex:1;border-radius:10px;padding:16px 10px;text-align:center;color:#fff;background:{DARK}}} .tile.c{{background:{C}}}
    .tile .k{{font-weight:700;font-size:18px;letter-spacing:.1em;text-transform:uppercase;opacity:.85}} .tile .v{{font-weight:800;font-size:64px;line-height:1.05}} .tile .s{{font-weight:600;font-size:17px;letter-spacing:.08em;text-transform:uppercase;opacity:.8}}
    .sstrip{{display:flex;margin:16px 0 14px}} .sstrip div{{flex:1;text-align:center;border-right:1px solid #B9C3CC}} .sstrip div:last-child{{border:0}}
    .sstrip b{{display:block;font-weight:800;font-size:46px;line-height:1.05}} .sstrip span{{font-weight:700;font-size:16px;letter-spacing:.1em;text-transform:uppercase;color:{SUBT}}} .sstrip em{{font-style:normal}}
    .sum{{background:#C9D5DF;border-radius:8px;padding:12px 18px;font-weight:600;font-size:25px}}
    .panel{{background:{PANEL};border-radius:12px;padding:16px 18px 14px;margin-top:14px}} .ph{{display:flex;justify-content:space-between;align-items:baseline}}
    h2{{font-weight:800;font-size:32px;text-transform:uppercase;letter-spacing:.01em}} .pnote{{font-weight:700;font-size:16px;letter-spacing:.08em;text-transform:uppercase;color:{SUBT}}}
    .grp{{font-weight:700;font-size:15px;letter-spacing:.12em;text-transform:uppercase;color:{SUBT};margin-top:10px;padding-top:6px;border-top:1px solid #C9D2DA}} .grp:first-of-type{{border:0}}
    .colh{{display:flex;font-weight:700;font-size:14px;letter-spacing:.1em;text-transform:uppercase;color:{SUBT};margin-top:4px}}
    .pr{{display:flex;align-items:center;height:38px}} .pl{{width:220px;font-weight:600;font-size:25px}} .ps{{width:500px}}
    .pv{{width:110px;text-align:right;font-weight:600;font-size:24px;color:#3A444D}} .pk{{width:120px;white-space:nowrap;text-align:right;font-weight:800;font-size:27px}} .pt{{width:110px;text-align:right;font-weight:700;font-size:20px;color:#3A444D}} .r10{{display:block;font-size:13px;font-weight:600;color:{SUBT};letter-spacing:.04em}} .pr{{height:52px !important}} .leg{{display:flex;gap:28px;font-weight:700;font-size:18px;color:{SUBT};margin:6px 0 4px}} .leg i{{display:inline-block;width:14px;height:14px;border-radius:3px;margin:0 5px 0 10px;vertical-align:-1px}}
    .ut{{width:100%;border-collapse:collapse;margin-top:6px}} .ut th{{font-weight:700;font-size:15px;letter-spacing:.1em;text-transform:uppercase;color:{SUBT};text-align:right;padding:10px 10px 4px}}
    .ut td{{text-align:right;padding:6px 10px;font-weight:600;font-size:23px;border-bottom:1px solid #D3DAE1}} .ut .who{{text-align:left}} .ut td.who{{font-weight:700}} .ut td.net{{font-weight:800;border-radius:4px}}
    .mx{{width:100%;border-collapse:separate;border-spacing:8px 8px;margin-top:4px}} .mx th{{font-weight:800;font-size:20px;text-align:center}} .mx td.who{{font-weight:700;font-size:22px;width:270px}}
    .cell{{border-radius:8px;text-align:center;padding:6px 4px;line-height:1.15}} .cell b{{display:block;font-weight:800;font-size:34px}} .cell span{{display:block;font-weight:600;font-size:15px;color:#3A444D}}
    .cell.dash{{outline:2px dashed #7B8794;outline-offset:-2px}} .cell.none{{border:1px solid #C9D2DA;color:{SUBT};font-size:19px;font-weight:600;padding:20px 0}}
    .fine{{font-weight:500;font-size:15px;color:{SUBT};margin-top:6px;line-height:1.35}}
    .foot{{margin-top:14px;padding-top:10px;border-top:1px solid #B9C3CC;font-weight:500;font-size:16px;color:{SUBT};line-height:1.4;display:flex;justify-content:space-between;gap:20px}} .foot b{{color:{DARK}}}
    svg text{{font-family:BC,sans-serif}}
    </style>"""
    pace = round(s["ptsp"]["v"] * 164)
    top = lambda sub: (f'<!doctype html><html><head><meta charset="utf-8">{css}</head><body><div class="card">'
        f'<div class="mast"><b>The Fine Print</b><span>{sub} · through {fmtd(d1)}</span></div>'
        f'<div class="hd">{logo(t, 96)}<div><div class="city">{city}</div><div class="nick">{nick}</div></div><div class="conf">{"Eastern" if t in EAST else "Western"} Conference<br>{rec["division"]} Division</div></div>')
    foot = lambda note: (f'<div class="foot"><div>{note}</div><div style="text-align:right;white-space:nowrap"><b>The Fine Print</b><br>Data: NHL · xG: house model</div></div></div></body></html>')
    main = (top("Team recap · season to date") +
        f'<div class="tiles"><div class="tile c"><div class="k">Season record</div><div class="v">{rec["w"]}-{rec["l"]}-{rec["otl"]}</div><div class="s">{gp} games played</div></div>'
        f'<div class="tile"><div class="k">Fine Print power rank</div><div class="v">{ordn(rk[t]) if t in rk else "-"}</div><div class="s">of 16 in the East</div></div>'
        f'<div class="tile"><div class="k">Points pace</div><div class="v">{pace}</div><div class="s">over 82 games at this rate</div></div></div>'
        f'<div class="sstrip"><div><b>{rec["pts"]}</b><span>Points</span></div>'
        f'<div><b>{fmt("ptsp", s["ptsp"]["v"], "pct")}</b><span>Points % · <em style="color:{GOOD if s["ptsp"]["rank"] <= 8 else (BAD if s["ptsp"]["rank"] >= 25 else DARK)}">{ordn(s["ptsp"]["rank"])}</em></span></div>'
        f'<div><b>{s["gd"]["v"] * gp:+.0f}</b><span>Goal difference · <em style="color:{GOOD if s["gd"]["rank"] <= 8 else (BAD if s["gd"]["rank"] >= 25 else DARK)}">{ordn(s["gd"]["rank"])}</em></span></div>'
        f'<div><b>{s["xgshare"]["v"]:.1%}</b><span>5v5 xG share · <em style="color:{GOOD if s["xgshare"]["rank"] <= 8 else (BAD if s["xgshare"]["rank"] >= 25 else DARK)}">{ordn(s["xgshare"]["rank"])}</em></span></div></div>'
        f'<div class="sum">{summ}</div>'
        f'<div class="panel"><div class="ph"><h2>Team performance</h2><div class="colh" style="margin:0"><div style="width:110px;text-align:right">Value</div><div style="width:120px;text-align:right">Rank</div><div style="width:100px;text-align:right">Last 10</div></div></div>'
        f'<div class="colh"><div style="width:220px"></div><div style="width:500px;display:flex;justify-content:space-between;padding:0 8px"><span>◀ 32nd</span><span style="text-transform:none;letter-spacing:.02em">League rank · ● season · ○ last 10 games · shaded: top 8 and bottom 8</span><span>1st ▶</span></div></div>{rows}</div>'
        + foot("Offense xGF per game · Defense xGA per game · Power play xGF, penalty kill xGA per game · Finishing = goals minus xG · Goaltending = xGA minus GA (saved above expected) · "
               "Schedule = opponents' points %, 1st = hardest. Ranks among 32 teams. Last 10 = the same stat over the last 10 games, and its rank among the 32 teams' last 10."))
    xs, gs = sum(x["net"] for x in g), sum(x["g5"] for x in g); gap = gs - xs
    tide_line = (f"{city} is {gs:+d} in 5-on-5 goals and {xs:+.1f} in 5-on-5 chances (expected goals). "
                 + ("The scoreboard is running ahead of the chances: finishing and goaltending are covering the difference." if gap > 6 else
                    "The scoreboard is running behind the chances: the results have been tougher than the play." if gap < -6 else
                    "The scoreboard and the chances tell the same story."))
    tide_pg = (top("Season tide · every game") + f'<div class="sum" style="margin-top:16px">{tide_line}</div>'
        f'<div class="panel"><div class="ph"><h2>The season tide</h2><div class="pnote">running totals · {fmtd(d0)} to {fmtd(d1)}</div></div>'
        f'<div class="leg"><span style="color:{C}">━━ Goal difference, 5v5</span><span>╍╍ Chance difference, 5v5 xG</span><span><i style="background:{GOOD}"></i>Win <i style="background:{BAD}"></i>Loss <i style="background:#C08A2B"></i>OT loss</span></div>{tide(g, C)}</div>'
        + foot("Running totals add each game to the one before. Both lines are 5-on-5, empty nets left out: goals for minus against, and expected goals for minus against. The shaded gap between them is finishing plus goaltending."))
    lines_pg = (top("Lines and pairs · 5 on 5") + f'<div class="panel"><div class="ph"><h2>Lines and pairs</h2><div class="pnote">5v5 · per 60 minutes together</div></div>{lt}</div>' + mx
        + foot(f"Shift data covers {ln.get('games', 0)} of {gp} games. Time together counts only 5v5 shifts of the same three forwards (or two defensemen). Small samples describe what happened, not a player rating."))
    return {"card": main, "tide": tide_pg, "lines": lines_pg}


NICK = {"ANA": "Ducks", "BOS": "Bruins", "BUF": "Sabres", "CAR": "Hurricanes", "CBJ": "Blue Jackets", "CGY": "Flames", "CHI": "Blackhawks", "COL": "Avalanche",
        "DAL": "Stars", "DET": "Red Wings", "EDM": "Oilers", "FLA": "Panthers", "LAK": "Kings", "MIN": "Wild", "MTL": "Canadiens", "NJD": "Devils", "NSH": "Predators",
        "NYI": "Islanders", "NYR": "Rangers", "OTT": "Senators", "PHI": "Flyers", "PIT": "Penguins", "SEA": "Kraken", "SJS": "Sharks", "STL": "Blues", "TBL": "Lightning",
        "TOR": "Maple Leafs", "UTA": "Mammoth", "VAN": "Canucks", "VGK": "Golden Knights", "WPG": "Jets", "WSH": "Capitals"}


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
    pages = {}
    for t in a.teams:
        for k, h in card(t, stats, lines, rk, st.loc[t]).items(): pages[f"{t}_{k}.png"] = h
    asyncio.run(shoot(pages, out))


if __name__ == "__main__":
    main()
