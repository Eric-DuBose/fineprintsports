"""What it should cost to re-sign an NHL player: one yearly salary (AAV) and one length, from his rank and what the market pays that rank.

python3 nhl/contracts/resign.py "Kucherov" 2027      price for a deal that starts in 2027-28
python3 nhl/contracts/resign.py --backtest           forward test: learn from earlier summers, price the next one

1. Rank every active player at his position on the day of the deal. The weights on each part of his game are learned from pay.
2. Learn what teams paid each rank, as a share of the salary cap they could see coming, by position, age and free agency (signings.csv).
3. Move his play from today to the summer the deal starts, the way players his age have changed since 2005-06 (later.py).
4. If he is reported to have refused an offer (offers.csv), the price is the middle of the outcomes above that offer.
Whitepaper: docs/whitepapers/nhl-resign-cost.md.
"""
import argparse, datetime as dt, functools, json, pathlib, sys
from statistics import NormalDist
import numpy as np, pandas as pd
from sklearn.linear_model import PoissonRegressor, Ridge
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "nhl/players"), str(ROOT / "nhl/contracts")]
import card_facts as CF  # noqa: E402
import goalies, later  # noqa: E402

HERE = pathlib.Path(__file__).parent
# Ceilings by season start, as they were known or projected when each summer's deals were signed. $M.
KNOWN = {2024: {2024: 88.0}, 2025: {2025: 95.5, 2026: 104.0, 2027: 113.5}, 2026: {2026: 104.0, 2027: 113.5}}
NOW = {2026: 104.0, 2027: 113.5, 2028: 127.5}  # set; league projection; the league's first estimate, reported September 2026
PAST = {2005: 39.0, 2016: 73.0, 2017: 75.0, 2018: 79.5, 2019: 81.5, 2020: 81.5, 2021: 81.5, 2022: 82.5, 2023: 83.5, 2024: 88.0, 2025: 95.5}
GROW = (PAST[2025] / PAST[2005]) ** (1 / 20) - 1   # a season nobody has given a number for grows at the cap's own long-run rate: 4.6% a year from the first cap ($39.0M, 2005-06) to 2025-26
NEWS = [("2025-01-31", 2024, {2024: 88.0, 2025: 95.5, 2026: 104.0, 2027: 113.5}), ("2026-09-26", 2026, NOW)]   # cap news between summers
MAX_SHARE, MAX_YEARS, FLOOR = .20, 7, .85      # CBA: no deal above 20% of the cap; 7 years with your own team (8 before NEW_CBA); league minimum
NEW_CBA = "2026-09-16"
HALF, K = 365, 40                              # half-life of a game in days, picked by cross-validation; games of average play mixed in
TOP = {"F": 60, "D": 30, "G": 10}              # "star" in the tests: about two forwards and one defenseman a team
FLAT = 200                                     # how gently the market curve bends near the top, by cross-validation; a better rank never prices lower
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
    d = L[["player_id", "pos", "date", "goals", "assists", "ixg", "toi_sec", "gsae", "shots_against", "goals_against", "starter"]].copy()
    d["day"] = pd.to_datetime(d.date)
    league = d.groupby("day").size() / (32 * 20) * 1.0        # team games a day, as a share of one full league round
    return d, league


@functools.lru_cache(1)
def people():
    b = pd.read_csv(CF.PD / "bios.csv", parse_dates=["birth_date"]).set_index("player_id")
    return b, dict(tuple(pd.read_csv(CF.PD / "careers.csv").groupby("player_id")))


def status(pid, pos, on, start):
    """His age, service and free-agent status for a deal that starts July 1 of `start`, as known on a date."""
    b, car = people(); on = pd.Timestamp(on)
    age = (pd.Timestamp(start, 7, 1) - b.birth_date[pid]).days / 365.25
    c = car.get(pid, pd.DataFrame(columns=["season", "gp"])); this = on.year if on.month >= 7 else on.year - 1   # season under way or next up
    c = c[c.season // 10000 < this]
    done = int((c.gp >= (30 if pos == "G" else 40)).sum()) + start - this       # seasons of service by the time the deal starts
    return dict(age=age, service=done, ufa=float(age >= 27 or done >= 7))


@functools.lru_cache(1)
def signings():
    S = pd.read_csv(HERE / "signings.csv")
    S["ahead"] = [ahead(r.start, path_at(r.summer, r.signed)) for r in S.itertuples()]
    S["cap"] = [ceiling(r.start, path_at(r.summer, r.signed)) for r in S.itertuples()]
    S["group"] = S.pos.map(group)
    return S.join(pd.DataFrame([status(r.player_id, r.pos, r.signed, r.start) for r in S.itertuples()], S.index))


@functools.lru_cache(None)
def snapshot(on):
    """Every active player's play before a date: recent games count more, and K games of average play are mixed in."""
    d, league = games(); t = pd.Timestamp(on); d = d[(d.day < t) & (d.day > t - pd.Timedelta(days=1200))]
    w = .5 ** ((t - d.day).dt.days / HALF); past = league[(league.index < t) & (league.index > t - pd.Timedelta(days=1200))]
    sched = (past * .5 ** ((t - past.index).days / HALF)).sum()
    c = ["goals", "assists", "ixg", "toi_sec", "gsae", "shots_against", "goals_against", "starter"]
    g = d[c].mul(w, axis=0).assign(w=w).groupby(d.player_id).sum()
    g["group"] = d.groupby("player_id").pos.last().map(lambda p: p if p in "GD" else "F")
    active = d.groupby("player_id").day.max() > t - pd.Timedelta(days=420)
    out = {}
    for G, x in g.groupby("group"):
        n = x.w + K; av = (x.w / sched).clip(0, 1.1)
        if G == "G": out[G] = pd.DataFrame(dict(gsae=x.gsae / n, sv=(x.shots_against - x.goals_against + .9 * K * 28) / (x.shots_against + K * 28), starts=x.starter / sched))
        else:
            r = lambda c, a: (x[c] + AVG[G][a] * K) / n
            out[G] = pd.DataFrame(dict(goals=r("goals", "g") ** .5, assists=r("assists", "a") ** .5, ixg=r("ixg", "ixg").clip(0) ** .5, toi=r("toi_sec", "toi") / 1000, avail=av))
    return out, active


group = lambda pos: pos if pos in ("G", "D") else "F"
PRIME = dict(age=27., ufa=1.)                  # only for the worth model's backtest, which compares itself with the old "Worth at 27" (nhl/worth/backtest.py)
bends = lambda age: dict(a27=(age - 27).clip(0), a32=(age - 32).clip(0), young=(25 - age).clip(0))   # pay by age bends at 25, 27 and 32


def weights(S):
    """How much each part of a player's game moves his pay, with age and free agency held equal. Learned from the signings, one set per position."""
    out = {}
    for G, q in S.groupby("group"):
        Z = pd.DataFrame([snapshot(r.signed)[0][G].loc[r.player_id] for r in q.itertuples()], q.index); n = Z.shape[1]
        B = Z.assign(ufa=q.ufa, **bends(q.age)); s = StandardScaler().fit(B)
        out[G] = (Ridge(5).fit(s.transform(B), np.log(q.aav / q.ahead)).coef_ / s.scale_)[:n]
    return out


def ranks(W, on):
    """Each player's rank at his position (forwards, defensemen, goalies) on a date: one more than the active players ahead of him."""
    plays, active = snapshot(on); out = []
    for G in W:
        v = pd.Series(plays[G].values @ W[G], plays[G].index); a = np.sort(v[active[v.index]])
        out.append(pd.Series(len(a) - np.searchsorted(a, v, side="right") + 1, v.index))
    return pd.concat(out)


def this_season(W, on):
    """Where everyone who has played this season stands on a date, for the odds he is still in the league later: skaters' rank among them, goalies' share of the starts."""
    plays, _ = snapshot(on); t = pd.Timestamp(on); d = games()[0]; seen = set(d.player_id[(d.day < t) & (d.day >= pd.Timestamp(t.year - (t.month < 9), 9, 1))]); out = {"G": plays["G"].starts[plays["G"].index.isin(seen)]}
    for G in set(W) - {"G"}: v = pd.Series(plays[G].values @ W[G], plays[G].index); out[G] = v[v.index.isin(seen)].rank(ascending=False, method="min")
    return out


def with_rank(S, W): return S.assign(rank=pd.concat([ranks(W, on)[q.player_id].set_axis(q.index) for on, q in S.groupby("signed")]))


def curve(S, new):
    """What the skater market curve sees: rank, position, age, free agency, and whether this is the latest summer's market."""
    lr = np.log(S["rank"] * np.where(S.pos == "D", 2, 1) + FLAT); D = S.pos.eq("D") * 1.; a = bends(S.age)
    return pd.DataFrame(dict(lr=lr, D=D, Dlr=D * lr, ufa=S.ufa, ulr=S.ufa * lr, a36=(S.age - 36).clip(0), ylr=a["young"] * lr, new=new * 1., **a))


def book(goalie):
    """The deals a price is learned from: every skater signing on file, or every goalie deal since 2010 (goalies.py)."""
    if goalie: return goalies.history()
    S = signings(); return S[S.pos != "G"]


def fit(S):
    """The market model for one group of signings: (pipeline, inputs, target scale). Skaters in dollars (log link), goalies on the square-root scale, from goalies.py."""
    y = S.aav / S.ahead
    if S.pos.eq("G").any(): X = S[goalies.PLAY + ["ufa", "a27", "a32"]]; return make_pipeline(StandardScaler(), Ridge(3)).fit(X, y ** .5), X
    X = curve(S, S.summer == S.summer.max())
    return make_pipeline(StandardScaler(), PoissonRegressor(alpha=.03 * y.mean(), max_iter=3000)).fit(X, y), X


def comparables(pid, pos, start, on=None, path=None, n=4):
    """The players most like him, each as he was on the day he signed: nearest in goals, assists, expected goals, ice time and games played
    (goalies: goals saved above expected, save percentage, starts), each counted as much as teams pay for it. Same position group, signed earlier, never himself.
    today = that deal's share of the cap in dollars of the season his own deal starts."""
    path = path or NOW; on = on or (dt.date.fromisoformat(str(CF.league()[0].date.max())) + dt.timedelta(1)).isoformat(); G = group(pos)
    S = signings(); S = S[S.pos.eq("G").eq(pos == "G") & (S.player_id != pid) & (S.signed < on)]
    W = weights(S)[G]; S = with_rank(S, weights(S)); S = S[S.group == G].sort_values("signed").drop_duplicates("player_id", keep="last")
    Z = pd.DataFrame([snapshot(r.signed)[0][G].loc[r.player_id] for r in S.itertuples()], S.index); me = snapshot(on)[0][G].loc[pid]
    d = (((Z - me) * W) ** 2).sum(axis=1) ** .5; cap = ceiling(start, path)
    return [dict(id=int(r.player_id), name=r.name, pos=r.pos, summer=int(r.summer), signed=int(r.signed[:4]), start=int(r.start), years=int(r.years), aav=float(r.aav), age=float(r.age), rank=int(r.rank),
                 share=float(r.aav / ceiling(r.start, PAST | NOW)), today=float(r.aav / ceiling(r.start, PAST | NOW) * cap), season=start) for r in S.loc[d.nsmallest(n).index].itertuples(index=False)]


def price(S, E):
    """(AAV, years, rank) for the deals in E, learned from the signings S. The skater curve is fit to dollars, so a star's deal counts as much as it cost.

    E.wait: years from the day his play is measured to the start of the deal, for a deal nobody has signed (0 when missing). His play is aged that far first."""
    wait = E["wait"] if "wait" in E else pd.Series(0., E.index); y = S.years.clip(1, 8)
    if S.pos.eq("G").any():
        fitted, X = fit(S); Xe = goalies.inputs(E, wait)[X.columns]; v = fitted.predict(Xe).clip(.05) ** 2; years = make_pipeline(StandardScaler(), Ridge(10)).fit(X, y).predict(Xe)
        few = (goalies.inputs(E).recent < goalies.FEW).values; usual = [goalies.typical(r.player_id, r.signed) if f else (0, 0) for f, r in zip(few, E.itertuples())]; v = np.where(few, [u[0] for u in usual], v); years = np.where(few, [u[1] for u in usual], years)
        E = with_rank(E, weights(signings().query("pos == 'G'")))              # only to say where he stands among goalies; the price never reads it
    else:
        W = weights(S); S, E = with_rank(S, W), with_rank(E, W); fitted, X = fit(S); now = E.age - wait
        E = E.assign(rank=[later.aged_rank(r, group(p), a, w) if w > 0 else r for r, p, a, w in zip(E["rank"], E.pos, now, wait)]); Xe = curve(E, pd.Series(True, E.index)); v = fitted.predict(Xe)
        years = 1 + make_pipeline(StandardScaler(), PoissonRegressor(alpha=.03 * (y - 1).mean(), max_iter=3000)).fit(X, y - 1).predict(Xe)   # length shrinks by a share for each year of age, so it settles at one year instead of a straight line that misses there
    return np.clip(v * E.ahead, FLOOR, MAX_SHARE * E.cap), years.clip(1, 8), E["rank"]


def forward(goalie):
    """Price each summer from the ones before it."""
    S = signings(); S = S[S.pos.eq("G") == goalie]; M = book(goalie); out = []
    for t in (2025, 2026):
        E = S[S.summer == t]; v, y, r = price(M[M.summer < t], E); out.append(E.assign(est=v, est_years=y, rank=r))
    return pd.concat(out)


def held_out():
    """The latest summer's skater deals, each priced without it but with the rest of that summer known: how the card's prices are made."""
    S = signings(); S = S[S.pos != "G"]; last = S[S.summer == S.summer.max()]; out = []
    for _, i in GroupKFold(8).split(last, groups=last.player_id):
        E = last.iloc[i]; v, y, r = price(S[~S.player_id.isin(E.player_id)], E); out.append(E.assign(est=v, est_years=y, rank=r))
    return pd.concat(out)


def early(years, aging=True):
    """Every deal priced from play measured this many years before he signed, without his own deals: does aging his play beat assuming it holds?"""
    S = signings(); out = []
    for goalie in (False, True):
        T = S[S.pos.eq("G") == goalie]; M = book(goalie); E = T.assign(signed=[(pd.Timestamp(d) - pd.Timedelta(days=round(365.25 * years))).date().isoformat() for d in T.signed]); lead = (pd.to_datetime(T.start.astype(str) + "-07-01") - pd.to_datetime(T.signed)).dt.days.clip(0) / 365.25
        E["wait"] = (years + lead) * aging; seen = {d: snapshot(d)[0] for d in E.signed.unique() if d >= "2022-06-30"}; E = E[[r.signed in seen and r.player_id in seen[r.signed][group(r.pos)].index for r in E.itertuples()]]
        for _, i in GroupKFold(8).split(E, groups=E.player_id):
            e = E.iloc[i]; v, y, r = price(M[~M.player_id.isin(e.player_id)], e); out.append(e.assign(est=v, est_years=y, rank=r))
    return pd.concat(out)


def band(pos, rank, v, few=False):
    """Which test a price is judged by: goalies (at $5M or more, or under, or with too few starts for the model), top players (by rank or an $8M price), everyone else."""
    if pos == "G": return "goalies, few starts" if few else "goalies $5M+" if v >= 5 else "goalies under $5M"
    return "top skaters" if rank <= TOP[group(pos)] or v >= 8 else "other skaters"


def turned_down(pid, start, on):
    """The best offer he is reported to have refused for this deal, by a date (offers.csv, news stories only)."""
    o = pd.read_csv(HERE / "offers.csv"); o = o[(o.player_id == pid) & (o.start == start) & (o.reported <= on)]
    return None if o.empty else o.loc[o.aav.idxmax()]


def above(v, floor, spread):
    """The middle price once we know the deal lands above `floor`: half of the outcomes that beat the refused offer are higher, half lower."""
    z = NormalDist(); p = z.cdf(np.log(floor / v) / spread)
    return v * np.exp(spread * z.inv_cdf((1 + p) / 2))


def estimate(pid, pos, start, on=None, path=None):
    """The model's price for a new deal starting July 1 of `start`, from his play before `on` and the cap path known then (default: now).

    With `on`, he signs that day. Without it he signs the day the deal starts, as 83% of deals on file were (stars often sign earlier), so his play is aged until then.
    rank: where he is now. rank_then: where he should be when it starts. still: the chance he is in the league that season."""
    signed_already = on is not None
    path = path or NOW; on = on or (dt.date.fromisoformat(str(CF.league()[0].date.max())) + dt.timedelta(1)).isoformat()
    S = book(pos == "G"); S = S[(S.player_id != pid) & (S.signed < on)]   # never learns from his own deals or later ones
    f, cap = status(pid, pos, on, start), ceiling(start, path)
    wait = 0. if signed_already else max((pd.Timestamp(start, 7, 1) - pd.Timestamp(on)).days / 365.25, 0.)
    E = pd.DataFrame([dict(player_id=pid, pos=pos, signed=on, start=start, wait=wait, ahead=ahead(start, path), cap=cap, **f)]); W = weights(signings().query("pos == 'G' and player_id != @pid and signed < @on") if pos == "G" else S); r0 = int(ranks(W, on)[pid]); at = float(this_season(W, on)[group(pos)].get(pid, snapshot(on)[0]["G"].starts[pid] if pos == "G" else r0))
    P = [np.asarray(x, float) for x in price(S, E)]; v, y, r = (float(x[0]) for x in P); market = v; w = None if signed_already else start - CF.CUR // 10000; q = json.loads((HERE / "backtest.json").read_text())
    no = turned_down(pid, start, on)
    if no is not None: v, y = min(above(v, no.aav, q["spread"]), MAX_SHARE * cap), max(y, no.years)   # the team has already offered that long
    years = int(np.clip(round(y), 1, MAX_YEARS if on >= NEW_CBA else 8)); t = q["bands"][band(pos, r, market, pos == "G" and goalies.ability(pid, on, start)["recent"] < goalies.FEW)]
    return dict(aav=float(v), years=years, share=float(v / cap), cap=cap, start=start, cap_known=start in path, cap_through=int(max(path)), rank=r0, rank_then=int(round(r)), market=market, refused=None if no is None else float(no.aav),
                age=f["age"], ufa=bool(f["ufa"]), deals=len(S), ufa_end=bool(f["age"] + years >= 27 or f["service"] + years >= 7), limit=bool(v > MAX_SHARE * cap - .01), miss=t["miss"] * float(np.interp(wait, range(4), q["early"]["goalies" if pos == "G" else "skaters"])), far=wait > 3, years_miss=t["years_miss"], tested=t["tested"], highest=t["highest"],
                still=1. if not w or w < 1 else float(later.still(later.spot(at, group(pos)) if pos != "G" else at, pos == "D", f["age"] - w + 1, w, goalie=pos == "G")))


def running(pid, season):
    """The deal a player is on, or his next one when today's is not on file: start, years, aav, end, and its share of the cap this season (or in its first, if that is later). None when his last deal on file is over."""
    d = pd.concat([pd.read_csv(HERE / "signings.csv"), pd.read_csv(HERE / "contracts.csv")]); d = d[(d.player_id == pid) & (d.start + d.years > season) & d.aav.notna()].sort_values("start")
    if d.empty: return None
    r = d.iloc[0]; return dict(start=int(r.start), years=int(r.years), aav=float(r.aav), end=int(r.start + r.years), share=float(r.aav / ceiling(max(int(r.start), season), NOW)))


def contract(pid, pos, season):
    """Deals on file for a player (contracts.csv, then signings.csv) and the model's price for his next one. season = the starting year now.

    now: the deal he is on. next: a signed deal that has not started. model: the price of his next deal, only when this one runs out next
    summer and nothing is signed (Eric, Dec 26 2026: a price years out said Jake Guentzel takes $6.9M at 36; prices more than three years out were never
    tested). left: for everyone else, each season he is signed for and the share of that season's cap he is paid. aav is None when only the length was reported (leave it blank in contracts.csv). All None when nobody has entered his current deal, because then we don't know when it ends."""
    A = pd.read_csv(HERE / "contracts.csv"); B = signings()
    rows = [dict(start=int(r.start), years=int(r.years), aav=None if pd.isna(r.aav) else float(r.aav), signed=r.signed, summer=getattr(r, "summer", None)) for d in (B, A) for r in d[d.player_id == pid].itertuples()]
    deals = list({d["start"]: d for d in rows}.values())
    for d in deals:
        d["end"] = d["start"] + d["years"]                                     # the summer it runs out
        d["share"], d["cap"], d["cap_known"] = d["aav"] and d["aav"] / ceiling(d["start"], PAST | NOW), ceiling(d["start"], PAST | NOW), d["start"] in PAST | NOW
        f = status(pid, pos, f"{season}-10-01", d["end"]); d["age"], d["ufa"] = int(f["age"]), bool(f["ufa"])
    now = max((d for d in deals if d["start"] <= season < d["end"]), key=lambda d: d["start"], default=None)
    nxt = min((d for d in deals if d["start"] > season), key=lambda d: d["start"], default=None)
    if not now: return dict(cap_now=ceiling(season, NOW), now=None, next=nxt, model=None, comps=[], left=[], grow=GROW)
    if nxt and not nxt["summer"]: raise SystemExit(f"{pid}: a next deal belongs in signings.csv, with the summer it was signed for")
    up = now["end"] == season + 1 and not nxt; m = estimate(pid, pos, now["end"]) if up else None
    left = [] if up else [dict(season=y, paid=d["aav"], cap=ceiling(y, NOW), share=d["aav"] and d["aav"] / ceiling(y, NOW)) for d in (now, nxt) if d for y in range(max(d["start"], season), d["end"])]
    c = comparables(pid, pos, nxt["start"], nxt["signed"], path_at(nxt["summer"], nxt["signed"]), n=12) if nxt else comparables(pid, pos, now["end"], n=12)
    return dict(cap_now=ceiling(season, NOW), now=now, next=nxt, model=m, comps=c, left=left, grow=GROW)


def backtest():
    """Prints the forward test and saves the numbers the card prints (backtest.json)."""
    held = held_out(); every = {}
    for G, name in ((False, "skaters"), (True, "goalies")):
        f = every[name] = forward(G); S = signings(); S = S[S.pos.eq("G") == G]
        for t, d in f.groupby("summer"):
            m = S[S.summer < t].aav.median(); e = d.est - d.aav; star = d["rank"] <= d.group.map(TOP)
            print(f"{name} {t}, earlier summers only: {len(d)} deals, average miss ${e.abs().mean():.2f}M (everyone at the median ${(d.aav - m).abs().mean():.2f}M), lean {e.mean():+.2f}M; "
                  f"top ranked {star.sum()}, miss ${e[star].abs().mean():.2f}M, lean {e[star].mean():+.2f}M")
    bands = {}
    for d in (held, every["goalies"]):                                         # goalies: too few in one summer, so both forward years
        for b, x in d.groupby([band(r.pos, r.rank, r.est) for r in d.itertuples()]):
            e = x.est - x.aav; bands[b] = dict(tested=len(x), miss=round(float(e.abs().mean()), 2), lean=round(float(e.mean()), 2), years_miss=round(float((x.est_years - x.years).abs().mean()), 1), highest=round(float(x.est.max()), 1))
            print(b, bands[b])
    x = goalies.history(True); x = x[x.summer >= 2018]; u = [goalies.typical(r.player_id, r.signed) for r in x.itertuples()]; x = x.assign(est=np.maximum([s for s, _ in u] * x.ahead, .775), est_years=[y for _, y in u]); e = x.est - x.aav
    bands["goalies, few starts"] = dict(tested=len(x), miss=round(float(e.abs().mean()), 2), lean=round(float(e.mean()), 2), years_miss=round(float((x.est_years - x.years).abs().mean()), 1), highest=round(float(x.est.max()), 1)); print("few starts", bands["goalies, few starts"])
    f = every["skaters"]; r = np.log(f.aav / f.est)[f["rank"] <= f.group.map(TOP)]   # how far top players land from the price, for refused offers
    size = {}; off = lambda d: (d.est - d.aav).abs().groupby(d.pos.eq("G")).mean()
    for k in range(4):                                                         # pricing a deal years before it is signed: how much bigger the miss gets
        a, b = early(k), early(k, False); size[k] = off(a); print(f"measured {k} years early: skaters miss ${size[k][False]:.2f}M aged, ${off(b)[False]:.2f}M if his play is held; goalies ${size[k][True]:.2f}M, ${off(b)[True]:.2f}M")
    grow = {n: [round(max(float(size[k][g] / size[0][g]), 1.), 2) for k in range(4)] for n, g in (("skaters", False), ("goalies", True))}
    grow = {n: [max(v[:i + 1]) for i in range(4)] for n, v in grow.items()}
    (HERE / "backtest.json").write_text(json.dumps(dict(spread=round(float(np.sqrt((r ** 2).mean())), 3), bands=bands, early=grow), indent=1) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("who", nargs="*"); ap.add_argument("--backtest", action="store_true"); a = ap.parse_args()
    if a.backtest: backtest()
    else:
        pid = CF.find(" ".join(a.who[:-1])); L = CF.league()[0]
        print(json.dumps(estimate(pid, L[L.player_id == pid].pos.iloc[-1], int(a.who[-1])), indent=1))
