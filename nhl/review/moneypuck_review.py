"""Does MoneyPuck's expected-goals data make the NHL pregame win chance (v3) more accurate? (Dec 12, 2026)

    python3 pull/moneypuck.py                                  # once: data/external/moneypuck/team_games.csv.gz
    OMP_NUM_THREADS=1 python3 nhl/review/moneypuck_review.py   # about 20 minutes on 4 cores; prints markdown

Same harness and rules as nhl/review/pregame_v3_review.py (imported, so the games, xG and walk-forward are identical):
every game predicted from a logistic regression refit before each game date on all earlier dates, inputs from earlier
dates only, each season's L2 strength picked on the season before. Acceptance rule (Eric, Dec 9): a change ships only
if it beats the current model on unseen games with a 95% paired interval that excludes a loss. Test seasons are
2025-26 and 2026-27 to date, as in the v3 review; the interval is shown per season and pooled.

Candidates (home minus away, same shrinkage as v2's rating: M = 20 xG toward last season's share regressed halfway):
  mp_gap      MoneyPuck 5v5 xG share, flurry- and score-and-venue-adjusted
  mp_all_gap  MoneyPuck all-situations xG share, score-and-venue-adjusted
  mp_prior    the house 5v5 rating, but 2021-22's prior taken from MoneyPuck's 2020-21 (the house data starts 2021-22,
              so v3 has no prior in its first season)
Models: v3 as shipped (FEATS_ERIC); v3 with the house xG rating swapped for mp_gap; v3 plus mp_gap; v3 plus
mp_all_gap; v3 plus the average of the house and MoneyPuck ratings in place of the house one.
Data: MoneyPuck.com (free for non-commercial use with credit; docs/data/SOURCES.md).
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import pregame_v3_review as R   # builds sh, B, F (the v3 harness) on import
from multiprocessing import Pool
import numpy as np, pandas as pd

V = R.V
ROOT = pathlib.Path(__file__).resolve().parents[2]
MPF = ROOT / "data" / "external" / "moneypuck" / "team_games.csv.gz"
P = V.P


def mp_long():
    d = pd.read_csv(MPF)
    d["seas"] = d.season * 10000 + d.season + 1
    d["side"] = np.where(d.home_or_away.str.upper() == "HOME", "h", "a")
    out = {}
    for sit, f, a in (("5on5", "flurryScoreVenueAdjustedxGoalsFor", "flurryScoreVenueAdjustedxGoalsAgainst"),
                      ("all", "scoreVenueAdjustedxGoalsFor", "scoreVenueAdjustedxGoalsAgainst")):
        x = d[d.situation == sit][["game_id", "seas", "side", f, a]].rename(columns={f: "xf", a: "xa"})
        out[sit] = x
    return out


def shrunk_from(L, xf, xa, done, prior_tot, m=P["m_prior"], regress=P["regress"]):
    """V._shrunk_season with the prior from a given {(season, side-agnostic team): share} table."""
    L = L.assign(_f=np.where(done, xf, 0.0), _a=np.where(done, xa, 0.0))
    g = L.groupby(["season", "team"])
    cf = g._f.transform(lambda s: s.shift(1).fillna(0).cumsum())
    ca = g._a.transform(lambda s: s.shift(1).fillna(0).cumsum())
    prior = np.array([0.5 + (1 - regress) * (prior_tot.get((s - 10001, t), 0.5) - 0.5) for s, t in zip(L.season, L.team)])
    return ((cf + m * prior) / (cf + ca + m)).values


def add_features(F, B):
    G = B["G"]
    L = V._long(G)
    MP = mp_long()
    # team id of each MoneyPuck row comes from our own schedule (join on game id and side), so no name mapping
    side_team = {(g_, "h"): h for g_, h in zip(G.gid, G.h)} | {(g_, "a"): a for g_, a in zip(G.gid, G.a)}
    for sit, col in (("5on5", "mp"), ("all", "mpall")):
        x = MP[sit].copy()
        x["team"] = [side_team.get((g_, s_)) for g_, s_ in zip(x.game_id, x.side)]
        # season totals for the prior, every MoneyPuck season (2020-21 included) for teams we can name
        nm = x.dropna(subset=["team"])
        tot = nm.groupby(["seas", "team"])[["xf", "xa"]].sum()
        prior_tot = (tot.xf / (tot.xf + tot.xa)).to_dict()
        # 2020-21 is not in our schedule: carry its team ids over from 2021-22 abbreviations via the 2021-22 rows
        if sit == "5on5":
            d0 = pd.read_csv(MPF)
            d0 = d0[(d0.situation == "5on5") & (d0.season == 2020)]
            ab = pd.read_csv(MPF)
            ab = ab[(ab.situation == "5on5") & (ab.season == 2021)][["game_id", "team", "home_or_away"]]
            ab["side"] = np.where(ab.home_or_away.str.upper() == "HOME", "h", "a")
            ab["tid"] = [side_team.get((g_, s_)) for g_, s_ in zip(ab.game_id, ab.side)]
            abbr = ab.dropna(subset=["tid"]).drop_duplicates("team").set_index("team").tid.to_dict()
            t20 = d0.groupby("team")[["flurryScoreVenueAdjustedxGoalsFor", "flurryScoreVenueAdjustedxGoalsAgainst"]].sum()
            for tm, r in t20.iterrows():
                if tm in abbr:
                    prior_tot[(20202021, abbr[tm])] = r.iloc[0] / (r.iloc[0] + r.iloc[1])
            prior20 = prior_tot
        key = x.set_index(["game_id", "team"])[["xf", "xa"]]
        key = key[~key.index.duplicated()]
        idx = list(zip(L.gid, L.team))
        xf = key.xf.reindex(idx).values; xa = key.xa.reindex(idx).values
        done = L.win.notna().values & ~np.isnan(xf)
        L[col] = shrunk_from(L, np.nan_to_num(xf), np.nan_to_num(xa), done, prior_tot)
        print(f"MoneyPuck {sit}: matched {np.isfinite(xf).sum()} of {len(L)} team-games "
              f"({L.win.notna().sum()} finished)", flush=True)
    # house rating with a MoneyPuck prior for 2021-22 only (later seasons: the house prior as shipped)
    S = V.team_game_shots(B["sh"], B.get("sw"))
    hx = S.reindex(list(zip(L.gid, L.team)))
    hdone = L.win.notna().values & hx.x5.notna().values
    tot = pd.DataFrame({"season": L.season, "team": L.team, "f": hx.x5.values, "a": hx.x5_a.values})[hdone].groupby(["season", "team"]).sum()
    house_prior = (tot.f / (tot.f + tot.a)).to_dict()
    house_prior.update({k: v for k, v in prior20.items() if k[0] == 20202021})
    L["hp"] = shrunk_from(L, hx.x5.fillna(0).values, hx.x5_a.fillna(0).values, hdone, house_prior)
    for col in ("mp", "mpall", "hp"):
        w = L.pivot_table(index="gid", columns="side", values=col)
        F[col + "_gap"] = (w.h - w.a).reindex(F.index).values
    F["mp_all_gap"] = F.pop("mpall_gap")
    F["mp_prior"] = F.pop("hp_gap")
    F["xg_mix_gap"] = (F.xg_gap + F.mp_gap) / 2
    return F


if __name__ == "__main__":
    F = add_features(R.F, R.B)
    R.F = F
    say = R.say
    say("# MoneyPuck xG in the NHL pregame win chance", "", __doc__.strip(), "")
    miss = R.done & F.mp_gap.isna().values
    say(f"Finished games without a MoneyPuck match: {int(miss.sum())}", "")
    pool = Pool(4)
    base = V.FEATS_ERIC
    swap = lambda new: [new if f == "xg_gap" else f for f in base]
    models = {
        "v3 as shipped": base,
        "v3, house xG swapped for MoneyPuck 5v5": swap("mp_gap"),
        "v3 + MoneyPuck 5v5": base + ["mp_gap"],
        "v3 + MoneyPuck all situations": base + ["mp_all_gap"],
        "v3, house and MoneyPuck xG averaged": swap("xg_mix_gap"),
        "v3, house xG with a MoneyPuck 2020-21 prior": swap("mp_prior"),
    }
    P_ = {k: R.tuned(v, pool=pool)[0] for k, v in models.items()}
    m = R.done.copy()
    for p in P_.values(): m &= ~np.isnan(p)
    y = R.y; sea = F.season.values
    say("| Model | " + " | ".join(R.label(s) for s in R.ALL) + " | Test (25-26 + 26-27) | All | Brier all |",
        "|---|" + "---|" * (len(R.ALL) + 3))
    for k, p in P_.items():
        cells = [f"{R.ll_vec(y[m & (sea == s)], p[m & (sea == s)]).mean():.4f}" for s in R.ALL]
        kt = m & np.isin(sea, R.TEST)
        say(f"| {k} | " + " | ".join(cells) + f" | {R.ll_vec(y[kt], p[kt]).mean():.4f} | {R.ll_vec(y[m], p[m]).mean():.4f} | "
            f"{np.mean((p[m] - y[m]) ** 2):.4f} |")
    say("", "Paired log-loss gain against v3 as shipped (thousandths, negative = better, 95% bootstrap over games):", "",
        "| Model | 2026-27 | 2025-26 | Test pooled | All seasons | Passes Eric's rule |", "|---|---|---|---|---|---|")
    b = P_["v3 as shipped"]
    for k, p in P_.items():
        if k == "v3 as shipped": continue
        g27, g26, gt, ga = (R.paired(p, b, s, m) for s in ([20262027], [20252026], R.TEST, R.ALL))
        say(f"| {k} | {R.fmt(g27)} | {R.fmt(g26)} | {R.fmt(gt)} | {R.fmt(ga)} | {'yes' if gt[2] < 0 else 'no'} |")
    say("", f"Games scored: {int(m.sum())}")
    (R.C.OUT / "moneypuck_review.md").write_text("\n".join(R.out))
