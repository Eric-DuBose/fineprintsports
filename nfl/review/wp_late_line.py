"""Does the pregame line count too much late in one-score games? (model 23, v3.2; needs the predictions wp_step_fresh.py saved)

    python nfl/review/wp_late_line.py

2010 to 2018, every season scored by a fit that never saw it. Result regressed on the model's own log-odds plus the line for the team
with the ball: a coefficient below zero means favorites were rated too high. 95% intervals resample games. ~1 min.
"""
import sys
import numpy as np, pandas as pd
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import load, TMP  # noqa: E402

lo = lambda p: np.log(np.clip(p, 1e-4, 1 - 1e-4) / (1 - np.clip(p, 1e-4, 1 - 1e-4)))


def fit(Z, y, w):
    b = np.array([0., 1., 0.])
    for _ in range(12):
        p = 1 / (1 + np.exp(-Z @ b)); b = b + np.linalg.solve((Z * (w * p * (1 - p))[:, None]).T @ Z + 1e-9 * np.eye(3), Z.T @ (w * (y - p)))
    return b


if __name__ == "__main__":
    A = pd.read_pickle(TMP / "wp_step_fresh.pkl"); A = A[(A.qtr == 4) & (A.game_seconds_remaining <= 720) & (A.sd.abs() <= 8) & ~A.tried & A.y.notna() & A["pub"].notna()]
    G = pd.concat([load(y, ["game_id", "home_team", "spread_line"]).drop_duplicates("game_id") for y in range(2010, 2019)]).set_index("game_id")
    A["line"] = A.game_id.map(G.spread_line) * np.where(A.posteam == A.game_id.map(G.home_team), 1, -1)
    rng = np.random.default_rng(0); t = A.game_seconds_remaining
    for n, m in {"all": t > 0, "12:00 to 5:00": t > 300, "5:00 to 2:00": t.between(121, 300), "last 2:00": t <= 120, "offense down 4 to 8": A.sd.between(-8, -4), "down 4 to 8, last 7:00": A.sd.between(-8, -4) & (t <= 420)}.items():
        x = A[m]; g = x.gid.astype("category").cat.codes.values; out = []
        for c in ("v32", "pub"):
            Z = np.c_[np.ones(len(x)), lo(x[c]), x.line]; y = x.y.values; b = fit(Z, y, np.ones(len(x)))
            bs = [fit(Z, y, np.bincount(rng.integers(0, g.max() + 1, g.max() + 1), minlength=g.max() + 1)[g])[2] for _ in range(200)]
            out.append(f"{c} {b[2]:+.3f} [{np.percentile(bs, 2.5):+.3f}, {np.percentile(bs, 97.5):+.3f}]")
        print(f"{n}: {len(x)} snaps, {x.gid.nunique()} games; line coefficient " + ", ".join(out))
    for n, m in {"favored by 7 or more, down 4 to 8, last 7:00": (A.line >= 7) & A.sd.between(-8, -4) & (t <= 420), "favored by 7 or more, one score, last 7:00": (A.line >= 7) & (t <= 420), "underdog by 7 or more, one score, last 7:00": (A.line <= -7) & (t <= 420)}.items():
        x = A[m]; k = x.groupby("gid")[["y", "v32", "pub"]].sum(); N = x.groupby("gid").size(); d = []
        for _ in range(2000): i = rng.integers(0, len(k), len(k)); d.append((k.v32.values[i] - k.y.values[i]).sum() / N.values[i].sum())
        print(f"{n}: {len(x)} snaps, {len(k)} games: won {x.y.mean():.3f}, v3.2 {x.v32.mean():.3f}, public {x['pub'].mean():.3f}; v3.2 minus won [{np.percentile(d, 2.5):+.3f}, {np.percentile(d, 97.5):+.3f}]")
