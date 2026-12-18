"""Assemble the 14-day prototype indexes from the per-game exports (prototype only).

    python3 site/prototype/assemble_site.py OUT_DIR D0 D1 [TODAY]   # OUT_DIR holds data/nhl and data/nfl from the exporters

Writes data/index.json (every game by day for both leagues, team list) and data/nhl/league.json (standings
through each day with official and 3-2-1 points, points history, last-10, team metrics as of that day).
"""
import csv, glob, json, pathlib, sys
from datetime import date, timedelta

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = pathlib.Path(sys.argv[1]) / "data"
D0, D1 = date.fromisoformat(sys.argv[2]), date.fromisoformat(sys.argv[3])
TODAY = sys.argv[4] if len(sys.argv) > 4 else None   # upcoming day: previews only, no results yet
days = [(D0 + timedelta(i)).isoformat() for i in range((D1 - D0).days + 1)]


def jl(p):
    return json.loads(pathlib.Path(p).read_text())


# ---------- NHL ----------
games = sorted(jl(OUT / "nhl/games_index.json"), key=lambda g: (g["date"], g["id"]))
nhl_days = {d: [] for d in days}
teams_nhl = {}
for g in games:
    G = jl(OUT / f"nhl/games/{g['id']}.json")
    pv = OUT / f"nhl/previews/{g['id']}.json"
    P = jl(pv) if pv.exists() else None
    h, a = G["home"], G["away"]
    for t, nm, pl in ((h, G["home_name"], G["home_place"]), (a, G["away_name"], G["away_place"])):
        teams_nhl.setdefault(t, dict(name=nm, place=pl))
    nhl_days[g["date"]].append(dict(
        id=g["id"], start=G["start_utc"], home=h, away=a, hs=G["score"][h], as_=G["score"][a], ot=G["outcome"],
        ink=G["ink"], pre_home=G["pre_home"], dtw_home=G["dtw_home"], xg=g["xg"], verdict=G["copy"].get("verdict"),
        preview=bool(P), pick_home=P["sim"]["home_win"] if P else None, posted=g["posted"]))
    if P:  # pair inks for the preview page (same game, same clash rules)
        P["ink"] = G["ink"]
        pv.write_text(json.dumps(P, separators=(",", ":"), default=str))

# upcoming games (TODAY): previews with no result yet
upcoming = []
if TODAY:
    for pv in sorted((OUT / "nhl/previews").glob("*.json")):
        P = jl(pv)
        if P["date"] != TODAY:
            continue
        h, a = P["home"], P["away"]
        if "ink" not in P:
            sys.path.insert(0, str(ROOT))
            import build
            build.PANEL_BG = build.THEMES["pressbox"]["bg"]   # paper background, same as the recap inks
            ca, ch = build.team_inks(a, h)
            P["ink"] = {a: ca, h: ch}
            pv.write_text(json.dumps(P, separators=(",", ":"), default=str))
        for t in (h, a):
            teams_nhl.setdefault(t, dict(name=t, place=P["teams"][t]["name"]))
        upcoming.append(dict(id=P["game_id"], start=P["start_utc"], home=h, away=a, ink=P["ink"], pick_home=P["sim"]["home_win"], upcoming=True))
    if upcoming:
        nhl_days[TODAY] = upcoming
        days.append(TODAY)

# standings through each day (from Nov 12) for the points race, rows for each day in the window
def stand(d):
    p = ROOT / f"data/standings_{d}.csv"
    if not p.exists():
        return None
    rows = {}
    for r in csv.DictReader(open(p)):
        n = {k: (int(v) if v.lstrip("-").isdigit() else v) for k, v in r.items()}
        n["otw"] = n["ot_w"] + n["so_w"]
        n["p321"] = 3 * n["rw"] + 2 * n["otw"] + n["otl"]
        rows[n["team"]] = n
    return rows

GS = list(csv.DictReader(open(ROOT / "nhl/game/data/games_20262027.csv")))
def results(team, thru):
    out = []
    for g in GS:
        if g["date"] > thru or g["state"] not in ("OFF", "FINAL") or team not in (g["home"], g["away"]):
            continue
        home = g["home"] == team
        gf, ga = (int(g["home_score"]), int(g["away_score"])) if home else (int(g["away_score"]), int(g["home_score"]))
        dec = g["last_period"]
        res = "W" if gf > ga else ("OTL" if dec in ("OT", "SO") else "L")
        out.append(dict(gid=int(g["game_id"]), date=g["date"], opp=g["away"] if home else g["home"], home=home, gf=gf, ga=ga, decision=dec, result=res))
    return out

hist, rows_by_day = {}, {}
d = D0 - timedelta(19)
while d <= D1:
    s = stand(d.isoformat())
    if s:
        for t, r in s.items():
            hist.setdefault(t, []).append([d.isoformat(), r["gp"], r["pts"], r["p321"]])
        if d >= D0:
            rows_by_day[d.isoformat()] = s
    d += timedelta(1)

# metrics as of each day: the newest preview-day snapshot on or before the next day (for the 14th, the first-slice file)
asof = {p.stem: jl(p) for p in sorted((OUT / "nhl/asof").glob("*.json"))}
league = dict(days=[], hist=hist, divisions={})
for day in [x for x in days if x <= D1.isoformat()]:
    s = rows_by_day.get(day)
    if not s:
        continue
    nxt = (date.fromisoformat(day) + timedelta(1)).isoformat()
    met, src = {}, {}
    for k in sorted(asof):
        if k <= nxt:
            for t, v in asof[k].items():
                met[t] = v["metrics"]; src[t] = k
    teams = []
    for t, r in s.items():
        rs = results(t, day)
        l10 = rs[-10:]
        teams.append(dict(team=t, name=r["name"], division=r["division"], gp=r["gp"], w=r["w"], l=r["l"], otl=r["otl"],
                          pts=r["pts"], rw=r["rw"], otw=r["otw"], p321=r["p321"],
                          last10=f"{sum(x['result']=='W' for x in l10)}-{sum(x['result']=='L' for x in l10)}-{sum(x['result']=='OTL' for x in l10)}",
                          recent=rs[-5:], metrics=met.get(t), metrics_asof=src.get(t)))
        league["divisions"][t] = r["division"]
        teams_nhl.setdefault(t, {})["division"] = r["division"]
    league["days"].append(dict(through=day, teams=teams))
(OUT / "nhl/league.json").write_text(json.dumps(league, separators=(",", ":")))

# ---------- NFL ----------
nfl_games = []
for p in sorted((OUT / "nfl/games").glob("*.json")):
    G = jl(p)
    nfl_games.append(dict(id=G["game_id"], week=G["week"], day=G["day"], time=G["time"], home=G["home"], away=G["away"],
                          hs=G["score"][G["home"]], as_=G["score"][G["away"]], ink=G["colors"], names=G["names"], places=G["places"],
                          pre_home=G["pre_w"] if G["win"] == G["home"] else 1 - G["pre_w"], dtw_win=G["DW"], win=G["win"],
                          verdict=G["verdict"], kicker=G["kicker"], posted=bool(G.get("posted"))))
weeks = {}
for p in sorted((OUT / "nfl/weeks").glob("*.json")):
    W = jl(p)
    weeks[p.stem] = dict(previews=[dict(id=x.get("game_id") or x.get("id"), day=x.get("day") or x.get("date")) for x in W.get("previews", [])])
teams_nfl = {}
for g in nfl_games:
    for t in (g["home"], g["away"]):
        teams_nfl.setdefault(t, dict(name=g["names"][t], place=g["places"][t], ink=g["ink"][t]))
colors = jl(ROOT / "site/prototype/data/colors.json")["pressbox"]["nhl"]
(OUT / "index.json").write_text(json.dumps(dict(days=days, colors=colors, nhl=nhl_days, nfl=nfl_games, nfl_weeks=sorted(weeks),
                                                teams=dict(nhl=teams_nhl, nfl=teams_nfl)), separators=(",", ":")))
if (OUT / "nfl/nfl_standings.json").exists():
    (OUT / "nfl/base.json").write_text((OUT / "nfl/nfl_standings.json").read_text())
print("nhl games", len(games), "nfl games", len(nfl_games), "league days", len(league["days"]))
