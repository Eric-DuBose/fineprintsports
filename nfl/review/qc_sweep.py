"""Season QC sweep for the review (models 25 and 26), without touching tracked files.

    python nfl/review/qc_sweep.py            # ~20 min; writes /tmp/nfl-review/qc_sweep.json

Same as the sweep in nfl/validate.py, except that it rescoring calls refresh.score() only (writes the git-ignored
nfl/data/pbp_2026_house.pkl) and skips refresh.game_table(), which rewrites the tracked nfl/data/game_table.pkl.
recap.py runs with NO_RENDER=1; it writes only git-ignored caches (nfl/data/pbp_2026_merged.pkl, league_credit_v2.pkl,
st_means.json, st_team_games.pkl) and nfl/raw/facts/<game>.json, which this script reads back.
"""
import json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
import pandas as pd

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import NFL, TMP  # noqa: E402


def main():
    t0 = time.time()
    if "--no-score" not in sys.argv:
        import refresh
        refresh.score()
    g = pd.read_csv(NFL / "raw/games.csv", low_memory=False)
    ids = g[(g.season == 2026) & g.result.notna() & (g.result != 0)].game_id.tolist()
    env = {**os.environ, "NO_RENDER": "1", "OMP_NUM_THREADS": "1"}

    def one(gid):
        r = subprocess.run([sys.executable, str(NFL / "recap.py"), gid], env=env, capture_output=True, text=True, cwd=NFL.parent)
        f = NFL / "raw/facts" / f"{gid}.json"
        if r.returncode or not f.exists():
            return {"game_id": gid, "pass": None, "fails": ((r.stderr or r.stdout).strip().splitlines()[-1:] or ["no output"]), "warns": []}
        q = json.load(open(f))
        return {"game_id": gid, "pass": q["qc"]["pass"], "fails": q["qc"]["fails"], "warns": q["qc"]["warns"], "potg": q.get("potg"),
                "top_players": q.get("top_players"), "DW": q.get("DW"), "pre_w": q.get("pre_w"), "min_w": q.get("min_w")}

    first = one(ids[0])
    with ThreadPoolExecutor(3) as ex:
        res = [first] + list(ex.map(one, ids[1:]))
    ok = sum(1 for r in res if r["pass"]); bad = [r for r in res if not r["pass"]]
    out = {"games": len(res), "pass": ok, "held": len(bad), "held_list": [(r["game_id"], r["fails"]) for r in bad],
           "warned": sum(1 for r in res if r["pass"] and r["warns"]), "results": res, "seconds": time.time() - t0}
    json.dump(out, open(TMP / "qc_sweep.json", "w"), indent=1, default=str)
    print(f"{ok} of {len(res)} pass; held:", *out["held_list"], sep="\n  ")


if __name__ == "__main__":
    main()
