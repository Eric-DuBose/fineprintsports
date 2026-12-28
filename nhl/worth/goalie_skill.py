"""How good is a goalie, and how sure are we? Goals saved above expected per expected goal faced, against an average goalie.

python3 nhl/worth/goalie_skill.py --fit      learn the settings from 2005-06 to 2020-21 (data/goalie_skill.json)
python3 nhl/worth/goalie_skill.py --test     grade them on every half season since January 2022
python3 nhl/worth/goalie_skill.py --frozen   grade the ratings frozen on Dec 27, 2026, once, after the regular season
python3 nhl/worth/goalie_skill.py            this season's goalies

His skill is a hidden number that drifts from season to season (a Kalman filter). Every season moves the estimate, busy seasons move it more, and a goalie with a
short record stays near average for his age. The age curve is learned with it. Before 2021-22 there is no shot data, so saves above the league's average rate stand in.
The settings never see a season after 2020-21, so everything since is a fair test. Paper: docs/whitepapers/nhl-goalie-skill.md.
"""
import argparse, functools, json, os, pathlib, sys
os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np, pandas as pd
from scipy.optimize import minimize

HERE = pathlib.Path(__file__).parent; sys.path[:0] = [str(HERE.parent / "contracts"), str(HERE.parent / "players")]
import card_facts as CF, goalies as G  # noqa: E402

FILE = HERE / "data/goalie_skill.json"; YEARS = np.arange(2005, 2026); LEARN = 16                 # 2005-06 to 2020-21
SHOTS, FACED = 28, 2.9                                                                             # shots and expected goals a start, to put saves and goals saved on one scale
START = dict(keep=3., drift=np.log(.0005), spread=np.log(.002), level=0., age=0., age2=0., noise=np.log(.95))
aged = lambda p, a: p["level"] + p["age"] * (a - 27) / 5 + p["age2"] * ((a - 27) / 5) ** 2


@functools.lru_cache(1)
def old():
    """Every goalie since 2005-06: saves above average and expected goals faced, goalie by season, and his age in mid-season."""
    s, lg, born = G.seasons(); s = s[(s.gp > 0) & s.sv_pct.notna() & s.player_id.isin(born.index)]; s = s.assign(r=(s.sv_pct - s.season.map(lg)) * SHOTS * s.gp, x=s.gp * FACED); ids = np.sort(s.player_id.unique()); b = pd.to_datetime(born); b = b.dt.year + b.dt.dayofyear / 365
    t = lambda c: s.pivot_table(index="player_id", columns="season", values=c, aggfunc="sum").reindex(index=ids, columns=YEARS).fillna(0).values
    return ids, t("r"), t("x"), YEARS[None] + 1.04 - b.reindex(ids).values[:, None], b


def follow(p, R, X, AGE, step=1., noise=None, state=None):
    """Runs the filter over the columns of R and X. Returns the score to minimize, the forecast before each column, its variance, and the state after the last one."""
    keep = (1 / (1 + np.exp(-p["keep"]))) ** step; drift, spread = np.exp(p["drift"]) * step, np.exp(p["spread"]); noise = noise or np.exp(p["noise"]); n, m = X.shape
    th, P, seen = state or (np.zeros(n), np.full(n, spread), np.zeros(n, bool)); score = 0.; F, V = np.zeros((n, m)), np.zeros((n, m))
    for j in range(m):
        on = X[:, j] > 0; F[:, j], V[:, j] = aged(p, AGE[:, j]) + th, P; v = P + noise / np.maximum(X[:, j], .1); e = np.where(on, R[:, j] / np.maximum(X[:, j], 1e-9) - F[:, j], 0); score += .5 * (np.log(v) + e * e / v)[on].sum()
        k = np.where(on, P / v, 0); seen = seen | on; th = keep * (th + k * e); P = np.where(seen, keep ** 2 * (1 - k) * P + drift, spread)
    return score, F, V, (th, P, seen)


def fit():
    ids, R, X, AGE, _ = old(); R, X, AGE = R[:, :LEARN], X[:, :LEARN], AGE[:, :LEARN]; x0 = np.array(list(START.values())); wide = np.array([3, 3, 3, 1, 1, 1, 1])
    loss = lambda v: follow(dict(zip(START, v)), R, X, AGE)[0] + .02 * (((v - x0) / wide) ** 2).sum(); r = min((minimize(loss, x0 + k, method="BFGS") for k in (0, -.5)), key=lambda r: r.fun)
    FILE.write_text(json.dumps(dict(learned="2005-06 to 2020-21", goalies=int((X > 0).any(1).sum()), seasons=int((X > 0).sum()), settings=dict(zip(START, r.x.round(5))), se=dict(zip(START, np.sqrt(np.diag(r.hess_inv)).round(5)))), indent=1) + "\n"); print(FILE.read_text())


settings = functools.lru_cache(1)(lambda: json.loads(FILE.read_text())["settings"])


@functools.lru_cache(4)
def spare(first=2008, last=2020):
    """A goalie any team could have used: 23 or older and outside the 64 expected busiest before the season. Goals he saves against an average goalie per expected goal, and the standard error."""
    ids, R, X, AGE, _ = old(); n = X / X.sum(0); a = b = 0
    for j in range(first - 2005, last - 2004):
        out = np.ones(len(ids), bool); out[np.argsort(-(n[:, j - 1] + .4 * n[:, j - 2]), kind="stable")[:64]] = False; out &= (X[:, j] > 0) & (AGE[:, j] >= 23); a, b = a + R[out, j].sum() - X[out, j].sum() * R[:, j].sum() / X[:, j].sum(), b + X[out, j].sum()
    return float(a / b), float((np.exp(settings()["noise"]) / b) ** .5)


@functools.lru_cache(1)
def nights():
    L = CF.league()[0]; d = L[L.pos == "G"]; return pd.DataFrame(dict(player_id=d.player_id.values, day=pd.to_datetime(d.date).values, r=d.gsae.values, x=d.xga.values, a=d.xga.values - d.gsae.values))


def halves(on):
    """Half seasons since 2021-22 that started before a date: the days they start (September 1 and January 1)."""
    return [d for y in range(2021, pd.Timestamp(on).year + 1) for d in (pd.Timestamp(y, 1, 1), pd.Timestamp(y, 9, 1)) if pd.Timestamp(2021, 9, 1) <= d < pd.Timestamp(on)]


def rate(on, p=None):
    """Every goalie on a date, from games before it: skill (against an average goalie, more is better) and its variance. An unseen goalie is not in the table."""
    p = p or settings(); on = pd.Timestamp(on); ids, R, X, AGE, born = old(); d = nights(); d = d[d.day < on]; H = halves(on); A = np.union1d(ids, d.player_id); at = np.searchsorted(A, ids); n = len(A)
    _, _, _, (t0, P0, s0) = follow(p, R[:, :LEARN], X[:, :LEARN], AGE[:, :LEARN]); th, P, seen = np.zeros(n), np.full(n, np.exp(p["spread"])), np.zeros(n, bool); th[at], P[at], seen[at] = np.where(s0, t0, 0), np.where(s0, P0, np.exp(p["spread"])), s0
    b = born.reindex(A).fillna(born.median()).values; years = lambda t: t.year + t.dayofyear / 365 + .2 - b
    if H:
        j = np.searchsorted(np.array(H, "datetime64[ns]"), d.day.values.astype("datetime64[ns]"), side="right") - 1; g = lambda c: d.groupby(["player_id", j])[c].sum().unstack().reindex(index=A, columns=range(len(H))).fillna(0).values
        r, x = g("r"), g("x"); r = r - x * r.sum(0) / np.maximum(x.sum(0), 1e-9); _, _, _, (th, P, seen) = follow(p, r, x, np.stack([years(t) for t in H], 1), .5, 1., (th, P, seen))      # 1: goals on a set of shots spread like a Poisson count
    return pd.DataFrame(dict(skill=aged(p, years(on)) + th, var=P, age=years(on) - .2, form=th), pd.Index(A, name="player_id"))[seen]


def change(age, form, years, p=None):
    """What his skill should be some years from now: his age curve moves, and his distance from it shrinks."""
    p = p or settings(); return aged(p, age + years) + form * (1 / (1 + np.exp(-p["keep"]))) ** years


def tests(first="2022-01-01", p=None):
    """Each half season since then, forecast from the games before it."""
    d = nights(); out = []; H = halves(d.day.max() + pd.Timedelta(days=1)); H = [h for h in H if h >= pd.Timestamp(first)]
    for a, b in zip(H, H[1:] + [d.day.max() + pd.Timedelta(days=1)]):
        y = d[(d.day >= a) & (d.day < b)].groupby("player_id")[["x", "a"]].sum(); s = rate(a, p); y["x"] *= y.a.sum() / y.x.sum(); y["skill"] = s.skill.reindex(y.index); y["var"] = s["var"].reindex(y.index); new = y.skill.isna(); f = aged(p or settings(), 25); y.loc[new, "skill"], y.loc[new, "var"] = f, np.exp((p or settings())["spread"])
        y = y[y.x > 0]; y["skill"] -= np.average(y.skill, weights=y.x); out.append(y.assign(half=str(a.date())))
    return pd.concat(out)


def grade(T, draws=3000):
    """Slope (1 is right), share of squared error removed against calling everyone average, and Poisson deviance gained, each with a 95% interval that resamples goalies."""
    y, q, w = 1 - T.a / T.x, T.skill, T.x; pay = lambda m: 2 * (np.where(T.a > 0, T.a * np.log(np.maximum(T.a, 1e-9) / m), 0) - (T.a - m)); c = np.stack([w * q * y, w * q * q, w * (y * y - (y - q) ** 2), w * y * y, pay(w) - pay(w * np.exp(-q))], 1)
    i, _ = pd.factorize(T.index); S = np.zeros((i.max() + 1, 5)); np.add.at(S, i, c); g = np.random.default_rng(0); B = np.array([S[g.integers(0, len(S), len(S))].sum(0) for _ in range(draws)]); s = S.sum(0)
    f = lambda t: np.stack([t[..., 0] / t[..., 1], t[..., 2] / t[..., 3], t[..., 4]], -1); return f(s), np.percentile(f(B), [2.5, 97.5], axis=0)


def test():
    for first, name in (("2022-01-01", "every half season since January 2022"), ("2023-09-01", "since September 2023")):
        T = tests(first); v, (lo, hi) = grade(T); z = (1 - T.a / T.x - T.skill) / np.sqrt(T["var"] + 1 / T.x); print(f"{name}: {len(T)} goalie halves, {T.index.nunique()} goalies. Slope {v[0]:.2f} [{lo[0]:.2f}, {hi[0]:.2f}], error removed {v[1]:.1%} [{lo[1]:.1%}, {hi[1]:.1%}], deviance {v[2]:.1f} [{lo[2]:.1f}, {hi[2]:.1f}], "
              f"80% ranges held {(z.abs() < 1.2816).mean():.0%}")


def frozen(write=False):
    """The one clean test (Model Reviewer). Ratings frozen on Dec 27, 2026 against the games after it, beside the simple rating in goalie_candidate.py. A goalie with no rating counts as average.
    Dollars come off the cards if error removed is below 0 on the new games and the interval over every half since 2022 includes 0. The rating stops being provisional when the new games alone
    give an interval above 0 and a slope interval that holds 1; if half a season cannot say, freeze again before 2027-28 and pool the two."""
    import goalie_candidate as K; f = HERE / "data/goalie_skill_frozen.csv"
    if write: rate(K.FROZEN)[["skill", "var"]].round(6).to_csv(f); return print("frozen")
    if pd.Timestamp.now() < pd.Timestamp(K.DUE): return print(f"Not graded before {K.DUE}")
    d = nights(); y = d[(d.day >= K.FROZEN) & (d.day < K.DUE)].groupby("player_id")[["x", "a"]].sum(); y["x"] *= y.a.sum() / y.x.sum(); y = y[y.x > 0]; got = {}
    for n, r in (("skill model", pd.read_csv(f, index_col=0).skill), ("simple rating", pd.read_csv(K.FILE, index_col=0).rating)):
        r = r.reindex(y.index); r = r.fillna(np.average(r.fillna(0), weights=y.x * r.notna())); v, (lo, hi) = got[n] = grade(y.assign(skill=r - np.average(r, weights=y.x))); print(f"{n}: slope {v[0]:.2f} [{lo[0]:.2f}, {hi[0]:.2f}], error removed {v[1]:.1%} [{lo[1]:.1%}, {hi[1]:.1%}]")
    v, (lo, hi) = got["skill model"]; t = tests(); a, (low, _) = grade(t[t.half < K.DUE]); print(f"every half since 2022, skill model: error removed {a[1]:.1%}, interval from {low[1]:.1%}")
    print("DECISION: " + ("take goalie dollars off the cards" if v[1] < 0 and low[1] < 0 else "no longer provisional" if lo[1] > 0 and lo[0] <= 1 <= hi[0] else "dollars stay, still provisional: freeze again before 2027-28 and pool the two"))


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--fit", action="store_true"); a.add_argument("--test", action="store_true"); a.add_argument("--frozen", action="store_true"); a = a.parse_args()
    if a.fit: fit()
    elif a.test: test()
    elif a.frozen: frozen()
    else:
        d = nights(); now = d[d.day >= "2026-09-01"].groupby("player_id").size(); s = rate(d.day.max() + pd.Timedelta(days=1)).reindex(now[now >= 8].index); s["skill"] -= np.average(s.skill, weights=now.reindex(s.index)); s.insert(0, "name", CF.league()[2].name.reindex(s.index)); print(s.assign(give=1.28 * s["var"] ** .5).sort_values("skill", ascending=False)[["name", "age", "skill", "give"]].round(3).to_string())
