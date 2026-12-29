"""Recap clock: starts the recap runs the moment a game ends, so they don't wait for GitHub's own clock.

    python social/recap_clock.py            one job watches the night: NHL, NBA and NFL
    python social/recap_clock.py --once     one look, prints what it would start, starts nothing

Why (Dec 28 2026): GitHub starts scheduled runs late when it is busy. The NBA runs, set for every 10 minutes, came 20 to 32 minutes apart that
evening, and finals sat without a recap. Runs started by hand begin at once, so this job looks every two minutes and starts
nhl-live.yml, nba-live.yml or nfl-live.yml when a game is final with no recap, or a finished recap is waiting to post.
The scheduled runs stay as they are: if this job dies, they still do the work.

It never posts, signs in or makes a paid call. Each game gets a few tries (TRIES), and none after three failed starts in a row, because every
try to post can cost one Copy Editor read; after that the scheduled runs carry on alone. A sport with a run already going is left alone, which also keeps posts about 5 minutes apart.
"""
import argparse, collections, datetime as dt, json, os, pathlib, subprocess, sys, time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "social"))
import league_check as LC  # noqa: E402

LIVE = {"nhl": "nhl/game/live.py", "nba": "nba/live.py", "nfl": "nfl/live.py"}
FIRST_END = {"nhl": 2.2, "nba": 2.0, "nfl": 2.7}         # hours from the start to the earliest final
TRIES = {"build": 4, "post": 3}                          # starts per game by this job
NFL_BUILD_TRIES = 10                                     # the NFL's play-by-play lands about 15 minutes after the final
TICK, GAP = 120, 170                                     # seconds between looks; and between two starts for one sport
WAIT_H = 1.25                                            # nothing can end within this long: stop, the next scheduled start takes over
STOP_H = 5.5                                             # GitHub ends a job at 6 hours; the start waiting behind this one takes over


def sh(*cmd):
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=300)
    if r.returncode: raise RuntimeError(f"{' '.join(cmd)}: {(r.stderr or r.stdout).strip()[-200:]}")
    return r.stdout.strip()


def boards(now):
    """{sport: yesterday's and today's games on ESPN}; None for a sport whose scoreboard did not load."""
    LC._SEEN.clear(); out = {}
    for s in LIVE:
        try: out[s] = LC.board(s, now.date() - dt.timedelta(days=1)) + LC.board(s, now.date())
        except LC.Unreachable as e: print(e, flush=True); out[s] = None
    return out


def ending(sport, games, now):
    """A game is on, or could end soon."""
    if games is None: return True
    h = lambda g: (now - g["start"]).total_seconds() / 3600
    return any(not g["done"] and (g["live"] or FIRST_END[sport] - WAIT_H <= h(g) < 7) for g in games)


def is_final(gid, games):
    """NFL only: its candidates are picked by the time since kickoff, so ask the scoreboard if the game is over."""
    a, h = (LC.code("nfl", t) for t in gid.split("_")[2:4])
    return games is None or any(g["done"] and {g["away"], g["home"]} == {a, h} for g in games)


def waiting(sport, games):
    """[(what, game)] this sport has to do now: ("build", id) for a final with no recap, ("post", id) for a recap not yet out."""
    ids = sh(sys.executable, LIVE[sport], "candidates").split("\n")[-1].split()
    if sport == "nfl": ids = [i for i in ids if is_final(i, games)]
    nxt = sh(sys.executable, LIVE[sport], "next-post").split("\n")[-1].split()
    return [("build", i) for i in ids] + [("post", i) for i in nxt[:1]]


def due(sport, todo, tries):
    """The part of todo that still has tries left."""
    cap = lambda what: NFL_BUILD_TRIES if (sport, what) == ("nfl", "build") else TRIES[what]
    return [(w, i) for w, i in todo if tries[sport, w, i] < cap(w)]


def runs(sport):
    return json.loads(sh("gh", "api", f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/workflows/{sport}-live.yml/runs?branch=main&per_page=20"))["workflow_runs"]


def running(rs):
    return any(r["status"] != "completed" for r in rs)


def failing(rs, now):
    """The last three hand or clock starts, all within two hours, failed: X is down or a check broke. The scheduled runs carry on alone,
    so a new watcher (its count of tries starts at zero) can't keep paying for the same Copy Editor read."""
    old = lambda r: now - dt.datetime.fromisoformat(r["created_at"].replace("Z", "+00:00")) > dt.timedelta(hours=2)
    mine = [r for r in rs if r["event"] == "workflow_dispatch" and not old(r)][:3]
    return len(mine) == 3 and all(r["conclusion"] == "failure" for r in mine)


def refresh():
    sh("git", "fetch", "-q", "--depth", "1", "origin", "main"); sh("git", "reset", "-q", "--hard", "FETCH_HEAD")


def look(now, tries, last, start=True):
    """One look at every sport. Returns True while there is something left to watch."""
    more = False
    for sport, games in boards(now).items():
        try:
            more |= ending(sport, games, now)
            if start:
                rs = runs(sport)   # first the runs, then main: a run that just ended has saved its record
                if running(rs): more = True; continue
                if failing(rs, now): print(f"{now:%H:%M:%S} {sport}: the last three starts failed, left to the scheduled runs", flush=True); continue
                refresh()
            todo = due(sport, waiting(sport, games), tries)
            if not todo: continue
            more = True
            if (now - last.get(sport, now - dt.timedelta(days=1))).total_seconds() < GAP: continue
            print(f"{now:%H:%M:%S} {sport}: {', '.join(f'{w} {i}' for w, i in todo)}", flush=True)
            if start:
                sh("gh", "workflow", "run", f"{sport}-live.yml", "--repo", os.environ["GITHUB_REPOSITORY"], "--ref", "main")
                last[sport] = now
                for w, i in todo: tries[sport, w, i] += 1
        except Exception as e:  # noqa: BLE001  one sport's trouble never stops the others
            print(f"{now:%H:%M:%S} {sport}: {type(e).__name__}: {str(e)[:300]}", flush=True); more = True
    return more


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--once", action="store_true"); a = ap.parse_args()
    tries, last, began = collections.Counter(), {}, time.time()
    while True:
        more = look(dt.datetime.now(LC.ET), tries, last, start=not a.once)
        if a.once: print("more to watch" if more else "nothing to watch"); return
        if not more: print("nothing left that can end soon: done"); return
        if time.time() - began > STOP_H * 3600: print("time is up: the next start takes over"); return
        time.sleep(TICK)


if __name__ == "__main__":
    main()
