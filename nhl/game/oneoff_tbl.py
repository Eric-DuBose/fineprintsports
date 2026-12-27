"""One-off (Dec 26 2026): play-by-play needed to check "Tampa Bay's worst game since 2020": 2019-20 and 2020-21 regular
seasons plus every Lightning playoff game 2019-20 to 2025-26. Writes nhl/game/data/oneoff/. Not for main."""
import csv, gzip, pathlib
from concurrent.futures import ThreadPoolExecutor
import fetch_pbp as F

OUT = pathlib.Path(__file__).parent / "data" / "oneoff"
OUT.mkdir(parents=True, exist_ok=True)
jobs = {}   # game id -> (season, date, type, home, away)
for y in range(2019, 2026):
    season = f"{y}{y+1}"
    teams = F.TEAMS + ["ARI"] if y < 2021 else ["TBL"]
    for t in teams:
        for g in (F.get(f"{F.API}/club-schedule-season/{t}/{season}", tries=3) or {}).get("games", []):
            gt, h, a = g.get("gameType"), g["homeTeam"]["abbrev"], g["awayTeam"]["abbrev"]
            if g.get("gameState") not in ("OFF", "FINAL"):
                continue
            if (gt == 2 and y < 2021) or (gt == 3 and "TBL" in (h, a)):
                jobs[g["id"]] = (season, g["gameDate"], gt, h, a)
print(len(jobs), "games")
with ThreadPoolExecutor(8) as ex:
    pbps = list(ex.map(lambda g: (g, F.get(f"{F.API}/gamecenter/{g}/play-by-play")), sorted(jobs)))
missing = [g for g, p in pbps if not p]
print("missing", missing)
with gzip.open(OUT / "events.csv.gz", "wt", newline="") as f:
    w = csv.writer(f); w.writerow(F.COLS)
    for g, p in pbps:
        if p: w.writerows(F.rows(g, jobs[g][0], p))
with open(OUT / "games.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["game_id", "season", "date", "game_type", "home", "away"])
    w.writerows([g, *jobs[g]] for g in sorted(jobs))
