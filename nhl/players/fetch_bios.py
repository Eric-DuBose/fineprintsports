"""Pull the bio line and career season totals for every player who has dressed this season, for the player cards,
and for everyone in nhl/contracts/signings.csv, for the re-sign cost model.

Runs in GitHub Actions (the cloud workspace can't reach NHL hosts). Output, under nhl/players/data/:
  bios.csv     player_id, number, team, birth date, height (in), weight (lb), country, draft year, pick and team
  careers.csv  one row per player per NHL regular season (games, goals, assists, points; goalies: record, save %, GAA)
Data: NHL. Credit "Data: NHL".
"""
import csv, gzip, json, pathlib, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = pathlib.Path(__file__).parent / "data"
GD = ROOT / "nhl/game/data"
BIO = ["player_id", "number", "team", "birth_date", "height_in", "weight_lb", "country", "draft_year", "draft_pick", "draft_team"]
CAR = ["player_id", "season", "teams", "gp", "goals", "assists", "points", "gs", "wins", "losses", "otl", "sv_pct", "gaa", "shutouts"]


def get(url, tries=5):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "fineprint-stats/0.1"}), timeout=30) as f:
                return json.load(f)
        except Exception as e:  # noqa: BLE001
            if i == tries - 1:
                print("FAIL", url, e, file=sys.stderr); return None
            time.sleep(1.5 * (i + 1))


def career(pid, d):
    """NHL regular seasons; a season split between teams becomes one row (save % and GAA weighted by shots and time)."""
    by = {}
    for r in d.get("seasonTotals", []):
        if r.get("leagueAbbrev") == "NHL" and r.get("gameTypeId") == 2: by.setdefault(r["season"], []).append(r)
    for s, rs in sorted(by.items()):
        t = lambda k: sum(r.get(k) or 0 for r in rs)
        sa, ga = t("shotsAgainst"), t("goalsAgainst")
        mins = sum(int(r["timeOnIce"].split(":")[0]) + int(r["timeOnIce"].split(":")[1]) / 60 for r in rs if ":" in str(r.get("timeOnIce") or ""))
        g = bool(sa)
        yield [pid, s, "/".join((r.get("teamName") or {}).get("default", "") for r in rs), t("gamesPlayed"), t("goals"), t("assists"), t("points"),
               t("gamesStarted"), t("wins"), t("losses"), t("otLosses"), round(1 - ga / sa, 4) if g else "", round(ga * 60 / mins, 3) if g and mins else "", t("shutouts")]


def main():
    ids = set()
    with gzip.open(max(GD.glob("lineups_*.csv.gz")), "rt") as f:
        for r in csv.DictReader(f): ids.add(int(r["player_id"]))
    now = len(ids)
    with open(ROOT / "nhl/contracts/signings.csv") as f:      # the re-sign model learns from players who have since left the league too
        for r in csv.DictReader(f): ids.add(int(r["player_id"]))
    ids = sorted(ids)
    print(now, "players this season,", len(ids) - now, "more from the signings file")
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(lambda p: (p, get(f"https://api-web.nhle.com/v1/player/{p}/landing")), ids))
    ok = [(p, d) for p, d in res if d]
    if len(ok) < .95 * len(ids): sys.exit(f"only {len(ok)} of {len(ids)} players answered; keeping the old files")
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "bios.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(BIO)
        for p, d in ok:
            dr = d.get("draftDetails") or {}
            w.writerow([p, d.get("sweaterNumber", ""), d.get("currentTeamAbbrev", ""), d.get("birthDate", ""), d.get("heightInInches", ""),
                        d.get("weightInPounds", ""), d.get("birthCountry", ""), dr.get("year", ""), dr.get("overallPick", ""), dr.get("teamAbbrev", "")])
    with open(OUT / "careers.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(CAR)
        for p, d in ok: w.writerows(career(p, d))
    print(len(ok), "players")


if __name__ == "__main__":
    main()
