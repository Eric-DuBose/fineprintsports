"""Run every NHL model review in order. Usage, from the repo root:

    python nhl/review/validate_all.py            # all reviews
    python nhl/review/validate_all.py xg dtw     # only these

Outputs land in /tmp/nhl-review/*.md (one per review). The xG review must run before dtw and goalie (they read its
cached production-model predictions). Expect about two hours on one core for the full set; wp and xg are the slow ones.
Each script caches intermediate results under /tmp/nhl-review/cache; delete that folder to recompute from scratch.
"""
import os, subprocess, sys, time

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MAXG", "10")   # scenarios back-test: nights with up to 10 games in a conference
ORDER = ["standings", "scenarios", "labels", "pregame", "wp", "upgrade", "xg", "dtw", "dtw_seed", "xg_drift", "goalie", "faceoff", "gamescore", "gotn", "recap_facts"]
HERE = os.path.dirname(os.path.abspath(__file__))
pick = sys.argv[1:] or ORDER
bad = []
for name in ORDER:
    if name not in pick: continue
    t0 = time.time()
    print(f"== {name}", flush=True)
    r = subprocess.run([sys.executable, "-W", "ignore", os.path.join(HERE, f"{name}_review.py")])
    print(f"   {name}: exit {r.returncode}, {time.time() - t0:.0f}s", flush=True)
    if r.returncode: bad.append(name)
print("All reviews ran." if not bad else f"Failed: {', '.join(bad)}")
sys.exit(1 if bad else 0)
