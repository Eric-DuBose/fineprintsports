"""NBA standings summary graphic (Press Box house style, basketball lens masthead).

Usage:
  python3 nba/standings.py --csv nba/data/standings_2026-12-06.csv --through 2026-12-06
  (nba/refresh.py writes that CSV each morning from ESPN; see nba/RUNBOOK.md)

Standard NBA standings, no points system. Seeds 1-6 are playoff position, 7-10 play-in, 11-15 outside.
PROJ is the projected final record from 10,000 simulated seasons (nba/season_sim.py, needs nba/data/schedule.csv).
The bottom right lists the week's best individual games (nba/data/player_box.csv, ranked by Game Score).
Order within a conference: win %, then the snapshot's order for exact ties (ESPN lists ties already
broken by the NBA's tiebreak rules), so keep the snapshot in the order the source gives it.
"""
import argparse, csv, datetime as dt, html, json, pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent
REPO = ROOT.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(ROOT))
from brand import masthead_html, team_logo  # noqa: E402
from teams import team_ink  # noqa: E402
from model import add_model_fields, SEASON_GAMES  # noqa: E402
import season_sim  # noqa: E402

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


# ---------- render ----------
def fmt_pct(p):
    return f"{p:.3f}".lstrip("0") if p < 1 else "1.000"


def signed(x, nd=1):
    return f"{x:+.{nd}f}".replace("-", "−")


def row_html(t):
    scls = "w" if t["streak"].startswith("W") else "l"
    line = " line6" if t["seed"] == 6 else " line10" if t["seed"] == 10 else ""
    dcls = "pos" if t["diff"] > 0 else "neg" if t["diff"] < 0 else ""
    return f"""
        <tr class="{t['zone']}{line}">
          <td class="rk">{t['seed']}</td>
          <td class="tm">{team_logo("nba", t["team"], 24)}<span class="city" style="margin-left:5px;color:{team_ink(t['team'])}">{html.escape(t['name'])}</span></td>
          <td class="rec">{t['w']}-{t['l']}</td>
          <td class="pct">{fmt_pct(t['pct'])}</td>
          <td class="num">{t['gb']}</td>
          <td class="num">{t['ppg']:.1f}</td>
          <td class="num">{t['opp_ppg']:.1f}</td>
          <td class="dif {dcls}">{signed(t['diff'])}</td>
          <td class="num">{t['l10']}</td>
          <td class="stk {scls}">{t['streak']}</td>
          <td class="prj">{t['proj_w']}-{t['proj_l']}</td>
        </tr>"""


def panel(conf, teams):
    return f"""
    <section class="panel">
      <header class="ph"><div class="big">{conf}ern Conference</div></header>
      <table>
        <thead><tr>
          <th>#</th><th class="tm">Team</th><th>W-L</th><th class="pct">PCT</th><th>GB</th>
          <th>PPG</th><th>PPA</th><th>DIFF</th><th>L10</th><th>STRK</th><th class="fp">PROJ</th>
        </tr></thead>
        <tbody>{''.join(row_html(t) for t in teams)}</tbody>
      </table>
    </section>"""


# ---------- player performances of the week ----------
def _mk(x):
    a, b = str(x).split("-")
    return int(a), int(b)


def _ord(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def player_week(through, n=5, days=1):
    """The best individual games of the last `days` days through `through` (1 = last night; 7 on Sundays), one per player,
    ranked by Game Score. If last night had no games, the most recent night that did is used.
    Each: name, team, stat line, opponent and result, date, and a note when the game ranks in the season's top 10."""
    import models as M
    from teams import abbr, TEAMS
    pb = M.PB[~M.PB.dnp.astype(bool)].copy()
    for c in ("MIN", "PTS", "OREB", "DREB", "REB", "STL", "AST", "BLK", "PF", "TO"):
        pb[c] = pd_num(pb[c])
    pb = pb.dropna(subset=["MIN", "PTS", "REB", "AST", "FG", "FT"])
    pb["gs"] = pb.apply(M.game_score, axis=1)
    pb["TPM"] = pb["3PT"].map(lambda v: _mk(v)[0] if isinstance(v, str) and "-" in v else 0)
    g = M.GAMES.set_index("game_id")
    pb = pb[pb.game_id.isin(g.index)]
    pb["date"] = pb.game_id.map(g.date_et)
    pb["season_rank"] = pb.gs.rank(ascending=False, method="min").astype(int)
    allgs = pb.gs.to_numpy(float)
    pb["pts_rank"] = pb.PTS.rank(ascending=False, method="min").astype(int)
    if days == 1 and not (pb.date == through).any():
        through = pb.date[pb.date <= through].max()
    lo = (dt.date.fromisoformat(through) - dt.timedelta(days=days - 1)).isoformat()
    wk = pb[(pb.date >= lo) & (pb.date <= through)].sort_values("gs", ascending=False).drop_duplicates("player_id").head(n)
    out = []
    for r in wk.itertuples():
        x = g.loc[r.game_id]
        home = r.team == x.home
        opp = x.away if home else x.home
        us, them = (x.home_score, x.away_score) if home else (x.away_score, x.home_score)
        bits = [f"{int(r.PTS)} pts", f"{int(r.REB)} reb", f"{int(r.AST)} ast"]
        if r.STL >= 3: bits.append(f"{int(r.STL)} stl")
        if r.BLK >= 3: bits.append(f"{int(r.BLK)} blk")
        fgm, fga = _mk(r.FG); tpm = int(r.TPM)
        shoot = f"{fgm}-{fga} FG" + (f", {tpm} threes" if tpm >= 5 else "")
        doubles = sum(v >= 10 for v in (r.PTS, r.REB, r.AST, r.STL, r.BLK))
        note = ""
        if r.pts_rank == 1:
            note = "Most points in a game this season"
        elif doubles >= 3:
            note = "Triple-double"
        d = dt.date.fromisoformat(r.date)
        out.append({"name": r.name, "team": abbr(r.team), "line": ", ".join(bits), "shoot": shoot,
                    "date": f"{d:%b} {d.day}", "ctx": f"{'W' if us > them else 'L'} {int(us)}-{int(them)} {'vs' if home else 'at'} {TEAMS[abbr(opp)][0]}, {d:%b} {d.day}",
                    "note": note, "gs": float(r.gs), "top": float((allgs >= r.gs).mean() * 100), "rank": int(r.season_rank)})
    return out, allgs, days, through


def pd_num(s):
    import pandas as pd
    return pd.to_numeric(s, errors="coerce")


def gs_curve(allgs, lo=-6.0, hi=56.0, n=160, bw=1.6):
    """Smoothed distribution (kernel density) of every player game's Game Score this season, as x/y arrays."""
    import numpy as np
    xs = np.linspace(lo, hi, n)
    ys = np.exp(-0.5 * ((xs[:, None] - allgs[None, :]) / bw) ** 2).sum(1)
    return xs, ys / ys.max()


def dist_svg(xs, ys, value, color, w=340, h=38):
    """The season's Game Score curve, faint, with this game marked by a line in the team's color."""
    lo, hi = xs[0], xs[-1]
    X = lambda v: (min(max(v, lo), hi) - lo) / (hi - lo) * w
    Y = lambda v: h - 2 - v * (h - 8)
    pts = " ".join(f"{X(x):.1f},{Y(y):.1f}" for x, y in zip(xs, ys))
    mx = X(value)
    return (f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'<polygon points="0,{h - 2} {pts} {w},{h - 2}" fill="#1A161214" stroke="none"/>'
            f'<polyline points="{pts}" fill="none" stroke="#1A161288" stroke-width="1.2"/>'
            f'<line x1="0" x2="{w}" y1="{h - 1.5}" y2="{h - 1.5}" stroke="#1A161255" stroke-width="1"/>'
            f'<line x1="{mx:.1f}" x2="{mx:.1f}" y1="3" y2="{h - 1.5}" stroke="{color}" stroke-width="3"/>'
            f'<circle cx="{mx:.1f}" cy="4" r="3.5" fill="{color}"/></svg>')


def top_str(pct):
    return "Top 0.1%" if pct < 0.1 else f"Top {pct:.1f}%" if pct < 10 else f"Top {pct:.0f}%"


def player_block(players, allgs, days, through):
    from teams import TEAMS
    xs, ys = gs_curve(allgs)
    # stats column only as wide as the longest line on this card, so the text sits toward the right edge and the curves
    # take the rest (Eric: use the white space on the right). ~7.7px per character of 14.5px Inter, bold/regular mix.
    longest = max(len(p["line"] + " · " + p["shoot"]) for p in players) if players else 30
    stat_w = int(min(470, max(280, longest * 7.7 + 16)))
    curve_w = 1132 - 190 - 92 - stat_w - 3 * 14
    rows = []
    for p in players:
        ink = team_ink(p["team"])
        rows.append(
            f'<div class="pl" style="grid-template-columns:190px 92px {curve_w}px {stat_w}px"><div class="pn" style="color:{ink}">{html.escape(p["name"])}'
            f'<span class="pt">{html.escape(TEAMS[p["team"]][0])}</span></div>'
            f'<div class="gsv"><b>No. {p["rank"]}</b><span>{top_str(p["top"])}</span></div>'
            f'<div class="dist">{dist_svg(xs, ys, p["gs"], ink, w=curve_w)}</div>'
            f'<div><div class="ps"><b>{html.escape(p["line"])}</b> <span>· {html.escape(p["shoot"])}</span></div>'
            f'<div class="pc">{("<b>" + html.escape(p["note"]) + "</b>" + (" · " if days > 1 else "")) if p["note"] else ""}{html.escape(p["date"]) if days > 1 else ""}</div></div></div>')
    d = dt.date.fromisoformat(through)
    title = "PLAYER PERFORMANCES OF THE WEEK" if days > 1 else f"TOP PERFORMANCES · {d:%b} {d.day}".upper()
    head = (f'<div class="phd"><span>{title}</span>'
            f'<span class="sub">Where each game ranks among all {len(allgs):,} player games this season</span></div>')
    return f'<div class="co">{head}<div class="plist">{"".join(rows)}</div></div>'


CSS = """
.card, .card *{font-family:Inter,sans-serif}
h1,.big,.meta .date,td.tm .city,.mvr b{font-family:Inter,sans-serif}
.mvr b,.big,.big.lname,.ph .lname,td.tm .city,tbody tr:first-child td.tm .city{font-style:normal!important}
.card{padding:40px 34px 24px}
.top{padding-bottom:14px;margin-bottom:6px;align-items:flex-end}
h1{font-size:60px;margin-top:0;font-weight:800;letter-spacing:-.02em}
.meta .date{font-weight:800}
.grid{gap:0 22px;flex:1;display:grid;grid-template-columns:1fr 1fr;margin-top:10px}
.panel{display:flex;flex-direction:column}
.ph{display:flex;justify-content:flex-start;align-items:center;min-height:64px;padding:0 2px}
.ph .right{text-align:right}
.big{font-size:24px;font-weight:800;letter-spacing:-.01em}
.eyebrow{font-weight:800;font-size:11.5px;letter-spacing:.1em;color:#3B342C;margin-top:4px;text-transform:uppercase}
.eyebrow i{font-style:normal;color:#6E655A}
table{flex:1}
th{font-size:10px;color:#3B342C;padding:8px 3px;letter-spacing:.04em}
th:first-child{padding-left:6px}
th.fp{color:var(--gold)}
td{height:auto;font-size:14px;padding:0 3px;color:#1A1612}
td.rk{color:#3B342C;font-weight:700;width:22px;padding-left:6px;padding-right:2px}
td.tm{padding-left:2px}
td.tm .city{font-size:14.5px;font-weight:700;letter-spacing:-.01em}
td.rec{font-weight:700;color:#1A1612;font-size:15px}
td.pct{font-weight:800;color:var(--ice);background:#1F3A5F14;font-size:14.5px}
th.pct{background:#1F3A5F14;color:var(--ice)}
td.num{color:#3B342C}
td.dif{font-weight:700}
td.dif.pos{color:#1E7A4C} td.dif.neg{color:#B4361B}
td.stk{font-weight:800;font-size:13.5px}
td.stk.w{color:#1E7A4C} td.stk.l{color:#B4361B}
td.prj{font-weight:800;color:var(--gold);font-size:14px;padding-right:6px;white-space:nowrap}
tr.pi td{background-color:#D4A02A26}
tr.pi td:first-child{box-shadow:inset 4px 0 0 #A87A12}
tr.out td{background-color:#1A161212;color:#3B342C}
tr.out td:first-child{box-shadow:inset 4px 0 0 #1A161299}
tr.out td.rec,tr.out td.pct{color:#1A1612}
tr.line6 td{border-bottom:2.5px solid #1A1612}
tr.line10 td{border-bottom:2.5px dashed #1A1612}
.callouts{margin-top:16px}
.co{min-width:0;border-top:1px solid var(--ink);padding-top:10px;display:flex;flex-direction:column;gap:5px}
.co .lbl{font-weight:800;font-size:11.5px;letter-spacing:.14em}
.lbl.up{color:#1E7A4C} .lbl.dn{color:#B4361B;margin-top:8px} .lbl.ink{color:#1A1612}
.items{display:flex;flex-direction:column;gap:3px;font-weight:600;font-size:14.5px;color:#3B342C}
.mvr b{font-weight:800;font-size:15px}
.plist{display:flex;flex-direction:column;margin-top:0}
.pl{display:grid;grid-template-columns:190px 92px 340px 1fr;column-gap:14px;align-items:center;padding:6px 0;border-bottom:1px solid #1A161226}
.phd{display:flex;align-items:baseline;gap:14px;font-weight:800;font-size:11.5px;letter-spacing:.14em;color:#1A1612}
.phd .sub{font-weight:500;font-size:12.5px;letter-spacing:0;color:#3B342C}
.gsv{display:flex;flex-direction:column;align-items:flex-end;line-height:1.1}.gsv b{font-size:20px;font-weight:800}.gsv span{font-size:11.5px;font-weight:700;color:#3B342C;white-space:nowrap}
.dist svg{display:block}
.pn{font-weight:800;font-size:15px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.pn .pt{display:block;font-size:12.5px;font-weight:700;margin-top:1px}
.ps{font-size:14.5px;color:#1A1612;white-space:nowrap}.ps b{font-weight:800}.ps span{color:#3B342C;font-weight:500}
.pc{font-size:12.5px;margin-top:1px;color:#3B342C;font-weight:500;white-space:nowrap}.pc b{font-weight:700;color:#1A1612}
footer{font-size:12px;color:#3B342C;margin-top:12px;line-height:1.6}
.k6,.k10{display:inline-block;width:22px;vertical-align:3px;margin-right:6px}
.k6{border-top:2.5px solid #1A1612}
.kpi,.kout{display:inline-block;width:20px;height:12px;margin:0 6px 0 2px;vertical-align:-1px}
.kpi{background:#D4A02A40;box-shadow:inset 4px 0 0 #A87A12}
.kout{background:#1A16121F;box-shadow:inset 4px 0 0 #1A161299}
"""


def render(confs, through, out_png, source, players, sims):
    base = (REPO / "templates" / "style.css").read_text() + (REPO / "templates" / "pressbox.css").read_text()
    thr = dt.date.fromisoformat(through)
    pub = thr + dt.timedelta(days=1)
    body = f"""<!doctype html><html><head><meta charset="utf-8"><style>{base}{CSS}</style></head><body>
    <div class="card theme-pressbox">{masthead_html("basketball")}
      <header class="top">
        <h1>NBA Standings</h1>
        <div class="meta">
          <div class="date">{pub:%b} {pub.day}, {pub.year}</div>
          <div class="thr">Games through {thr:%b} {thr.day}</div>
        </div>
      </header>
      <div class="grid">{''.join(panel(c, confs[c]) for c in CONFS)}</div>
      <div class="callouts">{player_block(*players)}</div>
      <footer style="display:flex;justify-content:space-between;align-items:flex-end;gap:20px">
        <div><span class="k6"></span>1–6: playoff position today<span style="margin:0 7px">·</span><span class="kpi"></span>7–10: play-in position
          <span style="margin:0 7px">·</span><span class="kout"></span>11–15: outside today<br>
          <b>PPA</b> points allowed per game · <b>DIFF</b> PPG − PPA · <b>PROJ</b> projected final record, the average of {sims:,} simulated seasons<br>
          Player games ranked by Game Score (John Hollinger's box-score formula: points, rebounds, assists, steals and blocks, minus misses, turnovers and fouls)</div>
        <div style="text-align:right;white-space:nowrap"><b>PROJ</b> Fine Print model<br>Data: {html.escape(source)}</div>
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
    R = season_sim.run(pub.isoformat(), {r["team"]: (r["w"], r["l"]) for r in rows})
    rep = R["_meta"].get("report")
    if rep is not None:
        print(f"season sim: injury report {rep['file']} ({rep['entries']} entries)" if rep["file"] else
              f"::warning::season sim for {pub}: no injury report saved for the day; availability from missed-game "
              "streaks only (nba-daily fetches the report before this step)")
    # what the projection read and its chances for the day, for nba/one_number.py (the card and the recap must print
    # the same chance); written with models.AVAILABILITY off too (report null), so the check never fails for its lack
    (REPO / "nba" / "data" / f"sim_{pub}.json").write_text(json.dumps(
        {"report": rep, "games": [[h, a, round(p, 12)] for d, h, a, p in R["_games"] if d == pub.isoformat()]},
        indent=1) + "\n")
    for r in rows:
        r.update({k: R[r["team"]][k] for k in ("proj_w", "proj_l", "p10", "p90")})
    pub_ = dt.date.fromisoformat(a.through) + dt.timedelta(days=1)
    players = player_week(a.through, days=7 if pub_.weekday() == 6 else 1)   # Sunday: the week
    out = (pathlib.Path(a.out) if a.out else REPO / "out" / f"nba_standings_{pub}.png").resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    json.dump(confs, open(out.with_suffix(".json"), "w"), indent=1, default=str)
    render(confs, a.through, out, a.source, players, R["_meta"]["S"])
    print("wrote", out)
