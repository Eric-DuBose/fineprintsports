#!/usr/bin/env python3
"""Counts for the staff meeting and the business review, so nobody estimates them: workflow runs, posts and merged pull requests.

    python3 -I scripts/week_stats.py [--days 7] [--end YYYY-MM-DD]     # ET days, ending yesterday unless --end is given

Reads GitHub (gh api) and graphics/posted/. No paid calls.
"""
import argparse, collections, datetime as dt, json, pathlib, subprocess
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parents[1]
REPO, ET = "Eric-DuBose/fineprintsports", ZoneInfo("America/New_York")


def gh(path):
    r = subprocess.run(["gh", "api", f"repos/{REPO}/{path}"], capture_output=True, text=True, timeout=60)
    if r.returncode: raise SystemExit(f"GitHub did not answer for {path}: {r.stderr.strip()[:200]}")
    return json.loads(r.stdout)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--days", type=int, default=7); ap.add_argument("--end"); a = ap.parse_args()
    last = dt.date.fromisoformat(a.end) if a.end else dt.datetime.now(ET).date() - dt.timedelta(days=1)
    t1 = dt.datetime.combine(last + dt.timedelta(days=1), dt.time(), ET); t0 = t1 - dt.timedelta(days=a.days)
    z = lambda t: t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"{t0:%a %b %-d} through {last:%a %b %-d} (ET)\n\nWorkflow runs")
    total = 0
    for w in sorted(gh("actions/workflows?per_page=100")["workflows"], key=lambda w: w["name"]):
        n = lambda extra="": gh(f"actions/workflows/{w['id']}/runs?per_page=1&created={z(t0)}..{z(t1 - dt.timedelta(seconds=1))}{extra}")["total_count"]
        runs = n()
        if runs: total += runs; print(f"  {w['name']}: {runs}, {n('&status=failure')} failed")
    print(f"  All: {total}\n\nPosts recorded in graphics/posted")
    c = collections.Counter()
    for f in (ROOT / "graphics/posted").glob("*.json"):
        d = json.loads(f.read_text())
        if not d.get("updated_at") or not t0 <= dt.datetime.fromisoformat(d["updated_at"]) < t1: continue
        desk = next((s for s in ("nfl", "nba") if s in f.stem), "nhl").upper()
        for p in ("x", "bluesky"):
            v = d.get(p); c[desk, p] += len([u for u in (v if isinstance(v, list) else [v]) if str(u).startswith("http")])
    for desk in ("NHL", "NBA", "NFL"): print(f"  {desk}: {c[desk, 'x']} on X, {c[desk, 'bluesky']} on Bluesky")
    merged, page = 0, 1
    while True:
        P = gh(f"pulls?state=closed&sort=updated&direction=desc&per_page=100&page={page}")
        merged += sum(1 for p in P if p["merged_at"] and z(t0) <= p["merged_at"] < z(t1))
        if len(P) < 100 or P[-1]["updated_at"] < z(t0): break
        page += 1
    print(f"\nPull requests merged: {merged}")


if __name__ == "__main__":
    main()
