"""Improvement tested for model 23 (FP-WP): rebuild the expected-score feature from the regularized EP classifier
(candidate B in ep_improve.py), refit FP-WP on 2016-25 with the deployed settings, score 2026 through Week 13.

    python nfl/review/wp_improve.py        # ~6 min single-threaded; writes /tmp/nfl-review/wp_improve.json
"""
import json, sys
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import load, chrono, state_mask, ep_feats, next_score_labels, bin_metrics, house_models, house_wp, TMP  # noqa: E402
import wp_model as W  # noqa: E402
from wp_review import design, fit_wp, MONO  # noqa: E402


def main():
    T = pd.concat([next_score_labels(load(y)) for y in range(2022, 2026)], ignore_index=True); T = T[state_mask(T)]
    EB = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=1000, l2_regularization=10.0,
                                        early_stopping=False, random_state=0).fit(ep_feats(T), T.ns)
    P = {y: chrono(load(y)) for y in range(2016, 2027)}
    out = {}
    for name, E, ko, m in (("deployed", house_models()["ep"], house_wp()["ko_ep"], house_wp()["wp"]), ("EP candidate B", EB, None, None)):
        if ko is None:
            ko = W.kickoff_ep(pd.concat([P[y] for y in range(2016, 2026)]), E)
            Xtr, ytr, _ = design(P, range(2016, 2026), E, ko)
            m = fit_wp(Xtr, ytr, W.FEATS, MONO)
        Xte, yte, meta = design(P, [2026], E, ko)
        ok = meta.vegas_wp.notna().values
        w = m.predict_proba(Xte[W.FEATS])[:, 1]
        r = bin_metrics(yte[ok], w[ok]); r.pop("cal")
        r["ko_ep"] = float(ko)
        out[name] = r
        print(name, r, flush=True)
    json.dump(out, open(TMP / "wp_improve.json", "w"), indent=1)


if __name__ == "__main__":
    main()
