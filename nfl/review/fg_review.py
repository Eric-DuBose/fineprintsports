"""Field-goal make model (models.py 91 to 92): deployed quadratic logistic vs a linear logistic, both fit on
2022 to 2025 attempts and tested on 2026.

    python nfl/review/fg_review.py      # ~1 min; writes /tmp/nfl-review/fg_review.json
"""
import json, sys
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import TMP, house_models, load  # noqa: E402

COLS = ["season", "field_goal_attempt", "kick_distance", "field_goal_result"]


def main():
    d = pd.concat([load(y, COLS) for y in range(2022, 2027)])
    d = d[(d.field_goal_attempt == 1) & d.kick_distance.notna()]
    tr, te = d[d.season < 2026], d[d.season == 2026]
    y_tr, y_te = (tr.field_goal_result == "made").astype(int), (te.field_goal_result == "made").astype(int)
    x = lambda s: np.c_[s.kick_distance, s.kick_distance ** 2]
    dep = house_models()["fg"]
    quad = LogisticRegression().fit(x(tr), y_tr)
    lin = LogisticRegression().fit(np.c_[tr.kick_distance], y_tr)
    preds = {"deployed (house_models.pkl)": dep.predict_proba(x(te))[:, 1], "quadratic refit": quad.predict_proba(x(te))[:, 1],
             "linear logit": lin.predict_proba(np.c_[te.kick_distance])[:, 1], "constant (train make rate)": np.full(len(te), y_tr.mean())}
    bins = pd.cut(te.kick_distance, [0, 30, 40, 50, 55, 60, 70, 80])
    out = {"train_attempts": int(len(tr)), "test_attempts": int(len(te)), "test_made": float(y_te.mean())}
    for k, p in preds.items():
        out[k] = {"brier": float(np.mean((p - y_te) ** 2)),
                  "logloss": float(-np.mean(y_te * np.log(p) + (1 - y_te) * np.log(1 - p))),
                  "by_distance": {str(b): [int(n), round(float(pp), 3), round(float(yy), 3)] for b, n, pp, yy in
                                  zip(bins.cat.categories, te.groupby(bins, observed=False).size(), pd.Series(p, index=te.index).groupby(bins, observed=False).mean(),
                                      y_te.groupby(bins, observed=False).mean())}}
    grid = np.arange(20, 76, 5.0)
    out["curves"] = {"distance": grid.tolist(), "deployed": dep.predict_proba(np.c_[grid, grid ** 2])[:, 1].round(3).tolist(),
                     "linear": lin.predict_proba(np.c_[grid])[:, 1].round(3).tolist()}
    print(json.dumps(out, indent=1))
    json.dump(out, open(TMP / "fg_review.json", "w"), indent=1)


if __name__ == "__main__":
    main()
