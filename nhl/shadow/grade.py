"""Log loss of the shadow log's three numbers on finished games, with a paired 95% interval against v3."""
import pathlib, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "nhl/game"))


def grade(log, games, n_boot=2000):
    """Rows of (column, games, log loss, gain vs p_v3 in thousandths, low, high). Negative is better than v3."""
    d = log.merge(games[["game_id", "state", "home_score", "away_score"]], on="game_id")
    d = d[d.state.isin(["OFF", "FINAL"])]
    y = (d.home_score > d.away_score).astype(float).values
    ll = {c: -(y * np.log(d[c].values) + (1 - y) * np.log(1 - d[c].values)) for c in ("p_v3", "p_player", "p_combo")}
    rng = np.random.default_rng(1); days, inv = np.unique(d.date.values, return_inverse=True); out = []
    for c, v in ll.items():
        dif = v - ll["p_v3"]; s = np.bincount(inv, dif); n = np.bincount(inv)
        boot = [s[k].sum() / n[k].sum() for k in (rng.integers(0, len(days), len(days)) for _ in range(n_boot))] if len(d) else [np.nan]
        out.append((c, len(d), float(v.mean()) if len(d) else np.nan, 1000 * float(dif.mean()) if len(d) else np.nan,
                    *(1000 * np.percentile(boot, [2.5, 97.5]))))
    return out


if __name__ == "__main__":
    f = ROOT / "data/models/nhl_pregame_rapm_shadow.csv"
    if not f.exists():
        sys.exit("no shadow rows yet")
    for c, n, l, g, lo, hi in grade(pd.read_csv(f), pd.read_csv(ROOT / "nhl/game/data/games_20262027.csv")):
        print(f"{c:9s} games {n:4d} log loss {l:.4f}  vs v3 {g:+.2f} [{lo:+.2f}, {hi:+.2f}] thousandths")
