"""Player values for the injury review: a regularized adjusted plus-minus (RAPM) on lineup stretches, pulled toward a
box-score prior and last season's value, refitted before every game date from earlier games only.

  python nba/review/inj_rapm.py beta          # fit the box-score prior's coefficients on the development seasons
  python nba/review/inj_rapm.py tune          # grid over the ridge weights on the development seasons (next-day lineups)
  python nba/review/inj_rapm.py run           # the chosen settings, every season 2017-18 to now -> /tmp/nba-inj/values_<s>.pkl

The lineup-level test scores each method by the weighted squared error of next-day stretch margins (points per 48 on
the floor, weighted by minutes): sum_g (b' A_g b - 2 b' c_g), plus a constant that cancels between methods.
"""
import json, math, pathlib, pickle, sys
import numpy as np, pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
import inj_data as D  # noqa: E402
import players as PL  # noqa: E402

SEASONS = list(range(2018, 2028))
DEV = [2018, 2019, 2020, 2021, 2022]
TEST = [2023, 2024, 2025, 2026, 2027]
CARRY = 0.5           # box-score totals from earlier seasons count this much per season back
MIN_HL_GAMES = 10     # typical minutes: exponentially weighted over the player's box-score games, this half-life


gs_row = PL.gs_row
prior, values = PL.prior, PL.values


class Chain(PL.Chain):
    """players.Chain fed with the review's season tables (inj_data.load)."""

    def season(self, s, params, need_values=True, final=False):
        d = D.load(s)
        yield from super().season(d["games"], d["box"], d["seg"], params, label=s, final=final)


def day_loss(state, b, hca):
    """Sum over the day's games of b'A_g b - 2 b'c_g (lineup stretch squared error up to a constant), and the same for
    a model with only the home edge (b = 0)."""
    n = len(state["players"]); out = 0.0; base = 0.0; w = 0.0
    bb = np.r_[b, hca]; b0 = np.r_[np.zeros(n), hca]
    for gid in state["games"].game_id:
        if gid not in state["eq"]:
            continue
        cols, Ag, cg = state["eq"][gid]
        cc = np.where(cols < 0, n, cols)
        x = bb[cc]; x0 = b0[cc]
        out += x @ Ag @ x - 2 * x @ cg; base += x0 @ Ag @ x0 - 2 * x0 @ cg; w += Ag[-1, -1]
    return out, base, w


# ---------------------------------------------------------------- box-score prior coefficients
def fit_beta(seasons=DEV):
    """OLS of stretch margins on lineup sums of box features as of the date (development seasons only):
    beta = (sum_g F'A_gF)^-1 sum_g F'c_g, with the home edge as an extra column."""
    ch = Chain(); k = len(PL.PRIOR_FEATS)
    ZZ = np.zeros((k + 1, k + 1)); Zy = np.zeros(k + 1)
    gsZZ = np.zeros((2, 2)); gsZy = np.zeros(2)
    for s in seasons:
        for st in ch.season(s, {"hl": None}):
            if st["lg"] is None or st["tot"].MIN.sum() < 20000:
                continue
            f = PL.box_features(st["tot"], st["lg"])
            F = np.c_[f[PL.PRIOR_FEATS].values, np.zeros(len(f))]
            F = np.r_[F, np.r_[np.zeros(k), 1.0][None, :]]
            gs48 = (st["tot"].GS + 0.0 * 300 / 48) / (st["tot"].MIN + 300) * 48      # Game Score per 48, shrunk to 0
            G = np.c_[gs48.values, np.zeros(len(f))]; G = np.r_[G, [[0.0, 1.0]]]
            n = len(st["players"])
            for gid in st["games"].game_id:
                if gid not in st["eq"]:
                    continue
                cols, Ag, cg = st["eq"][gid]
                cc = np.where(cols < 0, n, cols)
                Fg = F[cc]; ZZ += Fg.T @ Ag @ Fg; Zy += Fg.T @ cg
                Gg = G[cc]; gsZZ += Gg.T @ Ag @ Gg; gsZy += Gg.T @ cg
    bta = np.linalg.solve(ZZ, Zy)
    beta = dict(zip(PL.PRIOR_FEATS, map(float, bta[:k]))); beta["hca"] = float(bta[k])
    gs = np.linalg.solve(gsZZ, gsZy)
    return beta, {"gs_per48_coef": float(gs[0]), "hca": float(gs[1])}


# ---------------------------------------------------------------- tuning on the development seasons
def score_chain(params, beta, seasons, kinds=("rapm", "box", "gs"), gs_coef=None, start_day=14, burn=(2018,)):
    """Next-day lineup loss for each value kind, summed over game dates from day `start_day` of each season in
    `seasons` (the chain starts with the `burn` seasons, which are run but not scored)."""
    ch = Chain(); res = {k: 0.0 for k in kinds}; res["base"] = 0.0; res["w"] = 0.0
    per = {}
    for s in list(burn) + list(seasons):
        d0 = None; acc = {k: 0.0 for k in kinds}; acc["base"] = 0.0; acc["w"] = 0.0
        for st in ch.season(s, params):
            d0 = d0 or st["date"]
            v, hca, b0 = values(st, params, beta)
            if (pd.Timestamp(st["date"]) - pd.Timestamp(d0)).days < start_day:
                continue
            for k in kinds:
                if k == "rapm":
                    bb = v.values
                elif k == "box":
                    bb = b0.values
                else:
                    gs48 = st["tot"].GS / (st["tot"].MIN + 300) * 48
                    bb = gs_coef * gs48.values
                l, base, w = day_loss(st, bb, hca)
                acc[k] += l
            acc["base"] += base; acc["w"] += w
        ch.close(params, beta)
        if s in burn:
            continue
        per[s] = {k: (acc[k] - acc["base"]) / acc["w"] for k in kinds}
        for k in list(kinds) + ["base", "w"]:
            res[k] += acc[k]
    out = {k: (res[k] - res["base"]) / res["w"] for k in kinds}
    return out, per


def run(params, beta, seasons=SEASONS, export_before=2027):
    """Values before every game date of every season, with typical minutes, latest team and last box-score date.
    Also writes the chain's state before season `export_before` (the production prior file)."""
    ch = Chain()
    for s in seasons:
        if s == export_before:
            ex = ch.export()
            ex.to_csv(D.CACHE / f"player_prior_{s}.csv", float_format="%.10g")
        rows = {}
        for st in ch.season(s, params):
            v, hca, b0 = values(st, params, beta)
            rows[st["date"]] = (PL.roster_table(ch, st, v, b0), hca)
        ch.close(params, beta)
        (D.CACHE / f"values_{s}.pkl").write_bytes(pickle.dumps(rows))
        print(s, "values", len(rows), "dates", flush=True)
    (D.CACHE / "b_end.pkl").write_bytes(pickle.dumps(ch.b_prev))
    return ch


PARAMS = PL.PARAMS   # lam_box 50, lam_carry 50, no in-season decay: chosen on 2018-19 to 2021-22 (tune)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "beta":
        beta, gs = fit_beta()
        (D.CACHE / "beta.json").write_text(json.dumps({"beta": beta, "gs": gs}, indent=1)); print(beta, gs)
    elif cmd == "tune":
        B = json.loads((D.CACHE / "beta.json").read_text())
        grid = [dict(lam_box=lb, lam_carry=lc, hl=hl, v_unknown=-1.0)
                for lb in (3.0, 6.0, 12.0, 25.0) for lc in (0.0, 6.0, 12.0, 25.0) for hl in (None,)]
        out = []
        for p in grid:
            r, per = score_chain(p, B["beta"], DEV[1:], gs_coef=B["gs"]["gs_per48_coef"])
            out.append({**p, **r}); print(p, r, flush=True)
        (D.CACHE / "tune.json").write_text(json.dumps(out, indent=1))
    elif cmd == "run":
        run(PARAMS, PL.BETA)          # the rounded coefficients production uses (players.BETA)
    elif cmd == "lineup_test":
        B = json.loads((D.CACHE / "beta.json").read_text())
        r, per = score_chain(PARAMS, B["beta"], TEST, gs_coef=B["gs"]["gs_per48_coef"], burn=DEV)
        out = {"pooled": {k: round(float(v), 2) for k, v in r.items()},
               "by_season": {s: {k: round(float(v), 2) for k, v in x.items()} for s, x in per.items()}}
        (D.CACHE / "lineup_test.json").write_text(json.dumps(out, indent=1)); print(out)
