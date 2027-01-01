"""Right before the NBA Tonight page posts: read ESPN's injury report again and draw the page again from it.

The page is built about 6:30 AM and posts at 5 PM (noon on early days). A player ruled out, or cleared, in between would leave
"Who is out", the notes about him and the win chance wrong. Same page, same layout, with the report as it stands now. The new
report is saved as the day's report, so the recap later shows the same pregame chance as this page.
If the report can't be read (wait_for_report.py has already tried for up to an hour), the page is drawn again with the time of the
morning's list on it. If the page can't be drawn, every file goes back to the morning's and the run says so.

    python scripts/rebuild_nba_tonight.py 2026-12-29
"""
import csv, datetime as dt, json, pathlib, shutil, subprocess, sys, time, urllib.request
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "nba")]
import rosters  # noqa: E402
FILES = ("nba/data/injuries_{d}.json", "nba/data/rosters_{d}.json", "nba/data/gotn_{d}.json", "nba/data/tonight/nba_{d}.json", "nba/data/availability_shadow.csv", "graphics/nba/tonight/nba_tonight_{d}.png")
LEAST = 15   # ESPN lists players for nearly all 30 teams; far fewer means a broken answer


def report():
    """ESPN's injury report as it stands now, or None."""
    import predict as P
    for n in range(3):
        try:
            raw = json.load(urllib.request.urlopen(urllib.request.Request(P.INJ_URL, headers={"User-Agent": "Mozilla/5.0"}), timeout=15))
            rep = P.parse_injuries(raw)
            if len({e["team"] for e in rep}) >= LEAST: return rep
            print(f"injury report lists only {len({e['team'] for e in rep})} teams")
        except Exception as e:  # noqa: BLE001
            print("injury report:", repr(e))
        time.sleep(5 * (n + 1))


def changes(old, new, teams):
    """Who came on, went off or changed status since the morning, for tonight's teams."""
    from teams import ESPN_ABBR
    a, b = [{(ESPN_ABBR.get(e["team"], e["team"]), e["name"]): e["status"] for e in r or [] if ESPN_ABBR.get(e["team"], e["team"]) in teams} for r in (old, new)]
    return [f"{t} {n}: {a.get((t, n), 'not listed')} -> {b.get((t, n), 'not listed')}" for t, n in sorted(a.keys() | b.keys()) if a.get((t, n)) != b.get((t, n))]


def started(day, now=None):
    """True once the first game has tipped: the page is about games not played yet."""
    f = ROOT / f"nba/data/slate_{day}.csv"
    tips = [tuple(map(int, r["time_et"].split(":"))) for r in csv.DictReader(open(f))] if f.exists() else []
    if not tips: return True
    h, m = min(((h + 12) if h < 11 else h, m) for h, m in tips); now = now or dt.datetime.now(ZoneInfo("America/New_York"))
    return now >= dt.datetime.combine(dt.date.fromisoformat(day), dt.time(h % 24, m), ZoneInfo("America/New_York"))


def clock(utc):
    """'2027-01-01T11:41:05Z' -> '6:41 AM ET'; 'this morning' for a list saved before Jan 1 2027, which has no time on it."""
    return f"{dt.datetime.fromisoformat(utc.replace('Z', '+00:00')).astimezone(ZoneInfo('America/New_York')):%-I:%M %p} ET" if utc else "this morning"


def stamp(saved, asof):
    """The time of the list, for the phone cards (visual/phone/live.py)."""
    d = json.loads(saved.read_text()); d["asof"] = asof; saved.write_text(json.dumps(d, ensure_ascii=False) + "\n")


def draw(day, out, asof=None):
    subprocess.run([sys.executable, "nba/tonight.py", "--date", day, "--out", str(out), *(["--asof", asof] if asof else [])], cwd=ROOT, check=True, timeout=600)


def main(day):
    paths = [ROOT / f.format(d=day) for f in FILES]; inj, png = paths[0], paths[-1]
    if not png.exists(): print(f"no NBA Tonight page for {day}: nothing to rebuild"); return
    if started(day): print("the first game has started: the page is left as it is"); return
    was = {p: p.read_bytes() if p.exists() else None for p in paths}
    new = report()
    if new is None: print("::warning title=NBA injury list not refreshed::ESPN's injury report could not be read; the page keeps this morning's list and says when it was read")
    old = json.loads(was[inj]) if was[inj] else []; asof = None
    if new is None:
        if not old: return   # no list at all: the page already says "no injury report"
        new, asof = old, clock(next((e["read_utc"] for e in old if e.get("read_utc")), None))
    slate = {r[k] for r in csv.DictReader(open(ROOT / f"nba/data/slate_{day}.csv")) for k in ("away", "home")}
    diff = changes(old, new, slate); out = ROOT / f"out/nba_tonight_{day}.png"
    try:
        inj.write_text(json.dumps(new, indent=1) + "\n")
        rosters.save(day, ROOT / "nba/data")   # a trade since the morning; unread, the morning's rosters stay
        out.parent.mkdir(exist_ok=True); draw(day, out, *([asof] if asof else []))
        if asof: stamp(paths[3], f"Injury list as of {asof}")
        shutil.copy(out, png)
    except Exception as e:  # noqa: BLE001
        for p, b in was.items(): p.write_bytes(b) if b is not None else p.unlink(missing_ok=True)
        sys.exit(f"::error title=NBA Tonight page not redrawn::{e!r}; the morning page and list are back in place. Changes missed: {'; '.join(diff) or 'none'}")
    print(f"NBA Tonight page for {day} redrawn with the injury report as {'of ' + asof if asof else 'it stands now'}: {'; '.join(diff) or 'nobody changed'}")


if __name__ == "__main__":
    main(sys.argv[1])
