"""Pack the website's data into the app: python3 app/scripts/pack.py [--games N] [--stub]

Reads site/public/data/ (written by site/scripts/build_live.py, git-ignored) and writes app/src/data/*.json, also
git-ignored. The app ships with this snapshot. No model runs here: every number is copied from the site's files.
--stub writes empty files so a type check or a test build can run without data.
"""
import argparse, json, pathlib, re, subprocess, sys

APP = pathlib.Path(__file__).resolve().parents[1]
OUT = APP / "src/data"
ap = argparse.ArgumentParser(); ap.add_argument("--stub", action="store_true"); ap.add_argument("--games", type=int, default=0, help="newest N games per sport (0 = all)")
ap.add_argument("--cards", help="folder written by nhl/players/cards.py: puts the rating cards inside the app (a hosted build reads them from the site instead)")
ap.add_argument("--src", default=str(APP.parent / "site/public/data"), help="the site's data folder; a finished site build has it at dist/data")
A = ap.parse_args(); SRC = pathlib.Path(A.src)
OUT.mkdir(parents=True, exist_ok=True)
FILES = ("core", "nhl_games", "nfl_games", "nba_games", "previews", "teams", "season", "players")


def dump(name, x):
    p = OUT / f"{name}.json"; p.write_text(json.dumps(x, separators=(",", ":")))
    print(f"{name:10s} {p.stat().st_size / 1024:8.0f} KB")


folder = pathlib.Path(A.cards) if A.cards else None
dump("cards", {str(p.relative_to(folder))[:-5]: json.loads(p.read_text()) for p in sorted(folder.rglob("*.json"))} if folder else {})
if A.stub:
    empty = {"core": {"through": {}, "teams": {"nhl": {}, "nfl": {}, "nba": {}}, "games": [], "labels": {"nhl": {}, "nfl": {}, "nba": {}}, "metrics": {"nhl": {}, "nfl": {}, "nba": {}},
                      "race": {"nhl": {}, "nfl": {}, "nba": {}}, "nfl_record": None, "nfl_rows": {}, "nfl_odds": [], "nba_table": {}, "nhl_table": {}, "ot_home": 0.5}, "season": None}
    for f in FILES: dump(f, empty.get(f, {}))
    subprocess.run([sys.executable, str(APP / "scripts/play.py"), "--stub"], check=True)
    raise SystemExit

J = lambda p: json.loads((SRC / p).read_text()) if (SRC / p).exists() else None
rd = lambda v, n: None if v is None else round(v, n)
pick = lambda d, ks: {k: d[k] for k in ks if k in d}
newest = lambda files: sorted(files, key=lambda p: p.stem)[-A.games:] if A.games else sorted(files)

hs, hi = J("nhl/season.json"), J("nhl/index.json")
fs, fi = J("nfl/season.json"), J("nfl/index.json")
bs, bi = J("nba/season.json"), J("nba/index.json")
G = {s: {p.stem: json.loads(p.read_text()) for p in newest((SRC / s / "games").glob("*.json"))} for s in ("nhl", "nfl", "nba")}
PV = {s: {p.stem: json.loads(p.read_text()) for p in (SRC / s / "previews").glob("*.json")} for s in ("nhl", "nfl")}
TM = {s: {p.stem: json.loads(p.read_text()) for p in (SRC / s / "teams").glob("*.json")} for s in ("nhl", "nfl", "nba")}
sched = J("nhl/schedule.json") or {}
thin = lambda a, n: a if len(a) <= n else [a[round(i * (len(a) - 1) / (n - 1))] for i in range(n)]

# ---------- board: every game of the season, one short row each
rows = []
for d in hi["days"]:
    for g in hi["games"][d]:
        x = dict(s="nhl", id=str(g["id"]), d=d, t=g["start"], h=g["home"], a=g["away"], hs=g.get("hs"), as_=g.get("as_"), x="" if g.get("dec") in (None, "REG") else g["dec"],
                 pre=g.get("pre_home", g.get("pick_home")), dtw=g.get("dtw_home"), ink=g.get("ink"), page=str(g["id"]) in G["nhl"], pv=str(g["id"]) in PV["nhl"])
        if x["hs"] is None: x["pre"] = g.get("pick_home", x["pre"])
        if x["page"]: x["wp"] = [rd(q[1], 3) for q in thin(G["nhl"][x["id"]]["wp"], 60)]
        rows.append(x)
seen = {r["id"] for r in rows}
pairs = sched.get("pairs", {})
for gid, d, h, a, p in sched.get("games", []):   # rest of the schedule with the season model's chance for every game
    if str(gid) not in seen and d >= hi["today"]:
        c = pairs.get(f"{a}@{h}")
        rows.append(dict(s="nhl", id=str(gid), d=d, t=None, h=h, a=a, hs=None, as_=None, x="", pre=p, far=True, ink={a: c[0], h: c[1]} if c else None, page=False, pv=False))
odds_left = {str(gid): p for gid, _, _, _, p in sched.get("games", [])}
for x in rows:
    if x["s"] == "nhl" and x["hs"] is None and x["pre"] is None: x["pre"] = odds_left.get(x["id"])
for w in fi["weeks"]:
    for g in fi["games"][str(w)]:
        m = g.get("model") or {}
        x = dict(s="nfl", id=g["id"], d=g["date"], wk=g["week"], et=g["time"], h=g["home"], a=g["away"], hs=g["hs"], as_=g["as_"], x="", pre=m.get("p_home"), ink=g.get("ink"),
                 page=g["id"] in G["nfl"], pv=g["id"] in PV["nfl"])
        if g.get("dtw_win") is not None: x["dtw"] = g["dtw_win"] if g["win"] == g["home"] else rd(1 - g["dtw_win"], 4)
        if x["pv"]: x["ink"] = PV["nfl"][g["id"]]["ink"]
        if x["page"]:
            P = G["nfl"][g["id"]].get("page") or {}
            x["wp"] = [rd(q["wp"], 3) for q in thin([q for q in P.get("plays") or G["nfl"][g["id"]].get("plays", []) if q["wp"] is not None], 60)]
            if x["hs"] != x["as_"]: x["wp"].append(int(x["hs"] > x["as_"]))
        rows.append(x)
for d in bi["days"]:
    for g in bi["games"][d]:
        x = dict(s="nba", id=str(g["id"]), d=d, t=g.get("start"), h=g["home"], a=g["away"], hs=g.get("hs"), as_=g.get("as_"), x="OT" if g.get("ot") else "", pre=g.get("pre_home", g.get("p_home")), ink=g.get("ink"), page=str(g["id"]) in G["nba"], pv=False)
        if x["page"]: x["wp"] = [rd(q[1], 3) for q in thin(G["nba"][x["id"]]["wp"], 60)]
        rows.append(x)
up = {}
for t, T in TM["nba"].items():
    for g in T["schedule"]:
        up[g["gid"]] = dict(s="nba", id=str(g["gid"]), d=g["date"], t=g.get("start"), h=t if g["home"] else g["opp"], a=g["opp"] if g["home"] else t, hs=None, as_=None, x="", pre=None, page=False, pv=False)
for x in rows:   # tonight's games are in the index with no start time of their own; the team schedules have it
    if x["s"] == "nba" and not x["t"]: x["t"] = next((v["t"] for k, v in up.items() if str(k) == x["id"]), None)
rows += [v for k, v in up.items() if str(k) not in {r["id"] for r in rows if r["s"] == "nba"}]
rows.sort(key=lambda r: (r["d"], r["s"], r.get("t") or r.get("et") or "", r["id"]))
for r in rows:
    for k in [k for k, v in r.items() if v is None or v is False or v == ""]: del r[k]

nm = {t: x.get("name") for t, x in hi["teams"].items()}
from_games = {}
for g in G["nhl"].values(): from_games[g["home"]] = g["home_name"]; from_games[g["away"]] = g["away_name"]
NICK = dict(ANA="Ducks", BOS="Bruins", BUF="Sabres", CAR="Hurricanes", CBJ="Blue Jackets", CGY="Flames", CHI="Blackhawks", COL="Avalanche", DAL="Stars", DET="Red Wings", EDM="Oilers", FLA="Panthers",
            LAK="Kings", MIN="Wild", MTL="Canadiens", NJD="Devils", NSH="Predators", NYI="Islanders", NYR="Rangers", OTT="Senators", PHI="Flyers", PIT="Penguins", SEA="Kraken", SJS="Sharks", STL="Blues",
            TBL="Lightning", TOR="Maple Leafs", UTA="Mammoth", VAN="Canucks", VGK="Golden Knights", WPG="Jets", WSH="Capitals")
teams = dict(
    nhl={t["team"]: dict(n=from_games.get(t["team"]) or nm.get(t["team"]) or NICK[t["team"]], p=t["place"], ink=hs["ink"][t["team"]], g=t["division"], c=t["conference"]) for t in hs["table"]},
    nfl={t: dict(n=x["name"], p=TM["nfl"][t]["place"], ink=x["ink"], g=x["div"], c=x["conf"]) for t, x in fs["teams"].items()},
    nba={t: dict(n=x["name"], p=x["place"], ink=x["ink"], g=x["conf"], c=x["conf"]) for t, x in bi["teams"].items()})
core = dict(
    through=dict(nhl=hs["through"], nfl=max(g["d"] for g in rows if g["s"] == "nfl" and "hs" in g), nba=bs["through"]), today=hi["today"], teams=teams, games=rows,
    labels=dict(nhl=hs["metric_labels"], nfl=fs["metric_labels"], nba=bs["stat_labels"]),
    metrics=dict(nhl={t: x["metrics"] for t, x in TM["nhl"].items()}, nfl={t: {k: dict(v=m["v"], rank=m["rank"], l10=m["l4"], trend=m["trend"]) for k, m in x.items()} for t, x in fs["metrics"].items()}, nba=bs["metrics"]),
    race=dict(nhl={t: x["hist"] for t, x in TM["nhl"].items()}, nfl=fs["rank_hist"], nba={t: bs["race"][t] for t in bs["race"]}), nba_rating=bs["rating"],
    nhl_table={t["team"]: pick(t, ("gp", "w", "l", "otl", "rw", "pts", "p321", "l10", "streak", "xpts", "gf", "ga")) for t in hs["table"]},
    nba_table={t["team"]: pick(t, ("w", "l", "home", "away", "ppg", "opp", "streak", "l10", "proj", "rating")) for t in bs["table"]},
    nfl_rows={t: x["row"] for t, x in TM["nfl"].items()}, nfl_record=fs.get("record"), nfl_week=fs["next_week"], ot_home=hs["ot_home"])
wk = sorted((SRC / "nfl/weeks").glob("*.json"), key=lambda p: int(p.stem))
core["nfl_odds"] = [dict(wk=int(p.stem), t={x["team"]: x for x in json.loads(p.read_text())["teams"]}) for p in wk]
dump("core", core)

# ---------- game pages
def nhl_game(g):
    V = g["v10"]
    ch = {t: {k: pick(v, ("v", "pct", "mean", "rank", "l10", "trend", "series")) for k, v in x.items() if isinstance(v, dict)} for t, x in V["chances"]["teams"].items()}
    return dict(pick(g, ("game_id", "date", "venue", "home", "away", "ink", "score", "sog", "outcome", "end_m", "pre_home", "dtw_home", "wp", "goals", "pens", "pps", "stars", "linescore", "oz", "ppo", "ppg", "fo_wins")),
                names={g["home"]: g["home_name"], g["away"]: g["away_name"]}, story=V["story"], grid=dict(away=V["grid"]["away"][:9], home=V["grid"]["home"][:9], ot_home=V["grid"]["ot_home"]),
                shots=V["shots"], swings=V["swings"], xg=g.get("xg_posted"), chances=dict(teams=ch, avg=V["chances"]["avg"], n=V["chances"]["n"]),
                goalies={t: [pick(q, ("pid", "name", "saves", "sa", "ga", "xga", "gsax", "own", "lg", "hq", "slot", "season", "danger")) for q in x] for t, x in V["goalies"]["teams"].items()}, n_ranked=V["goalies"]["n_ranked"])


def sentence(head, g):
    """Our NFL headlines are printed in capitals. Put them back in sentence case, keeping every name we know."""
    if not head or head != head.upper(): return head
    known, phrases = {}, []
    for t in core["teams"]["nfl"].values(): phrases += [t["p"], t["n"]]
    for p in (g.get("page") or {}).get("players", []): phrases.append(p["name"])
    phrases += re.findall(r"(?<=[a-z,] )[A-Z][\w.'-]+(?: [A-Z][\w.'-]+)*", g.get("deck") or "") + ["NFL", "NFC", "AFC", "Super Bowl", "Los Angeles", "New York"]
    for p in phrases:
        for w in ([p] if " " not in p else [p, p.split(" ", 1)[1]]): known[re.sub(r"'s$", "", w).lower()] = re.sub(r"'s$", "", w)
    s = head.lower()
    for k in sorted(known, key=len, reverse=True): s = re.sub(rf"(?<![\w]){re.escape(k)}(?![\w])", lambda _: known[k], s)
    return (s[0].upper() + s[1:]).replace("\u2013", "-")


def nfl_game(g):
    P = g.get("page"); base = pick(g, ("game_id", "week", "day", "home", "away", "win", "names", "places", "colors", "score", "qsc", "records", "kicker", "deck", "verdict", "cond", "DW"))
    if not P: return None
    base["kicker"] = sentence(g.get("kicker"), g)
    return dict(base, plays=[pick(p, ("t", "q", "clock", "pos", "wp", "wpa", "epa", "hs", "as_", "tt", "ty", "dn", "tg", "yl", "yds", "dr")) for p in P["plays"]], scores=P["scores"], drives=P["drives"],
                dtw=P["dtw"], rare=[pick(r, ("label", "big", "hot", "text")) for r in P["rare"]], match=P["match"], players=[pick(p, ("name", "team", "pos", "side", "epa", "wpa", "line", "sea")) for p in P["players"]],
                turning=P["turning"], units=P["verdict"], era=P["era"])


def nba_game(g):
    return pick(g, ("game_id", "date", "home", "away", "names", "ink", "score", "records", "lines", "pre", "wp", "moments", "shots", "ft", "runs", "box", "stints", "xpts", "ff", "rarity", "team", "end"))


dump("nhl_games", {k: nhl_game(g) for k, g in G["nhl"].items()})
fx = {k: nfl_game(g) for k, g in G["nfl"].items()}
for k in [k for k, v in fx.items() if v is None]: print("no recap page for", k)
dump("nfl_games", {k: v for k, v in fx.items() if v})
dump("nba_games", {k: nba_game(g) for k, g in G["nba"].items()})
gone = {k for k, v in fx.items() if v is None}
if gone:
    for r in core["games"]:
        if r["id"] in gone: r.pop("page", None)
    dump("core", core)

# ---------- previews
def nhl_prev(p):
    sim = p["sim"]
    return dict(pick(p, ("game_id", "date", "home", "away", "ink", "start_utc", "venue", "grid")), teams={t: pick(x, ("record", "last10", "metrics", "little", "recent")) for t, x in p["teams"].items()},
                goalies=p["goalies"], h2h=p["h2h"][-6:], sim=pick(sim, ("n", "home_win", "mean_home", "mean_away", "pick_final", "one_goal", "ot_share", "top5")))
def nfl_prev(p): return pick(p, ("game_id", "week", "day", "time", "away", "home", "ink", "names", "model", "eric", "radar", "gaps", "sim", "swing", "injuries", "weather", "h2h"))
dump("previews", dict(nhl={k: nhl_prev(p) for k, p in PV["nhl"].items()}, nfl={k: nfl_prev(p) for k, p in PV["nfl"].items()}))

# ---------- team pages, season machine, players
R = {p.stem: json.loads(p.read_text()) for p in (SRC / "nhl/rosters").glob("*.json")}
dump("teams", dict(nhl={t: dict(games=[pick(g, ("gid", "date", "opp", "home", "gf", "ga", "dec", "res", "pre", "dtw", "xf", "xa")) for g in x["games"]], heat=x["heat"]) for t, x in TM["nhl"].items()},
                   nfl={t: dict(games=[pick(g, ("gid", "week", "date", "opp", "home", "pf", "pa", "res", "dtw", "off", "deff", "qb")) for g in x["games"]], units=x["units"]) for t, x in TM["nfl"].items()},
                   nba={t: dict(games=[pick(g, ("gid", "date", "opp", "home", "pf", "pa", "res", "ortg", "drtg", "xm", "pre")) for g in x["games"]]) for t, x in TM["nba"].items()}))
po = J("nhl/playoffs.json")
if po: po["history"] = [dict(asof=h["asof"], odds=h["odds"]) for h in po["history"]]; po.pop("rooting", None)
dump("season", po)
pl = J("nhl/players.json") or {}
SK, GK = ("gid", "date", "opp", "home", "toi", "g", "a1", "a2", "sog", "ixg", "gs"), ("gid", "date", "opp", "home", "toi", "sa", "sv", "ga", "gsax", "dec", "gs")
app = lambda k: {"gsae": "gsax"}.get(k, k)          # the site's name for goals saved above expected, and the app's
logs = {}
for r in R.values():
    for p in r["players"]:
        src, keep = (r["gk_cols"], GK) if p["goalie"] else (r["sk_cols"], SK)
        ix = [[app(k) for k in src].index(c) for c in keep]
        logs[str(p["id"])] = dict(n=p["name"], pos=p["pos"], t=r["team"], s={app(k): v for k, v in p["s"].items()}, log=[[q[i] for i in ix] for q in p["log"]])
flat = lambda cols, rows: ([app(c) for c in cols if not c.startswith("rk_")], [q[:sum(not c.startswith("rk_") for c in cols)] for q in rows])     # the ranks sit at the end of each row
skc, skr = flat(pl.get("sk_cols", []), pl.get("skaters", [])); gkc, gkr = flat(pl.get("gk_cols", []), pl.get("goalies", []))
dump("players", dict(asof=pl.get("asof"), min=pl.get("min", 10), sk_cols=skc, gk_cols=gkc, skaters=skr, goalies=gkr, logs=logs, sk_log=SK, gk_log=GK))
print("packed", len(rows), "games;", {s: len(x) for s, x in G.items()}, "game pages")
