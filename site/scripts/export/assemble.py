"""Index files for the NHL and NFL sections of the website (the NBA exporter writes its own).

    python3 site/scripts/export/assemble.py DATA_DIR TODAY

DATA_DIR holds nhl/ (season.json + teams/ from nhl_season.py, games/ and previews/ from the prototype exporters) and
nfl/ (season.json from nfl_season.py, games/ and weeks/ from export_nfl_games.py, previews/ from nfl_season.py).
Writes nhl/index.json (every date of the season with every game: result, xG, deserve to win, pregame chance, and
whether a full game page or preview exists) and nfl/index.json (every week with every game).
"""
import csv, datetime, json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import fpjson  # noqa: E402
from posted_picks import posted, posted_home  # noqa: E402

DATA = pathlib.Path(sys.argv[1]); TODAY = sys.argv[2]
jl = lambda p: json.loads(pathlib.Path(p).read_text())

# ---------- NHL
N = DATA / "nhl"
if (N / "season.json").exists():
    S = jl(N / "season.json")
    teams = {}; BOOK = posted()
    for t in S["table"]:
        teams[t["team"]] = dict(place=t["place"], division=t["division"], conference=t["conference"], ink=S["ink"].get(t["team"]))
    recaps = {int(p.stem): jl(p) for p in (N / "games").glob("*.json")}
    previews = {int(p.stem): jl(p) for p in (N / "previews").glob("*.json")}
    for G in recaps.values():   # nicknames from the game files
        teams.setdefault(G["home"], {})["name"] = G["home_name"]; teams.setdefault(G["away"], {})["name"] = G["away_name"]
    logs = {t: {g["gid"]: g for g in jl(N / "teams" / f"{t}.json")["games"]} for t in teams if (N / "teams" / f"{t}.json").exists()}
    GS = list(csv.DictReader(open(ROOT / f"nhl/game/data/games_{S['season']}.csv")))
    days, PRE = {}, {}
    for g in GS:
        d = g["date"]
        if d > TODAY: continue
        gid, h, a = int(g["game_id"]), g["home"], g["away"]
        lg = logs.get(h, {}).get(gid)
        R, P = recaps.get(gid), previews.get(gid)
        x = dict(id=gid, date=d, start=g["start_utc"], home=h, away=a, recap=bool(R), preview=bool(P))
        if lg:
            x.update(hs=lg["gf"], as_=lg["ga"], dec=lg["dec"], pre_home=lg.get("pre"), dtw_home=lg.get("dtw"),
                     xg={h: lg.get("xf"), a: lg.get("xa")}, final=True)
        if R:
            x.update(pre_home=R["pre_home"], dtw_home=R["dtw_home"], verdict=(R.get("auto_verdict") or R["copy"].get("verdict")),
                     xg={t: (R.get("xg_posted") or {}).get(t) or round(sum(s["xg"] for s in R["shots"][t] if s["st"] != "EN"), 2) for t in (h, a)}, ink=R["ink"])   # as the game page shows it: posted number, no empty-net shots
        if P:
            x.update(pick_home=P["sim"]["home_win"], ink=P.get("ink") or x.get("ink"))
            if lg: x["pre_home"] = P["sim"]["home_win"]
        ph = posted_home(BOOK, d, a, h, g["start_utc"]) if lg else None
        if ph is not None:   # a finished game is rebuilt with who played, so every page takes the number we posted instead
            x["pre_home"] = ph
            if P: x["pick_home"] = ph
            for k, F in (("previews", P), ("games", R)):
                if F: F["posted_home"] = ph; fpjson.dump(N / k / f"{gid}.json", F)
        if lg and x.get("pre_home") is not None: PRE[gid] = x["pre_home"]
        if not lg and d < TODAY and not P:
            continue   # postponed or not in the data
        days.setdefault(d, []).append(x)
    # one pregame number on every page: nhl_season.py runs before the previews exist, so the team logs and the upsets take it here
    for t in logs:
        f = N / "teams" / f"{t}.json"; T = jl(f)
        for q in T["games"]:
            if q["gid"] in PRE: q["pre"] = round(PRE[q["gid"]] if q["home"] else 1 - PRE[q["gid"]], 4)
        fpjson.dump(f, T); logs[t] = {q["gid"]: q for q in T["games"]}
    ups = [dict(gid=q["gid"], date=q["date"], home=t, away=q["opp"], hs=q["gf"], as_=q["ga"], dec=q["dec"], pre_home=q["pre"], dtw_home=q.get("dtw"),
                winner_pre=round(q["pre"] if q["gf"] > q["ga"] else 1 - q["pre"], 4)) for t, L in logs.items() for q in L.values() if q["home"] and q.get("pre") is not None]
    S["upsets"] = sorted(ups, key=lambda u: u["winner_pre"])[:40]; fpjson.dump(N / "season.json", S)
    for v in days.values(): v.sort(key=lambda x: (x["start"], x["id"]))
    rd = sorted(G["date"] for G in recaps.values())
    fpjson.dump(N / "index.json", dict(sport="nhl", today=TODAY, through=S["through"], days=sorted(days), games=days, teams=teams,
                                       recaps=[rd[0], rd[-1]] if rd else None, n_previews=len(previews),
                                       built=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")))
    print("nhl index:", len(days), "days,", len(recaps), "game pages,", len(previews), "previews")

# ---------- NFL
F = DATA / "nfl"
if (F / "season.json").exists():
    S = jl(F / "season.json")
    recaps = {p.stem: jl(p) for p in (F / "games").glob("*.json")}
    previews = {p.stem for p in (F / "previews").glob("*.json")}
    weeks = {int(p.stem): jl(p) for p in (F / "weeks").glob("*.json")}
    picks = {}
    for w, W in weeks.items():   # the model's numbers entering each week (as-of standings and sim)
        for g in W.get("games", []):
            picks[g["game_id"]] = dict(p_home=g["p_home"], fav=g["fav"], line=abs(g["line"]), total=g["total"], pick=g["pick"], market=g.get("market"))
    led = {x["gid"]: x for x in S["ledger"]}
    games = {}
    for g in S["schedule"]:
        R = recaps.get(g["gid"])
        x = dict(id=g["gid"], week=g["week"], date=g["date"], time=g["time"], home=g["home"], away=g["away"], hs=g["hs"], as_=g["as_"],
                 recap=bool(R), preview=g["gid"] in previews, model=picks.get(g["gid"]), ledger=led.get(g["gid"]))
        if R:
            x.update(dtw_win=R["DW"], win=R["win"], pre_w=R["pre_w"], verdict=R.get("verdict"), ink=R["colors"])
        games.setdefault(g["week"], []).append(x)
    fpjson.dump(F / "index.json", dict(sport="nfl", today=TODAY, last_week=S["last_week"], next_week=S["next_week"], weeks=sorted(games),
                                       games=games, teams=S["teams"], recap_weeks=sorted({R["week"] for R in recaps.values()}),
                                       odds_weeks=sorted(weeks)))
    print("nfl index:", len(games), "weeks,", len(recaps), "game pages,", len(previews), "previews")
