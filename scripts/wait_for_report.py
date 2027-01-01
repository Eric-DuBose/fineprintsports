"""Before a Tonight page posts: wait for an injury report (and, in the NHL, published starters) we can read.

    python scripts/wait_for_report.py nba|nhl 2027-01-02

Eric approved this Jan 1 2027. Without it, a report that couldn't be read at posting time meant the page went out on the
morning's list as if nothing had changed. Looks every 10 minutes until an hour after the post's set time, and never inside 20
minutes of the first game. Then the page posts anyway and prints the time of the list it used (rebuild_tonight.py, rebuild_nba_tonight.py).
Runs as its own job ahead of the posting job, so nothing else that posts waits behind it. Always exits 0: a failure here
never stops a post. While it waits, graphics/posted/waiting/<date>-<kind>.json tells the post watch the post is not missing yet.
"""
import csv, datetime as dt, json, pathlib, subprocess, sys, time
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
ET = ZoneInfo("America/New_York")
EVERY, LONGEST, GAP = 10, 60, 20          # minutes: between looks, most we wait, and how long before the first game we stop
KIND = {"nba": "nba-tonight", "nhl": "tonight"}
SET = {"nba": ((12, 5), (17, 0)), "nhl": ((10, 30), (16, 30))}   # set times: early slate, normal (nba-post.yml, post.yml)


def first_game(sport, day):
    """Start of the day's first game, ET, or None."""
    if sport == "nba":
        f = ROOT / f"nba/data/slate_{day}.csv"
        t = [tuple(map(int, r["time_et"].split(":"))) for r in csv.DictReader(open(f))] if f.exists() else []
        if not t: return None
        h, m = min((h + 12 if h < 11 else h, m) for h, m in t); return dt.datetime.combine(dt.date.fromisoformat(day), dt.time(h, m), ET)
    t = [dt.datetime.fromisoformat(r["start_utc"].replace("Z", "+00:00")) for f in (ROOT / "nhl/game/data").glob("games_*.csv") for r in csv.DictReader(open(f))
         if r["date"] == day and r["state"] not in ("PPD", "CNCL")]
    return min(t).astimezone(ET) if t else None


def early(sport, day, first):
    if sport == "nba": return first.hour < 17
    f = ROOT / f"graphics/captions/{day}.json"
    return bool(f.exists() and (json.loads(f.read_text()).get("tonight") or {}).get("early"))


def deadline(sport, day, first):
    """The latest minute we keep looking."""
    at = dt.datetime.combine(dt.date.fromisoformat(day), dt.time(*SET[sport][0 if early(sport, day, first) else 1]), ET)
    if sport == "nba" and first.hour == 17: at = at.replace(hour=16, minute=0)   # a 5 PM tip: the page goes out at 4 (nba-post.yml)
    return at, min(at + dt.timedelta(minutes=LONGEST), first - dt.timedelta(minutes=GAP))


def readable(sport, day):
    if sport == "nba":
        sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "nba")]
        import rebuild_nba_tonight as R
        return R.report() is not None
    sys.path[:0] = [str(ROOT / "nhl/game")]
    import news
    news.MAX_AGE_MIN = 0          # a real look every time
    return bool(news.parse_injuries(news._get(news.INJ_URL, f"injuries_{day}")) and news._get(news.SCORE_URL.format(ymd=day.replace("-", "")), f"scoreboard_{day}"))


def tell(sport, day, until):
    """The note for the post watch, on main."""
    name = f"graphics/posted/waiting/{day}-{KIND[sport]}.json"; f = ROOT / name; f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(dict(until=until.isoformat(), why="the injury report or the published starters could not be read")) + "\n")
    git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, timeout=300).returncode == 0
    git("config", "user.name", "fineprint-bot"); git("config", "user.email", "actions@users.noreply.github.com")
    git("add", name); git("commit", "-m", f"{day} {KIND[sport]} waits for a report it can read [skip ci]")
    for n in range(4):
        if git("pull", "--rebase", "--autostash", "origin", "main") and git("push", "origin", "HEAD:main"): return
        time.sleep(4 * (n + 1))
    print("::warning::the waiting note could not be saved; the post watch may call this post missing")


def wait(sport, day, now=lambda: dt.datetime.now(ET), look=readable, sleep=time.sleep, note=tell):
    """What happened, in one line."""
    done = ROOT / f"graphics/posted/{day}-{KIND[sport]}.json"; d = json.loads(done.read_text()) if done.exists() else {}
    if d.get("x") and d.get("bluesky"): return "already posted"
    first = first_game(sport, day)
    if first is None: return "no games"
    at, until = deadline(sport, day, first); told = False
    if now() < at - dt.timedelta(minutes=5): return "ahead of the set time: not waiting"
    while True:
        try: ok = look(sport, day)
        except Exception as e:  # noqa: BLE001
            print("look failed:", repr(e)); ok = False
        if ok: return "the report can be read"
        if now() + dt.timedelta(minutes=EVERY) > until: return "the report can't be read and time is up: posting with the time of the last list"
        if not told: note(sport, day, until); told = True
        print(f"{now():%H:%M} ET: report not readable, looking again in {EVERY} minutes (until {until:%H:%M})", flush=True); sleep(EVERY * 60)


if __name__ == "__main__":
    try:
        said = wait(*sys.argv[1:3]); print(f"::{'warning' if 'time is up' in said else 'notice'} title=Injury report::{said}")
    except Exception as e:  # noqa: BLE001
        print(f"::warning title=Injury report wait failed::{e!r}; the post goes ahead")
