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
    return dict(gp=gp, p=s("p"), g=s("goals"), a=s("assists"), ixg=s("ixg"), fin=s("gne") - s("ixg"), p60=s("p") / h, toi=h * 60 / gp, sog=s("sog"))


RANKED = {True: ["gsae", "svp", "hqsv", "strong"], False: ["p", "g", "a", "ixg", "fin", "p60", "toi"]}
PER_GAME = {"gsae", "p", "g", "a", "ixg", "fin"}      # totals: the last-10 arrow compares them per game


@functools.lru_cache(None)
def ranks(season, group):
    L, _, _ = league()
    g = group == "goalies"
    t = pd.DataFrame(line(L[(L.season == season) & (L.group == group)].groupby("player_id"), g))
    t = t[t.gp >= (MIN_NOW if season == CUR else MIN_G if g else MIN_S)]
    return t[RANKED[g]].round(6).rank(ascending=False, method="min"), len(t)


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


def compare(pid, me, group, k, now, gp):
    """The headline number beside four yardsticks: last season, his own average and a typical regular at the same number of games, and the leader so far."""
    L, _, P = league(); col, o = k, {}
    at = {s: float(d[col].iloc[:gp].sum()) for s, d in me[me.season != CUR].groupby("season") if len(d) >= gp}
    prev = max((s for s in L.season.unique() if s < CUR))
    if prev in at: o["last"] = at[prev]
    if len(at) >= 2: o["own"] = dict(v=float(np.mean(list(at.values()))), n=len(at))
    t = L[(L.season == CUR) & (L.group == group)].groupby("player_id").agg(v=(col, "sum"), gp=("game_id", "count"), toi=("toi_sec", "mean"), st=("starter", "sum"))
    t = t[t.gp >= MIN_NOW]
    reg = t.nlargest(32, "st") if group == "goalies" else t.nlargest(96 if group == "forwards" else 64, "toi")   # one starter, three first-line forwards, two top-pair defensemen a team
    o["typical"] = float((reg.v / reg.gp).median() * gp)
    lead = t.v.drop(pid, errors="ignore").sort_values(ascending=False)
    o["best"] = dict(name=P.name[lead.index[0]], v=float(lead.iloc[0]), first=bool(now > lead.iloc[0]))
    return o


def facts(who):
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
    F["compare"] = compare(pid, me, group, "gsae" if G else "p", ln["gsae" if G else "p"], int(ln["gp"]))
    sys.path.insert(0, str(ROOT / "nhl/contracts")); import resign   # here, because resign reads this module
    F["contract"] = resign.contract(pid, F["pos"], CUR // 10000)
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
