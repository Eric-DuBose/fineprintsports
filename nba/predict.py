"""Fine Print game predictions for the NBA schedule card: winner, win probability, projected final score.

  python3 nba/predict.py                      # walk-forward validation on every final so far
  python3 nba/predict.py --date 2026-12-07    # tonight's slate (needs nba/data/slate_<D>.csv)

How the number is built (all from public box scores, ESPN play-by-play and ESPN's injury report):
  1. Team strength: a recency-weighted ridge rating on per-100-possession margin, where the target mixes the
     real margin (70%) with the margin the shots deserved (30%, the Fine Print Margin: house shot-quality xFG
     plus free throws at each shooter's own FT%). Walk-forward, that 30% cut error about 1% against real margin
     alone; more than 40% does not help. Small, but it stays as the season grows.
  2. Home court, fitted from this season's games, and a back-to-back penalty.
  3. Injuries: each player who is out costs his team his box-score value over a replacement player
     (Game Score above 5, scaled by minutes), questionable players count half, total capped. A heuristic,
     there is no injury history here to fit it on, so it is shown on the card as a named adjustment.
  4. Score: possessions from both teams' pace, points from each side's offense against the other's defense,
     then shifted so the projected margin equals the model margin.
  5. Win probability: normal curve on the margin, sd fitted from the walk-forward errors.
"""
import argparse, csv, datetime as dt, json, math, pathlib, re, sys, urllib.request
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import models as M  # noqa: E402

W_SHOT = 0.30       # share of the rating target taken from shot quality (walk-forward, Dec 2026)
SIGMA = 13.5        # sd of final margin around the forecast
SHRINK_PACE, SHRINK_EFF = 0.5, 0.3
B2B = 1.5           # points off for the second night of a back-to-back
INJ_K, INJ_REPL, INJ_CAP = 0.22, 5.0, 6.0
HALF_LIFE, LAM = 40, 8.0
XM_CSV = ROOT / "data" / "xmargin.csv"


# ---------- team ratings ----------
def _xm():
    return {r["game_id"]: float(r["xm"]) for r in csv.DictReader(open(XM_CSV))} if XM_CSV.exists() else {}


def ratings(asof):
    """(rating by team in points per 100, home court in points per 100, league pace). asof: 'YYYY-MM-DD'."""
    t = M.tg(); x = t[t.home & (t.date < asof)].copy()
    xm = _xm()
    x["xm"] = x.game_id.astype(str).map(xm)
    x["xnet"] = (x.xm / x.poss * 100).fillna(x.net)          # no shot data for a game: use the real margin
    y = ((1 - W_SHOT) * x.net + W_SHOT * x.xnet).values
    teams = sorted(set(M.GAMES.home) | set(M.GAMES.away)); ix = {k: i for i, k in enumerate(teams)}; n = len(teams)
    X = np.zeros((len(x), n + 1))
    for k, r in enumerate(x.itertuples()):
        X[k, ix[r.team]] = 1; X[k, ix[r.opp]] = -1; X[k, n] = 1
    age = (pd.to_datetime(asof) - pd.to_datetime(x.date)).dt.days.values
    w = 0.5 ** (age / HALF_LIFE)
    P = np.eye(n + 1) * LAM; P[n, n] = 0.1
    b = np.linalg.solve(X.T @ (X * w[:, None]) + P, X.T @ (w * y))
    r = pd.Series(b[:n], index=teams); r -= r.mean()
    pace = float(x.poss.mean()) if len(x) else M.PACE_LAST_SEASON   # opening night: last season's pace
    return r, float(b[n]), pace


# ---------- team stat profiles (YTD and last 10) for the comparison panel ----------
STATS = [  # key, label, higher_is_better, format
    ("ortg", "Offense", True, "{:.1f}"), ("drtg", "Defense", False, "{:.1f}"), ("net", "Net rating", True, "{:+.1f}"),
    ("efg", "Shooting eFG%", True, "{:.1%}"), ("tovr", "Turnover %", False, "{:.1%}"),
    ("orbr", "Off. rebound %", True, "{:.1%}"), ("pace", "Pace", None, "{:.1f}"),
]


def profile(asof, n=None):
    """{team: {stat: value}} over every game before asof, or each team's last n."""
    t = M.tg(); t = t[t.date < asof].sort_values("date")
    if t.empty:                                    # opening night: no games yet
        return pd.DataFrame(columns=["ortg", "drtg", "efg", "tovr", "orbr", "pace", "gp", "net"], dtype=float)
    if n:
        t = t.groupby("team").tail(n)
    g = t.groupby("team")
    out = pd.DataFrame({
        "ortg": g.apply(lambda d: 100 * d.pts.sum() / d.poss.sum(), include_groups=False),
        "drtg": g.apply(lambda d: 100 * d.pts_o.sum() / d.poss.sum(), include_groups=False),
        "efg": g.apply(lambda d: (d.fgm.sum() + 0.5 * d.tpm.sum()) / d.fga.sum(), include_groups=False),
        "tovr": g.apply(lambda d: d.tov.sum() / (d.fga.sum() + 0.44 * d.fta.sum() + d.tov.sum()), include_groups=False),
        "orbr": g.apply(lambda d: d.orb.sum() / (d.orb.sum() + d.drb_o.sum()), include_groups=False),
        "pace": g.poss.mean(), "gp": g.size(),
    })
    out["net"] = out.ortg - out.drtg
    return out


# ---------- injuries (ESPN's public injury report; fetched when the card renders, cached for the day) ----------
INJ_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries"
TEAM_NAME_TO_ABBR = None


def fetch_injuries(date):
    """[{team: ESPN abbr, id, name, status, detail}] ; [] when the report can't be reached (never blocks the card)."""
    f = ROOT / "data" / f"injuries_{date}.json"
    if f.exists():
        return json.loads(f.read_text())
    try:
        req = urllib.request.Request(INJ_URL, headers={"User-Agent": "Mozilla/5.0"})
        raw = json.load(urllib.request.urlopen(req, timeout=15))
    except Exception as e:  # noqa: BLE001
        print("injury report unavailable:", e)
        return []
    out = parse_injuries(raw)
    if out:
        f.write_text(json.dumps(out, indent=1) + "\n")
    return out


def athlete_id(a):
    """ESPN athlete id from an injury-report athlete block: its id field, else the uid ("s:40~l:46~a:<id>"), else the
    player page link (".../player/_/id/<id>/..."). "" when none is there. The Dec 2026 feed left the id field empty
    for every player, which is why the injury adjustment never fired (review finding 3)."""
    if a.get("id"):
        return str(a["id"])
    m = re.search(r"a:(\d+)", str(a.get("uid", "")))
    if m:
        return m.group(1)
    for ln in a.get("links") or []:
        m = re.search(r"/id/(\d+)", str(ln.get("href", "")))
        if m:
            return m.group(1)
    return ""


def parse_injuries(raw):
    names = {}
    for r in M.GAMES.itertuples():
        names[r.home_name] = r.home; names[r.away_name] = r.away
    out = []
    for blk in raw.get("injuries", []):
        team = names.get(blk.get("displayName"))
        if not team:
            continue
        for i in blk.get("injuries", []):
            a = i.get("athlete") or {}
            out.append({"team": team, "id": athlete_id(a), "name": a.get("displayName", ""),
                        "status": i.get("status", ""), "detail": (i.get("shortComment") or "")[:140]})
    return out


def player_values():
    """{player_id: (name, team, minutes per game, Game Score per game)} from this season's box scores, last 30 days weighted by nothing
    (a season average is steadier than a hot week)."""
    pb = M.PB[~M.PB.dnp.astype(bool)].copy()
    for c in ("MIN", "PTS", "OREB", "DREB", "STL", "AST", "BLK", "PF", "TO"):
        pb[c] = pd.to_numeric(pb[c], errors="coerce")
    pb = pb.dropna(subset=["MIN", "PTS", "OREB", "DREB", "STL", "AST", "BLK", "PF", "TO", "FG", "FT"])
    pb["gs"] = pb.apply(M.game_score, axis=1)
    g = pb.groupby("player_id").agg(name=("name", "last"), team=("team", "last"), mpg=("MIN", "mean"),
                                    gs=("gs", "mean"), gp=("gs", "size"))
    return g[g.gp >= 5]


def injury_cost(team, inj, vals):
    """(points off the team's margin, [(name, status, points)]) for the team's reported players."""
    rows = []
    for i in inj:
        if i["team"] != team:
            continue
        st = i["status"].lower()
        share = 1.0 if "out" in st else 0.5 if ("question" in st or "doubt" in st or "day" in st) else 0.0
        v = vals.loc[i["id"]] if i["id"] in vals.index else None
        if v is None or share == 0:
            continue
        pts = INJ_K * max(0.0, v.gs - INJ_REPL) * min(1.0, v.mpg / 32) * share
        if pts >= 0.5:
            rows.append((i["name"], i["status"], round(pts, 1)))
    rows.sort(key=lambda r: -r[2])
    return min(INJ_CAP, sum(r[2] for r in rows)), rows


# ---------- the prediction ----------
def predict(home, away, asof, rating=None, prof=None, b2b=(), inj=(), vals=None):
    r, hca, pace = rating or ratings(asof)
    prof = prof if prof is not None else profile(asof)
    m = (r[home] - r[away] + hca) * pace / 100
    m += (B2B if away in b2b else 0) - (B2B if home in b2b else 0)
    ci_h, rows_h = injury_cost(home, inj, vals) if inj else (0, [])
    ci_a, rows_a = injury_cost(away, inj, vals) if inj else (0, [])
    m += ci_a - ci_h
    # totals: shrink each side toward the league (team offense/defense/pace are noisy over a few weeks)
    lg_o = prof.ortg.mean() if len(prof) else M.ORTG_LAST_SEASON       # opening night: last season's league averages
    lg_p = prof.pace.mean() if len(prof) else M.PACE_LAST_SEASON
    st = lambda col, t, lg: prof[col][t] if t in prof.index else lg    # a team with no game yet sits at the league average
    poss = lg_p + SHRINK_PACE * ((st("pace", home, lg_p) - lg_p) + (st("pace", away, lg_p) - lg_p))
    o_h = lg_o + SHRINK_EFF * ((st("ortg", home, lg_o) - lg_o) + (st("drtg", away, lg_o) - lg_o))
    o_a = lg_o + SHRINK_EFF * ((st("ortg", away, lg_o) - lg_o) + (st("drtg", home, lg_o) - lg_o))
    tot = poss * (o_h + o_a) / 100
    sh, sa = (tot + m) / 2, (tot - m) / 2
    p = 0.5 * (1 + math.erf(m / (SIGMA * math.sqrt(2))))
    sh, sa = round(sh), round(sa)
    if sh == sa:                                   # basketball has no ties: the modeled winner gets the extra point
        sh, sa = (sh + 1, sa) if m >= 0 else (sh, sa + 1)
    return {"margin": m, "p_home": p, "score_home": sh, "score_away": sa, "total": tot,
            "inj_home": rows_h, "inj_away": rows_a, "inj_pts_home": ci_h, "inj_pts_away": ci_a}


# ---------- head to head and situations ----------
def head_to_head(a, b, asof):
    G = M.GAMES[(M.GAMES.date_et < asof) & (((M.GAMES.home == a) & (M.GAMES.away == b)) | ((M.GAMES.home == b) & (M.GAMES.away == a)))]
    return [(r.date_et, r.home, r.away, int(r.home_score), int(r.away_score)) for r in G.sort_values("date_et").itertuples()]


# ---------- validation ----------
def validate():
    G = M.GAMES.sort_values("date_et"); dates = sorted(G.date_et.unique())[12:]
    err, hit, tot_err, tot_base, ps, ys = [], [], [], [], [], []
    for d in dates:
        r = ratings(d); prof = profile(d)
        for g in G[G.date_et == d].itertuples():
            if g.home not in prof.index or g.away not in prof.index:
                continue
            p = predict(g.home, g.away, d, rating=r, prof=prof)
            y = g.home_score - g.away_score
            err.append((y - p["margin"]) ** 2); hit.append((y > 0) == (p["margin"] > 0))
            tot_err.append(abs(g.home_score + g.away_score - p["total"]))
            tot_base.append(abs(g.home_score + g.away_score - prof.ortg.mean() * prof.pace.mean() / 50))
            ps.append(p["p_home"]); ys.append(y > 0)
    ps = np.clip(ps, 1e-3, 1 - 1e-3); ys = np.array(ys)
    ll = -np.mean(ys * np.log(ps) + (1 - ys) * np.log(1 - ps))
    out = {"games": len(err), "margin_rmse": math.sqrt(np.mean(err)), "winner_pct": float(np.mean(hit)),
           "log_loss": float(ll), "total_mae": float(np.mean(tot_err)), "total_mae_league_avg": float(np.mean(tot_base))}
    print(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--date")
    a = ap.parse_args()
    if not a.date:
        validate()
    else:
        d = a.date; r = ratings(d); prof = profile(d)
        for g in csv.DictReader(open(ROOT / "data" / f"slate_{d}.csv")):
            print(g["away"], "@", g["home"], predict(g["home"], g["away"], d, rating=r, prof=prof))
