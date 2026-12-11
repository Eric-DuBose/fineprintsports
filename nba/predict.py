"""Fine Print game predictions for the NBA schedule card: winner, win probability, projected final score.

  python3 nba/predict.py                      # walk-forward validation on every final so far
  python3 nba/predict.py --date 2026-12-07    # tonight's slate (needs nba/data/slate_<D>.csv)

How the number is built (all from public box scores and ESPN's injury report):
  1. Team strength, home court and back-to-backs: the shared rating in models.py (models.rating and
     models.pregame_wp), the same one the recap and the season simulation use, so the card, the recap and the
     standings projection give one number for the same game on the same day.
  2. Injuries: each player who is out or suspended costs his team his box-score value over a replacement player
     (Game Score above 5, scaled by minutes, from games before the date), questionable, doubtful and day-to-day players
     count half, total capped. Players are matched to the report by ESPN id when the feed has one, else by team and
     name. A heuristic shown on the card as a named adjustment; tested on 2025-26 and this season with box-score
     absences (nba/review/upgrades_check.py).
  3. Score: possessions from both teams' pace, points from each side's offense against the other's defense,
     then shifted so the projected margin equals the model margin.
  4. Win probability: models.win_prob, Phi(margin / 11.5).
"""
import argparse, csv, datetime as dt, json, math, pathlib, re, sys, unicodedata, urllib.request
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import models as M  # noqa: E402
import cup  # noqa: E402

SIGMA, B2B = M.SIGMA, M.B2B   # the shared rating's win-chance scale and back-to-back points (models.py)
SHRINK_PACE, SHRINK_EFF = 0.5, 0.3
INJ_K, INJ_REPL, INJ_CAP = 0.22, 5.0, 6.0


# ---------- team ratings: the shared rating ----------
def ratings(asof):
    """(rating by ESPN code in points per 100, home edge per 100, league pace) from games before asof: models.rating."""
    return M.rating(asof)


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


def fetch_injuries(date, fetch=True):
    """[{team: ESPN abbr, id, name, status, detail}] ; [] when the report can't be reached (never blocks the card).
    fetch=False reads only the copy cached when the card rendered (the recap must not use a report from after tip-off)."""
    f = ROOT / "data" / f"injuries_{date}.json"
    if f.exists():
        return json.loads(f.read_text())
    if not fetch:
        return []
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


_VALS = {}
def player_values(asof=None):
    """Players with 5+ games before asof (every game when None), indexed by ESPN id: name, team (ESPN code, his latest),
    minutes per game and Game Score per game. A season average is steadier than a hot week."""
    if asof in _VALS:
        return _VALS[asof]
    pb = M.PB[~M.PB.dnp.astype(bool)].copy()
    if asof:
        pb = pb[pb.game_id.map(M.GAMES.set_index("game_id").date_et) < asof]
    for c in ("MIN", "PTS", "OREB", "DREB", "STL", "AST", "BLK", "PF", "TO"):
        pb[c] = pd.to_numeric(pb[c], errors="coerce")
    pb = pb.dropna(subset=["MIN", "PTS", "OREB", "DREB", "STL", "AST", "BLK", "PF", "TO", "FG", "FT"])
    pb["gs"] = pb.apply(M.game_score, axis=1)
    g = pb.groupby("player_id").agg(name=("name", "last"), team=("team", "last"), mpg=("MIN", "mean"),
                                    gs=("gs", "mean"), gp=("gs", "size"))
    _VALS[asof] = g[g.gp >= 5]
    return _VALS[asof]


def name_key(name):
    """Name as a matching key: accents, punctuation, case and Jr./Sr./II/III/IV dropped ("Dereck Lively II" -> "dereck lively")."""
    s = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", "", s.replace("-", " "))
    return " ".join(w for w in s.split() if w not in ("jr", "sr", "ii", "iii", "iv"))


def status_share(status):
    """Share of a player's value his team loses: 1 for out or suspended, 0.5 for questionable, doubtful or day-to-day."""
    st = str(status).lower()
    if "out" in st or "suspen" in st:
        return 1.0
    return 0.5 if ("question" in st or "doubt" in st or "day" in st) else 0.0


def injury_cost(team, inj, vals):
    """(points off the team's margin, [(name, status, points)]) for the team's reported players. Each report entry is
    matched to a player by ESPN id, else by team and name (the Dec 2026 feed has no ids, review finding 3)."""
    by_name = {(t, name_key(n)): pid for pid, n, t in zip(vals.index, vals.name, vals.team)}
    rows = []
    for i in inj:
        if i["team"] != team:
            continue
        share = status_share(i["status"])
        pid = i["id"] if i.get("id") in vals.index else by_name.get((team, name_key(i["name"])))
        if pid is None or share == 0:
            continue
        v = vals.loc[pid]
        pts = INJ_K * max(0.0, v.gs - INJ_REPL) * min(1.0, v.mpg / 32) * share
        if pts >= 0.5:
            rows.append((i["name"], i["status"], round(pts, 1)))
    rows.sort(key=lambda r: -r[2])
    return min(INJ_CAP, sum(r[2] for r in rows)), rows


# ---------- the prediction ----------
def predict(home, away, asof, rating=None, prof=None, b2b=(), inj=(), vals=None, neutral=False):
    """Card prediction. b2b: ESPN codes on the second night of a back-to-back; inj: injury report; vals: player_values(asof)."""
    prof = prof if prof is not None else profile(asof)
    _, m = M.pregame_wp(home, away, rating or ratings(asof), b2b_home=home in b2b, b2b_away=away in b2b, neutral=neutral)
    if inj and vals is None:
        vals = player_values(asof)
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
    p = M.win_prob(m)
    sh, sa = round(sh), round(sa)
    if sh == sa:                                   # basketball has no ties: the modeled winner gets the extra point
        sh, sa = (sh + 1, sa) if m >= 0 else (sh, sa + 1)
    return {"margin": m, "p_home": p, "score_home": sh, "score_away": sa, "total": tot,
            "inj_home": rows_h, "inj_away": rows_a, "inj_pts_home": ci_h, "inj_pts_away": ci_a}


def pregame(home, away, date, fetch=False):
    """The pregame number for one game on one date, as the card prints it: shared rating, back-to-backs from the
    previous day's finals, and the injury report cached for that date (fetched only when fetch=True, as the card does).
    The recap and the rarity table call this, so they start from the card's number."""
    inj = fetch_injuries(date, fetch=fetch)
    if date not in _PROF:
        _PROF[date] = profile(date)
    return predict(home, away, date, prof=_PROF[date], b2b=[t for t in (home, away) if M.back_to_back(t, date)],
                   inj=inj, vals=player_values(date) if inj else None,
                   neutral=cup.neutral(date, home, away))


_PROF = {}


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
            p = predict(g.home, g.away, d, rating=r, prof=prof, b2b=[t for t in (g.home, g.away) if M.back_to_back(t, d)])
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
        from teams import ESPN_ABBR
        to_espn = {v: k for k, v in ESPN_ABBR.items() if k not in ("PHO", "BRK", "CHO")}   # slate uses house codes
        d = a.date
        for g in csv.DictReader(open(ROOT / "data" / f"slate_{d}.csv")):
            print(g["away"], "@", g["home"], pregame(to_espn.get(g["home"], g["home"]), to_espn.get(g["away"], g["away"]), d))
