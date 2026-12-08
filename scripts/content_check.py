#!/usr/bin/env python3
"""Light daily content check for The Fine Print (no AI needed).

Usage: python3 -I scripts/content_check.py [--hours 24]

Looks at the last N hours and prints one line per problem, or "ALL OK" with counts. Exit code 0 = all OK, 1 = problems.
Checks: every posted record in graphics/posted/ has a link on BOTH X and Bluesky (or is flagged broken / by hand);
a failed posting workflow is a PROBLEM only if it has not succeeded since (recovered failures are printed as notes).
It cannot see images or the live posts; that stays a human spot check.
"""
import argparse, collections, glob, json, os, subprocess, sys
from datetime import datetime, timedelta, timezone

REPO = "Eric-DuBose/fineprintsports"
POSTING = ("live recaps", "post graphics", "daily graphics", "nba daily", "nba post", "nhl daily", "nfl live", "nba live", "nhl live")

ap = argparse.ArgumentParser(); ap.add_argument("--hours", type=int, default=24); a = ap.parse_args()
now = datetime.now(timezone.utc); since = now - timedelta(hours=a.hours)
problems, notes, counts = [], [], collections.Counter()

for f in sorted(glob.glob("graphics/posted/*.json")):
    d = json.load(open(f)); u = d.get("updated_at", "")
    try: t = datetime.fromisoformat(u)
    except ValueError: continue
    if t < since: continue
    n = os.path.basename(f)[:-5]
    desk = "NFL" if n.startswith("nfl") else "NBA" if n.startswith("nba") else "NHL"
    counts[desk] += 1
    for plat in ("x", "bluesky"):
        v = str(d.get(plat, ""))
        if not v.startswith("http"):
            problems.append(f"{desk} {n}: {plat} {'missing' if not v else v[:60]}")
    if d.get("x_broken") or d.get("bluesky_broken"):
        problems.append(f"{desk} {n}: a broken post is still live ({d.get('x_broken') or d.get('bluesky_broken')})")

try:
    out = subprocess.run(["gh", "api", f"repos/{REPO}/actions/runs?per_page=100&created=>={since:%Y-%m-%dT%H:%M:%SZ}",
                          "--jq", '.workflow_runs[]|[.name,.conclusion,.created_at,.head_branch,.event]|@tsv'],
                         capture_output=True, text=True, timeout=60).stdout
    runs = [l.split("\t") for l in out.splitlines() if l.strip()]
    by = collections.defaultdict(list)
    for name, concl, created, branch, event in runs:
        if branch == "main" and any(p in name.lower() for p in POSTING):
            by[name].append((created, concl))
    for name, rs in by.items():
        rs.sort()
        fails = [c for c, k in rs if k == "failure"]
        if fails:
            later_ok = any(k == "success" and c > fails[-1] for c, k in rs)
            msg = f"workflow '{name}': {len(fails)} failed run(s), last {fails[-1][:16]}Z, " + ("recovered since" if later_ok else "STILL FAILING")
            (notes if later_ok else problems).append(msg)
except Exception as e:
    problems.append(f"could not read workflow runs: {e}")

for n_ in notes: print("note:", n_)
if problems:
    print("PROBLEMS"); [print(" -", p) for p in problems]
    print("posted:", dict(counts)); sys.exit(1)
print("ALL OK posted:", dict(counts)); sys.exit(0)
