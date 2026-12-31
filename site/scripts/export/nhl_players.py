"""NHL players for the website, every number from the player card's own facts (nhl/players/card_facts.py).

    OMP_NUM_THREADS=1 python3 site/scripts/export/nhl_players.py OUT_DIR

Writes, under OUT_DIR (site/public/data/nhl, git-ignored):
  players.json          every skater and goalie this season, one row each, with his rank in his position group
  rosters/<TEAM>.json   each team's players: every stat with rank, last 10 and trend, and the full game log
  players/<id>.json     the card, live: the facts plus the layers under them (rolling form, every season's running
                        totals, every shot by cell, season, type and strength, the goals he scored, set up or allowed)

This file reshapes; it does not model. Ranks are among forwards, defensemen or goalies with 10+ games, and expected goals
are scaled so the league's expected goals equal its goals, both as card_facts does them. Stats the card does not print
(shots, hits, Game Score and so on) are ranked by the same rule here.
A player whose card data fails is skipped with a line in the log: his page falls back to the roster file. Card facts are
read with money=False, only named fields are copied out, and clean() refuses a file with a contract field in it.
"""
import pathlib, re, sys, time
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path[:0] = [str(pathlib.Path(__file__).parent), str(ROOT / "nhl/players"), str(ROOT / "nhl/game")]
import fpjson  # noqa: E402
import card, card_facts as CF, logo_ink, xg  # noqa: E402

OUT = pathlib.Path(sys.argv[1]); (OUT / "rosters").mkdir(parents=True, exist_ok=True); (OUT / "players").mkdir(exist_ok=True)
T0 = time.time()
lap = lambda m: print(f"nhl_players: {m} ({time.time() - T0:.0f}s)", flush=True)
def r(v, n=15):
    """Rounded for the page (15 places by default, so the page prints what the card prints); None for a missing value; whole numbers without a decimal."""
    if v is None or not np.isfinite(float(v)): return None
    v = round(float(v), n); return int(v) if v == int(v) else v


CUR = CF.CUR

L, SH, P = CF.league()
NOW = L[L.season == CUR].copy()
lap("card facts loaded")

# =============== what the card does not carry: primary assists, faceoffs, penalties, Game Score ===============
EV = xg.load(); EV = EV[EV.season == CUR]
ev = EV[EV.period_type != "SO"]
count = lambda d, who: d.dropna(subset=[who]).groupby(["game_id", who]).size()
gl, fo, pn = (ev[ev.type == t] for t in ("goal", "faceoff", "penalty"))
s5 = SH[(SH.season == CUR) & (SH.own_sk == 5) & (SH.opp_sk == 5) & ~SH.own_pulled]
key = list(zip(NOW.game_id, NOW.player_id)); look = lambda s: s.reindex(key).fillna(0).values
NOW["a1"], NOW["fow"], NOW["fol"], NOW["pt"], NOW["pd"] = (look(count(*x)) for x in ((gl, "p2"), (fo, "p1"), (fo, "p2"), (pn, "p1"), (pn, "p2")))
NOW["ixg5"] = look(s5.groupby(["game_id", "p1"]).xg.sum())
for c in ("blocks", "sog", "plus_minus", "hits", "pim", "saves"): NOW[c] = pd.to_numeric(NOW[c], errors="coerce").fillna(0)
NOW["a2"] = (NOW.assists - NOW.a1).clip(lower=0)
NOW["gs"] = np.where(NOW.pos == "G", -0.75 * NOW.goals_against + 0.1 * NOW.saves,       # house Game Score (nhl/game/gamedata.py weights)
                     0.75 * NOW.goals + 0.7 * NOW.a1 + 0.55 * NOW.a2 + 0.075 * NOW.sog + 0.05 * NOW.blocks + 0.15 * NOW.pd - 0.15 * NOW.pt
                     + 0.01 * NOW.fow - 0.01 * NOW.fol + 0.15 * NOW.plus_minus)
isH = NOW.team_id == NOW.home_id
NOW["team"], NOW["opp"], NOW["ishome"] = np.where(isH, NOW.home, NOW.away), np.where(isH, NOW.away, NOW.home), isH

EXTRA = {False: ["sog", "ixg5", "gs", "pm", "blk", "hits", "pim", "fo"], True: ["gaa", "sa", "gs"]}
FEWER, RATE = {"pim", "gaa"}, {"gs", "fo", "gaa"}         # fewer is better; a rate, not a season total


def more(d, goalie):
    """The stats the card leaves out, for some of a player's games (or a groupby of players), in the style of card_facts.line."""
    s = lambda c: d[c].sum()
    if goalie: return dict(gaa=s("goals_against") * 3600 / s("toi_sec"), sa=s("shots_against"), gs=d.gs.mean())
    n = s("fow") + s("fol"); fo_ = 100 * CF.div(s("fow"), n)
    return dict(sog=s("sog"), ixg5=s("ixg5"), gs=d.gs.mean(), pm=s("plus_minus"), blk=s("blocks"), hits=s("hits"), pim=s("pim"), fow=s("fow"), fol=s("fol"),
                fo=fo_.where(n >= 50) if isinstance(n, pd.Series) else fo_ if n >= 50 else float("nan"))


GROUPS = ["forwards", "defensemen", "goalies"]
MORE_RANK, FORM_RANK, FORM_N, LINES = {}, {}, {}, {}
for g in GROUPS:
    G = g == "goalies"; by = NOW[NOW.group == g].groupby("player_id")
    LINES[g] = pd.DataFrame({**CF.line(by, G), **more(by, G)})
    t = LINES[g][LINES[g].gp >= CF.MIN_NOW]
    MORE_RANK[g] = (t[EXTRA[G]].round(6) * [-1 if k in FEWER else 1 for k in EXTRA[G]]).rank(ascending=False, method="min")
    f = pd.DataFrame(CF.line(NOW[(NOW.group == g) & NOW.player_id.isin(t.index)].groupby("player_id").tail(10).groupby("player_id"), G))   # his last 10 against everyone else's last 10
    FORM_RANK[g] = (f[CF.RANKED[G]].round(6) * [-1 if k in CF.LOW else 1 for k in CF.RANKED[G]]).rank(ascending=False, method="min"); FORM_N[g] = len(f)


def rank(t, pid, k):
    v = t[k].get(pid, float("nan")); return None if np.isnan(v) else int(v)


def stats(pid, d, g):
    """{stat: value, rank in his position group, last 10, trend}: the card's stats through card_facts, the rest by the same rule."""
    G = g == "goalies"; a, b = {**CF.line(d, G), **more(d, G)}, {**CF.line(d.tail(10), G), **more(d.tail(10), G)}; n = a["gp"]; o = dict(gp=dict(v=int(n), rank=None, l10=None, trend=None))
    for k in CF.RANKED[G]:
        q = CF.rank_of(pid, CUR, g, k); o[k] = dict(v=r(a[k]), rank=q and q[0], l10=r(b[k]), trend=CF.arrow(k, a[k], b[k], n))
    for k in EXTRA[G]: o[k] = dict(v=r(a[k]), rank=rank(MORE_RANK[g], pid, k), l10=r(b[k]), trend=CF.arrow("toi" if k in RATE else "g", a[k], b[k], n))   # arrow() only needs to know rate or total
    return o


# =============== rosters and the index ===============
SK_LOG = ["gid", "date", "opp", "home", "toi", "g", "a1", "a2", "sog", "ixg", "gs", "pm", "blk", "hits", "pim", "fow", "fol", "team"]
GK_LOG = ["gid", "date", "opp", "home", "toi", "sa", "sv", "ga", "gsae", "dec", "gs", "team"]


def log(d, G):
    if G: return [[int(x.game_id), x.date, x.opp, bool(x.ishome), int(x.toi_sec), int(x.shots_against), int(x.saves), int(x.goals_against), r(x.gsae, 3),
                   x.decision if isinstance(x.decision, str) else "", r(x.gs, 3), x.team] for x in d.itertuples()]
    return [[int(x.game_id), x.date, x.opp, bool(x.ishome), int(x.toi_sec), int(x.goals), int(x.a1), int(x.a2), int(x.sog), r(x.ixg, 3), r(x.gs, 3), int(x.plus_minus),
             int(x.blocks), int(x.hits), int(x.pim), int(x.fow), int(x.fol), x.team] for x in d.itertuples()]


THROUGH = str(NOW.date.max())
ONICE = str(NOW[NOW.ev > 0].date.max())                    # five-on-five numbers come from shift reports, which are pulled by hand
SK_COLS = ["id", "name", "team", "pos", "gp", "g", "a", "p", "ixg", "fin", "p60", "toi", "xga60", "xgs", "sog", "gs", "pm"]
GK_COLS = ["id", "name", "team", "pos", "gp", "gsae", "svp", "hqsv", "strong", "gaa", "gs"]
rosters, idx = {}, {True: [], False: []}
for pid, d in NOW.groupby("player_id"):
    pid = int(pid); g = d.group.iloc[-1]; G = g == "goalies"; s = stats(pid, d, g); team = d.team.iloc[-1]
    p = dict(id=pid, name=P.name.get(pid, d.name.iloc[-1]), pos=d.pos.iloc[-1], goalie=G, team=team, teams=list(dict.fromkeys(d.team)), s=s, log=log(d, G))
    rosters.setdefault(team, []).append(p)
    ks = (GK_COLS if G else SK_COLS)[4:]
    idx[G].append([pid, p["name"], team, p["pos"], *[r(s[k]["v"], 15 if k == "toi" else 6) for k in ks], *[s[k]["rank"] for k in ks]])
for t, ps in rosters.items(): fpjson.dump(OUT / "rosters" / f"{t}.json", dict(team=t, asof=THROUGH, onice=ONICE, sk_cols=SK_LOG, gk_cols=GK_LOG, players=ps))
cols = lambda c: c + [f"rk_{k}" for k in c[4:]]
fpjson.dump(OUT / "players.json", dict(asof=THROUGH, onice=ONICE, min=CF.MIN_NOW, pool={g: CF.ranks(CUR, g)[1] for g in GROUPS}, sk_cols=cols(SK_COLS), gk_cols=cols(GK_COLS), skaters=idx[False], goalies=idx[True]))
lap(f"index and rosters ({len(idx[False])} skaters, {len(idx[True])} goalies)")

# =============== one file per player: the card and the layers under it ===============
CAR = pd.read_csv(CF.PD / "careers.csv"); CAR = CAR[CAR.season == CUR].set_index("player_id").gp     # career totals are pulled weekly: find the day they run through
days = sorted(NOW.date.unique())[-21:]; fit = lambda d: (NOW[NOW.date <= d].groupby("player_id").size().reindex(CAR.index).fillna(0) == CAR).mean()
CAREER = max(days, key=fit)                                 # the first day that matches when nobody played after it
CAREER = THROUGH if fit(CAREER) == fit(THROUGH) else str(CAREER)
GAMES = L[["game_id", "home", "away", "home_id", "date"]].drop_duplicates("game_id").set_index("game_id")
SINCE = sorted(SH.season.unique())[-3:]
Z = SH[SH.season.isin(SINCE)].join(GAMES, on="game_id")
Z["kind"] = Z.shot_type.map(CF.SHOTS).fillna("Other")
Z["how"] = np.where(Z.own_pulled, 2, np.where((Z.own_sk == 5) & (Z.opp_sk == 5), 0, np.where(Z.own_sk > Z.opp_sk, 1, 2)))      # five-on-five, the shooting team's power play, anything else
Z["his"], Z["other"] = np.where(Z.team_id == Z.home_id, Z.home, Z.away), np.where(Z.team_id == Z.home_id, Z.away, Z.home)
BY = {False: dict(tuple(Z.groupby("p1"))), True: dict(tuple(Z[Z.goalie_id.notna()].groupby("goalie_id")))}
GOALS = Z[Z.goal == 1]
FEED = pd.concat([CF.passes(s) for s in SINCE])            # the goals the card's set-up rink counts
FED = GOALS.merge(FEED[["game_id", "idx", "p2"]], on=["game_id", "idx"]); FED = dict(tuple(FED.groupby("p2")))
FEED_THROUGH = str(GAMES.date.reindex(FEED.game_id).max())
every = xg.load(); every = every[(every.type == "goal") & every.season.isin(SINCE)][["game_id", "idx", "p2"]]; EVERY = GOALS.merge(every, on=["game_id", "idx"]).groupby("p2").size()
who = lambda i: P.name.get(i, "") if i == i else ""


def goal_rows(z, other, opp):
    """Goals as rows: date, game, opponent, the other man (goalie beaten, scorer), shot, feet, chance to score, strength, period, second."""
    return [[x.date, int(x.game_id), getattr(x, opp), who(getattr(x, other)), CF.SHOT_ORDER.index(x.kind), int(round(x.dist)), r(x.xg, 3), int(x.how), int(x.period), int(x.sec)] for x in z.sort_values(["date", "game_id", "period", "sec"]).itertuples()]


SPOT, U = {}, Z[["depth", "lat"]].drop_duplicates()      # the card's own cell for every spot on the rink: a shot on the edge of two cells has to land in the one the card picks
for i in range(0, len(U), 60):                             # 60 spots a call, each with its own power of two as "goals", so a cell's total says which spots are in it
    u = U.iloc[i:i + 60].assign(goal=2 ** np.arange(len(U.iloc[i:i + 60]))); at = list(zip(u.depth, u.lat))
    for y, x, _, bits in CF.cells(u): SPOT.update({at[j]: (y, x) for j in range(len(at)) if bits >> j & 1})
lap(f"rink cells for {len(SPOT)} spots")


def shots(z, cells):
    """Every shot as [cell, season, type, strength, zone, goal, chance to score x 1000], so the page can filter the rink."""
    if not len(z): return []
    j = {tuple(x[:2]): i for i, x in enumerate(cells)}; i = np.array([j[SPOT[k]] for k in zip(z.depth, z.lat)])
    n, g = np.bincount(i, minlength=len(cells)), np.bincount(i, z.goal.values, len(cells))
    if [list(map(int, x)) for x in zip(n, g)] != [x[2:] for x in cells]: raise ValueError("shots do not add up to the card's cells")
    return np.c_[i, z.season.map(SINCE.index), z.kind.map(CF.SHOT_ORDER.index), z.how, z.zone.map(CF.ZONES.index), z.goal, (z.xg * 1000).round()].astype(int).tolist()


MONEY = re.compile(r"contract|worth|surplus|salary|cap(_|$)|^cap|aav|price|paid|^pay|deal|comps|dollar|money", re.I)


def clean(o, path=""):
    """No contract or worth field leaves this script (no rights review yet)."""
    if isinstance(o, dict):
        for k, v in o.items():
            if MONEY.search(str(k)): raise ValueError(f"money field {path}.{k}")
            clean(v, f"{path}.{k}")
    elif isinstance(o, (list, tuple)):
        for v in o: clean(v, path)
    elif isinstance(o, str) and "$" in o: raise ValueError(f"dollar sign in {path}")
    return o


RUN = {False: dict(p="p", g="goals", a="assists", ixg="ixg", fin=None), True: dict(gsae="gsae", strong="strong", wins=None)}


def player(pid):
    F = CF.facts(str(pid), money=False); G, g, gp = F["goalie"], F["group"], int(F["line"]["gp"])
    me = L[L.player_id == pid]; now = me[me.season == CUR]; ks = CF.RANKED[G]
    runs = {}
    for k, c in RUN[G].items():
        x = me.gne - me.ixg if k == "fin" else (me.decision == "W").astype(int) if k == "wins" else me[c]
        runs[k] = [[r(v, 3) for v in np.r_[0, q.cumsum().values]] for _, q in x.groupby(me.season)]
    if any(not np.allclose(a, b["y"], atol=.002) for a, b in zip(runs["gsae" if G else "p"], F["runs"])): raise ValueError("running totals differ from the card")
    form = [CF.line(now.iloc[i - 10:i], G) for i in range(10, gp + 1)]
    z = BY[G].get(pid, Z.iloc[:0]); Y = F["yard"]; C = F.get("career"); role = F.get("role") or {}
    o = dict(id=pid, name=F["name"], team=F["team"], pos=F["pos"], group=g, goalie=G, pool=F["pool"], through=F["through"], onice=ONICE, ink=logo_ink.NHL[F["team"]][0], ink2=card.second(F["team"]),
             full=card.TEAM[F["team"]], number=int(F["bio"]["number"]) if F["bio"].get("number") else None, role=card.role(F), role_through=role.get("through"),
             bio=[x for x in card.bio(F) if x], headline=card.story(F), line={k: r(v) for k, v in F["line"].items()},
             stats={k: dict(v=r(s["v"]), rank=s["rank"] and s["rank"][0], l10=r(s["l10"]), trend=s["arrow"]) for k, s in F["stats"].items()}, l10={k: r(v) for k, v in F["l10"].items()},
             own=Y["own"] and {k: r(v) for k, v in Y["own"].items()}, typical=Y["peer"] and {k: v if isinstance(v, str) else r(v) for k, v in Y["peer"].items()},
             lead={k: dict(name=v["name"], v=r(v["v"]), me=v["me"]) for k, v in Y["lead"].items()},
             years=[{**{k: s[k] if isinstance(s[k], str) else r(s[k]) for k in ["season", "gp", *ks, *(["record", "sa60", "starts"] if G else [])]}, "rank": {k: v and v[0] for k, v in s["rank"].items()}, "of": max([v[1] for v in s["rank"].values() if v] or [0])} for s in F["seasons"]],
             runs=runs, form={k: [r(x[k], 4) for x in form] for k in ks}, form_rank={k: rank(FORM_RANK[g], pid, k) for k in ks} if pid in FORM_RANK[g].index else None, form_of=FORM_N[g],
             spans={str(n): {k: r(v) for k, v in CF.line(now.tail(n), G).items()} for n in (5, 10, 20) if gp >= n},
             since=F["zones_since"], seasons=[CF.season_name(s) for s in SINCE], zones={k: dict(shots=v["shots"], goals=v["goals"], avg=r(v["avg"], 4)) for k, v in F["zones"].items()},
             types=[dict(name=v["name"], shots=v["shots"], goals=v["goals"], avg=r(v["avg"], 4)) for v in F["shot_types"]], cells=[x[:2] for x in F["cells"]], shots=shots(z, F["cells"]),
             goals=goal_rows(z[z.goal == 1], "p1" if G else "goalie_id", "his" if G else "other"), last=F["last"])
    for t, x in zip(o["last"], now.tail(10).itertuples()): t["gid"] = int(x.game_id); t.update({k: r(t[k], 4) for k in ("ixg", "gsae", "toi", "min") if k in t})
    if C: o["career"] = dict(gp=C["gp"], g=C["g"], a=C["a"], p=C["p"], wins=C["wins"], record=C["record"], since=C["since"], through=CAREER)
    if not G:
        S, f = F["setups"], FED.get(pid, GOALS.iloc[:0]); behind = EVERY.get(pid, 0) != S["goals"]
        if len(f) != S["goals"]: raise ValueError("set-ups differ from the card")
        o["setups"] = dict(goals=S["goals"], cells=S["cells"], zones=S["zones"], to=S["to"], rows=goal_rows(f, "p1", "other"), through=FEED_THROUGH if behind else THROUGH)
    return clean(o)


bad, off, off_n = [], [], 0
for t, ps in rosters.items():
    for p in ps:
        try: o = player(p["id"])
        except (Exception, SystemExit) as e:
            bad.append(p["name"]); print(f"nhl_players: {p['name']} ({p['id']}) keeps the simple page: {type(e).__name__}: {e}", flush=True); continue
        fpjson.dump(OUT / "players" / f"{p['id']}.json", o)
if bad and len(bad) > .05 * len(NOW.player_id.unique()): print(f"::warning::nhl_players: {len(bad)} players have no card data", flush=True)
assert not {"resign", "worth"} & set(sys.modules), "contract code was loaded"
lap(f"{sum(map(len, rosters.values())) - len(bad)} player files, {len(bad)} on the simple page; games through {THROUGH}, five-on-five through {ONICE}, set-ups through {FEED_THROUGH}, careers through {CAREER}")
