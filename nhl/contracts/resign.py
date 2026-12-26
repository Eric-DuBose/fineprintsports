"""What it should cost to re-sign an NHL player: yearly salary (AAV) and length, with a range.

python3 nhl/contracts/resign.py "Kucherov" 2027      estimate for a deal that starts in 2027-28
python3 nhl/contracts/resign.py --backtest           forward test: learn from earlier summers, price the next one

Learns from signings.csv (hand-entered from news reports, summers 2024 to 2026). The target is the AAV as a share of the
average salary cap over the deal's first three seasons, using the cap path teams could see when they signed, so a rising
cap raises the price. Features are what was known at signing: recent play (older games count less), ice time, games
played, age when the deal starts, and whether he could be an unrestricted free agent. Half ridge regression, half
boosted trees; the length is estimated first and fed to the price. Goalies have their own, much smaller, model.
Whitepaper: docs/whitepapers/nhl-resign-cost.md.
"""
import argparse, datetime as dt, functools, json, pathlib, sys
import numpy as np, pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "nhl/players")]
import card_facts as CF  # noqa: E402

HERE = pathlib.Path(__file__).parent
GROW = .05                                     # a season nobody has given a number for: the last known cap plus 5% a year
# Ceilings by season start, as they were known or projected when each summer's deals were signed. $M.
KNOWN = {2024: {2024: 88.0}, 2025: {2025: 95.5, 2026: 104.0, 2027: 113.5}, 2026: {2026: 104.0, 2027: 113.5}}
NOW = {2026: 104.0, 2027: 113.5, 2028: 127.5}  # set; league projection; the league's first estimate, reported September 2026
PAST = {2016: 73.0, 2017: 75.0, 2018: 79.5, 2019: 81.5, 2020: 81.5, 2021: 81.5, 2022: 82.5, 2023: 83.5, 2024: 88.0, 2025: 95.5}
NEWS = [("2025-01-31", 2024, {2024: 88.0, 2025: 95.5, 2026: 104.0, 2027: 113.5}), ("2026-09-26", 2026, NOW)]   # cap news between summers
MAX_SHARE, MAX_YEARS, FLOOR = .20, 7, .85      # CBA: no deal above 20% of the cap; 7 years with your own team; league minimum
SKATER = dict(half=180, k=40, l=10)            # half-life in days, games of average play mixed in, ridge penalty: picked by cross-validation
GOALIE = dict(half=365, k=40, l=10)
BIG = 5.0                                      # the range is measured separately for estimates of $5M and up
AVG = {"D": dict(g=.05, a=.17, ixg=.06, toi=1050), "F": dict(g=.13, a=.18, ixg=.14, toi=840)}


def ceiling(season, path):
    top = max(path)
    return path[season] if season in path else path[top] * (1 + GROW) ** (season - top)


def path_at(summer, signed):
    """The cap path teams could see on the day a deal was signed."""
    return next((p for day, s, p in NEWS if s == summer and signed >= day), KNOWN[summer])


ahead = lambda start, path: float(np.mean([ceiling(start + i, path) for i in range(3)]))


@functools.lru_cache(1)
def games():
    L, _, _ = CF.league()
    d = L[["player_id", "date", "goals", "assists", "ixg", "toi_sec", "gsae", "shots_against", "goals_against", "starter"]].copy()
    d["day"] = pd.to_datetime(d.date)
    league = d.groupby("day").size() / (32 * 20) * 1.0        # team games a day, as a share of one full league round
    return dict(tuple(d.groupby("player_id"))), league


@functools.lru_cache(1)
def people():
    b = pd.read_csv(CF.PD / "bios.csv", parse_dates=["birth_date"]).set_index("player_id")
    return b, dict(tuple(pd.read_csv(CF.PD / "careers.csv").groupby("player_id")))


def features(pid, pos, on, start, half, k):
    """What was known about a player on a date, for a deal that starts July 1 of `start`."""
    by, league = games(); b, car = people()
    d = by.get(pid); on = pd.Timestamp(on)
    d = d[d.day < on] if d is not None else pd.DataFrame(columns=["day"])
    w = .5 ** ((on - d.day).dt.days / half) if len(d) else pd.Series(dtype=float)
    past = league[league.index < on]; sched = (past * .5 ** ((on - past.index).days / half)).sum()
    W = w.sum(); s = lambda c: float((w * d[c]).sum()) if len(d) else 0.
    age = (pd.Timestamp(start, 7, 1) - b.birth_date[pid]).days / 365.25
    c = car.get(pid, pd.DataFrame(columns=["season", "gp"])); this = on.year if on.month >= 7 else on.year - 1   # season under way or next up
    c = c[c.season // 10000 < this]
    done = int((c.gp >= (30 if pos == "G" else 40)).sum()) + start - this       # seasons of service by the time the deal starts
    f = dict(age=age, a27=max(age - 27, 0), a32=max(age - 32, 0), a36=max(age - 36, 0), ufa=float(age >= 27 or done >= 7),
             service=done, avail=W / sched, career=np.log1p(c.gp.sum()))
    if pos == "G":
        f.pop("a36")                                                           # a handful of deals that late: they taught it that price rises with age
        f.update(gsae=s("gsae") / (W + k), sv=(s("shots_against") - s("goals_against") + .9 * k * 28) / (s("shots_against") + k * 28), st=s("starter") / sched)
        return f
    D = float(pos == "D"); a = AVG["D" if D else "F"]
    r = {n: (s(c) + a[n] * k) / (W + k) for n, c in (("g", "goals"), ("a", "assists"), ("ixg", "ixg"), ("toi", "toi_sec"))}
    x = dict(g=r["g"] ** .5, a=r["a"] ** .5, ixg=max(r["ixg"], 0) ** .5, toi=r["toi"] / 1000)
    for n, v in x.items(): f[n] = v; f[n + "D"] = v * D
    p = r["g"] + r["a"]
    f.update(D=D, toi2=x["toi"] ** 2, pufa=p * f["ufa"], pyoung=p * (age < 25))
    return f


@functools.lru_cache(1)
def signings():
    S = pd.read_csv(HERE / "signings.csv")
    S["ahead"] = [ahead(r.start, path_at(r.summer, r.signed)) for r in S.itertuples()]
    return S


@functools.lru_cache(None)
def table(goalie, half, k):
    S = signings(); S = S[S.pos.eq("G") == goalie]
    return pd.DataFrame([features(r.player_id, r.pos, r.signed, r.start, half, k) for r in S.itertuples()], S.index).drop(columns="service")


def learn(X, y, Xe, goalie, l, trees=3):
    r = make_pipeline(StandardScaler(), Ridge(l)).fit(X, y).predict(Xe)
    if goalie: return r                                                        # about 50 goalies: too few for trees
    t = [GradientBoostingRegressor(n_estimators=150, max_depth=2, learning_rate=.05, min_samples_leaf=8, subsample=.7, random_state=s).fit(X, y).predict(Xe) for s in range(trees)]   # averaged over random seeds
    return (r + np.mean(t, 0)) / 2


def level(S, est):
    """How far the latest summer's prices ran above or below the pooled model, shrunk by how much summers really differ."""
    r = np.log(S.aav / est); g = r.groupby(S.summer); m, se2 = g.mean() - r.mean(), g.var() / g.size()
    if len(m) < 2: return 1.
    t2 = max(m.var() - se2.mean(), 0)
    return float(np.exp(m.iloc[-1] * t2 / (t2 + se2.iloc[-1])))


def price(X, S, Xe, ahead_e, cap_e, goalie, l, trend=True):
    """(AAV, years) for the rows of Xe, learned from the signings S with features X."""
    X, Xe, yr, folds = X.copy(), Xe.copy(), S.years.astype(float).clip(1, 8), list(GroupKFold(5).split(X, groups=S.player_id))
    est, own = pd.Series(0., S.index), pd.Series(0., S.index)                  # each training deal's length, then price, estimated without it
    for a, h in folds: est.iloc[h] = learn(X.iloc[a], yr.iloc[a], X.iloc[h], goalie, l)
    te = learn(X, yr, Xe, goalie, l, 40).clip(1, 8)
    X["years"], Xe["years"] = est.clip(1, 8), te
    y = np.sqrt(S.aav / S.ahead); back = lambda v: v.clip(.05) ** 2
    up = 1.
    if trend:
        for a, h in folds: own.iloc[h] = back(learn(X.iloc[a], y.iloc[a], X.iloc[h], goalie, l)) * S.ahead.iloc[h]
        up = level(S, own)
    v = back(learn(X, y, Xe, goalie, l, 40)) * ahead_e * up                    # with only a few seeds one player's price swung by $0.5M
    return np.clip(v, FLOOR, MAX_SHARE * np.asarray(cap_e)), te


def forward(goalie, flat=False, trend=True):
    """Price each summer from the ones before it. flat=True ignores future cap growth (the starting cap only)."""
    o = GOALIE if goalie else SKATER; S = signings().copy(); S = S[S.pos.eq("G") == goalie]; X = table(goalie, o["half"], o["k"]); out = []
    S["cap"] = [ceiling(r.start, path_at(r.summer, r.signed)) for r in S.itertuples()]
    if flat: S["ahead"] = S.cap
    for t in (2025, 2026):
        a, b = S.summer < t, S.summer == t
        v, y = price(X[a], S[a], X[b], S[b].ahead.values, S[b].cap.values, goalie, o["l"], trend)
        out.append(S[b].assign(est=v, est_years=y))
    return pd.concat(out)


def estimate(pid, pos, start, on=None, path=None):
    """The model's price for a new deal starting July 1 of `start`, from his play before `on` and the cap path known then (default: now)."""
    path = path or NOW
    G = pos == "G"; o = GOALIE if G else SKATER; S = signings(); keep = S.pos.eq("G").eq(G) & (S.player_id != pid); S = S[keep]   # never learns from his own deals
    on = on or (dt.date.fromisoformat(str(CF.league()[0].date.max())) + dt.timedelta(1)).isoformat()
    Xe = pd.DataFrame([features(pid, pos, on, start, o["half"], o["k"])]); cap = ceiling(start, path); done = Xe.pop("service")[0]
    v, y = price(table(G, o["half"], o["k"]).loc[S.index], S, Xe, ahead(start, path), [cap], G, o["l"])
    v = float(v[0]); q = json.loads((HERE / "range.json").read_text())["goalies" if G else "skaters $5M+" if v >= BIG else "skaters under $5M"]
    top = MAX_SHARE * cap
    years = int(np.clip(round(float(y[0])), 1, MAX_YEARS)); age = float(Xe.age[0])
    return dict(aav=v, lo=max(v * q["lo"], FLOOR), hi=min(v * q["hi"], top), years=years, share=v / cap, cap=cap, start=start, cap_known=start in path,
                age=age, ufa=bool(Xe.ufa[0]), held=q["held"], tested=q["tested"], deals=q["deals"], ufa_end=bool(age + years >= 27 or done + years >= 7))


def contract(pid, pos, season):
    """Deals on file for a player (contracts.csv, then signings.csv) and the model's price for his next one. season = the starting year now.

    now: the deal he is on. next: a signed deal that has not started. model: the price of his next deal; when that one is already
    signed, the price on the day he signed it. All None when nobody has entered his current deal, because then we don't know when it ends.
    Goalies get no price for now: too few sign to give an honest range (Model Reviewer, Dec 26 2026)."""
    A = pd.read_csv(HERE / "contracts.csv"); B = signings()
    rows = [dict(start=int(r.start), years=int(r.years), aav=float(r.aav), signed=r.signed, summer=getattr(r, "summer", None)) for d in (B, A) for r in d[d.player_id == pid].itertuples()]
    deals = list({d["start"]: d for d in rows}.values())
    for d in deals:
        d["end"] = d["start"] + d["years"]                                     # the summer it runs out
        d["share"], d["cap"], d["cap_known"] = d["aav"] / ceiling(d["start"], PAST | NOW), ceiling(d["start"], PAST | NOW), d["start"] in PAST | NOW
        f = features(pid, pos, f"{season}-10-01", d["end"], 365, 40); d["age"], d["ufa"] = int(f["age"]), bool(f["ufa"])
    now = max((d for d in deals if d["start"] <= season < d["end"]), key=lambda d: d["start"], default=None)
    nxt = min((d for d in deals if d["start"] > season), key=lambda d: d["start"], default=None)
    if not now: return dict(cap_now=ceiling(season, NOW), now=None, next=nxt, model=None)
    if nxt and not nxt["summer"]: raise SystemExit(f"{pid}: a next deal belongs in signings.csv, so it can be priced on the day he signed")
    m = None if pos == "G" else estimate(pid, pos, nxt["start"], nxt["signed"], path_at(nxt["summer"], nxt["signed"])) if nxt else estimate(pid, pos, now["end"])
    return dict(cap_now=ceiling(season, NOW), now=now, next=nxt, model=m)


def backtest():
    """Forward test, against two simpler rules, and the 80% range the card prints (saved to range.json)."""
    out = {}; rng = np.random.default_rng(7)
    for G, name in ((False, "skaters"), (True, "goalies")):
        f = forward(G); alt = {"no future cap growth": forward(G, flat=True), "no latest-summer level": forward(G, trend=False)}
        r = np.log(f.aav / f.est)
        for band, d in ({"goalies": r} if G else {"skaters under $5M": r[f.est < BIG], "skaters $5M+": r[f.est >= BIG]}).items():
            lo, mid, hi = np.exp(d.quantile([.1, .5, .9])); out[band] = dict(lo=round(lo, 3), hi=round(hi, 3), n=len(d))
            print(f"{band}: {len(d)} deals, real price over estimate: 10% {lo:.2f}, middle {mid:.2f}, 90% {hi:.2f}")
        mean = lambda d: (d.est - d.aav).abs()
        for t in (2025, 2026):
            d = f[f.summer == t]; m = signings(); m = m[(m.summer < t) & (m.pos.eq("G") == G)].aav.median()
            print(f"{name} {t}: {len(d)} deals, typical miss ${mean(d).median():.2f}M, average miss ${mean(d).mean():.2f}M (everyone at the median: ${(d.aav - m).abs().mean():.2f}M), "
                  f"bias {(d.est - d.aav).mean():+.2f}M, log R2 {1 - (np.log(d.aav / d.est) ** 2).sum() / ((np.log(d.aav) - np.log(d.aav).mean()) ** 2).sum():.2f}, length off by {(d.est_years - d.years).abs().mean():.1f} years")
        for n, g in alt.items():
            d = (mean(g) - mean(f)).values; b = [rng.choice(d, len(d)).mean() for _ in range(4000)]
            print(f"  against {n}: average miss {mean(g).mean():.3f} -> {mean(f).mean():.3f}M, gain {d.mean():+.3f} [{np.quantile(b, .025):+.3f}, {np.quantile(b, .975):+.3f}]")
        for band, i in ({"goalies": f.est > 0} if G else {"skaters under $5M": f.est < BIG, "skaters $5M+": f.est >= BIG}).items():
            a, z = r[i & (f.summer == 2025)].quantile([.1, .9]), r[i & (f.summer == 2026)]
            out[band].update(held=int(((z >= a[.1]) & (z <= a[.9])).sum()), tested=len(z), deals=int((signings().pos.eq("G") == G).sum()))
            print(f"  {band}: a range set on 2025 holds {((z >= a[.1]) & (z <= a[.9])).mean():.0%} of {len(z)} deals in 2026, {(z > a[.9]).mean():.0%} above")
    (HERE / "range.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("who", nargs="*"); ap.add_argument("--backtest", action="store_true"); a = ap.parse_args()
    if a.backtest: backtest()
    else:
        pid = CF.find(" ".join(a.who[:-1])); L = CF.league()[0]
        print(json.dumps(estimate(pid, L[L.player_id == pid].pos.iloc[-1], int(a.who[-1])), indent=1))
