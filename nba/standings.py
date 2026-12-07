"""NBA standings summary graphic (Press Box house style, basketball lens masthead).

Usage:
  python3 nba/standings.py --csv nba/data/standings_2026-12-06.csv --through 2026-12-06
  (nba/refresh.py writes that CSV each morning from ESPN; see nba/RUNBOOK.md)

Standard NBA standings, no points system. Seeds 1-6 are playoff position, 7-10 play-in, 11-15 outside.
House stats (nba/model.py): ±xW (record vs Pythagorean expected wins) and PROJ (projected final wins).
Order within a conference: win %, then the snapshot's order for exact ties (ESPN lists ties already
broken by the NBA's tiebreak rules), so keep the snapshot in the order the source gives it.
"""
import argparse, csv, datetime as dt, html, json, pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent
REPO = ROOT.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(ROOT))
from brand import masthead_html  # noqa: E402
from teams import team_ink  # noqa: E402
from model import add_model_fields, SEASON_GAMES  # noqa: E402

CONFS = ["East", "West"]


def load_csv(path):
    rows = []
    for r in csv.DictReader(open(path)):
        r["w"], r["l"] = int(r["w"]), int(r["l"])
        r["ppg"], r["opp_ppg"] = float(r["ppg"]), float(r["opp_ppg"])
        rows.append(add_model_fields(r))
    return rows


def gb_str(gb):
    return "–" if gb == 0 else (f"{gb:.1f}".rstrip("0").rstrip(".") if gb % 1 else f"{gb:.0f}")


def compute(rows):
    confs = {}
    for c in CONFS:
        team = [t for t in rows if t["conf"] == c]
        team.sort(key=lambda t: -t["pct"])  # stable: exact ties keep source order
        lead = team[0]
        for i, t in enumerate(team, 1):
            t["seed"] = i
            t["zone"] = "po" if i <= 6 else "pi" if i <= 10 else "out"
            t["gb"] = gb_str(((lead["w"] - t["w"]) + (t["l"] - lead["l"])) / 2)
        confs[c] = team
    return confs


def stage(avg_gp):
    """Scale the language with the calendar (Eric's rule: positioning, not verdicts, early on)."""
    p = avg_gp / SEASON_GAMES
    if p < 0.30:
        return "Early positioning", "Seeds are where teams stand today, not where they'll finish."
    if p < 0.55:
        return "Taking shape", "The middle of the table is where the play-in is decided."
    if p < 0.80:
        return "The race tightens", "Every game against a neighbor in the table now counts double."
    return "Stretch run", "Seeds are close to final; watch the 6/7 and 10/11 lines."


# ---------- render ----------
def fmt_pct(p):
    return f"{p:.3f}".lstrip("0") if p < 1 else "1.000"


def signed(x, nd=1):
    return f"{x:+.{nd}f}".replace("-", "−")


def row_html(t):
    scls = "w" if t["streak"].startswith("W") else "l"
    luck = round(t["luck"])
    line = " line6" if t["seed"] == 6 else " line10" if t["seed"] == 10 else ""
    dcls = "pos" if t["diff"] > 0 else "neg" if t["diff"] < 0 else ""
    return f"""
        <tr class="{t['zone']}{line}">
          <td class="rk">{t['seed']}</td>
          <td class="tm"><span class="city" style="color:{team_ink(t['team'])}">{html.escape(t['name'])}</span></td>
          <td class="rec">{t['w']}-{t['l']}</td>
          <td class="pct">{fmt_pct(t['pct'])}</td>
          <td class="num">{t['gb']}</td>
          <td class="num">{t['ppg']:.1f}</td>
          <td class="num">{t['opp_ppg']:.1f}</td>
          <td class="dif {dcls}">{signed(t['diff'])}</td>
          <td class="num">{t['l10']}</td>
          <td class="stk {scls}">{t['streak']}</td>
          <td class="lk{' hi' if abs(luck) >= 2 else ''}">{signed(luck, 0) if luck else '0'}</td>
          <td class="prj">{t['proj']:.0f}</td>
        </tr>"""


def panel(conf, teams):
    lead = teams[0]
    return f"""
    <section class="panel">
      <header class="ph">
        <div class="big">{conf}ern Conference</div>
        <div class="right">
          <div class="big lname" style="color:{team_ink(lead['team'])}">{html.escape(lead['name'])}</div>
          <div class="eyebrow">{lead['w']}-{lead['l']} <i>·</i> {signed(lead['diff'])} DIFF <i>·</i> on pace for {lead['proj']:.0f} wins</div>
        </div>
      </header>
      <table>
        <thead><tr>
          <th>#</th><th class="tm">Team</th><th>W-L</th><th class="pct">PCT</th><th>GB</th>
          <th>PPG</th><th>OPP</th><th>DIFF</th><th>L10</th><th>STRK</th><th class="fp">±xW</th><th class="fp">PROJ</th>
        </tr></thead>
        <tbody>{''.join(row_html(t) for t in teams)}</tbody>
      </table>
    </section>"""


def callouts(confs):
    allt = [t for ts in confs.values() for t in ts]
    nm = lambda t: f'<b style="color:{team_ink(t["team"])}">{html.escape(t["name"])}</b>'
    l10w = lambda t: int(t["l10"].split("-")[0])
    hot = sorted(allt, key=lambda t: (-l10w(t), -t["diff"]))[:3]
    cold = sorted(allt, key=lambda t: (l10w(t), t["diff"]))[:3]
    lucky = sorted(allt, key=lambda t: -t["luck"])[:2]
    unlucky = sorted(allt, key=lambda t: t["luck"])[:2]
    item = lambda t, s: f'<span class="mvr">{nm(t)}&nbsp;{s}</span>'
    says = lambda t: f"{t['w']}-{t['l']}, margin says {t['xw']:.0f}-{t['gp'] - round(t['xw'])}"
    form = ('<div class="co"><div class="lbl up">HOT · LAST 10</div><div class="items">'
            + "".join(item(t, t["l10"]) for t in hot) + "</div>"
            + '<div class="lbl dn">COLD · LAST 10</div><div class="items">'
            + "".join(item(t, t["l10"]) for t in cold) + "</div></div>")
    fp = ('<div class="co"><div class="lbl ink">THE FINE PRINT · RECORD VS MARGIN</div><div class="items">'
          + "".join(item(t, says(t)) for t in unlucky)
          + '</div><div class="sub">Winning less than their margin says. Due a climb if the margin holds.</div><div class="items">'
          + "".join(item(t, says(t)) for t in lucky)
          + '</div><div class="sub">Winning more than their margin says. Close games have gone their way.</div></div>')
    return form + fp


CSS = """
.card{padding:40px 40px 24px}
.top{padding-bottom:14px;margin-bottom:6px;align-items:flex-end}
h1{font-size:62px;margin-top:0}
.stagebar{display:flex;align-items:center;gap:14px;margin:12px 0 14px;font:600 15px Inter;color:#3B342C}
.meter{flex:none;width:220px;height:10px;background:#1A161214;position:relative}
.meter i{position:absolute;inset:0 auto 0 0;background:#1A1612}
.stagebar b{font-family:Lora;font-style:italic;font-size:19px;color:var(--ink)}
.grid{gap:0 26px;flex:1;display:grid;grid-template-columns:1fr 1fr}
.panel{display:flex;flex-direction:column}
.ph{display:flex;justify-content:space-between;align-items:flex-end;padding:12px 2px 10px}
.ph .right{text-align:right}
.big{font-size:26px}
td.tm .city,.big{word-spacing:normal}
.eyebrow{font:800 11.5px Inter;letter-spacing:.1em;color:#3B342C;margin-top:4px;text-transform:uppercase}
.eyebrow i{font-style:normal;color:#6E655A}
table{flex:1}
th{font-size:10px;color:#3B342C;padding:7px 1px;letter-spacing:.04em}
th:first-child{padding-left:6px}
th.fp{color:var(--gold)}
td{height:auto;font-size:14.5px;padding:0 2px;color:#1A1612}
td.rk{color:#3B342C;font-weight:700;width:26px;padding-left:6px}
td.tm{padding-left:4px}
td.tm .city{font-size:16.5px}
tbody tr:first-child td.tm .city{font-style:italic}
td.rec{font-weight:700;color:#1A1612;font-size:15.5px}
td.pct{font-weight:800;color:var(--ice);background:#1F3A5F14;font-size:15px}
th.pct{background:#1F3A5F14;color:var(--ice)}
td.num{color:#3B342C}
td.dif{font-weight:700}
td.dif.pos{color:#1E7A4C} td.dif.neg{color:#B4361B}
td.stk{font-weight:800;font-size:13.5px}
td.stk.w{color:#1E7A4C} td.stk.l{color:#B4361B}
td.lk{font-weight:600;color:#3B342C}
td.lk.hi{font-weight:800;color:#1A1612}
td.prj{font-weight:800;color:var(--gold);font-size:15.5px}
tr.pi td{background-color:#D4A02A26}
tr.pi td:first-child{box-shadow:inset 4px 0 0 #A87A12}
tr.out td{background-color:#1A161212;color:#3B342C}
tr.out td:first-child{box-shadow:inset 4px 0 0 #1A161299}
tr.out td.rec,tr.out td.pct{color:#1A1612}
tr.line6 td{border-bottom:2.5px solid #1A1612}
tr.line10 td{border-bottom:2.5px dashed #1A1612}
.callouts{display:grid;grid-template-columns:1fr 1.35fr;gap:30px;margin-top:16px}
.co{border-top:1px solid var(--ink);padding-top:10px;display:flex;flex-direction:column;gap:5px}
.co .lbl{font:800 11.5px Inter;letter-spacing:.14em}
.lbl.up{color:#1E7A4C} .lbl.dn{color:#B4361B;margin-top:6px} .lbl.ink{color:#1A1612}
.items{display:flex;flex-wrap:wrap;gap:4px 16px;font:500 15px Inter;color:#3B342C}
.mvr b{font-family:Lora;font-style:italic;font-weight:700;font-size:16.5px}
.co .sub{font:italic 400 13.5px Lora;color:#3B342C;margin:-1px 0 5px}
footer{font-size:12px;color:#3B342C;margin-top:12px;line-height:1.6}
.k6,.k10{display:inline-block;width:22px;vertical-align:3px;margin-right:6px}
.k6{border-top:2.5px solid #1A1612}
.kpi,.kout{display:inline-block;width:20px;height:12px;margin:0 6px 0 2px;vertical-align:-1px}
.kpi{background:#D4A02A40;box-shadow:inset 4px 0 0 #A87A12}
.kout{background:#1A16121F;box-shadow:inset 4px 0 0 #1A161299}
"""


def render(confs, through, out_png, source):
    base = (REPO / "templates" / "style.css").read_text() + (REPO / "templates" / "pressbox.css").read_text()
    allt = [t for ts in confs.values() for t in ts]
    avg_gp = sum(t["gp"] for t in allt) / len(allt)
    st_name, st_note = stage(avg_gp)
    thr = dt.date.fromisoformat(through)
    pub = thr + dt.timedelta(days=1)
    done = avg_gp / SEASON_GAMES
    body = f"""<!doctype html><html><head><meta charset="utf-8"><style>{base}{CSS}</style></head><body>
    <div class="card theme-pressbox">{masthead_html("basketball")}
      <header class="top">
        <h1>NBA Standings</h1>
        <div class="meta">
          <div class="date">{pub:%b} {pub.day}, {pub.year}</div>
          <div class="thr">Games through {thr:%b} {thr.day}</div>
        </div>
      </header>
      <div class="stagebar"><div class="meter"><i style="width:{done*100:.0f}%"></i></div>
        <span>{done*100:.0f}% of the season played</span><span>·</span><b>{st_name}.</b><span>{st_note}</span></div>
      <div class="grid">{''.join(panel(c, confs[c]) for c in CONFS)}</div>
      <div class="callouts">{callouts(confs)}</div>
      <footer style="display:flex;justify-content:space-between;align-items:flex-end;gap:20px">
        <div><span class="k6"></span>1–6: playoff position today<span style="margin:0 7px">·</span><span class="kpi"></span>7–10: play-in position
          <span style="margin:0 7px">·</span><span class="kout"></span>11–15: outside today<br>
          <b>DIFF</b> point differential per game (PPG − OPP) · <b>±xW</b> wins above (+) or below (−) what the margin predicts
          · <b>PROJ</b> projected final wins</div>
        <div style="text-align:right;white-space:nowrap"><b>±xW, PROJ</b> Fine Print models<br>Data: {html.escape(source)}</div>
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
    ap.add_argument("--csv", required=True)
    ap.add_argument("--through", required=True, help="last game date included (YYYY-MM-DD)")
    ap.add_argument("--source", default="ESPN")
    ap.add_argument("--out")
    a = ap.parse_args()
    rows = load_csv(a.csv)
    assert len(rows) == 30, f"expected 30 teams, got {len(rows)}"
    assert sum(r["w"] for r in rows) == sum(r["l"] for r in rows), "league wins != losses"
    confs = compute(rows)
    pub = dt.date.fromisoformat(a.through) + dt.timedelta(days=1)
    out = (pathlib.Path(a.out) if a.out else REPO / "out" / f"nba_standings_{pub}.png").resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    json.dump(confs, open(out.with_suffix(".json"), "w"), indent=1, default=str)
    render(confs, a.through, out, a.source)
    print("wrote", out)
