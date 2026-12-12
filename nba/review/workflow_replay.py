"""Replay nba-daily's Render graphics step on a fresh copy of the repo, in workflow order, with ESPN's injury endpoint
served from the saved Dec 12 2026 report (re-shaped to the feed's raw form) through a sitecustomize module written to a
scratch folder. Scenarios: A the new order, B the old order (sim before the report) and the workflow's self-heal, C ESPN
down all morning. Expected exit codes: A 0, B 1 then 0, C 0 (Model Reviewer F1, Dec 12 2026). Nothing in the checkout
is written; the copy and the scratch folder live under /tmp/nba-replay.

  python nba/review/workflow_replay.py
"""
import json, os, pathlib, shutil, subprocess, sys

SITECUSTOMIZE = '''# Test harness only: serves ESPN's injury endpoint from a local file (ONENUM_RAW) or fails (ONENUM_DOWN=1).
import io, os, urllib.request
_orig = urllib.request.urlopen
def _fake(req, *a, **k):
    url = req.full_url if hasattr(req, "full_url") else str(req)
    if "basketball/nba/injuries" in url:
        if os.environ.get("ONENUM_DOWN"):
            raise OSError("ESPN unreachable (harness)")
        with open(os.environ["ONENUM_RAW"], "rb") as f:
            b = f.read()
        r = io.BytesIO(b); r.status = 200
        return r
    return _orig(req, *a, **k)
urllib.request.urlopen = _fake
'''
SRC = pathlib.Path(__file__).resolve().parents[2]; TMP = pathlib.Path("/tmp/nba-replay"); W = TMP / "fps"
(TMP / "site").mkdir(parents=True, exist_ok=True); (TMP / "out").mkdir(exist_ok=True)
(TMP / "site" / "sitecustomize.py").write_text(SITECUSTOMIZE)
D, L = "2026-12-12", "2026-12-11"
def fresh():
    if W.exists(): shutil.rmtree(W)
    skip = {".git", "raw", "nfl", "nhl", "node_modules", "site", "graphics"}
    shutil.copytree(SRC, W, ignore=lambda d, names: [n for n in names if n in skip])
    for f in (W / "nba/data").glob(f"*_{D}.json"):
        if f.name.startswith(("injuries_", "sim_")): f.unlink()
def raw():
    sys.path.insert(0, str(SRC / "nba")); import models as M
    full = {}
    for r in M.GAMES.itertuples(): full[r.home] = r.home_name; full[r.away] = r.away_name
    rep = json.loads((SRC / f"nba/data/injuries_{D}.json").read_text()); blocks = {}
    for e in rep:
        blocks.setdefault(full[e["team"]], []).append({"athlete": {"id": e["id"], "displayName": e["name"]},
                                                       "status": e["status"], "shortComment": e["detail"]})
    p = TMP / "raw.json"
    p.write_text(json.dumps({"injuries": [{"displayName": k, "injuries": v} for k, v in blocks.items()]})); return p
def run(cmd, env):
    r = subprocess.run(cmd, cwd=W, env=env, capture_output=True, text=True)
    out = (r.stdout + r.stderr).strip().splitlines()
    print("$", " ".join(cmd[1:]), "-> exit", r.returncode); print("   " + "\n   ".join(l for l in out if l.strip())[-1500:])
    return r.returncode
env = dict(os.environ, OMP_NUM_THREADS="1", PYTHONPATH=str(TMP / "site"), ONENUM_RAW=str(raw()))
st = ["python", "nba/standings.py", "--csv", f"nba/data/standings_{L}.csv", "--through", L, "--out", str(TMP / "out" / "st.png")]
tn = ["python", "nba/tonight.py", "--date", D, "--out", str(TMP / "out" / "tn.png")]
chk = ["python", "nba/one_number.py", "--date", D]
res = {}
print("=== A. new workflow order"); fresh()
run(["python", "nba/predict.py", "--injuries", D], env); run(st, env); run(tn, env); res["A"] = run(chk, env)
print("=== B. old order (sim before the report), then the workflow's self-heal"); fresh()
run(st, env); run(tn, env); res["B_first"] = run(chk, env); run(st, env); res["B_heal"] = run(chk, env)
print("=== C. ESPN down all morning"); fresh(); envd = dict(env, ONENUM_DOWN="1")
run(["python", "nba/predict.py", "--injuries", D], envd); run(st, envd); run(tn, envd); res["C"] = run(chk, envd)
print(res)
