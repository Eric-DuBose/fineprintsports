"""Every number on an NHL player card, as one dict. The card image (card.py) and the website read the same facts.

facts("Vasilevskiy") -> dict. Goalies are ranked with goalies, forwards with forwards, defensemen with defensemen.
xG is FP-xG v1, cross-fitted by season (deep_dive.scored_shots): no shot is scored by a model that saw it. Each season is
then scaled so league xG equals league goals, which makes zero an average shooter or goalie that season.
Empty-net shots are left out of xG, and out of the goals compared with it. Data: NHL.
"""
import functools, json, math, pathlib, sys, unicodedata
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "nhl/players"), str(ROOT / "nhl/game")]
import deep_dive  # noqa: E402

GD, PD = ROOT / "nhl/game/data", ROOT / "nhl/players/data"
CUR = deep_dive.CUR
HQ = .15                                   # a high-quality chance, same cut as the recap
MIN_NOW, MIN_G, MIN_S = 10, 25, 40         # games to be ranked: this season; earlier seasons, goalies and skaters
ZONES = ["Inner slot", "High slot", "Left side", "Right side", "Point"]
season_name = lambda s: f"{s // 10000}-{s % 100:02d}"


def zone(depth, lat):
    """The recap's zones (recap.ZONES). lat > 0 is the shooter's left."""
    a = np.abs(lat)
    return np.select([(depth < 20) & (a < 9 + np.maximum(depth, 0) * .1), (depth >= 20) & (depth < 38) & (a < 14), (depth < 38) & (lat > 0), depth < 38],
                     ["Inner slot", "High slot", "Left side", "Right side"], "Point")


@functools.lru_cache(1)
def league():
    """(player-games, shots, players): the whole league since 2021-22, one row per player per game he played."""
    sh = deep_dive.scored_shots()
    sh = sh[~sh.empty_net].copy()
    k = sh.groupby("season").goal.sum() / sh.groupby("season").xg.sum()
    sh["xg"] = sh.xg * sh.season.map(k)
    sh["hq"], sh["on"], sh["zone"] = sh.xg >= HQ, sh.type != "missed-shot", zone(sh.depth, sh.lat)
    games = pd.concat([pd.read_csv(f) for f in sorted(GD.glob("games_*.csv"))]).drop_duplicates("game_id")
    L = pd.concat([pd.read_csv(f) for f in sorted(GD.glob("lineups_*.csv.gz"))]).drop_duplicates(["game_id", "player_id"])
    L = L[L.toi_sec > 0].merge(games[["game_id", "season", "date", "home", "away", "home_id", "home_score", "away_score", "last_period"]], on="game_id")
    s = sh.groupby(["game_id", "p1"]).agg(ixg=("xg", "sum"), gne=("goal", "sum")).rename_axis(["game_id", "player_id"])
    q = sh[sh.goalie_id.notna()]
    g = q.groupby(["game_id", "goalie_id"]).agg(xga=("xg", "sum"), ga=("goal", "sum")).rename_axis(["game_id", "player_id"])
    h = q[q.hq & q.on].groupby(["game_id", "goalie_id"]).agg(hqs=("goal", "size"), hqg=("goal", "sum")).rename_axis(["game_id", "player_id"])
    L = L.join(s, on=["game_id", "player_id"]).join(g, on=["game_id", "player_id"]).join(h, on=["game_id", "player_id"])
    num = ["ixg", "gne", "xga", "ga", "hqs", "hqg", "shots_against", "goals_against", "starter"]
    L[num] = L[num].fillna(0)
    on = pd.concat([pd.read_csv(f) for f in sorted(PD.glob("onice_*.csv.gz"))])           # five-on-five expected goals with him on the ice (onice.py)
    L = L.merge(on, on=["game_id", "player_id"], how="left"); L[["ev", "xgf", "xga5"]] = L[["ev", "xgf", "xga5"]].fillna(0)
    L["p"], L["gsae"] = L.goals + L.assists, L.xga - L.ga
    L["group"] = np.select([L.pos == "G", L.pos == "D"], ["goalies", "defensemen"], "forwards")
    L["strong"] = ((L.gsae > 0) & (L.starter == 1)).astype(int)
    P = pd.read_csv(GD / "players.csv").drop_duplicates("player_id").set_index("player_id")
    return L.sort_values(["date", "game_id"]), sh, P


plain = lambda s: "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)).lower().replace(".", "").strip()


def find(who):
    """Player id from an id or any part of a name. Only players who have played this season; asks for more if several fit."""
    L, _, P = league()
    now = set(L[L.season == CUR].player_id)
    if str(who).isdigit():
        if int(who) not in now: raise SystemExit(f"{who} has not played this season")
        return int(who)
    names = {i: plain(P.name[i]) for i in now if i in P.index}
    q = plain(who)
    hit = [i for i, n in names.items() if n == q] or [i for i, n in names.items() if n.split(" ", 1)[-1] == q] or [i for i, n in names.items() if q in n]
    if len(hit) == 1: return hit[0]
    raise SystemExit(f"{who}: " + ("no player this season by that name" if not hit else "which one? " + ", ".join(f"{P.name[i]} ({i})" for i in hit)))


def div(a, b):
    """a / b, or nan when there is nothing to divide by (a backup who never started, a season without a best chance faced)."""
    return a / b if isinstance(b, pd.Series) else a / b if b else float("nan")


def line(d, goalie):
    """The season line for some of a player's games. d may be a groupby of players, giving one row each."""
    s = lambda c: d[c].sum()
    gp, h = d.game_id.count(), s("toi_sec") / 3600
    if goalie:
        return dict(gp=gp, gsae=s("gsae"), svp=1 - div(s("goals_against"), s("shots_against")), hqsv=1 - div(s("hqg"), s("hqs")), strong=div(s("strong"), s("starter")),
                    n_strong=s("strong"), starts=s("starter"), sa60=s("shots_against") / h, shots=s("shots_against"), ga=s("goals_against"))
    return dict(gp=gp, p=s("p"), g=s("goals"), a=s("assists"), ixg=s("ixg"), fin=s("gne") - s("ixg"), p60=s("p") / h, toi=h * 60 / gp, sog=s("sog"),
                xga60=div(s("xga5"), s("ev")) * 3600, xgs=div(s("xgf"), s("xgf") + s("xga5")))


RANKED = {True: ["gsae", "svp", "hqsv", "strong"], False: ["p", "g", "a", "ixg", "fin", "p60", "toi", "xga60", "xgs"]}
LOW = {"xga60"}                            # fewer is better
PER_GAME = {"gsae", "p", "g", "a", "ixg", "fin"}      # totals: the last-10 arrow compares them per game


@functools.lru_cache(None)
def ranks(season, group):
    L, _, _ = league()
    g = group == "goalies"
    t = pd.DataFrame(line(L[(L.season == season) & (L.group == group)].groupby("player_id"), g))
    t = t[t.gp >= (MIN_NOW if season == CUR else MIN_G if g else MIN_S)]
    return (t[RANKED[g]].round(6) * [-1 if k in LOW else 1 for k in RANKED[g]]).rank(ascending=False, method="min"), len(t)


def rank_of(pid, season, group, k):
    r, n = ranks(season, group)
    v = r[k].get(pid, float("nan"))
    return None if math.isnan(v) else [int(v), n]


def arrow(k, now, last, gp):
    """Last 10 games against the whole season: up, down, or flat inside 10% (save percentages: 5 points)."""
    if gp < 12 or any(math.isnan(x) for x in (now, last)): return None
    a, b = (last / 10, now / gp) if k in PER_GAME else (last, now)
    tol = .005 if k in ("svp", "hqsv") else max(abs(b) * .1, .02)
    return "flat" if abs(a - b) <= tol else "up" if a > b else "down"


SHOTS = {"wrist": "Wrist or snap", "snap": "Wrist or snap", "slap": "Slap", "backhand": "Backhand", "tip-in": "Tip", "deflected": "Tip"}   # the league's wrist and snap labels depend on the building, so they are one type here
SHOT_ORDER = ["Wrist or snap", "Slap", "Backhand", "Tip", "Other"]
LINES = {"forwards": (3, ["First line", "Second line", "Third line", "Fourth line"]), "defensemen": (2, ["First pair", "Second pair", "Third pair"])}
ROLE_GAMES = 20                            # a role is read from his last 20 games with shift reports


@functools.lru_cache(1)
def usage():
    """Seconds each skater played at five-on-five, on the power play and on the penalty kill in each game this season, beside his team's totals.

    Counted second by second from the shift reports (nhl/holiday/data, pulled in GitHub Actions). Both goalies in net; a power play is more skaters than the other side."""
    f = ROOT / f"nhl/holiday/data/shifts_{CUR}.csv.gz"
    L = league()[0]; L = L[L.season == CUR]; cols = ["game_id", "player_id", "ev", "pp", "pk", "tev", "tpp", "tpk"]
    if not f.exists(): return pd.DataFrame(columns=cols + ["group", "date", "team_id", "toi_sec"])
    S = pd.read_csv(f); S = S[S.period <= 4]; S["a"], S["b"] = (S.period - 1) * 1200 + S.start, (S.period - 1) * 1200 + S.end
    pos = L.set_index(["game_id", "player_id"]).pos.to_dict(); rows = []
    for gid, g in S.groupby("game_id"):
        ids = g.player_id.unique(); ix = g.player_id.map({p: i for i, p in enumerate(ids)}).values; T = int(g.b.max()) + 1
        M = np.zeros((len(ids), T + 1), np.int16); np.add.at(M, (ix, g.a.values), 1); np.add.at(M, (ix, g.b.values), -1); on = M.cumsum(1)[:, :T] > 0
        team = g.groupby("player_id").team.first().reindex(ids).values; kind = np.array([pos.get((gid, p), "") for p in ids]); teams = list(dict.fromkeys(team))
        if len(teams) != 2: continue
        sk = {t: on[(team == t) & (kind != "G") & (kind != "")].sum(0) for t in teams}; net = on[kind == "G"].sum(0) == 2
        for t, o in (teams, teams[::-1]):
            ev, pp, pk = net & (sk[t] == 5) & (sk[o] == 5), net & (sk[t] > sk[o]) & (sk[o] >= 3), net & (sk[t] < sk[o]) & (sk[t] >= 3)
            rows += [(gid, ids[i], (on[i] & ev).sum(), (on[i] & pp).sum(), (on[i] & pk).sum(), ev.sum(), pp.sum(), pk.sum()) for i in np.where((team == t) & (kind != "G") & (kind != ""))[0]]
    return pd.DataFrame(rows, columns=cols).merge(L[["game_id", "player_id", "group", "date", "team_id", "toi_sec"]], on=["game_id", "player_id"])


def split(v):
    """The natural break in a set of numbers: the cut that leaves the two sides tightest (two-group k-means in one dimension)."""
    v = np.sort(np.asarray(v, float)); n = len(v); c, c2 = np.cumsum(v), np.cumsum(v ** 2); i = np.arange(1, n)
    within = (c2[i - 1] - c[i - 1] ** 2 / i) + (c2[-1] - c2[i - 1] - (c[-1] - c[i - 1]) ** 2 / (n - i))
    k = int(np.argmin(within)); return float((v[k] + v[k + 1]) / 2)


@functools.lru_cache(1)
def roles():
    """Each skater's line or pair and how he is used, from his last 20 games: {player: role}, and the cuts that separate regulars on each special team.

    Line or pair: where his total ice time ranks among his team's forwards (three to a line) or defensemen (two to a pair) each game, averaged.
    The average holds from one 20-game stretch to the next more often than his most common line (73% against 60%, Model Reviewer, Dec 26 2026).
    A regular on the power play or penalty kill plays a share of his team's time there above the natural break for his position, which for
    forwards on the power play falls between first and second units. Players with fewer than 10 games get no role.
    Total ice time, not five-on-five (Dec 26 2026): at five-on-five Cale Makar came out second pair, because his power-play minutes cost him even-strength shifts."""
    U = usage()
    if U.empty: return {}, {}
    per, names = U.group.map(lambda g: LINES[g][0]), U.group.map(lambda g: len(LINES[g][1]))
    U = U.assign(line=np.minimum(np.ceil(U.groupby(["game_id", "team_id", "group"]).toi_sec.rank(ascending=False, method="first") / per), names).astype(int)).sort_values("date")
    t = U.groupby("player_id").tail(ROLE_GAMES); g = t.groupby("player_id")
    a = pd.DataFrame(dict(group=g.group.last(), n=g.size(), pp=g.pp.sum() / g.tpp.sum().clip(lower=1), pk=g.pk.sum() / g.tpk.sum().clip(lower=1),
                          line=g.line.mean().round().astype(int)))
    cuts = {grp: dict(pp=split(q.pp[q.n >= MIN_NOW]), pk=split(q.pk[q.n >= MIN_NOW])) for grp, q in a.groupby("group")}
    out = {}
    for pid, r in a[a.n >= MIN_NOW].iterrows():
        c = cuts[r.group]; pp, pk = r.pp >= c["pp"], r.pk >= c["pk"]; fwd = r.group == "forwards"
        kind = "two-way" if pp and pk else ("scoring" if fwd else "offensive") if pp else ("checking" if fwd else "defensive") if pk else "even-strength"
        out[pid] = dict(line=int(r.line), slot=LINES[r.group][1][int(r.line) - 1], kind=kind, pp=float(r.pp), pk=float(r.pk), games=int(r.n), through=str(t.date.max()))
    return out, cuts


CELL = 4.6                                 # feet across a rink cell


def cells(z):
    """Shots and goals in six-sided cells of the attacking end: [feet from the goal line, feet to the shooter's left, shots, goals]."""
    dx, dy = CELL, CELL * .75 ** .5
    row = np.round(z.depth / dy); col = np.round(z.lat / dx - (row % 2) / 2) + (row % 2) / 2
    # a point near a slanted edge can be closer to a cell in the next row: check the neighbors
    best = np.hypot(z.depth - row * dy, z.lat - col * dx)
    for step in (-1, 1):
        r = row + step; c = np.round(z.lat / dx - (r % 2) / 2) + (r % 2) / 2; d = np.hypot(z.depth - r * dy, z.lat - c * dx)
        m = d < best; row, col, best = row.where(~m, r), col.where(~m, c), best.where(~m, d)
    t = z.groupby([(row * dy).round(3), (col * dx).round(3)]).goal.agg(["size", "sum"])
    return [[float(a), float(b), int(n), int(g)] for (a, b), n, g in t.itertuples()]


YARD = {True: ["gsae", "svp", "hqsv", "strong"], False: ["g", "a", "p", "ixg", "p60", "xga60", "xgs"]}     # the numbers at the top of the card


def yardsticks(pid, me, group, gp):
    """Three yardsticks for each number at the top of the card (Eric, Dec 26 2026): his own average and the average regular in his role at the same
    number of games, and the league leader. own is None without two earlier seasons that long; peer without a role."""
    L, _, P = league(); G = group == "goalies"; ks = YARD[G]; mine = roles()[0].get(pid)
    past = [line(d.iloc[:gp], G) for _, d in me[me.season != CUR].groupby("season") if len(d) >= gp]
    own = {k: float(np.nanmean([x[k] for x in past])) for k in ks} | dict(n=len(past)) if len(past) >= 2 else None
    now = L[(L.season == CUR) & (L.group == group)]; t = pd.DataFrame(line(now.groupby("player_id"), G)); t = t[t.gp >= MIN_NOW]; peer = None
    if G:
        first = now.groupby(["team_id", "player_id"]).starter.sum().groupby("team_id").idxmax().map(lambda x: x[1])   # each team's goalie with the most starts
        name, reg = "No. 1 goalie", t[t.index.isin(set(first))]
    elif mine: name, reg = mine["slot"].lower().replace(" ", "-") + (" forward" if group == "forwards" else " defenseman"), t[[roles()[0].get(i, {}).get("line") == mine["line"] for i in t.index]]
    if G or mine: peer = {k: float((reg[k] / reg.gp).mean() * gp if k in PER_GAME else reg[k].mean()) for k in ks} | dict(name=name, slot="No. 1" if G else mine["slot"], pace=float((reg["gsae" if G else "p"] / reg.gp).mean()))
    lead = {}
    for k in ks:
        i = t[k].idxmin() if k in LOW else t[k].idxmax(); lead[k] = dict(name=P.name[i], v=float(t[k][i]), me=bool(i == pid))
    return dict(own=own, peer=peer, lead=lead)


@functools.lru_cache(None)
def passes(season):
    """Every goal of a season with the player who made the last pass (p2)."""
    ev = pd.read_csv(GD / f"events_{season}.csv.gz", usecols=["game_id", "idx", "type", "p2"])
    new = [pd.read_csv(f, usecols=ev.columns) for f in sorted((GD / "live").glob(f"{season // 10000}*.csv.gz"))]     # games since the last full pull, one file each; they win, as in xg.load()
    if new: new = pd.concat(new); ev = pd.concat([ev[~ev.game_id.isin(new.game_id.unique())], new])
    return ev.query("type == 'goal'")


def deal(F, pid):
    """Adds his contract, the players most like him and what he is worth."""
    sys.path.insert(0, str(ROOT / "nhl/contracts")); import resign   # here, because resign reads this module
    F["contract"] = resign.contract(pid, F["pos"], CUR // 10000)
    sys.path.insert(0, str(ROOT / "nhl/worth")); import worth
    his = lambda i: worth.worth(i) if i in worth.tables()[0].index else None
    for c in F["contract"]["comps"]:
        w = his(c["id"]) or {}; c["worth"], c["worth_share"], c["deal"] = w.get("printed"), w.get("share"), resign.running(c["id"], CUR // 10000)
    for y in F["contract"]["left"]: y["worth"] = (worth.worth(pid, y["season"]) if pid in worth.tables()[0].index else {}).get("dollars")   # each year left on his deal: a year older, on that season's cap
    C = F["contract"]["comps"]; C.sort(key=lambda c: not (c["deal"] and c["worth"])); F["contract"]["comps"] = C[:4]   # nearest first, ahead of anyone without a deal on file or a game this season
    F["worth"] = his(pid)


def facts(who, money=True):
    """money=False leaves out the contract and the worth (the website): nothing in nhl/contracts or nhl/worth is read."""
    L, sh, P = league()
    pid = find(who)
    me = L[L.player_id == pid]
    now = me[me.season == CUR]
    group = now.group.iloc[-1]; G = group == "goalies"
    bios = pd.read_csv(PD / "bios.csv").set_index("player_id")
    bio = {k: (None if pd.isna(v) else v) for k, v in bios.loc[pid].items()} if pid in bios.index else {}
    team = now.home.iloc[-1] if now.team_id.iloc[-1] == now.home_id.iloc[-1] else now.away.iloc[-1]
    last = now.tail(10)
    ln, l10 = line(now, G), line(last, G)
    F = dict(id=pid, name=P.name[pid], pos=now.pos.iloc[-1], hand=P.hand.get(pid), group=group, goalie=G, team=team, bio=bio,
             through=str(L[L.season == CUR].date.max()), pool=ranks(CUR, group)[1], line=ln)
    F["stats"] = {k: dict(v=ln[k], rank=rank_of(pid, CUR, group, k), l10=l10[k], arrow=arrow(k, ln[k], l10[k], ln["gp"])) for k in RANKED[G]}
    F["l10"] = l10
    F["seasons"], F["runs"] = [], []
    for s, d in me.groupby("season"):
        x = line(d, G)
        x.update(season=season_name(s), rank={k: rank_of(pid, s, group, k) for k in RANKED[G]})
        if G: x["record"] = "-".join(str(int((d.decision == c).sum())) for c in "WLO")
        F["seasons"].append(x)
        F["runs"].append(dict(season=season_name(s), y=[0.] + d["gsae" if G else "p"].cumsum().tolist()))
    since = sorted(sh.season.unique())[-3:]
    z = sh[(sh["goalie_id" if G else "p1"] == pid) & sh.season.isin(since)]
    F["zones"] = {n: dict(shots=int(len(q)), goals=int(q.goal.sum()), avg=float(q.xg.sum())) for n in ZONES for q in [z[z.zone == n]]}
    F["cells"] = cells(z)
    if not G:                                                                  # goals he set up: the league records who made the last pass and where the shot came from, not where the pass did
        ev = pd.concat([passes(s).query("p2 == @pid") for s in since]); a = sh[sh.goal == 1].merge(ev[["game_id", "idx"]], on=["game_id", "idx"])
        by = a.p1.value_counts(); F["setups"] = dict(goals=int(len(a)), cells=cells(a), zones={n: int((a.zone == n).sum()) for n in ZONES}, to=[dict(name=P.name[i], n=int(v)) for i, v in by.head(3).items()])
    kind = z.shot_type.map(SHOTS).fillna("Other")
    F["shot_types"] = [dict(name=n, shots=int(len(q)), goals=int(q.goal.sum()), avg=float(q.xg.sum())) for n in SHOT_ORDER for q in [z[kind == n]]]
    if not G:
        r, cuts = roles(); F["role"] = r.get(pid); F["role_cuts"] = cuts.get(group)
    F["yard"] = yardsticks(pid, me, group, int(ln["gp"]))
    if money: deal(F, pid)
    F["zones_since"] = season_name(max(since[0], me.season.min()))
    F["last"] = []
    for r in last.itertuples():
        home = r.team_id == r.home_id
        us, them = (r.home_score, r.away_score) if home else (r.away_score, r.home_score)
        t = dict(date=r.date, opp=r.away if home else r.home, home=bool(home), us=int(us), them=int(them), extra=r.last_period if r.last_period in ("OT", "SO") else "")
        t.update(dict(sa=int(r.shots_against), ga=int(r.goals_against), gsae=r.gsae, relief=not r.starter, min=r.toi_sec / 60) if G else
                 dict(g=int(r.goals), a=int(r.assists), sog=int(max(r.sog, r.goals)), ixg=r.ixg, toi=r.toi_sec / 60))
        F["last"].append(t)
    c = pd.read_csv(PD / "careers.csv"); c = c[c.player_id == pid]
    if len(c):
        F["career"] = dict(gp=int(c.gp.sum()), g=int(c.goals.sum()), a=int(c.assists.sum()), p=int(c.points.sum()), wins=int(c.wins.sum()),
                           record=f"{int(c.wins.sum())}-{int(c.losses.sum())}-{int(c.otl.sum())}", since=season_name(int(c.season.min())))
        o = c[c.season == CUR]
        F["official"] = o.iloc[0].to_dict() if len(o) else {}
    return F


if __name__ == "__main__":
    print(json.dumps(facts(" ".join(sys.argv[1:])), indent=1, default=float))
