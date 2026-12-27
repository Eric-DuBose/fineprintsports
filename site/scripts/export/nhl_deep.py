"""The deep NHL pages: Fine Print metrics, playoff odds, the what-if inputs and the rooting guide.

    OMP_NUM_THREADS=1 python3 site/scripts/export/nhl_deep.py OUT_DIR ASOF [--history 30] [--n 10000]

ASOF is the morning the numbers are for (the site's "today"): every game that started on an earlier date is final.
Writes, under OUT_DIR (site/public/data/nhl, git-ignored):
  metrics.json            the Fine Print team metrics (docs/whitepapers/nhl-fine-print-metrics.md): value, rank,
                          last 10, per-game values, and the league's notable games for each
  playoffs.json           season simulation (nhl/game/season_sim.py): odds today, the last --history mornings rerun
                          from the games before each, the rooting guide for the next game day, and everything the
                          in-browser what-if simulator needs (remaining games with win chances, how games end, team
                          strengths, the table and head-to-head points so far)
  schedule.json           every remaining game with the model's win chance (team pages, head-to-head)

House code only: pregame v3 (nhl/game/pregame_v3.py), FP-xG v1 (the production fit pregame v3 reads), live win
probability v2 (nhl/game/gamedata.py). Players come from the card facts (nhl_players.py). Nothing here posts.
"""
import argparse, pathlib, sys, time
from datetime import date, timedelta
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(pathlib.Path(__file__).parent)); sys.path.insert(0, str(ROOT / "nhl/game"))
import fpjson  # noqa: E402
import pregame_v3 as V, season_sim as SS, gamedata as GD, xg  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("out"); ap.add_argument("asof"); ap.add_argument("--history", type=int, default=30); ap.add_argument("--n", type=int, default=SS.N_SIMS)
ap.add_argument("--skip-history", action="store_true")
A = ap.parse_args()
OUT = pathlib.Path(A.out); OUT.mkdir(parents=True, exist_ok=True)
T0 = time.time()
lap = lambda m: print(f"nhl_deep: {m} ({time.time() - T0:.0f}s)", flush=True)
r = lambda v, n=3: None if v is None or (isinstance(v, float) and not np.isfinite(v)) else round(float(v), n)

B = V.build()
lap("inputs loaded")
I = SS.inputs(B, A.asof)
SEASON = I["season"]
G = B["G"]; GSZ = G[(G.season == SEASON)].copy()
GSZ["H"] = GSZ.h.map(SS.ABBR); GSZ["A"] = GSZ.a.map(SS.ABBR)
DONE = GSZ[GSZ.hw.notna() & (GSZ.day < pd.Timestamp(A.asof))]
DONE_IDS = set(DONE.gid)
GINFO = {int(g.gid): g for g in DONE.itertuples()}
ID2 = SS.ABBR

# =============== season simulation ===============
o = SS.simulate(I, A.n)
odds = SS.summary(I, o)
lap("simulation")
day, rgames, rbase = SS.rooting(I, A.n)
lap("rooting guide")
hist = []
if not A.skip_history:
    last_key, last = None, None
    for k in range(A.history - 1, 0, -1):
        d = (date.fromisoformat(A.asof) - timedelta(k)).isoformat()
        played = int((DONE.day < pd.Timestamp(d)).sum())
        if played == last_key and last is not None:
            hist.append(dict(asof=d, odds=last)); continue
        if played < 16 * 5:
            continue
        Ik = SS.inputs(B, d)
        ok = SS.simulate(Ik, A.n)
        sk = SS.summary(Ik, ok)
        last_key, last = played, {t: [r(v["playoffs"], 4), r(v["division"], 4), r(v["cup"], 4), r(v["pts"], 1)] for t, v in sk.items()}
        hist.append(dict(asof=d, odds=last))
    lap(f"history ({len(hist)} mornings)")
hist.append(dict(asof=A.asof, odds={t: [r(v["playoffs"], 4), r(v["division"], 4), r(v["cup"], 4), r(v["pts"], 1)] for t, v in odds.items()}))
rest = I["rest"]
po_ends = I["ends"]
playoffs = dict(
    asof=A.asof, season=SEASON, n=A.n, seed=SS.SEED, tau=SS.TAU, po_scale=SS.PO_SCALE, n_train=I["n_train"], teams=SS.TEAMS,
    divisions=SS.DIV, conferences=SS.CONF,
    odds={t: {k: (r(v, 4) if not isinstance(v, list) else [r(x, 4) for x in v]) for k, v in d.items()} for t, d in odds.items()},
    history=hist,
    rooting=dict(day=day, games=[dict(gid=g["gid"], home=g["H"], away=g["A"], p=r(g["p"], 4), probs={k: r(v, 4) for k, v in g["probs"].items()},
                                      odds={k: {t: r(x, 4) for t, x in v.items()} for k, v in g["odds"].items()}) for g in rgames],
                 base={t: r(v, 4) for t, v in (rbase or {}).items()}),
    sim=dict(home=r(I["home"], 4), strength={t: r(I["strength"][SS.TI[t]], 4) for t in SS.TEAMS}, ends={k: (r(v, 5) if not isinstance(v, list) else [r(x, 5) for x in v]) for k, v in po_ends.items() if k != "n"},
             coef={k: r(v, 4) for k, v in I["coef"].items()},
             table={k: [int(x) for x in v] for k, v in I["table"].items()}, h2h=[[int(x) for x in row] for row in I["h2h"]],
             games=[[int(g.gid), g.day.date().isoformat(), g.H, g.A, r(g.p, 4)] for g in rest.itertuples()]),
)
fpjson.dump(OUT / "playoffs.json", playoffs)
sys.path.insert(0, str(ROOT))
import logo_ink  # noqa: E402  (pair colors: alternate inks when two teams' logo colors clash)
PAIRS = {f"{a}@{h}": list(logo_ink.inks("nhl", a, h)) for a in SS.TEAMS for h in SS.TEAMS if a != h}
fpjson.dump(OUT / "schedule.json", dict(asof=A.asof, games=playoffs["sim"]["games"], home=playoffs["sim"]["home"], strength=playoffs["sim"]["strength"],
                                         pairs=PAIRS, ink={t: c[0] for t, c in logo_ink.NHL.items()}))
lap("playoffs.json")

# =============== this season's events and shots, for the team metrics (players: nhl_players.py) ===============
EV = xg.load(); EV = EV[EV.season == SEASON]; EV = EV[EV.game_id.isin(DONE_IDS)].copy()
SH = B["sh"]; SH = SH[(SH.season == SEASON) & SH.game_id.isin(DONE_IDS) & (SH.period_type != "SO")].copy()

# =============== Fine Print team metrics ===============
# live win probability v2 (gamedata.fit_wp), fit on earlier seasons with the pregame v3 walk-forward chance as its prior
wf = I["wf"]
EV_ALL = xg.load()
prior = EV_ALL[EV_ALL.season < SEASON]
wpm, ot_home = GD.fit_wp(prior, wf[wf.index.isin(prior.game_id.unique())])
lap("win probability fit")
E = EV.sort_values(["game_id", "idx"]).copy()
E["abs"] = (E.period - 1) * 1200 + E.sec
E = E[E.period_type != "SO"]
isg = (E.type == "goal")
E["hg"] = (isg & (E.team_id == E.home_id)).groupby(E.game_id).cumsum()
E["ag"] = (isg & (E.team_id != E.home_id)).groupby(E.game_id).cumsum()
sit = pd.to_numeric(E.situation, errors="coerce").fillna(1551).astype(int).astype(str).str.zfill(4)
E["a_g"], E["a_s"], E["h_s"], E["h_g"] = (sit.str[i].astype(int) for i in range(4))
E["sk"] = ((E.h_s - (E.h_g == 0)) - (E.a_s - (E.a_g == 0))).clip(-2, 2)
lpre = GD.logit_pre(wf.reindex(E.game_id).fillna(0.5).values)
rem = ((3600 - E["abs"]).clip(lower=0) / 3600).values
X, off = GD._wp_X((E.hg - E.ag).values, rem, E.sk.values, (E.h_g == 0).astype(int).values, (E.a_g == 0).astype(int).values, lpre)
wp = wpm.prob(X, off)
diff = (E.hg - E.ag).values
ot = E["abs"].values >= 3600
wp = np.where(ot, np.where(diff > 0, 1.0, np.where(diff < 0, 0.0, np.clip(ot_home + 0.12 * np.sign(E.sk.values), .05, .95))), wp)
E["wp"] = wp
lap("win probability per event")

home_of = dict(zip(DONE.gid, DONE.H)); away_of = dict(zip(DONE.gid, DONE.A)); hid_of = dict(zip(DONE.gid, DONE.h))
res = {}
for g in DONE.itertuples():
    hw, extra = bool(g.hg > g.ag), g.decision in ("OT", "SO")
    res[(int(g.gid), g.H)] = dict(win=hw, pts=2 if hw else int(extra))
    res[(int(g.gid), g.A)] = dict(win=not hw, pts=int(extra) if hw else 2)
PER = {}   # (gid, team) -> per-game pieces for every metric

def put(gid, t, **kw): PER.setdefault((gid, t), {}).update(kw)

# 1 Escapes: the first moment a team's win chance fell to 25% or lower; won anyway?
LOW = 0.25
for gid, d in E.groupby("game_id"):
    H, Aw = home_of.get(gid), away_of.get(gid)
    if H is None: continue
    w0 = float(wf.get(gid, 0.5))
    for t, ser in ((H, np.r_[w0, d.wp.values]), (Aw, 1 - np.r_[w0, d.wp.values])):
        hit = np.where(ser <= LOW)[0]
        put(gid, t, low=float(ser.min()))
        if len(hit):
            put(gid, t, esc_n=1, esc_w=float(ser[hit[0]]), esc_won=int(res[(gid, t)]["win"]))
        else:
            put(gid, t, esc_n=0, esc_w=0.0, esc_won=0)
# 2 Lead holds: leading after two periods; the model's chance then against the result
pre2 = E[E["abs"] <= 2400].groupby("game_id")[["hg", "ag"]].last()
for gid, s2 in pre2.iterrows():
    H, Aw = home_of.get(gid), away_of.get(gid)
    if H is None: continue
    dif = int(s2.hg - s2.ag)
    if dif == 0:
        for t in (H, Aw): put(gid, t, hold_n=0, hold_w=0.0, hold_won=0)
        continue
    Xh, oh = GD._wp_X([dif], [1 / 3], [0], 0, 0, GD.logit_pre([wf.get(gid, 0.5)]))
    ph = float(wpm.prob(Xh, oh)[0])
    lead, trail, pl = (H, Aw, ph) if dif > 0 else (Aw, H, 1 - ph)
    put(gid, lead, hold_n=1, hold_w=pl, hold_won=int(res[(gid, lead)]["win"]))
    put(gid, trail, hold_n=0, hold_w=0.0, hold_won=0)
# shots, for the xG-based metrics
S = SH[~SH.empty_net].copy()
S["abs"] = (S.period - 1) * 1200 + S.sec
S["team"] = S.team_id.map(ID2)
S["opp"] = np.where(S.team_id == S.home_id, S.away_id, S.home_id); S["opp"] = S.opp.map(ID2)
# 3 Answer back: the two minutes after a team concedes (same period, until the next goal)
WIN = 120
goals = E[(E.type == "goal")][["game_id", "period", "abs", "team_id", "home_id", "away_id", "a_g", "h_g"]].copy()
goals["scorer"] = goals.team_id.map(ID2)
goals["conc"] = np.where(goals.team_id == goals.home_id, goals.away_id, goals.home_id); goals["conc"] = goals.conc.map(ID2)
en_goal = np.where(goals.team_id == goals.home_id, goals.a_g == 0, goals.h_g == 0)
goals = goals[~en_goal & (goals.period <= 3)]
S_by = {gid: d for gid, d in S.groupby("game_id")}
G_by = {gid: d for gid, d in goals.groupby("game_id")}
for gid, gd_ in G_by.items():
    s = S_by.get(gid)
    if s is None: continue
    allg = gd_
    for x in gd_.itertuples():
        end = min(x.abs + WIN, x.period * 1200)
        nx = allg[(allg["abs"] > x.abs)]["abs"]
        if len(nx): end = min(end, nx.min())
        w = s[(s["abs"] > x.abs) & (s["abs"] <= end)]
        mine = w[w.team == x.conc]; theirs = w[w.team == x.scorer]
        q = PER.setdefault((gid, x.conc), {})
        q["ans_n"] = q.get("ans_n", 0) + 1
        q["ans_f"] = q.get("ans_f", 0) + float(mine.xg.sum()); q["ans_a"] = q.get("ans_a", 0) + float(theirs.xg.sum())
        q["ans_g"] = q.get("ans_g", 0) + int(mine.goal.sum())
# 4 Short-handed danger: xG allowed per 60 minutes short-handed (time from the gaps between recorded events)
E2 = E.copy()
E2["nxt"] = E2.groupby(["game_id", "period"])["abs"].shift(-1)
E2["dt"] = (E2.nxt - E2["abs"]).clip(lower=0, upper=600).fillna(0)
both_in = (E2.h_g == 1) & (E2.a_g == 1)
for side, own, opp in (("H", "h_s", "a_s"), ("A", "a_s", "h_s")):
    sh_mask = both_in & (E2[own] < E2[opp])
    tsec = E2[sh_mask].groupby("game_id").dt.sum()
    for gid, v in tsec.items():
        t = home_of.get(gid) if side == "H" else away_of.get(gid)
        if t: put(gid, t, sh_sec=float(v))
pk = S[(S.own_sk > S.opp_sk) & ~S.own_pulled]       # shots by the team with more skaters, both goalies in
for (gid, t), v in pk.groupby(["game_id", "opp"]).xg.sum().items():
    put(gid, t, sh_xga=float(v))
for (gid, t), v in pk.groupby(["game_id", "opp"]).goal.sum().items():
    put(gid, t, sh_ga=int(v))
# 5 After an icing: the 40 seconds after the faceoff that follows a team's icing (its tired skaters cannot change)
ICE = 40
E2["prev_type"] = E2.groupby("game_id").type.shift(1); E2["prev_reason"] = E2.groupby("game_id").reason.shift(1)
icef = E2[(E2.type == "faceoff") & (E2.prev_type == "stoppage") & (E2.prev_reason == "icing")]
stops = E2[E2.type.isin(["stoppage", "goal", "period-end", "penalty"])][["game_id", "abs"]]
st_by = {gid: np.sort(d["abs"].values) for gid, d in stops.groupby("game_id")}
for x in icef.itertuples():
    owner = ID2.get(int(x.team_id)) if x.team_id == x.team_id else None
    if owner is None: continue
    other = away_of.get(x.game_id) if owner == home_of.get(x.game_id) else home_of.get(x.game_id)
    icer = owner if x.zone == "D" else other if x.zone == "O" else None
    if icer is None: continue
    nxt = st_by.get(x.game_id, np.array([]))
    nxt = nxt[nxt > x.abs]
    end = min(x.abs + ICE, nxt[0] if len(nxt) else x.abs + ICE)
    s = S_by.get(x.game_id)
    if s is None: continue
    w = s[(s["abs"] >= x.abs) & (s["abs"] <= end) & (s.team != icer)]
    q = PER.setdefault((x.game_id, icer), {})
    q["ice_n"] = q.get("ice_n", 0) + 1; q["ice_xga"] = q.get("ice_xga", 0) + float(w.xg.sum()); q["ice_ga"] = q.get("ice_ga", 0) + int(w.goal.sum())
# 6 Third-period push: 5-on-5 xG share in the third period with the score within one goal
s3 = S[(S.period == 3) & (S.own_sk == 5) & (S.opp_sk == 5) & ~S.own_pulled & (S.score_diff.abs() <= 1)]
for (gid, t), v in s3.groupby(["game_id", "team"]).xg.sum().items(): put(gid, t, p3_f=float(v))
for (gid, t), v in s3.groupby(["game_id", "opp"]).xg.sum().items(): put(gid, t, p3_a=float(v))
lap("metric pieces")

METRICS = [
    dict(k="escapes", name="Escapes", unit="wins over expected", hi=True, nd=1,
         short="Wins after the team's win chance fell to 25% or lower, minus the wins the model expected from those spots.",
         val=lambda L: sum(x.get("esc_won", 0) - x.get("esc_w", 0) for x in L), extra=lambda L: dict(n=sum(x.get("esc_n", 0) for x in L), won=sum(x.get("esc_won", 0) for x in L), exp=sum(x.get("esc_w", 0) for x in L))),
    dict(k="holds", name="Lead Holds", unit="wins over expected", hi=True, nd=1,
         short="Wins when leading after two periods, minus the wins the model expected from those leads.",
         val=lambda L: sum(x.get("hold_won", 0) - x.get("hold_w", 0) for x in L), extra=lambda L: dict(n=sum(x.get("hold_n", 0) for x in L), won=sum(x.get("hold_won", 0) for x in L), exp=sum(x.get("hold_w", 0) for x in L))),
    dict(k="answer", name="Answer Back", unit="xG share %", hi=True, nd=1,
         short="Share of the expected goals in the two minutes after the team concedes.",
         val=lambda L: 100 * sum(x.get("ans_f", 0) for x in L) / max(sum(x.get("ans_f", 0) + x.get("ans_a", 0) for x in L), 1e-9) if sum(x.get("ans_n", 0) for x in L) else None,
         extra=lambda L: dict(n=sum(x.get("ans_n", 0) for x in L), goals=sum(x.get("ans_g", 0) for x in L))),
    dict(k="shdanger", name="Short-Handed Danger", unit="xG allowed per 60", hi=False, nd=2,
         short="Expected goals allowed per 60 minutes while short-handed.",
         val=lambda L: 3600 * sum(x.get("sh_xga", 0) for x in L) / sum(x.get("sh_sec", 0) for x in L) if sum(x.get("sh_sec", 0) for x in L) > 600 else None,
         extra=lambda L: dict(minutes=sum(x.get("sh_sec", 0) for x in L) / 60, ga=sum(x.get("sh_ga", 0) for x in L))),
    dict(k="icing", name="After the Icing", unit="xG allowed per 100 icings", hi=False, nd=1,
         short="Expected goals allowed in the 40 seconds after the team ices the puck, per 100 icings.",
         val=lambda L: 100 * sum(x.get("ice_xga", 0) for x in L) / sum(x.get("ice_n", 0) for x in L) if sum(x.get("ice_n", 0) for x in L) >= 10 else None,
         extra=lambda L: dict(n=sum(x.get("ice_n", 0) for x in L), ga=sum(x.get("ice_ga", 0) for x in L))),
    dict(k="push", name="Third-Period Push", unit="5-on-5 xG share %", hi=True, nd=1,
         short="5-on-5 expected-goal share in third periods with the score within one goal.",
         val=lambda L: 100 * sum(x.get("p3_f", 0) for x in L) / max(sum(x.get("p3_f", 0) + x.get("p3_a", 0) for x in L), 1e-9),
         extra=lambda L: dict(xf=sum(x.get("p3_f", 0) for x in L), xa=sum(x.get("p3_a", 0) for x in L))),
]
team_games = {t: [] for t in SS.TEAMS}
for g in DONE.sort_values(["day", "gid"]).itertuples():
    for t in (g.H, g.A):
        team_games[t].append(int(g.gid))
mout = dict(asof=A.asof, metrics=[], teams={t: {} for t in SS.TEAMS})
for M in METRICS:
    vals = {}
    for t in SS.TEAMS:
        L = [PER.get((gid, t), {}) for gid in team_games[t]]
        v, v10 = M["val"](L), M["val"](L[-10:]) if len(L) >= 10 else None
        # one value per game for the trend line: rolling over the last 10 games
        roll = [r(M["val"](L[max(0, i - 9): i + 1]), 3) if i >= 9 else None for i in range(len(L))]
        vals[t] = dict(v=v, l10=v10, extra={k: r(x, 2) for k, x in M["extra"](L).items()}, roll=roll)
    have = [t for t in SS.TEAMS if vals[t]["v"] is not None]
    order = sorted(have, key=lambda t: -vals[t]["v"] if M["hi"] else vals[t]["v"])
    for i, t in enumerate(order):
        x = vals[t]
        per10 = (x["v"] / max(len(team_games[t]), 1) * 10) if M["unit"].startswith("wins") else x["v"]
        tr = None
        if x["l10"] is not None:
            tol = 0.25 if M["unit"].startswith("wins") else max(abs(per10) * 0.05, 0.05)
            tr = "flat" if abs(x["l10"] - per10) <= tol else ("up" if (x["l10"] > per10) == M["hi"] else "down")
        mout["teams"][t][M["k"]] = dict(v=r(x["v"], M["nd"] + 1), rank=i + 1, l10=r(x["l10"], M["nd"] + 1), trend=tr, extra=x["extra"], roll=x["roll"])
    # split-half check: the metric on odd games against even games, across teams (how much is repeatable)
    odd_ = [M["val"]([PER.get((gid, t), {}) for gid in team_games[t][0::2]]) for t in SS.TEAMS]
    even = [M["val"]([PER.get((gid, t), {}) for gid in team_games[t][1::2]]) for t in SS.TEAMS]
    ok = [(a, b) for a, b in zip(odd_, even) if a is not None and b is not None]
    rel = float(np.corrcoef(*zip(*ok))[0, 1]) if len(ok) > 5 else None
    mout["metrics"].append({**{k: M[k] for k in ("k", "name", "unit", "hi", "nd", "short")}, "split_half": r(rel, 3)})
# notable games: the biggest escapes and the leads that got away
esc = [(gid, t, x["esc_w"]) for (gid, t), x in PER.items() if x.get("esc_won") and x.get("esc_n")]
esc.sort(key=lambda z: z[2])
blown = [(gid, t, x["hold_w"]) for (gid, t), x in PER.items() if x.get("hold_n") and not x.get("hold_won")]
blown.sort(key=lambda z: -z[2])
lowest = sorted(((gid, t, x["low"]) for (gid, t), x in PER.items() if "low" in x and res.get((gid, t), {}).get("win")), key=lambda z: z[2])
def gline(gid, t, w):
    g = GINFO[gid]
    return dict(gid=gid, date=g.day.date().isoformat(), team=t, opp=g.A if t == g.H else g.H, home=t == g.H, gf=int(g.hg if t == g.H else g.ag),
                ga=int(g.ag if t == g.H else g.hg), dec=g.decision, w=r(w, 4))
mout["notable"] = dict(escapes=[gline(*z) for z in esc[:15]], blown=[gline(*z) for z in blown[:15]], lowest=[gline(*z) for z in lowest[:15]])
mout["league"] = dict(escape_rate=r(sum(x.get("esc_won", 0) for x in PER.values()) / max(1, sum(x.get("esc_n", 0) for x in PER.values())), 4),
                      escape_expected=r(sum(x.get("esc_w", 0) for x in PER.values()) / max(1, sum(x.get("esc_n", 0) for x in PER.values())), 4),
                      hold_rate=r(sum(x.get("hold_won", 0) for x in PER.values()) / max(1, sum(x.get("hold_n", 0) for x in PER.values())), 4),
                      hold_expected=r(sum(x.get("hold_w", 0) for x in PER.values()) / max(1, sum(x.get("hold_n", 0) for x in PER.values())), 4),
                      games=len(DONE))
mout["team_games"] = {t: team_games[t] for t in SS.TEAMS}
fpjson.dump(OUT / "metrics.json", mout)
lap("metrics.json")
print(f"nhl_deep: done in {time.time() - T0:.0f}s")
