"""The facts an NFL post prints, in one "league" block of its caption file, so social/league_check.py can compare them with the
league's own feed right before the post goes out (Eric, Dec 28 2026: nothing is checked only against the file it was drawn from).

    "league": {"rows":    {"NYG": "8-5-1"},                              W-L(-T) as printed
               "seeds":   {"NYG": 3},                                    conference seed, 1 to 16
               "streaks": {"NYG": "W2"},
               "slate":   [["NYG", "DET", "2026-12-28", "8:15"]],        away, home, ET date, ET kickoff ("9:30 AM" before noon)
               "finals":  [["JAX", 30, "DAL", 24, "2026-12-27"]],        away, its points, home, its points, ET date
               "qbs":     {"NYG": "J.J. McCarthy"}}                      the quarterback we name as the starter

A writer puts in only the keys its graphic or caption shows; the check compares whichever keys are there. This file decides
nothing about what is true: it only reports what our own schedule file says, which is the thing being checked.

    python nfl/league_block.py --games games.csv --teams NYG DET --seeds --streaks --weeks 17 18     prints the block (one-off cards)
"""
import argparse, json, pathlib, sys

import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))


def clock(gametime):
    """ET kickoff as the league check reads it: "8:15" is the evening, a morning game says so ("9:30 AM")."""
    h, m = str(gametime).split(":")[:2]
    return f"{int(h) % 12 or 12}:{m}" + (" AM" if int(h) < 12 else "")


def slate(rows):
    """Games still to play, as printed: [[away, home, date, kickoff]], no kickoff while the league hasn't set one. rows: schedule rows (a DataFrame)."""
    return [[x.away_team, x.home_team, str(x.gameday)] + ([clock(x.gametime)] if ":" in str(x.gametime) else []) for x in rows.sort_values(["gameday", "gametime"]).itertuples()]


def finals(rows):
    """Finished games: [[away, points, home, points, date]]."""
    return [[x.away_team, int(x.away_score), x.home_team, int(x.home_score), str(x.gameday)]
            for x in rows[rows.home_score.notna() & rows.away_score.notna()].sort_values(["gameday", "gametime"]).itertuples()]


def block(g, teams=None, rows=True, seeds=False, streaks=False, games=None, done=None, qbs=None):
    """g: weekly.load()'s season. teams: whose record (and seed, streak) the post shows; None is all 32.
    games: schedule rows the post lists as still to come; done: rows whose final scores it prints."""
    import weekly as W
    rec = W.records(g); out = {}
    if seeds: W.seed(rec)
    teams = list(rec) if teams is None else list(dict.fromkeys(teams))
    if rows and teams: out["rows"] = {t: W.wl(rec[t]) for t in teams}
    if seeds: out["seeds"] = {t: rec[t]["seed"] for t in teams if rec[t].get("seed")}
    if streaks: out["streaks"] = {t: rec[t]["streak"] for t in teams if rec[t]["res"]}
    if games is not None and len(games): out["slate"] = slate(games)
    if done is not None and len(done): out["finals"] = finals(done)
    if qbs: out["qbs"] = {t: n for t, n in qbs.items() if isinstance(n, str) and n.strip()}
    return out


if __name__ == "__main__":
    import weekly as W
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--games", required=True); ap.add_argument("--teams", nargs="*"); ap.add_argument("--seeds", action="store_true")
    ap.add_argument("--streaks", action="store_true"); ap.add_argument("--weeks", nargs="*", type=int, default=[], help="list these weeks' games still to play")
    ap.add_argument("--finals", nargs="*", type=int, default=[], help="list these weeks' final scores")
    a = ap.parse_args(); g = W.load(a.games); mine = g if not a.teams else g[g.home_team.isin(a.teams) | g.away_team.isin(a.teams)]
    print(json.dumps(block(g, a.teams, seeds=a.seeds, streaks=a.streaks, games=mine[mine.week.isin(a.weeks) & ~mine.done], done=mine[mine.week.isin(a.finals)])))
