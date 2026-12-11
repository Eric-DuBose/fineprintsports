"""Pull NHL play-by-play (NHL public game-center API) for xG training and one target game.

Runs in GitHub Actions (the cloud workspace can't reach NHL hosts). Outputs, under nhl/game/data/:
  events_<season>.csv.gz   every event of every regular-season game played (compact columns)
  players.csv              player id, name, team, position (from roster spots)
  target/<game_id>_pbp.json, _box.json   full raw JSON for the target game (default: the Rangers' latest final)
Data: NHL. Credit "Data: NHL" on anything built from it.
"""
import csv, gzip, json, os, pathlib, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

API = "https://api-web.nhle.com/v1"
OUT = pathlib.Path(__file__).parent / "data"
TEAMS = ["ANA", "BOS", "BUF", "CGY", "CAR", "CHI", "COL", "CBJ", "DAL", "DET", "EDM", "FLA", "LAK", "MIN", "MTL", "NSH",
         "NJD", "NYI", "NYR", "OTT", "PHI", "PIT", "SJS", "SEA", "STL", "TBL", "TOR", "UTA", "VAN", "VGK", "WSH", "WPG"]
SEASONS = os.environ.get("SEASONS", "20212022,20222023,20232024,20242025,20252026,20262027").split(",")
SKIP_EXISTING = os.environ.get("SKIP_EXISTING", "1") == "1"   # finished seasons are pulled once
TARGET_TEAM = os.environ.get("TARGET_TEAM", "NYR")
COLS = ["game_id", "season", "home_id", "away_id", "idx", "period", "period_type", "sec", "situation", "home_def_side",
        "type", "x", "y", "zone", "shot_type", "team_id", "p1", "p2", "goalie_id", "pen_min", "pen_desc", "reason"]


def get(url, tries=5):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "fineprint-stats/0.1"}), timeout=30) as f:
                return json.load(f)
        except Exception as e:  # noqa: BLE001
            if i == tries - 1:
                print("FAIL", url, e, file=sys.stderr); return None
            time.sleep(1.5 * (i + 1))


def game_ids(season):
    ids, sched = {}, {}
    for t in TEAMS:
        d = get(f"{API}/club-schedule-season/{t}/{season}") or {}
        for g in d.get("games", []):
            if g.get("gameType") == 2 and g.get("gameState") in ("OFF", "FINAL"):
                ids[g["id"]] = g["gameDate"]
            if t == TARGET_TEAM:
                sched[g["id"]] = g
    return ids, sched


def rows(game_id, season, pbp):
    h, a = pbp["homeTeam"]["id"], pbp["awayTeam"]["id"]
    for i, p in enumerate(pbp.get("plays", [])):
        d = p.get("details", {}) or {}
        mm, ss = (p.get("timeInPeriod") or "0:0").split(":")
        yield [game_id, season, h, a, i, p["periodDescriptor"]["number"], p["periodDescriptor"].get("periodType", ""),
               int(mm) * 60 + int(ss), p.get("situationCode", ""), p.get("homeTeamDefendingSide", ""), p.get("typeDescKey", ""),
               d.get("xCoord", ""), d.get("yCoord", ""), d.get("zoneCode", ""), d.get("shotType", ""), d.get("eventOwnerTeamId", ""),
               d.get("shootingPlayerId") or d.get("scoringPlayerId") or d.get("winningPlayerId") or d.get("committedByPlayerId")
               or d.get("hittingPlayerId") or d.get("playerId") or "",
               d.get("assist1PlayerId") or d.get("losingPlayerId") or d.get("drawnByPlayerId") or d.get("hitteePlayerId")
               or d.get("blockingPlayerId") or "",
               d.get("goalieInNetId", ""), d.get("duration", ""), d.get("descKey", ""), d.get("reason", "")]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    players, latest = {}, None
    for season in SEASONS:
        ids, sched = game_ids(season)
        out = OUT / f"events_{season}.csv.gz"
        if SKIP_EXISTING and out.exists() and season != SEASONS[-1]:
            print(season, "already pulled"); continue
        print(season, len(ids), "finished games")
        done = [(gid, d) for gid, d in sched.items() if d.get("gameType") == 2 and d.get("gameState") in ("OFF", "FINAL")]
        if done:
            cand = max(done, key=lambda kv: kv[1]["gameDate"])
            if latest is None or cand[1]["gameDate"] > latest[1]["gameDate"]:
                latest = cand
        with ThreadPoolExecutor(8) as ex:
            pbps = list(ex.map(lambda g: (g, get(f"{API}/gamecenter/{g}/play-by-play")), sorted(ids)))
        with gzip.open(OUT / f"events_{season}.csv.gz", "wt", newline="") as f:
            w = csv.writer(f); w.writerow(COLS)
            for gid, pbp in pbps:
                if not pbp: continue
                w.writerows(rows(gid, season, pbp))
                for r in pbp.get("rosterSpots", []):
                    players[r["playerId"]] = [r["playerId"], f'{r["firstName"]["default"]} {r["lastName"]["default"]}',
                                              r["teamId"], r.get("positionCode", "")]
    # merge with players already on file, then add handedness (shoots/catches) from each player's page
    pf = OUT / "players.csv"
    known = {}
    if pf.exists():
        for r in csv.DictReader(open(pf)):
            known[int(r["player_id"])] = r
    need = [pid for pid in set(players) | set(known) if not (known.get(pid) or {}).get("hand")]
    with ThreadPoolExecutor(8) as ex:
        bios = dict(zip(need, ex.map(lambda pid: get(f"{API}/player/{pid}/landing") or {}, need)))
    with open(pf, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["player_id", "name", "team_id", "pos", "hand"])
        for pid in sorted(set(players) | set(known)):
            base = players.get(pid) or [pid, known[pid]["name"], known[pid]["team_id"], known[pid]["pos"]]
            hand = (known.get(pid) or {}).get("hand") or (bios.get(pid) or {}).get("shootsCatches", "")
            w.writerow(base + [hand])
    if latest:
        gid = latest[0]
        (OUT / "target").mkdir(exist_ok=True)
        for kind, url in (("pbp", f"{API}/gamecenter/{gid}/play-by-play"), ("box", f"{API}/gamecenter/{gid}/boxscore"),
                          ("landing", f"{API}/gamecenter/{gid}/landing")):
            (OUT / "target" / f"{gid}_{kind}.json").write_text(json.dumps(get(url)))
        print("target", gid, latest[1]["gameDate"])
    # game dates, lineups, goalie starts, scratches and EDGE team summaries (fetch_games.py)
    sys.path.insert(0, str(pathlib.Path(__file__).parent))
    import fetch_games
    fetch_games.main(get, TEAMS, SEASONS, SKIP_EXISTING)


if __name__ == "__main__":
    main()
