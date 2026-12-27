"""Tests of the worth model. learn_all() needs the raw shifts and writes the committed files; report() reruns the tests from those files.

Everything is walk-forward: a season is predicted from ratings made the day before it starts, with weights learned only from earlier periods.
"Pay" is the re-sign model's market price for every player (nhl/contracts/resign.py), standing in for salary because most deals signed before 2024
are not on file. Its weights come from the 2024 to 2026 summers, which favors it in the earlier seasons."""
import argparse, json, os, pathlib, pickle, warnings
os.environ.setdefault("OMP_NUM_THREADS", "1")                          # four processes, one thread each
from multiprocessing import Pool
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
import ratings as B, worth as W
from ratings import C, DATA, NC, PAIRS, SEASONS

warnings.filterwarnings("ignore", category=FutureWarning); R = W.R; TEST = range(1, 6); UTAH = {53: 68, 59: 68}   # Arizona's players became Utah's
WIDE = 2.869347                                                            # the range's variance multiplier (model.json weights.widen), used to give past signings the range the card gives now
SHOW = [8476453, 8480069, 8480803, 8477404, 8477402, 8480208]     # the skaters with cards so far


# ---------- writing the committed files (needs the shifts) ----------

def market(a):
    """The pay model's price for everyone it has seen, on a $104M cap: likely pay, and the figure the card called "Worth at 27"."""
    on, start = a; b = pd.DataFrame(dict(birth_date=C.born)); car = R.people()[1]; R.people = lambda: (b, car); S = R.signings(); d = R.games()[0]; d = d[(d.day < on) & (d.day > pd.Timestamp(on) - pd.Timedelta(days=1200))].groupby("player_id").pos.last(); out = []
    E = pd.DataFrame([dict(player_id=p, pos=q, signed=on, start=start, ahead=104., cap=104., **R.status(p, q, on, start)) for p, q in d.items()])
    for g in (True, False):
        e = E[E.pos.eq("G") == g]; s = R.book(g); v = np.asarray(R.price(s, e)[0]); old = np.maximum(v, np.asarray(R.price(s, e.assign(**R.PRIME))[0])) if not g else v
        out.append(pd.DataFrame(dict(pay=v, place=np.where(e.age >= 27, old, v)), e.player_id.values))
    return pd.concat(out)


def grid_job(a): return a, B.rapm_grid(*a)


def signing(a): on, Q, win, zero = a; return on, B.season_value(on, Q, win, zero).war


def signing_range(a):
    """On a signing date: the standard error of every player's wins, and his wins from the other zero line, the way the card's range is made."""
    on, Q, win, zero, other = a; v = B.season_value(on, Q, win[0], zero, cov=True); return on, pd.DataFrame(dict(sd=np.sqrt(v["var"] * win[0] ** 2 + (v.goals + v.base) ** 2 * win[1] ** 2), other=B.season_value(on, Q, win[0], other).war))


def simple(i):
    """Two simple baselines per player before pair i: points a game and minutes a game, with 15 games of a small role mixed in."""
    s = B.sums(PAIRS[i][0], .5); o = pd.DataFrame(0., C.ids, ["ppg", "toig"]); w = s.gp.values
    for g in "FD":
        m = C.G == g; f = lambda v: v[m].sum() / w[m].sum(); p = (s.goals + s.assists).values; t = s.toi_sec.values / 60; o.loc[m, "ppg"] = ((p + 9 * f(p)) / (w + 15))[m]; o.loc[m, "toig"] = ((t + 12 * f(t)) / (w + 15))[m]
    return o


def table(i, V, pay, price):
    v = V.copy(); v["worth"] = W.money(v.war, 104., price).clip(upper=R.MAX_SHARE * 104); v = v.join(pay).fillna(dict(pay=R.FLOOR, place=R.FLOOR)).join(simple(i)); return v.fillna(0)


def games_table(i, v, RS):
    """Home minus away for one test period: dollars of the players who dressed and of the starting goalie (his per season, divided by the share of games we expect him to start), plus the baselines."""
    a, b = B.span(i); d = C.D[(C.D.day >= a) & (C.D.day < b) & ((C.D.G != "G") | (C.D.starter == 1))]; x = d[["game_id", "team_id", "player_id", "G"]].merge(v.drop(columns="G"), left_on="player_id", right_index=True, how="left")
    gk = x.G == "G"; per = np.where(gk, (x.games / 82).clip(.1, 1), 1); k = [x.game_id, x.team_id]; y = {c: (x[c] / per).groupby(k).sum() for c in ("worth", "pay", "place")} | {c + "_skaters": x[c].where(~gk, 0).groupby(k).sum() for c in ("worth", "pay")}
    y |= {c: x[c].groupby(k).sum() for c in ("ppg", "toig")} | {c: (x[c] / x.games.clip(lower=1)).groupby(k).sum() for c in W.PARTS}   # goals a game, part by part
    y = pd.DataFrame(y); Z = RS[(RS.day >= a) & (RS.day < b)]; at = lambda s: y.reindex(pd.MultiIndex.from_arrays([Z.index, Z[s]])).fillna(0).values
    p = RS[(RS.day < a) & (RS.day >= a - pd.Timedelta(days=370))]; last = pd.concat([pd.DataFrame(dict(t=p[s].replace(UTAH), g=k_ * p.gd)) for s, k_ in (("home", 1), ("away", -1))]).groupby("t").g.mean()
    out = Z[["season", "home", "away", "win", "gd"]].join(pd.DataFrame(at("home") - at("away"), Z.index, y.columns)).assign(i=i); out["last_gd"] = Z.home.replace(UTAH).map(last).fillna(0) - Z.away.replace(UTAH).map(last).fillna(0)
    T = y.reset_index(); T["team"] = T.team_id.replace(UTAH); g = pd.concat([pd.DataFrame(dict(team=Z[s].replace(UTAH), g=k_ * Z.gd)) for s, k_ in (("home", 1), ("away", -1))]).groupby("team").g.mean()
    # the same prices put on last season's lineups: the difference is who came and went
    e = C.D[(C.D.day < a) & (C.D.day >= a - pd.Timedelta(days=370)) & ((C.D.G != "G") | (C.D.starter == 1))]; e = e.assign(team=e.team_id.replace(UTAH)).merge(v[["worth", "pay", "place", "games"]], left_on="player_id", right_index=True, how="left"); pe = np.where(e.G == "G", (e.games / 82).clip(.1, 1), 1)
    was = pd.DataFrame({c + "_before": (e[c] / pe).groupby([e.team, e.game_id]).sum().groupby(level=0).mean() for c in ("worth", "pay", "place")}); t = T.groupby("team")[["worth", "pay", "place", "ppg", "toig"]].mean().join(was).assign(gd=g, last_gd=last, games=Z.home.replace(UTAH).value_counts() + Z.away.replace(UTAH).value_counts(), i=i)
    return out, t.reset_index()


def alone(i, goals):
    """Each skater's own 5v5 results in pair i, by a light ridge toward zero on that period only, so neither worth nor pay helped make it: (net, offense, defense) per hour."""
    A, bx, bg = B.target("ev", i); n = len(C.ids); j = np.r_[np.where(A.diagonal()[:2 * n] > 0)[0], 2 * n + np.arange(NC)]; M = A[j][:, j].toarray(); M[np.diag_indices(len(j))] += np.r_[np.full(len(j) - NC, 2e4), np.ones(NC)]
    x = np.zeros(2 * n); x[j[:-NC]] = np.linalg.solve(M, (bg if goals else bx)[j])[:-NC]; return x[:n], -x[n:]


def players_table(i, v, Q, contracts):
    """One row a skater and test period: what each method said before it, and what happened in it."""
    A = B.target("ev", i)[0].tocsr(); n = len(C.ids); o, d = alone(i, False); go, gd = alone(i, True); y = pd.DataFrame(dict(sec=A.diagonal()[:n], xg_off=o, xg_def=d, goals_net=go + gd), C.ids)
    r = B.rates(PAIRS[i][0], Q, cov=True); s2 = Q["noise"]["ev"]; beta = np.r_[r.off, -r.dfn, np.zeros(NC)]; _, bx, _ = B.target("ev", i)
    # everyone else at his rating, the free columns refitted: what this player's own rows say about him, and how far that should be from his rating
    beta[2 * n:] = np.linalg.solve(A[2 * n:, 2 * n:].toarray() + 1e-3 * np.eye(NC), bx[2 * n:] - A[2 * n:, :2 * n] @ beta[:2 * n]); e = bx - A @ beta; dg = A.diagonal()
    for c, k, var in (("off", 0, r.v_off), ("dfn", n, r.v_dfn)): y["miss_" + c], y["luck_" + c], y["var_" + c] = e[k:k + n] / dg[k:k + n].clip(1), s2 / dg[k:k + n].clip(1), var.values
    a, b = B.span(i); team = lambda q, how: getattr(q.sort_values("day").groupby("player_id").team_id, how)().replace(UTAH).reindex(C.ids); was, now = team(C.sk[(C.sk.day < a) & (C.sk.day >= a - pd.Timedelta(days=370))], "last"), team(B.after(C.sk, i), "first")
    s = B.after(C.sk, i).groupby("player_id")[["fin", "ixg", "pt", "pd", "toi_sec"]].sum().reindex(C.ids).fillna(0); y["moved"] = ((was != now) & was.notna()).astype(int); yr = int(PAIRS[i][0][:4])
    c = contracts[(contracts.start <= yr) & (contracts.start + contracts.years > yr)].drop_duplicates("player_id", keep="last").set_index("player_id").aav; y = y.join(s).join(v[["G", "worth", "pay", "place", "ppg", "toig", "war", "seen", "games"]]).assign(i=i, salary=c.reindex(C.ids)); 
    g = B.after(C.gk, i).groupby("player_id")[["gsae", "xga"]].sum().join(v[["worth", "pay", "war", "games"]]).assign(i=i, G="G"); return pd.concat([y[y.sec > 0], g]).reset_index(names="player_id")


def whole(S, a):
    """What each deal bought: his wins averaged over its years as he ages, and the cap averaged over the same years as teams could see it on signing day."""
    years = [range(int(r.years)) for r in S.itertuples()]; path = [R.path_at(r.summer, r.signed) for r in S.itertuples()]
    return S.assign(wins=[np.mean([W.aged(max(r.war, 0), r.age, t, a) for t in y]) for r, y in zip(S.itertuples(), years)], cap=[np.mean([R.ceiling(s + t, p) for t in y]) for y, s, p in zip(years, S.start, path)])


def prices(S, wins="wins", cap="cap", B_=1000):
    """What teams paid per win above the league minimum, as a share of the cap. Total dollars over total wins."""
    f = lambda d: ((d.aav - R.FLOOR) / d[cap]).sum() / d[wins].clip(lower=0).sum(); g = np.random.default_rng(0); b = [f(S.iloc[g.integers(0, len(S), len(S))]) for _ in range(B_)]; return f(S), float(np.std(b)), np.percentile(b, [2.5, 97.5])


def aging(V):
    """How wins change with age: every rated player (half a win or more) one to three years on, those who left the league counted as replacement players."""
    out = []
    for i in TEST:
        for h in (1, 2, 3):
            if i + h > 5: continue
            on, later = PAIRS[i][0], PAIRS[i + h][0]; v = V[i]; n = B.after(C.D, i).groupby("player_id").size(); v = v[v.index.isin(n.index[n >= 20]) & (v.war > .5)]; stay = v.index.isin(B.after(C.D, i + h).player_id)
            out.append(pd.DataFrame(dict(i=i, h=h, t=i + h, age=((pd.Timestamp(on) - C.born.reindex(v.index)).dt.days / 365.25).values, w0=v.war.values, w1=np.where(stay, V[i + h].war.reindex(v.index), 0), player_id=v.index)))
    return pd.concat(out)


def aging_fit(X, w=None):
    m = X.age + X.h / 2; D = np.c_[X.h * X.w0, X.h * X.w0 * (m - 27).clip(lower=0) / 5, X.h * X.w0 * (25 - m).clip(lower=0) / 5]; w = np.ones(len(X)) if w is None else np.asarray(w); return np.linalg.solve((D * w[:, None]).T @ D, (D * w[:, None]).T @ (X.w1 - X.w0)), D


def widen(k):
    """How many times the regression's own variance the players' real misses call for, once shot luck is taken out."""
    return float(max(1, sum((k["miss_" + c] ** 2 - k["luck_" + c]).sum() for c in ("off", "dfn")) / sum(k["var_" + c].sum() for c in ("off", "dfn"))))


def spread(X, D, a):
    """Yearly variance of the miss, in wins squared: a constant plus a share of his wins squared, because stars move by more."""
    from scipy.optimize import nnls
    r2 = ((X.w1 - X.w0) - D @ a) ** 2; return [float(v) for v in nnls(np.c_[X.h, X.h * X.w0 ** 2], r2)[0]]


def small(x):
    if isinstance(x, dict): return {str(k): small(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, np.ndarray)): return [small(v) for v in x]
    return float(f"{x:.7g}") if isinstance(x, (float, np.floating)) else int(x) if isinstance(x, np.integer) else x


def store_past(Q):
    """past.npz: the regression sums of every finished season as they stood on REF, whole seconds, and each skater's minutes a game. This is what lets the season refresh without raw shifts."""
    out = dict(ids=C.ids); n = len(C.ids)
    for k in ("ev", "st"):
        phi = Q["set"][k][0]; A, b = B.past(k, B.REF, phi); T = sp_triu(A); r, c, v = T.row, T.col, np.rint(T.data).astype(np.int32); q = v >= 3                                                      # two skaters who shared under 3 seconds: dropping them moves nobody by more than 0.02 goals
        if k == "ev": q &= ~((r >= n) & (c < 2 * n))                       # at 5v5 every stretch is counted from both sides, so the defense block repeats the offense block
        r, c, v = r[q], c[q], v[q]; o = np.lexsort((c, r)); r, c, v = r[o], c[o], v[o]
        out |= {k + "_row": np.diff(np.r_[0, r]).astype(np.int16), k + "_col": c.astype(np.int16), k + "_val": v, k + "_b": b.astype(np.float32), k + "_phi": phi}
    d = C.sk[C.sk.seen & (C.sk.season < B.CUR)]; np.savez_compressed(DATA / "past.npz", game_id=d.game_id.values.astype(np.int32), player_id=d.player_id.values.astype(np.int32), **{c: d[c].values.astype(np.int16) for c in ("ev", "pp", "pk")}, **out)


def sp_triu(A): return B.sp.triu(A).tocoo()


def learn_all(folder):
    files = {s: B.this_season() if s == B.CUR else folder / f"shifts_{s}.csv.gz" for s in SEASONS}; B.load(files); print("loaded", flush=True); keep = B.rapm_grid
    f = folder / "grid.pkl"                                               # the slow step, kept between runs; delete it when the shifts or the grid change
    if not f.exists():
        with Pool(4) as p: f.write_bytes(pickle.dumps(dict(p.imap_unordered(grid_job, [(k, i) for k in B.GRID for i in range(6)], chunksize=1))))
    G = pickle.loads(f.read_bytes())
    B.rapm_grid = lambda k, i: G[k, i]; Q = {}
    for u in range(7): Q[u] = B.learn(u); print(u, Q[u]["set"], Q[u]["goalie"], small(Q[u]["zero"]), flush=True)
    RS = B.results(); win = B.wins_per_goal(RS); V = {i: B.season_value(PAIRS[i][0], Q[i], win[0]) for i in range(6)}
    S = R.signings().copy(); S["on"] = S.signed.str[:7] + "-01"; done = lambda on: sum(B.span(i)[1] <= pd.Timestamp(on) for i in range(6))
    with Pool(4) as p: war = dict(p.imap_unordered(signing, [(on, Q[done(on)], win[0], Q[6]["zero"]) for on in sorted(S.on.unique())], chunksize=1)); pay = dict(zip(range(6), p.map(market, [(PAIRS[i][0], int(PAIRS[i][0][:4])) for i in range(6)], chunksize=1)))
    Q6 = [(on, Q[done(on)] | dict(widen=WIDE), win, Q[6]["zero"], B.levels(Q[6], TEST, "used")) for on in sorted(S.on.unique())]
    with Pool(4) as p: rng = dict(p.imap_unordered(signing_range, Q6, chunksize=1))
    for c in ("sd", "other"): S["war_" + c] = [rng[r.on][c].get(r.player_id, np.nan) for r in S.itertuples()]
    X = aging({i: B.season_value(PAIRS[i][0], Q[6], win[0]) for i in TEST}); X.round(3).to_csv(DATA / "test_aging.csv.gz", index=False); a, D = aging_fit(X); a = dict(base=a[0], past27=a[1], under25=a[2], spread=spread(X, D, a))
    S["war"] = [war[r.on].get(r.player_id, np.nan) for r in S.itertuples()]; S = whole(S, a)[["player_id", "name", "pos", "summer", "signed", "start", "years", "aav", "ahead", "cap", "age", "ufa", "war", "wins", "war_sd", "war_other", "on"]].round(4); S.drop(columns="on").to_csv(DATA / "signings_war.csv", index=False)
    U = S[S.ufa == 1]; share = prices(U)[0]; other = B.levels(Q[6], TEST, "used"); P, last = W.write_players(B, Q[6] | dict(widen=1.), win, other)   # share: the free-agent price, one of four ways to price a win
    T = {i: table(i, V[i], pay[i], W.cap_price(P.war)) for i in range(6)}; G_, T_ = zip(*(games_table(i, T[i], RS) for i in range(6))); pd.concat(G_).round(4).to_csv(DATA / "test_games.csv.gz"); pd.concat(T_[1:]).round(4).to_csv(DATA / "test_teams.csv", index=False)
    contracts = pd.concat([pd.read_csv(W.ROOT / "nhl/contracts" / f)[["player_id", "start", "years", "aav"]] for f in ("signings.csv", "contracts.csv")]); pd.concat([players_table(i, T[i], Q[i], contracts) for i in TEST]).round(dict(sec=0, toi_sec=0, worth=1, pay=1, place=1, games=0, seen=0, war=2) | {c: 3 for c in ("xg_off", "xg_def", "goals_net", "ppg", "toig", "fin", "ixg", "gsae", "xga")} | {c: 5 for c in ("miss_off", "luck_off", "var_off", "miss_dfn", "luck_dfn", "var_dfn")}).to_csv(DATA / "test_players.csv.gz", index=False)
    k = pd.read_csv(DATA / "test_players.csv.gz"); Q[6]["widen"] = widen(k[k.sec > 12000])   # players land further from their rating than the regression's own error says: widen it to fit
    checks = {}
    for k in B.GRID:                                                       # each design choice taken away, scored on the five test periods at the final settings
        checks[k] = {str(i): round(B.gain(k, i, B.ridge(k, PAIRS[i][0], Q[i]["set"][k], B.columns(PAIRS[i][0], Q[i]) @ np.array(Q[i]["box"][k])))[1], 3) for i in TEST}
    lines = {}                                                             # the same players and the same deals measured from two other zero lines; the price of a win moves with the line
    for h in ("used", "any age"):
        z = B.levels(Q[6], TEST, h)
        with Pool(4) as p: war = dict(p.imap_unordered(signing, [(on, Q[done(on)], win[0], z) for on in sorted(U.on.unique())], chunksize=1))
        s_ = whole(U.assign(war=[war[r.on].get(r.player_id, np.nan) for r in U.itertuples()]), a); v = prices(s_)[0]; w = signing((last, Q[6], win[0], z))[1].reindex(P.index)
        lines[h] = dict(line=z, per_win=v * 104, dollars={P.loc[i, "name"]: float(W.money(w[i], 104., v)) for i in SHOW}, usual={P.loc[i, "name"]: float(W.money(P.war[i], 104., share)) for i in SHOW})
    ways = dict(cap_share=W.cap_price(P.war), free_agents=share, first_year=prices(U, "war", "ahead")[0], stars=prices(U[U.wins >= 1.5])[0])
    price = dict(share=ways["cap_share"], share_other=W.cap_price(P.war_other), se=float(np.std(list(ways.values()), ddof=1)), ways=ways, deals=len(U), star_deals=int((U.wins >= 1.5).sum()))   # se: how far the four ways sit apart
    M = dict(through="", price=price, win=dict(per_goal=win[0], se=win[1]), aging=a, slopes=checks, other_lines=lines, weights=Q[6])
    (DATA / "model.json").write_text(json.dumps(small(M), indent=1) + "\n"); store_past(Q[6]); P, on = W.write_players(B, Q[6], win, other); M["through"] = str((pd.Timestamp(on) - pd.Timedelta(days=1)).date()); (DATA / "model.json").write_text(json.dumps(small(M), indent=1) + "\n"); report()


# ---------- the tests, from the committed files ----------

def draws(Z, n=2000, seed=1):
    """Bootstrap weights over team-seasons: a game counts as often as both of its teams were drawn, because a team's surprises last all season."""
    g = np.random.default_rng(seed); t = pd.factorize(pd.concat([Z.season.astype(str) + "_" + Z[c].astype(str) for c in ("home", "away")]))[0]; m = len(Z); k = t.max() + 1; c = np.array([np.bincount(g.integers(0, k, k), minlength=k) for _ in range(n)], float); return c[:, t[:m]] * c[:, t[m:]]


def forecast(Z, cols):
    """(log loss, squared error of the goal difference, win chance) for every game of the five test periods; the fit sees earlier periods only."""
    L, E, P = [], [], []
    for i in TEST:
        a, b = Z[Z.i < i], Z[Z.i == i]; x, y = np.c_[np.ones(len(a)), a[cols]], np.c_[np.ones(len(b)), b[cols]]
        if cols: sd = a[cols].std().values; p = LogisticRegression(C=1e6, max_iter=2000).fit(a[cols].values / sd, a.win).predict_proba(b[cols].values / sd)[:, 1]
        else: p = np.full(len(b), a.win.mean())
        L.append(-(b.win * np.log(p) + (1 - b.win) * np.log(1 - p)).values); E.append((b.gd.values - y @ np.linalg.lstsq(x, a.gd, rcond=None)[0]) ** 2); P.append(p)
    return np.concatenate(L), np.concatenate(E), np.concatenate(P)


ci = lambda v, k=3: [round(float(x), k) for x in np.percentile(v, [2.5, 97.5])]


def corr(x, y, w): x, y = x - (w * x).sum() / w.sum(), y - (w * y).sum() / w.sum(); return (w * x * y).sum() / np.sqrt((w * x * x).sum() * (w * y * y).sum())


def by_player(d, f, n=500):
    """(f on everyone, its values with players resampled)"""
    g = np.random.default_rng(0); d = d.reset_index(drop=True); ix = list(d.groupby("player_id").indices.values()); return f(d), np.array([f(d.iloc[np.concatenate([ix[j] for j in g.integers(0, len(ix), len(ix))])]) for _ in range(n)])


def signings_in_range(S, pr):
    """Eric's check (Dec 26 2026): for deals that were signed, did the pay land near the bottom of the worth range? The ratings use games before the signing month. The range's width and today's price of a win were set later."""
    S = S[(S.pos != "G") & S.war.notna()].copy(); cap = np.array([R.ceiling(r.start, R.path_at(r.summer, r.signed)) for r in S.itertuples()]); top = R.MAX_SHARE * cap; v, o = W.money(S.war, cap, pr["share"]), W.money(S.war_other, cap, pr["share_other"])
    e = W.Z80 * np.sqrt((cap * pr["share"] * S.war_sd) ** 2 + (cap * S.war.clip(lower=0) * pr["se"]) ** 2 + ((v - o) / 2) ** 2); S["v"], S["lo"], S["hi"] = v.clip(upper=top), (v - e).clip(lower=R.FLOOR, upper=top), (v + e).clip(upper=top); r = {}
    for n, d in (("all", S), ("worth $8M or more", S[S.v >= 8]), ("worth $8M or more, free agents", S[(S.v >= 8) & (S.ufa == 1)]), ("paid $8M or more", S[S.aav >= 8])):
        p, lo, hi = (d.aav - d.lo) / (d.hi - d.lo), d.aav < d.lo - .005, d.aav > d.hi + .005; f = lambda q: round(float(q.mean()), 2)
        r[n] = dict(deals=len(d), below=f(lo), bottom_quarter=f(~lo & (p < .25)), middle_half=f((p >= .25) & (p <= .75)), top_quarter=f(~hi & (p > .75)), above=f(hi), median_pay_over_worth=round(float((d.aav / d.v).median()), 2), width=round(float((d.hi - d.lo).mean()), 1))
    return r


def report():
    """Prints every test in the whitepaper and saves the numbers (backtest.json)."""
    out = {}; Z = pd.read_csv(DATA / "test_games.csv.gz"); T = Z[Z.i > 0].reset_index(drop=True); w = draws(T); M = json.loads((DATA / "model.json").read_text())
    F = {k: forecast(Z, c) for k, c in {"home ice only": [], "worth": ["worth"], "pay": ["pay"], "worth at 27 (old card figure)": ["place"], "points a game": ["ppg"], "ice time": ["toig"], "last season's goal difference": ["last_gd"],
                                       "worth, skaters": ["worth_skaters"], "pay, skaters": ["pay_skaters"], "worth and pay": ["worth", "pay"]}.items()}
    def beat(a, b):
        r = {}
        for n, j in (("log_loss", 0), ("goal_diff_sq_error", 1)): d = F[b][j] - F[a][j]; r[n] = [round(float(d.mean()), 4), *ci(w @ d / w.sum(1), 4)]
        r["by_season"] = [round(float(x), 4) for x in pd.Series(F[b][0] - F[a][0]).groupby(T.i).mean()]; return r
    print(f"GAMES: {len(T)} in five test periods"); out["games"] = len(T); out["scores"] = {k: dict(log_loss=round(float(v[0].mean()), 4), goal_diff_mse=round(float(v[1].mean()), 3), r=round(float(np.corrcoef(v[2], T.gd)[0, 1]), 3)) for k, v in F.items()}
    for k, v in out["scores"].items(): print(f"  {k:32s} {v}")
    out["PRIMARY worth over pay"] = beat("worth", "pay"); print("PRIMARY, gain of worth over pay:", out["PRIMARY worth over pay"])
    out["gains"] = {f"{a} over {b}": beat(a, b) for a, b in [("worth", k) for k in F if k not in ("worth", "pay", "worth, skaters", "pay, skaters", "worth and pay")] + [("pay", "home ice only"), ("worth, skaters", "pay, skaters"), ("worth and pay", "worth"), ("worth and pay", "pay")]}
    for k, v in out["gains"].items(): print("  ", k, v)
    fit = lambda X, y: (lambda A: (lambda q: np.linalg.solve(A.T @ (A * q[:, None]), A.T @ (q * y))))(np.c_[np.ones(len(X)), X]); y = T.gd.values
    X = T[["worth", "pay"]].values / T[["worth", "pay"]].std().values; f = fit(X, y); c = f(np.ones(len(T))); b = np.array([f(q) for q in w[:1000]]); out["both"] = {k: [round(float(c[j]), 2), *ci(b[:, j], 2)] for j, k in ((1, "worth"), (2, "pay"))}; print("goal difference per standard deviation of the lineup gap, both in one regression:", out["both"])
    T["all"] = T[W.PARTS].sum(axis=1); T["attack"] = T.offense + T.finishing + T.special; out["weights"] = {}
    for cols in (["all"], ["attack", "defense", "penalties", "goaltending"], W.PARTS): f = fit(T[cols].values, y); c = f(np.ones(len(T))); b = np.array([f(q) for q in w[:1000]]); out["weights"][f"{len(cols)} parts"] = {k: [round(float(c[j + 1]), 2), *ci(b[:, j + 1], 2)] for j, k in enumerate(cols)}
    print("goals on the scoreboard per projected goal, part by part:", *out["weights"].values(), sep="\n   ")
    out["slope_by_season"] = {}
    for i in TEST: k = (T.i == i).values; f = fit(T.loc[k, ["all"]].values, y[k]); b = np.array([f(q)[1] for q in w[:1000, k]]); out["slope_by_season"][str(SEASONS[i])] = [round(float(f(np.ones(k.sum()))[1]), 2), *ci(b, 2)]
    print("   all parts together, season by season:", out["slope_by_season"])
    Z["all"] = Z[W.PARTS].sum(axis=1); one = free = 0
    for i in TEST:
        a, b = Z[Z.i < i], Z[Z.i == i]; one += ((b.gd - a.gd.mean() - b["all"]) ** 2).sum(); free += ((b.gd - np.c_[np.ones(len(b)), b[W.PARTS]] @ np.linalg.lstsq(np.c_[np.ones(len(a)), a[W.PARTS]], a.gd, rcond=None)[0]) ** 2).sum()
    out["unseen_mse"] = dict(every_part_counts_once=round(one / len(T), 3), free_weights=round(free / len(T), 3)); print("   unseen games:", out["unseen_mse"])

    Q = pd.read_csv(DATA / "test_teams.csv"); g = np.random.default_rng(0); picks = [g.integers(0, len(Q), len(Q)) for _ in range(2000)]; flat = lambda q, k: q[k] - q.groupby("i")[k].transform("mean")
    lev = lambda k: lambda q: np.corrcoef(flat(q, k), q.gd)[0, 1]
    def chg(k): return lambda q: (lambda y, A, D: 1 - ((y - D @ np.linalg.lstsq(D, y, rcond=None)[0]) ** 2).sum() / ((y - A @ np.linalg.lstsq(A, y, rcond=None)[0]) ** 2).sum())(q.gd - q.last_gd, np.c_[np.ones(len(q)), q.last_gd], np.c_[np.ones(len(q)), q.last_gd, q[k] - q[k + "_before"]])
    print(f"TEAM SEASONS: {len(Q)}"); out["teams"] = {}
    for n, f, ks in (("correlation with goal difference", lev, ("worth", "pay", "place", "ppg", "toig", "last_gd")), ("share of the change in goal difference explained by who came and went", chg, ("worth", "pay", "place"))):
        v = {k: (f(k)(Q), np.array([f(k)(Q.iloc[p]) for p in picks])) for k in ks}; out["teams"][n] = {k: [round(float(a), 3), *ci(b)] for k, (a, b) in v.items()} | {"worth minus pay": [round(float(v["worth"][0] - v["pay"][0]), 3), *ci(v["worth"][1] - v["pay"][1])]}; print("  ", n, out["teams"][n])

    P = pd.read_csv(DATA / "test_players.csv.gz"); K = P[P.G != "G"].copy(); K["xg_net"] = K.xg_off + K.xg_def; K["finishing"], K["penalties"] = K.fin / K.ixg.clip(lower=.01), (K.pd - K.pt) / K.toi_sec * 3600; out["players"] = {}
    def own(d, k, o): q = [d.G, d.i]; h = lambda c: d[c] - (d[c] * d.sec).groupby(q).transform("sum") / d.sec.groupby(q).transform("sum"); return corr(h(k), h(o), d.sec)
    print("PLAYERS: correlation of the preseason number with his own 5v5 results that season (a separate light ridge; within position and season, weighted by ice time)")
    for n, d in (("all skaters", K), ("forwards", K[K.G == "F"]), ("defensemen", K[K.G == "D"]), ("changed teams", K[K.moved == 1]), ("salary on file", K[K.salary.notna() & (K.seen > 0)])):
        ks = ["worth", "pay", "ppg", "toig"] + ["salary"] * (n == "salary on file")
        for o in ("xg_net", "goals_net"):
            v, b = by_player(d, lambda q: [own(q, k, o) for k in ks], 300); r = {k: round(float(x), 2) for k, x in zip(ks, v)}; r["worth minus pay"] = [round(float(v[0] - v[1]), 3), *ci(b[:, 0] - b[:, 1])]
            if "salary" in ks: r["worth minus salary"] = [round(float(v[0] - v[-1]), 3), *ci(b[:, 0] - b[:, -1])]
            out["players"][f"{n}, {'expected goals' if o == 'xg_net' else 'goals'}"] = dict(rows=len(d), **r); print("  ", n, o, len(d), r)
    print("REPEATABILITY: one season's results against the next, enough ice time in both"); out["repeat"] = {}
    for n, c, e, lo in (("5v5 offense", "xg_off", "sec", 24000), ("5v5 defense", "xg_def", "sec", 24000), ("finishing", "finishing", "ixg", 5), ("penalties", "penalties", "toi_sec", 36000)):
        for s in "FD":
            q = K[K.G == s][["player_id", "i", c, e]]; m = q.merge(q.assign(i=q.i - 1), on=["player_id", "i"], suffixes=("", "2")); m = m[(m[e] > lo) & (m[e + "2"] > np.where(m.i == 4, lo / 2, lo))]; m["w"] = 1 / (1 / m[e] + 1 / m[e + "2"])
            v, b = by_player(m, lambda x: corr(x[c], x[c + "2"], x.w)); out["repeat"][f"{n}, {s}"] = [round(float(v), 2), *ci(b, 2), len(m)]
    q = P[P.G == "G"].assign(r=lambda x: x.gsae / x.xga.clip(lower=.01))[["player_id", "i", "r", "xga"]]; m = q.merge(q.assign(i=q.i - 1), on=["player_id", "i"], suffixes=("", "2")); m = m[(m.xga > 40) & (m.xga2 > 20)]; m["w"] = 1 / (1 / m.xga + 1 / m.xga2); v, b = by_player(m, lambda x: corr(x.r, x.r2, x.w)); out["repeat"]["goaltending"] = [round(float(v), 2), *ci(b, 2), len(m)]
    for k, v in out["repeat"].items(): print("  ", k, v)
    q = K[K.sec > 12000].copy(); q["f"] = q.i.map({i: widen(q[q.i < i]) for i in TEST if i > 1}); q = q[q.i > 1]; q["top"] = q.groupby("i").war.rank(ascending=False) <= 60; out["ranges"] = dict(widened_by={str(SEASONS[i]): round(float(v), 2) for i, v in q.groupby("i").f.first().items()})
    for n, d in (("all skaters", q), ("top 60 by worth", q[q.top])):          # each season's width is set on the seasons before it
        for c in ("off", "dfn"): z = d["miss_" + c] / np.sqrt(d["luck_" + c] + d.f * d["var_" + c]); out["ranges"][f"{n}, {'offense' if c == 'off' else 'defense'}"] = dict(sd=round(float(z.std()), 2), inside_80=round(float((z.abs() < W.Z80).mean()), 3), inside_50=round(float((z.abs() < .6745).mean()), 3), rows=len(d))
    print("   his results inside the 80% range (rating error plus shot luck), width set on earlier seasons only:", out["ranges"])

    S = pd.read_csv(DATA / "signings_war.csv"); out["price"] = {}; cap = R.ceiling(W.SEASON, R.NOW)
    for n, d in (("free agents", S[S.ufa == 1]), ("free agents, 1 or 2 years", S[(S.ufa == 1) & (S.years <= 2)]), ("free agents, 3 or more years", S[(S.ufa == 1) & (S.years > 2)]), ("free agents, 1.5 wins or more", S[(S.ufa == 1) & (S.wins >= 1.5)]), ("free agents, skaters", S[(S.ufa == 1) & (S.pos != "G")]), ("free agents, goalies", S[(S.ufa == 1) & (S.pos == "G")]), *((f"free agents, {t}", S[(S.ufa == 1) & (S.summer == t)]) for t in (2024, 2025, 2026)), ("not yet free agents", S[S.ufa == 0])):
        v, _, r = prices(d); p = np.polyfit(d.war, (d.aav / d.ahead) * cap, 1); out["price"][n] = dict(deals=len(d), per_win=round(v * cap, 2), range=[round(float(x) * cap, 2) for x in r], fitted_line=[round(float(x), 2) for x in p[::-1]], corr=round(float(d.war.corr(d.aav / d.ahead)), 2)); print("PRICE" if n == "free agents" else "     ", n, out["price"][n])
    U = S[S.ufa == 1].copy(); U["y"] = U.aav / U.ahead * cap; U["x"] = U.war.clip(lower=0); fold = np.random.default_rng(0).integers(0, 10, len(U)); shapes = {"one price a win, from the minimum": lambda a, b: R.FLOOR + b.x * (a.y - R.FLOOR).sum() / a.x.sum(), "straight line, free start": lambda a, b: np.polyval(np.polyfit(a.war, a.y, 1), b.war), "bent line": lambda a, b: np.polyval(np.polyfit(a.war, a.y, 2), b.war)}
    out["price_shape_rmse"] = {k: round(float(np.sqrt(np.mean(np.concatenate([(h(U[fold != j], U[fold == j]) - U.y[fold == j]) ** 2 for j in range(10)])))), 2) for k, h in shapes.items()}; print("      predicting the pay of unseen deals, root mean squared miss in $M:", out["price_shape_rmse"])
    v = prices(S[S.ufa == 1], "war", "ahead"); out["price"]["free agents, first-year wins only"] = round(v[0] * cap, 2); print("      free agents, first-year wins only:", out["price"]["free agents, first-year wins only"])
    out["signings"] = signings_in_range(S, M["price"]); print("REAL SIGNINGS (skaters): where the yearly pay landed in the worth range he would have had that day, first season's cap"); [print("  ", k, v) for k, v in out["signings"].items()]
    X = pd.read_csv(DATA / "test_aging.csv.gz"); a, D = aging_fit(X); e = s = 0
    for t in range(2, 6): q = (X.t != t) * 1.; h, _ = aging_fit(X, q); k = X.t == t; e += ((X.w1 - X.w0 - D @ h)[k] ** 2).sum(); s += ((X.w1 - X.w0)[k] ** 2).sum()
    _, b = by_player(X, lambda q: aging_fit(q)[0]); out["aging"] = dict(rows=len(X), yearly={k: [round(float(a[j]), 3), *ci(b[:, j])] for j, k in enumerate(("base", "past27", "under25"))}, unseen_error_cut=round(1 - e / s, 3), left_by_33=round(float((X.w1[(X.age > 33) & (X.h == 2)] == 0).mean()), 2)); print("AGING", out["aging"])
    W.tables.cache_clear(); PL, _ = W.tables(); tot = PL.war.clip(lower=0).sum(); pr = M["price"]; sk = PL[PL.G != "G"]
    out["league"] = dict(wins=round(float(tot), 1), above_minimum=round(float(pr["share"] * cap * tot)), cap_above_minimum=round(32 * (cap - W.ROSTER * R.FLOOR)), cap=round(32 * cap), at_max=int((W.money(sk.war, cap, pr["share"]) >= R.MAX_SHARE * cap - .05).sum()), above_maximum=round(float((W.money(PL.war, cap, pr["share"]) - R.MAX_SHARE * cap).clip(lower=0).sum()), 1), per_win={k: round(v * cap, 2) for k, v in pr["ways"].items()}, wins_a_goal=[round(M["win"]["per_goal"], 4), round(M["win"]["se"], 4)]); print("LEAGUE", out["league"])
    (pathlib.Path(__file__).parent / "backtest.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--learn", metavar="DIR", help="relearn everything from DIR/shifts_<season>.csv.gz"); a = ap.parse_args()
    learn_all(pathlib.Path(a.learn)) if a.learn else report()
