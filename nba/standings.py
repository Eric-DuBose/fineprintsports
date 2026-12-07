"""NBA standings summary graphic (Press Box house style, basketball lens masthead).

Usage:
  python3 nba/standings.py --csv nba/data/standings_2026-12-05.csv --through 2026-12-05
  python3 nba/standings.py --live            # ESPN standings JSON (needs network; not reachable from the cloud sandbox)

Standard NBA standings, no points system: W-L, PCT, GB from the conference leader, last 10, streak,
net points per game. Seeds 1-6 go straight to the playoffs, 7-10 are the play-in, 11-15 are out.
House stat ("the fine print"): Pythagorean expected wins from points for/against (exponent 14);
a team's record minus its expected wins shows who is winning more, or less, than its margin says.

Order within a conference: win %, then the source's order for exact ties (ESPN and NBA.com list ties
already broken by the NBA's tiebreak rules), so keep the snapshot in the order the source gives it.
"""
import argparse, csv, datetime as dt, html, json, pathlib, subprocess, sys, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
REPO = ROOT.parent
sys.path.insert(0, str(REPO))
from brand import masthead_html  # noqa: E402

SEASON_GAMES = 82
PYTHAG_EXP = 14
CONFS = ["East", "West"]

# Primary, secondary — used only to tint team names (no logos, per house rules).
COLORS = {
    "ATL": ("#C8102E", "#FDB927"), "BOS": ("#007A33", "#BA9653"), "BKN": ("#000000", "#707271"),
    "CHA": ("#1D1160", "#00788C"), "CHI": ("#CE1141", "#000000"), "CLE": ("#860038", "#041E42"),
    "DAL": ("#00538C", "#002B5E"), "DEN": ("#0E2240", "#FEC524"), "DET": ("#C8102E", "#1D42BA"),
    "GSW": ("#1D428A", "#FFC72C"), "HOU": ("#CE1141", "#000000"), "IND": ("#002D62", "#FDBB30"),
    "LAC": ("#C8102E", "#1D428A"), "LAL": ("#552583", "#FDB927"), "MEM": ("#5D76A9", "#12173F"),
    "MIA": ("#98002E", "#F9A01B"), "MIL": ("#00471B", "#EEE1C6"), "MIN": ("#0C2340", "#236192"),
    "NOP": ("#0C2340", "#C8102E"), "NYK": ("#006BB6", "#F58426"), "OKC": ("#007AC1", "#EF3B24"),
    "ORL": ("#0077C0", "#C4CED4"), "PHI": ("#006BB6", "#ED174C"), "PHX": ("#1D1160", "#E56020"),
    "POR": ("#E03A3E", "#000000"), "SAC": ("#5A2D81", "#63727A"), "SAS": ("#000000", "#C4CED4"),
    "TOR": ("#CE1141", "#000000"), "UTA": ("#002B5C", "#F9A01B"), "WAS": ("#002B5C", "#E31837"),
}
PAPER = "#F4EFE6"


# ---------- data ----------
def load_csv(path):
    rows = []
    for r in csv.DictReader(open(path)):
        r["w"], r["l"] = int(r["w"]), int(r["l"])
        r["ppg"], r["opp_ppg"] = float(r["ppg"]), float(r["opp_ppg"])
        rows.append(r)
    return rows


def load_live():
    """ESPN site API. Untested from the cloud sandbox (ESPN is blocked there); run from GitHub Actions or a laptop."""
    url = "https://site.api.espn.com/apis/v2/sports/basketball/nba/standings?level=2"
    with urllib.request.urlopen(url, timeout=20) as f:
        js = json.load(f)
    rows = []
    for child in js["children"]:
        conf = "East" if "East" in child["name"] else "West"
        entries = sorted(child["standings"]["entries"],
                         key=lambda e: next((s["value"] for s in e["stats"] if s["name"] == "playoffSeed"), 99))
        for e in entries:
            st = {}
            for s in e["stats"]:
                st[s.get("name") or s.get("type")] = s
                if s.get("type"):
                    st[s["type"]] = s
            dv = lambda *ks: next((st[k].get("displayValue") or st[k].get("summary") for k in ks if k in st), "")
            t = e["team"]
            rows.append(dict(
                team=t["abbreviation"], name=t.get("shortDisplayName") if t["location"].startswith("LA") or t["location"] == "Los Angeles" else t["location"],
                conf=conf, w=int(st["wins"]["value"]), l=int(st["losses"]["value"]),
                home=dv("home", "Home"), away=dv("road", "Road"), div_rec=dv("vsdiv", "vs. Div."), conf_rec=dv("vsconf", "vs. Conf."),
                ppg=float(st["avgPointsFor"]["value"]), opp_ppg=float(st["avgPointsAgainst"]["value"]),
                streak=dv("streak"), l10=dv("lasttengames", "Last Ten Games"),
            ))
    for r in rows:  # ESPN names: "LA Clippers" / "Los Angeles Lakers"
        if r["team"] == "LAL":
            r["name"] = "LA Lakers"
        if r["team"] == "LAC":
            r["name"] = "LA Clippers"
    return rows


def compute(rows):
    for t in rows:
        gp = t["w"] + t["l"]
        t["gp"], t["pct"] = gp, t["w"] / gp if gp else 0
        t["net"] = t["ppg"] - t["opp_ppg"]
        pf, pa = t["ppg"] ** PYTHAG_EXP, t["opp_ppg"] ** PYTHAG_EXP
        t["xw"] = gp * pf / (pf + pa) if gp else 0
        t["luck"] = t["w"] - t["xw"]
    confs = {}
    for c in CONFS:
        team = [t for t in rows if t["conf"] == c]  # snapshot order = official tiebreak order
        team.sort(key=lambda t: -t["pct"])            # stable: exact ties keep source order
        lead = team[0]
        for i, t in enumerate(team, 1):
            t["seed"] = i
            t["zone"] = "po" if i <= 6 else "pi" if i <= 10 else "out"
            gb = ((lead["w"] - t["w"]) + (t["l"] - lead["l"])) / 2
            t["gb"] = "–" if gb == 0 else (f"{gb:.1f}".rstrip("0").rstrip(".") if gb % 1 else f"{gb:.0f}")
        # gap to the lines (positioning, not verdicts)
        six = team[5]
        for t in team:
            ref = six if t["seed"] > 6 else None
            t["to6"] = ((ref["w"] - t["w"]) + (t["l"] - ref["l"])) / 2 if ref else None
        confs[c] = team
    return confs


def stage(avg_gp):
    """Scale the language with the calendar (Eric's rule: positioning early, stakes later)."""
    p = avg_gp / SEASON_GAMES
    if p < 0.30:
        return "Early positioning", "Seeds are where teams stand today, not where they'll finish."
    if p < 0.55:
        return "Taking shape", "The middle of the table is where the play-in is decided."
    if p < 0.80:
        return "The race tightens", "Every game against a neighbor in the table now counts double."
    return "Stretch run", "Seeds are close to final; watch the 6/7 and 10/11 lines."


# ---------- colour ----------
def _lum(hx):
    r, g, b = (int(hx[i:i + 2], 16) / 255 for i in (1, 3, 5))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _contrast(a, b=PAPER):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def team_ink(abbr, target=4.5):
    """Same rule as build.py: primary colour darkened in HSL until 4.5:1 on Paper; black primaries use secondary."""
    import colorsys
    prim, sec = COLORS.get(abbr, ("#1A1612", "#1A1612"))
    neutral = lambda hx: max(int(hx[i:i + 2], 16) for i in (1, 3, 5)) - min(int(hx[i:i + 2], 16) for i in (1, 3, 5)) < 24
    base = sec if neutral(prim) and not neutral(sec) else prim
    if neutral(base):
        return "#1A1612"
    r, g, b = (int(base[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    c = base
    while _contrast(c) < target and l > 0.05:
        l -= 0.02
        c = "#" + "".join(f"{round(v * 255):02X}" for v in colorsys.hls_to_rgb(h, l, s))
    return c


# ---------- render ----------
def fmt_pct(p):
    return f"{p:.3f}".lstrip("0") if p < 1 else "1.000"


def signed(x, nd=1):
    s = f"{x:+.{nd}f}"
    return s.replace("-", "−")


def row_html(t):
    streak = t["streak"]
    scls = "w" if streak.startswith("W") else "l"
    luck = round(t["luck"])
    lcls = "lk up" if luck >= 2 else "lk dn" if luck <= -2 else "lk"
    line = ""
    if t["seed"] == 6:
        line = " line6"
    elif t["seed"] == 10:
        line = " line10"
    return f"""
        <tr class="{t['zone']}{line}">
          <td class="rk">{t['seed']}</td>
          <td class="tm"><span class="city" style="color:{team_ink(t['team'])}">{html.escape(t['name'])}</span></td>
          <td class="rec">{t['w']}-{t['l']}</td>
          <td class="pct">{fmt_pct(t['pct'])}</td>
          <td class="num">{t['gb']}</td>
          <td class="num">{t['l10']}</td>
          <td class="stk {scls}">{streak}</td>
          <td class="net">{signed(t['net'])}</td>
          <td class="{lcls}">{signed(luck, 0) if luck else '0'}</td>
        </tr>"""


def panel(conf, teams):
    lead = teams[0]
    return f"""
    <section class="panel">
      <header class="ph">
        <div class="big">{conf}ern Conference</div>
        <div class="right">
          <div class="big lname" style="color:{team_ink(lead['team'])}">{html.escape(lead['name'])}</div>
          <div class="eyebrow">{lead['w']}-{lead['l']} <i>·</i> {fmt_pct(lead['pct'])} <i>·</i> {signed(lead['net'])} NET</div>
        </div>
      </header>
      <table>
        <thead><tr>
          <th>#</th><th class="tm">Team</th><th>W-L</th><th class="pct">PCT</th><th>GB</th>
          <th>L10</th><th>STRK</th><th>NET</th><th>±xW</th>
        </tr></thead>
        <tbody>{''.join(row_html(t) for t in teams)}</tbody>
      </table>
    </section>"""


def callouts(confs):
    allt = [t for ts in confs.values() for t in ts]
    nm = lambda t: f'<b style="color:{team_ink(t["team"])}">{html.escape(t["name"])}</b>'
    l10w = lambda t: int(t["l10"].split("-")[0])
    hot = sorted(allt, key=lambda t: (-l10w(t), -t["net"]))[:3]
    cold = sorted(allt, key=lambda t: (l10w(t), t["net"]))[:3]
    lucky = sorted(allt, key=lambda t: -t["luck"])[:2]
    unlucky = sorted(allt, key=lambda t: t["luck"])[:2]
    item = lambda t, s: f'<span class="mvr">{nm(t)}&nbsp;{s}</span>'
    form = (f'<div class="co"><div class="lbl up">HOT · LAST 10</div><div class="items">'
            + "".join(item(t, f"{t['l10']}") for t in hot) + "</div>"
            + '<div class="lbl dn">COLD · LAST 10</div><div class="items">'
            + "".join(item(t, f"{t['l10']}") for t in cold) + "</div></div>")
    fp = (f'<div class="co"><div class="lbl ink">THE FINE PRINT · RECORD VS MARGIN</div><div class="items">'
          + "".join(item(t, f"{t['w']}-{t['l']}, margin says {t['xw']:.0f}-{t['gp'] - t['xw']:.0f}") for t in unlucky)
          + '</div><div class="sub">Winning less than their margin says. Due a climb if the margin holds.</div><div class="items">'
          + "".join(item(t, f"{t['w']}-{t['l']}, margin says {t['xw']:.0f}-{t['gp'] - t['xw']:.0f}") for t in lucky)
          + '</div><div class="sub">Winning more than their margin says. Close games have gone their way.</div></div>')
    return form + fp


CSS = """
.card{padding:40px 44px 26px}
.top{padding-bottom:14px;margin-bottom:6px;align-items:flex-end}
h1{font-size:60px}
.stagebar{display:flex;align-items:center;gap:14px;margin:12px 0 14px;font:600 15px Inter;color:#3B342C}
.meter{flex:none;width:220px;height:10px;background:#1A161214;position:relative}
.meter i{position:absolute;inset:0 auto 0 0;background:#1A1612}
.stagebar b{font-family:Lora;font-style:italic;font-size:19px;color:var(--ink)}
.grid{gap:0 34px;flex:1;display:grid;grid-template-columns:1fr 1fr}
.panel{display:flex;flex-direction:column}
.ph{display:flex;justify-content:space-between;align-items:flex-end;padding:12px 2px 10px}
.ph .right{text-align:right}
.big{font-size:27px}
.eyebrow{font:800 12.5px Inter;letter-spacing:.12em;color:#3B342C;margin-top:4px}
.eyebrow i{font-style:normal;color:#6E655A}
table{flex:1}
th{font-size:11px;color:#4A4239;padding:7px 2px}
td{height:auto;font-size:17px;padding:0 3px;color:#1A1612}
td.rk{color:#3B342C;font-weight:700;width:34px;padding-left:8px}
th:first-child{padding-left:8px}
td.tm .city,.big{word-spacing:normal}
tr.out td{color:#3B342C}
tr.out td.rec,tr.out td.pct{color:#1A1612}
td.tm{padding-left:6px}
td.tm .city{font-size:18.5px}
tbody tr:first-child td.tm .city{font-style:italic}
td.rec{font-weight:700;color:#1A1612}
td.pct{font-weight:800;color:var(--ice);background:#1F3A5F14;font-size:17.5px}
th.pct{background:#1F3A5F14;color:var(--ice)}
td.num{color:#3B342C}
td.stk{font-weight:800;font-size:15px}
td.stk.w{color:#1E7A4C} td.stk.l{color:#B4361B}
td.net{color:#3B342C;font-size:16px}
td.lk{font-weight:700;color:#3B342C;font-size:16px}
td.lk.up,td.lk.dn{color:#1A1612;font-weight:800}
tr.pi td{background-color:#B4361B0D}
tr.pi td:first-child{box-shadow:inset 3px 0 0 #B4361B99}
tr.out td{background-color:#1A16120F}
tr.out td:first-child{box-shadow:inset 3px 0 0 #1A161299}
tr.line6 td{border-bottom:2.5px solid #1A1612}
tr.line10 td{border-bottom:2.5px dashed #1A1612}
.callouts{display:grid;grid-template-columns:1fr 1.35fr;gap:34px;margin-top:16px}
.co{border-top:1px solid var(--ink);padding-top:10px;display:flex;flex-direction:column;gap:5px}
.co .lbl{font:800 11.5px Inter;letter-spacing:.14em}
.lbl.up{color:#1E7A4C} .lbl.dn{color:#B4361B;margin-top:6px} .lbl.ink{color:#1A1612}
.items{display:flex;flex-wrap:wrap;gap:4px 16px;font:500 15px Inter;color:#3B342C}
.mvr b{font-family:Lora;font-style:italic;font-weight:700;font-size:16.5px}
.co .sub{font:italic 400 13.5px Lora;color:#3B342C;margin:-1px 0 5px}
footer{font-size:12.5px;color:#3B342C;margin-top:12px;line-height:1.6}
.k6,.k10{display:inline-block;width:22px;vertical-align:3px;margin-right:6px}
.k6{border-top:2.5px solid #1A1612} .k10{border-top:2.5px dashed #1A1612}
.kpi{display:inline-block;width:20px;height:12px;background:#B4361B1A;box-shadow:inset 3px 0 0 #B4361B99;margin:0 6px 0 2px;vertical-align:-1px}
.kout{display:inline-block;width:20px;height:12px;background:#1A161214;box-shadow:inset 3px 0 0 #1A161299;margin:0 6px 0 2px;vertical-align:-1px}
"""


def render(confs, through, out_png, source):
    base = (REPO / "templates" / "style.css").read_text() + (REPO / "templates" / "pressbox.css").read_text()
    allt = [t for ts in confs.values() for t in ts]
    avg_gp = sum(t["gp"] for t in allt) / len(allt)
    st_name, st_note = stage(avg_gp)
    thr = dt.date.fromisoformat(through)
    pub = thr + dt.timedelta(days=1)
    pct_done = avg_gp / SEASON_GAMES
    body = f"""<!doctype html><html><head><meta charset="utf-8"><style>{base}{CSS}</style></head><body>
    <div class="card theme-pressbox">{masthead_html("basketball")}
      <header class="top">
        <div>
          <div class="kicker">WHERE EVERY TEAM STANDS · 2026–27</div>
          <h1>NBA Standings</h1>
        </div>
        <div class="meta">
          <div class="date">{pub:%b} {pub.day}, {pub.year}</div>
          <div class="thr">Games through {thr:%b} {thr.day}</div>
        </div>
      </header>
      <div class="stagebar"><div class="meter"><i style="width:{pct_done*100:.0f}%"></i></div>
        <span>{pct_done*100:.0f}% of the season played</span><span>·</span><b>{st_name}.</b><span>{st_note}</span></div>
      <div class="grid">{''.join(panel(c, confs[c]) for c in CONFS)}</div>
      <div class="callouts">{callouts(confs)}</div>
      <footer style="display:flex;justify-content:space-between;align-items:flex-end;gap:20px">
        <div><span class="k6"></span>Top 6: playoff position today<span style="margin:0 8px">·</span><span class="kpi"></span>7–10: play-in position
          <span style="margin:0 8px">·</span><span class="kout"></span>11–15: outside today<br>
          <b>NET</b> points per game minus points allowed · <b>±xW</b> wins above (+) or below (−) what the margin predicts</div>
        <div style="text-align:right"><b>xW</b> Pythagorean wins, exponent {PYTHAG_EXP}<br>Data: {html.escape(source)}</div>
      </footer>
    </div></body></html>"""
    out_png.parent.mkdir(parents=True, exist_ok=True)
    html_path = out_png.with_suffix(".html")
    html_path.write_text(body)
    subprocess.run([
        "google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
        "--force-device-scale-factor=2", "--window-size=1200,1500",
        f"--screenshot={out_png}", html_path.as_uri(),
    ], check=True, capture_output=True)
    return html_path


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv")
    ap.add_argument("--through", help="last game date included (YYYY-MM-DD)")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--source", default="ESPN standings, cross-checked with Basketball-Reference")
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.live:
        rows = load_live()
        through = a.through or (dt.date.today() - dt.timedelta(days=1)).isoformat()
    else:
        rows, through = load_csv(a.csv), a.through
    assert sum(r["w"] for r in rows) == sum(r["l"] for r in rows), "league wins != losses"
    assert len(rows) == 30, f"expected 30 teams, got {len(rows)}"
    confs = compute(rows)
    out = pathlib.Path(a.out) if a.out else REPO / "out" / f"nba_standings_{dt.date.fromisoformat(through) + dt.timedelta(days=1)}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    json.dump(confs, open(out.with_suffix(".json"), "w"), indent=1, default=str)
    render(confs, through, out, a.source)
    print("wrote", out)
