#!/usr/bin/env python3
"""Light daily content check for The Fine Print (no AI needed).

Usage: python3 -I scripts/content_check.py [--hours 24]

Looks at the last N hours and prints one line per problem, or "ALL OK" with counts. Exit code 0 = all OK, 1 = problems.
Checks: every posted record in graphics/posted/ has a link on BOTH X and Bluesky, unless that side is marked "by hand"
(Eric posts it himself); a record flagged broken is a problem;
the post watch (social/watch.py) has no open "Posts at risk or missing" issue, which is how a post that was never built shows up;
a failed posting workflow is a PROBLEM only if it has not succeeded since (recovered failures are printed as notes).
It cannot see images or the live posts; that stays a human spot check.
"""
import argparse, collections, glob, json, os, re, subprocess, sys
from datetime import datetime, timedelta, timezone

REPO = "Eric-DuBose/fineprintsports"
POSTING = ("live recaps", "post graphics", "daily graphics", "nba daily", "nba post", "nhl daily", "nfl live", "nba live", "nhl live", "nfl scorecard", "post watch",
           "nfl odds", "nfl game cards", "nfl weekly graphics", "nhl game previews", "model watch", "audience")

ap = argparse.ArgumentParser(); ap.add_argument("--hours", type=int, default=24); a = ap.parse_args()
now = datetime.now(timezone.utc); since = now - timedelta(hours=a.hours)
problems, notes, counts = [], [], collections.Counter()

def sport(n):
    """The desk a record belongs to: the league in its name wherever it sits (2026-12-29-nba-tonight, scheduled-nhl-hiller-...).
    A date with no league is NHL's own (2026-12-29-standings), and the playoff race card is the NFL's. A promo that names no league is Other."""
    m = re.search(r"(?:^|-)(nfl|nba|nhl)(?:-|$)", n)
    if m: return m[1].upper()
    if n.startswith("scheduled-playoff-"): return "NFL"
    return "NHL" if re.fullmatch(r"\d{4}-\d\d-\d\d-(standings|tonight)", n) else "Other"


for f in sorted(glob.glob("graphics/posted/*.json")):
    d = json.load(open(f)); u = d.get("updated_at", "")
    try: t = datetime.fromisoformat(u)
    except ValueError: continue
    if t < since: continue
    n = os.path.basename(f)[:-5]
    desk = sport(n)
    counts[desk] += 1
    # Bluesky-only by design: a single-game NHL preview whose build file lists only bluesky (Eric, Dec 22), or a record with x_skipped
    want = ["x", "bluesky"]
    if n.startswith("nhl-preview-"):
        if d.get("x_skipped"): want = ["bluesky"]
        else:
            for c in glob.glob(f"graphics/nhl/previews/*/{n[len('nhl-preview-'):]}.json"):
                try: want = json.load(open(c)).get("platforms") or want
                except ValueError: pass
    for plat in want:
        raw = d.get(plat, "")
        vals = raw if isinstance(raw, list) else [raw]  # multi-post records store a list of links
        if plat == "x" and d.get("x_skipped"): continue   # left off X on purpose
        if str(raw).startswith("by hand"): continue        # Eric posts this one himself (the Bluesky-only promo cards)
        other = re.fullmatch(r"posted on its own, with a shorter caption: ([\w-]+)", str(raw))
        if other:   # the link is in that record (a promo whose Bluesky caption had to be shorter); it still has to be there
            try: vals = [json.load(open(f"graphics/posted/{other[1]}.json")).get(plat, "")]
            except (OSError, ValueError): pass
        if not vals or not all(str(v).startswith("http") for v in vals):
            problems.append(f"{desk} {n}: {plat} {'missing' if not raw else str(raw)[:60]}")
    if d.get("x_broken") or d.get("bluesky_broken"):
        problems.append(f"{desk} {n}: a broken post is still live ({d.get('x_broken') or d.get('bluesky_broken')})")

def gh(path, jq):
    r = subprocess.run(["gh", "api", f"repos/{REPO}/{path}", "--jq", jq], capture_output=True, text=True, timeout=60)
    if r.returncode: raise RuntimeError(r.stderr.strip()[:200] or "gh api failed")
    return [l for l in r.stdout.splitlines() if l.strip()]


# A post that was never built leaves no record above, so ask the post watch, which compares the schedule with what went out
watch_open = False   # the watch run goes red on purpose while its issue is open
try:
    for l in gh("issues?state=open&per_page=100", '.[]|select(.title=="Posts at risk or missing")|.body'):
        watch_open = True
        if l.startswith("- "): problems.append(l[2:].strip())   # the rest is the line that names Eric
except Exception as e:
    problems.append(f"could not read the post watch issue: {e}")

try:
    runs = []
    for page in range(1, 11):   # a busy day has several hundred runs
        rows = gh(f"actions/runs?per_page=100&page={page}&created=>={since:%Y-%m-%dT%H:%M:%SZ}",
                  '.workflow_runs[]|[.name,.conclusion,.created_at,.head_branch,.event]|@tsv')
        runs += [l.split("\t") for l in rows]
        if len(rows) < 100: break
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
            expected = name.lower() == "post watch" and watch_open   # what it found is already listed above
            (notes if later_ok or expected else problems).append(msg)
except Exception as e:
    problems.append(f"could not read workflow runs: {e}")

# Model watch (scripts/model_watch.py, 7:15 AM ET): its flags go to Eric with the morning check (Eric, Dec 12)
mw = sorted(glob.glob("logs/model-watch/*.md"))
if mw:
    flags = [l[2:].strip() for l in open(mw[-1]) if l.startswith("- ") and l[2:].split(" ")[0] in ("GAP", "CALIB:", "WORSE:", "SHARP:", "BROKEN:")]
    mwline = (f" | MODEL WATCH FLAGS for Eric ({os.path.basename(mw[-1])[:-3]}): " + " / ".join(flags)) if flags else ""
else:
    mwline = ""
for n_ in notes: print("note:", n_)
if problems:
    print("PROBLEMS"); [print(" -", p) for p in problems]
    print("posted:", dict(counts), mwline); sys.exit(1)
print("ALL OK posted:", dict(counts), mwline); sys.exit(0)
