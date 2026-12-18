"""Post watchdog: exits 1 (so the workflow goes red and GitHub emails Eric) when a sport that had games has gone quiet.

NBA checks (the sport that went silent on Dec 16-17 without anyone noticing):
  1. every recap that is HELD (page did not fit, play-by-play mismatch, ...) and older than GRACE_H hours
  2. every checked recap ("auto") with no X+Bluesky marker older than GRACE_H hours
  3. zero NBA posts of any kind in the last 24 hours while the slate files show games on those days
A held recap is retried by nba-live.yml; this only reports what is still stuck.
"""
import datetime as dt, json, pathlib, sys, zoneinfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
GFX = ROOT / "graphics/nba"
POSTED = ROOT / "graphics/posted"
ET = zoneinfo.ZoneInfo("America/New_York")
GRACE_H = 3


def posted_at(p):
    try:
        d = json.loads(p.read_text())
    except (OSError, json.JSONDecodeError):
        return None, {}
    return d.get("updated_at"), d


def main():
    now = dt.datetime.now(dt.timezone.utc)
    today = now.astimezone(ET).date()
    problems = []
    # 1 + 2: recaps stuck held or unposted
    for f in sorted(GFX.glob("20*/*.json")):
        day = dt.date.fromisoformat(f.parent.name)
        if day < today - dt.timedelta(days=2):
            continue
        try:
            cap = json.loads(f.read_text())
        except json.JSONDecodeError:
            continue
        age_h = (now - dt.datetime.combine(day + dt.timedelta(days=1), dt.time(3), tzinfo=ET).astimezone(dt.timezone.utc)).total_seconds() / 3600
        mk = POSTED / f"nba-{f.stem}.json"
        done = posted_at(mk)[1] if mk.exists() else {}
        st = cap.get("status", "")
        if st.startswith("held") and age_h > GRACE_H:
            problems.append(f"NBA recap {f.stem} ({day}) is HELD: {st}")
        elif st == "auto" and not (done.get("x") and done.get("bluesky")) and age_h > GRACE_H + 3:
            problems.append(f"NBA recap {f.stem} ({day}) is ready but not on both platforms yet (x={bool(done.get('x'))}, bluesky={bool(done.get('bluesky'))})")
    # 3: a day with games and no NBA post at all in 24h
    days = [today - dt.timedelta(days=1), today]
    games = [d for d in days if (ROOT / f"nba/data/slate_{d}.csv").exists()]
    recent = 0
    for p in POSTED.glob("*nba*.json"):
        ts = posted_at(p)[0]
        if ts and (now - dt.datetime.fromisoformat(ts)).total_seconds() < 24 * 3600:
            recent += 1
    if games and recent == 0:
        problems.append(f"NBA had games on {', '.join(map(str, games))} but nothing posted in the last 24 hours")
    print(f"NBA posts in the last 24h: {recent}; slate days: {[str(d) for d in games]}")
    for p in problems:
        print(f"::error::{p}")
    if problems:
        sys.exit(1)
    print("watch: ok")


if __name__ == "__main__":
    main()
