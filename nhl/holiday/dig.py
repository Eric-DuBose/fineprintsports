"""Why a player is up or down: this season against last season, from every shot and every lineup. python3 nhl/holiday/dig.py 2026-12-22 "B. Point" "A. Ovechkin"

Per game: shots on goal, attempts, expected goals, minutes. Then finishing, distance, what share of his attempts are unblocked and on net, the power play split and the last 15 games.
"""
import pathlib, sys
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "nhl/holiday"), str(ROOT / "nhl/game")]
import facts as FA, xg   # noqa: E402


def load(day):
    G = FA.games(FA.S, day); sh = xg.features(xg.load()); m = xg.fit(sh[xg.window(sh)]); sh = sh[sh.period_type != "SO"].copy(); sh["xg"] = xg.predict(m, sh)
    L = pd.concat([pd.read_csv(FA.D / f"lineups_{s}.csv.gz").assign(s=s) for s in (FA.P, FA.S)]); L = L[(L.game_id // 10000 % 100 == 2) & ((L.s == FA.P) | L.game_id.isin(set(G.game_id)))]
    return sh[sh.game_id.isin(set(L.game_id))], L


if __name__ == "__main__":
    sh, L = load(sys.argv[1]); print("shot columns:", list(sh.columns)); rows = []
    for n in sys.argv[2:]:
        ids = L[L.name == n].groupby("player_id").toi_sec.sum(); pid = ids.idxmax(); l = L[L.player_id == pid].sort_values("game_id"); s = sh[sh.p1 == pid]
        cur = l[l.s == FA.S]; parts = [("last", l[l.s == FA.P]), ("this", cur), ("l15", cur.tail(15))]
        for tag, z in parts:
            q = s[s.game_id.isin(set(z.game_id))]; N = len(z); pp = (q.own_sk > q.opp_sk) & ~q.own_pulled.astype(bool); ne = q.empty_net.astype(bool)
            if N: rows.append(dict(n=n, w=tag, gp=N, g=int(z.goals.sum()), a=int(z.assists.sum()), toi=round(z.toi_sec.mean() / 60, 1), sog=round(z.sog.sum() / N, 2), xg=round(q[~ne].xg.sum(), 1), xg_g=round(q[~ne].xg.sum() / N, 3), att=round(len(q) / N, 2), sh=round(100 * z.goals.sum() / max(z.sog.sum(), 1), 1), xgshot=round(q[~ne].xg.mean(), 3), dist=round(q[~ne].distance.mean(), 1) if "distance" in q else None, ppg=int(z.ppg.sum()), pp_att=round(pp.sum() / N, 2), ev_g=int(q[~pp & ~ne].goal.sum()), ev_xg=round(q[~pp & ~ne].xg.sum(), 1), pp_xg=round(q[pp].xg.sum(), 1)))
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); print(pd.DataFrame(rows).to_string(index=False))
