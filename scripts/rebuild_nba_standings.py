"""Right before the NBA standings post: read ESPN's injury report and rosters again and redraw the page, so the projected records
count who is hurt now (Eric, Jan 1 2027: always the most accurate rosters). The page is built about 6:30 AM and posts at 11 AM.

Only the projections can change: the standings are last night's. The fresh report stays in this job, where the phone cards read it;
the Tonight page reads its own right before it posts. Any failure puts the morning page and lists back, and the run says so.

    python scripts/rebuild_nba_standings.py 2027-01-02
"""
import datetime as dt, json, pathlib, shutil, subprocess, sys

import rebuild_nba_tonight as R

ROOT = R.ROOT
FILES = ("nba/data/injuries_{d}.json", "nba/data/rosters_{d}.json", "nba/data/sim_{d}.json", "graphics/nba/standings/nba_standings_{d}.png")


def main(day):
    paths = [ROOT / f.format(d=day) for f in FILES]; inj, png = paths[0], paths[-1]
    last = str(dt.date.fromisoformat(day) - dt.timedelta(days=1)); csv = ROOT / f"nba/data/standings_{last}.csv"
    if not png.exists() or not csv.exists(): print(f"no NBA standings page for {day}: nothing to rebuild"); return
    new = R.report()
    if new is None: print("::warning title=NBA standings projections not refreshed::ESPN's injury report could not be read; the page keeps this morning's projections"); return
    was = {p: p.read_bytes() if p.exists() else None for p in paths}; old = json.loads(was[inj]) if was[inj] else []
    out = ROOT / f"out/nba_standings_{day}.png"; out.parent.mkdir(exist_ok=True)
    try:
        inj.write_text(json.dumps(new, indent=1) + "\n")
        R.rosters.save(day, ROOT / "nba/data")
        subprocess.run([sys.executable, "nba/standings.py", "--csv", str(csv), "--through", last, "--out", str(out)], cwd=ROOT, check=True, timeout=600)
        shutil.copy(out, png)
    except Exception as e:  # noqa: BLE001
        for p, b in was.items(): p.write_bytes(b) if b is not None else p.unlink(missing_ok=True)
        sys.exit(f"::error title=NBA standings not redrawn::{e!r}; the morning page is back in place")
    from teams import ESPN_ABBR
    print(f"NBA standings for {day} redrawn with the injury report as it stands now: {'; '.join(R.changes(old, new, {ESPN_ABBR.get(e['team'], e['team']) for e in old + new})) or 'nobody changed'}")


if __name__ == "__main__":
    main(sys.argv[1])
