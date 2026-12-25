"""NHL shadow test (pre-registered Dec 25 2026; nhl/shadow/README.md): today's posted model (v3) next to the same model
with player on-ice ratings added, one write-once row per game in data/models/nhl_pregame_rapm_shadow.csv.
Changes nothing that is posted.

    python3 nhl/shadow/shadow.py                 today's games (ET)
    python3 nhl/shadow/shadow.py --date D        the games of date D (rows for games already played are not written)
    python3 nhl/shadow/shadow.py --check D       print the numbers for D, write nothing
"""
import csv, datetime as dt, pathlib, sys
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "nhl/game")]
import pregame_v3 as V, player_ratings as R   # noqa: E402

DATA = HERE / "data"
LOG = ROOT / "data/models/nhl_pregame_rapm_shadow.csv"
SEASON = 20262027
# v3 is the posted model; "player" adds the rating; "combo" (the primary challenger, picked on 2022-25) swaps the
# lineup input for the rating, roster level and shooting talent
MODELS = {"p_v3": V.FEATS_ERIC, "p_player": V.FEATS_ERIC + ["r_gap"],
          "p_combo": ["xg_gap", "gk_gap", "st_gap", "r_gap", "b2b_gap", "lu_lvl_gap", "talent"]}
COLS = ["date", "game", "game_id", *MODELS, "games_without_shifts", "logged_utc"]


def load_shifts():
    return pd.concat([pd.read_csv(f) for f in sorted((DATA / "shifts").glob("*.csv.gz"))], ignore_index=True)


def talent(G, LU, sh, K=250):
    """Home minus away: summed shooting talent (career goals above xG per shot, shrunk with K shots) of the dressed
    skaters; a game not played yet uses each team's last lineup."""
    dressed = {k: list(v) for k, v in LU[LU.pos != "G"].groupby(["game_id", "team_id"]).player_id}
    reg = sh[(sh.period_type != "SO") & ~sh.empty_net]
    ps = reg.groupby(["game_id", "p1"]).agg(g=("goal", "sum"), x=("xg", "sum"), n=("goal", "size"))
    ps = {k: (r.g, r.x, r.n) for k, r in zip(ps.index, ps.itertuples())}
    acc, last, out = {}, {}, {}
    for r in G.sort_values(["day", "t"]).itertuples():
        v = []
        for t in (r.h, r.a):
            cur = dressed.get((r.gid, t))
            s = 0
            for p in (cur if cur is not None else last.get(t, [])):
                g, x, n, gp = acc.get(p, (0, 0, 0, 0))
                if n: s += (g - x) / (n + K) * (n / max(gp, 1))
            v.append(s)
        out[r.gid] = v[0] - v[1]
        for t in (r.h, r.a):
            cur = dressed.get((r.gid, t))
            if cur and not np.isnan(r.hw):
                for p in cur:
                    g, x, n, gp = acc.get(p, (0, 0, 0, 0)); a = ps.get((r.gid, p), (0, 0, 0))
                    acc[p] = (g + a[0], x + a[1], n + a[2], gp + 1)
                last[t] = cur
    return out


def rating_gaps(G, LU, sh, shifts, days):
    """{game: rating gap} for every current-season game dated on or before max(days). Past seasons come from
    data/history.csv; ratings are refit at the start of each week of the season from earlier days only."""
    base = np.load(DATA / "base.npz")
    ids = [int(p) for p in base["ids"]]
    cur = G[G.season == SEASON].sort_values(["day", "t"])
    SK = LU[(LU.pos != "G")]
    ids += sorted(set(SK[SK.game_id.isin(cur.gid)].player_id) - set(ids))
    ix = {p: i for i, p in enumerate(ids)}; n, n0 = len(ids), len(base["ids"])
    P = 2 * n + R.NK
    # place the stored prior (n0 players) into today's columns
    where = np.r_[np.arange(n0), n + np.arange(n0), 2 * n + np.arange(R.NK)]
    A = np.zeros((P, P)); b = np.zeros(P)
    A[where[base["row"]], where[base["col"]]] = base["val"]; b[where] = base["b"]
    team = {(g, p): t for g, p, t in zip(SK.game_id, SK.player_id, SK.team_id)}
    home = dict(zip(cur.gid, cur.h)); day = dict(zip(cur.gid, cur.day))
    ev, gl = R.shot_index(sh[sh.season == SEASON])
    st, toi = R.stints(shifts, home, team, ev, gl)
    X, y, w, d = R.design(st, ix, day)
    # recent 5v5 seconds per skater: carried from last season, then this season game by game
    hist = {}
    for p, t in zip(base["toi_player"], base["toi_sec"]): hist.setdefault(int(p), []).append(float(t))
    dressed = {k: list(v) for k, v in SK.groupby(["game_id", "team_id"]).player_id}
    last = {}
    for r in G[G.season < SEASON].sort_values(["day", "t"]).itertuples():
        for t in (r.h, r.a):
            if (r.gid, t) in dressed: last[t] = dressed[(r.gid, t)]
    weights = {}
    for r in cur.itertuples():
        for t in (r.h, r.a):
            # who actually dressed once a game is played (the model trains on it), else the team's last lineup
            lineup = (dressed.get((r.gid, t)) if r.day < max(days) else None) or last.get(t, [])
            weights[(r.gid, t)] = {p: (np.mean(hist[p][-10:]) if p in hist else R.NEW_TOI) for p in lineup}
        for t in (r.h, r.a):
            now = dressed.get((r.gid, t))
            if now and not np.isnan(r.hw):
                last[t] = now
                for p in now:
                    if (r.gid, p) in toi: hist.setdefault(p, []).append(toi[(r.gid, p)])
    first = cur.day.min(); out = {}; net = None; upto = None
    for r in cur[cur.day <= max(days)].itertuples():
        t0 = first + pd.Timedelta(days=7 * ((r.day - first).days // 7))
        if t0 != upto:
            m = d < np.datetime64(t0)
            a_, b_ = R.normal(X[m], y[m], w[m]) if m.any() else (0, 0)
            net = R.solve(A + (a_.toarray() if m.any() else 0), b + b_, n); upto = t0
        out[r.gid] = (R.team_strength(weights[(r.gid, r.h)], net, ix) - R.team_strength(weights[(r.gid, r.a)], net, ix))
    return out


def numbers(date):
    day = pd.Timestamp(date)
    B = V.build(); G, LU, sh = B["G"], B["LU"], B["sh"]
    today = G[(G.day == day) & (G.season == SEASON)]
    if today.empty: return today, None, 0
    F = V.features_v3(B)
    shifts = load_shifts()
    played = G[(G.season == SEASON) & (G.day < day) & G.hw.notna()]
    missing = int((~played.gid.isin(shifts.game_id)).sum())
    hist = pd.read_csv(DATA / "history.csv")
    gaps = dict(zip(hist.game_id, hist.r_gap)); gaps.update(rating_gaps(G, LU, sh, shifts, [day]))
    F["r_gap"] = pd.Series(gaps).reindex(F.index)
    F["talent"] = pd.Series(talent(G.copy(), LU, sh)).reindex(F.index)
    names = V.ID
    out = today[["gid", "h", "a", "t", "hw"]].copy()
    out["game"] = [f"{names[a]}@{names[h]}" for h, a in zip(out.h, out.a)]
    for col, feats in MODELS.items():
        model, _ = V.fit(F, feats, before=day)
        out[col] = [V.win_prob(model, F, g) for g in out.gid]
    return out, F, missing


def main(argv):
    now = dt.datetime.now(dt.timezone.utc)
    check = "--check" in argv
    date = argv[argv.index("--check" if check else "--date") + 1] if len(argv) > 1 else str(now.astimezone(ZoneInfo("America/New_York")).date())
    out, _, missing = numbers(date)
    if not len(out):
        print("shadow: no games on", date); return
    print(out[["game", *MODELS]].to_string(index=False), f"\nfinished games without shift data: {missing}")
    if check: return
    have = set()
    if LOG.exists():
        have = {int(r["game_id"]) for r in csv.DictReader(open(LOG))}
    new = out[(out.t > now) & ~out.gid.isin(have)]       # before puck drop only, first row wins
    fresh = not LOG.exists()
    with open(LOG, "a", newline="") as f:
        w = csv.writer(f)
        if fresh: w.writerow(COLS)
        for r in new.itertuples():
            w.writerow([date, r.game, r.gid, *[f"{getattr(r, c):.4f}" for c in MODELS], missing, now.strftime("%Y-%m-%dT%H:%M:%SZ")])
    print(f"shadow: {len(new)} rows added")


if __name__ == "__main__":
    main(sys.argv[1:])
