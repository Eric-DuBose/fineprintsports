"""Pull game dates, lineups, goalie starts and scratches (NHL public API). Called at the end of fetch_pbp.py, and
run on its own every morning for the current season (python3 nhl/game/fetch_games.py, .github/workflows/nhl-daily-data.yml).

Runs in GitHub Actions (the cloud workspace can't reach NHL hosts). Outputs, under nhl/game/data/:
  games_<season>.csv          every regular-season game, played or not: date, start time (UTC), teams, venue, state, score
  lineups_<season>.csv.gz     one row per player who dressed: ice time, points, shots; goalies: starter flag, shots, saves, decision
  scratches_<season>.csv.gz   players listed as scratched for each game
  edge/<season>/<team>_<kind>.json   NHL EDGE team tracking summaries (best effort; internal modelling only until
                                     Rights and Compliance clears public use)
Finished seasons are pulled once. Data: NHL.
"""
import csv, gzip, json, os, pathlib, sys
from concurrent.futures import ThreadPoolExecutor

API = "https://api-web.nhle.com/v1"
OUT = pathlib.Path(__file__).parent / "data"
EDGE_KINDS = ["team-detail", "team-shot-location-detail", "team-zone-time-details", "team-skating-distance-detail",
              "team-shot-speed-detail", "team-skating-speed-detail"]
G_COLS = ["game_id", "season", "date", "start_utc", "home", "away", "home_id", "away_id", "venue", "state", "home_score",
          "away_score", "last_period"]
L_COLS = ["game_id", "team_id", "player_id", "name", "pos", "toi_sec", "goals", "assists", "sog", "pim", "hits", "blocks",
          "ppg", "shifts", "plus_minus", "starter", "shots_against", "saves", "goals_against", "decision"]


def sec(t):
    try:
        m, s = str(t or "0:0").split(":"); return int(m) * 60 + int(s)
    except ValueError:
        return 0


def schedule(get, teams, season):
    games = {}
    for t in teams:
        for g in (get(f"{API}/club-schedule-season/{t}/{season}") or {}).get("games", []):
            if g.get("gameType") != 2: continue
            h, a = g.get("homeTeam", {}), g.get("awayTeam", {})
            games[g["id"]] = [g["id"], season, g.get("gameDate", ""), g.get("startTimeUTC", ""), h.get("abbrev", ""), a.get("abbrev", ""),
                              h.get("id", ""), a.get("id", ""), (g.get("venue") or {}).get("default", ""), g.get("gameState", ""),
                              h.get("score", ""), a.get("score", ""), (g.get("gameOutcome") or {}).get("lastPeriodType", "")]
    return games


def lineup_rows(gid, box):
    for side in ("homeTeam", "awayTeam"):
        tid = (box.get(side) or {}).get("id", "")
        st = (box.get("playerByGameStats") or {}).get(side) or {}
        for grp in ("forwards", "defense"):
            for p in st.get(grp, []):
                yield [gid, tid, p.get("playerId"), (p.get("name") or {}).get("default", ""), p.get("position", ""), sec(p.get("toi")),
                       p.get("goals", 0), p.get("assists", 0), p.get("sog", 0), p.get("pim", 0), p.get("hits", 0),
                       p.get("blockedShots", 0), p.get("powerPlayGoals", 0), p.get("shifts", 0), p.get("plusMinus", 0), "", "", "", "", ""]
        for p in st.get("goalies", []):
            sa = p.get("shotsAgainst", "")
            yield [gid, tid, p.get("playerId"), (p.get("name") or {}).get("default", ""), "G", sec(p.get("toi")), 0, 0, 0,
                   p.get("pim", 0), 0, 0, 0, 0, 0, int(bool(p.get("starter"))), sa, p.get("saves", ""), p.get("goalsAgainst", ""),
                   p.get("decision", "")]


def scratch_rows(gid, rail, ids):
    info = rail.get("gameInfo") or {}
    for side in ("homeTeam", "awayTeam"):
        for p in (info.get(side) or {}).get("scratches", []):
            nm = f'{(p.get("firstName") or {}).get("default", "")} {(p.get("lastName") or {}).get("default", "")}'.strip()
            yield [gid, ids.get(side, ""), p.get("id", ""), nm]


def main(get, teams, seasons, skip_existing=True, edge=True):
    OUT.mkdir(parents=True, exist_ok=True)
    for season in seasons:
        gf = OUT / f"games_{season}.csv"
        done_before = skip_existing and gf.exists() and (OUT / f"lineups_{season}.csv.gz").exists() and season != seasons[-1]
        if done_before:
            print(season, "games and lineups already pulled"); continue
        games = schedule(get, teams, season)
        if not games:
            print(season, "no schedule: skipped", file=sys.stderr); continue
        with open(gf, "w", newline="") as f:
            w = csv.writer(f); w.writerow(G_COLS); w.writerows(games[g] for g in sorted(games))
        played = sorted(g for g, r in games.items() if r[9] in ("OFF", "FINAL"))
        print(season, len(games), "scheduled,", len(played), "played: pulling lineups and scratches")
        with ThreadPoolExecutor(8) as ex:
            boxes = list(ex.map(lambda g: get(f"{API}/gamecenter/{g}/boxscore") or {}, played))
            rails = list(ex.map(lambda g: get(f"{API}/gamecenter/{g}/right-rail") or {}, played))
        with gzip.open(OUT / f"lineups_{season}.csv.gz", "wt", newline="") as f:
            w = csv.writer(f); w.writerow(L_COLS)
            for g, b in zip(played, boxes): w.writerows(lineup_rows(g, b))
        with gzip.open(OUT / f"scratches_{season}.csv.gz", "wt", newline="") as f:
            w = csv.writer(f); w.writerow(["game_id", "team_id", "player_id", "name"])
            for g, r in zip(played, rails):
                w.writerows(scratch_rows(g, r, {"homeTeam": games[g][6], "awayTeam": games[g][7]}))
    # NHL EDGE team tracking summaries, current season, best effort
    if not edge: return
    season = seasons[-1]
    ed = OUT / "edge" / season; ed.mkdir(parents=True, exist_ok=True)
    ids = {r["home"]: r["home_id"] for r in csv.DictReader(open(OUT / f"games_{season}.csv"))} if (OUT / f"games_{season}.csv").exists() else {}
    ok = 0
    for t, tid in sorted(ids.items()):
        for kind in EDGE_KINDS:
            d = get(f"{API}/edge/{kind}/{tid}/{season}/2", tries=2)
            if d:
                (ed / f"{t}_{kind}.json").write_text(json.dumps(d)); ok += 1
    print("EDGE files saved:", ok, "of", len(ids) * len(EDGE_KINDS))


if __name__ == "__main__":
    # Daily refresh (nhl-daily-data.yml): this season's games, lineups and scratches only, so the pregame model (v3)
    # sees last night's starters and lineups and tonight's schedule. Add --edge for the EDGE summaries too.
    sys.path.insert(0, str(pathlib.Path(__file__).parent))
    import fetch_pbp
    main(fetch_pbp.get, fetch_pbp.TEAMS, fetch_pbp.SEASONS[-1:], skip_existing=False, edge="--edge" in sys.argv)
