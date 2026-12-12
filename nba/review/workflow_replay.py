"""Replay nba-daily's "Render graphics" step the way production runs it: the step's bash block is read from
.github/workflows/nba-daily.yml and run verbatim (bash -eo pipefail, as GitHub Actions does) on a fresh copy of the repo,
with ESPN's injury endpoint served from the saved Dec 12 2026 report (re-shaped to the feed's raw form) or failing,
through a sitecustomize module written to a scratch folder. After the step, the harness lists what the Commit step would
add (graphics/nba and nba/data) and whether the tonight card was held.

Scenarios (Model Reviewer F1 and C1, Dec 12 2026):
  A  ESPN up                                      exit 0, card in place, one number per game
  C  ESPN down all day                            exit 0, card in place, streaks only, ::warning:: lines
  D  ESPN late: down for the three pre-sim tries, up when the card renders
                                                  first check fails, the projection re-runs, exit 0, card in place
  F  a slate game missing from schedule.csv (DEN at UTA removed)
                                                  exit 0, ::warning:: naming the game, card in place
  FD F with ESPN down all day                     exit 0, card in place
  G  a real mismatch that survives the re-run (the sim's availability term skewed 0.3 points, harness only)
                                                  exit 0, card held in graphics/nba/held/, standings and data commit
  H  the check itself crashes (harness only)      exit 0, card held, standings and data commit
Nothing in the checkout is written; the copy and the scratch folder live under /tmp/nba-replay. Waits between fetch
tries are skipped (time.sleep is a no-op in the harness).

  OMP_NUM_THREADS=1 python nba/review/workflow_replay.py [A C D F FD G H]
"""
import json, os, pathlib, re, shutil, subprocess, sys

SITECUSTOMIZE = r'''# Test harness only (nba/review/workflow_replay.py). Serves ESPN's NBA injury endpoint from ONENUM_RAW, or fails it
# (ONENUM_DOWN=1 always; ONENUM_DOWN_FIRST=n the first n requests, counted in ONENUM_COUNT). ONENUM_SKEW adds points
# to the season sim's availability terms in standings.py; ONENUM_CRASH makes one_number.py's pregame call raise.
import io, os, sys, time, urllib.request, importlib.abc, importlib.util
time.sleep = lambda s: None
_orig = urllib.request.urlopen
def _fake(req, *a, **k):
    url = req.full_url if hasattr(req, "full_url") else str(req)
    if "basketball/nba/injuries" in url:
        n = 0
        if os.environ.get("ONENUM_COUNT"):
            p = os.environ["ONENUM_COUNT"]
            n = int(open(p).read() or 0) if os.path.exists(p) else 0
            open(p, "w").write(str(n + 1))
        if os.environ.get("ONENUM_DOWN") or n < int(os.environ.get("ONENUM_DOWN_FIRST", "0")):
            raise OSError("ESPN unreachable (harness)")
        with open(os.environ["ONENUM_RAW"], "rb") as f:
            b = f.read()
        r = io.BytesIO(b); r.status = 200
        return r
    return _orig(req, *a, **k)
urllib.request.urlopen = _fake
_argv = " ".join(getattr(sys, "orig_argv", []))
class _Hook(importlib.abc.MetaPathFinder):
    def __init__(self, name, patch): self.name, self.patch = name, patch
    def find_spec(self, name, path, target=None):
        if name != self.name: return None
        sys.meta_path.remove(self); spec = importlib.util.find_spec(name); sys.meta_path.insert(0, self)
        ex = spec.loader.exec_module
        def run(m): ex(m); self.patch(m)
        spec.loader.exec_module = run
        return spec
if os.environ.get("ONENUM_SKEW") and "standings.py" in _argv:
    def _skew(m, x=float(os.environ["ONENUM_SKEW"])):
        f = m.availability_terms
        m.availability_terms = lambda asof, games: {k: v + x for k, v in f(asof, games).items()}
    sys.meta_path.insert(0, _Hook("season_sim", _skew))
if os.environ.get("ONENUM_CRASH") and "one_number.py" in _argv:
    def _crash(m):
        def boom(*a, **k): raise RuntimeError("pregame failed (harness)")
        m.pregame = boom
    sys.meta_path.insert(0, _Hook("predict", _crash))
'''
SRC = pathlib.Path(__file__).resolve().parents[2]; TMP = pathlib.Path("/tmp/nba-replay"); W = TMP / "fps"
D, L = "2026-12-12", "2026-12-11"


def step_script():
    """The Render graphics step's bash block, with the step outputs it reads filled in."""
    y = (SRC / ".github/workflows/nba-daily.yml").read_text()
    m = re.search(r"- name: Render graphics\n(?:.*\n)*?        run: \|\n((?:          .*\n|\s*\n)+)", y)
    body = "\n".join(l[10:] for l in m.group(1).splitlines())
    return body.replace("${{ steps.d.outputs.date }}", D).replace("${{ steps.d.outputs.last }}", L)


def fresh():
    if W.exists():
        shutil.rmtree(W)
    skip = {".git", "nfl", "nhl", "node_modules", "site", "graphics", "__pycache__"}
    shutil.copytree(SRC, W, ignore=lambda d, names: [n for n in names if n in skip])
    for f in (W / "nba/data").glob(f"*_{D}.json"):
        if f.name.startswith(("injuries_", "sim_")):
            f.unlink()
    (W / "graphics").mkdir()


def raw():
    sys.path.insert(0, str(SRC / "nba")); import models as M
    full = {}
    for r in M.GAMES.itertuples():
        full[r.home] = r.home_name; full[r.away] = r.away_name
    rep = json.loads((SRC / f"nba/data/injuries_{D}.json").read_text()); blocks = {}
    for e in rep:
        blocks.setdefault(full[e["team"]], []).append({"athlete": {"id": e["id"], "displayName": e["name"]},
                                                       "status": e["status"], "shortComment": e["detail"]})
    p = TMP / "raw.json"
    p.write_text(json.dumps({"injuries": [{"displayName": k, "injuries": v} for k, v in blocks.items()]}))
    return p


def snapshot():
    return {str(f.relative_to(W)): f.stat().st_mtime_ns for f in list((W / "nba/data").rglob("*")) + list((W / "graphics").rglob("*"))
            if f.is_file()}


def scenario(name, env_extra, prep=None):
    print(f"=== {name}", flush=True)
    fresh()
    if prep:
        prep()
    before = snapshot()
    out_file = TMP / "github_output"; out_file.write_text("")
    cnt = TMP / "count"; cnt.unlink(missing_ok=True)
    env = dict(BASE_ENV, GITHUB_OUTPUT=str(out_file), ONENUM_COUNT=str(cnt), **env_extra)
    r = subprocess.run(["bash", "-eo", "pipefail", "-c", step_script()], cwd=W, env=env, capture_output=True, text=True)
    log = (r.stdout + r.stderr).splitlines()
    keep = [l for l in log if l.startswith(("::", "$", "injury report", "season sim", "one-number", "No NBA"))
            or "games compared" in l or " at " in l and ("sim " in l or "not in" in l) or "injury report differs" in l]
    print("   " + "\n   ".join(keep[-40:]))
    after = snapshot()
    changed = sorted(k for k, v in after.items() if before.get(k) != v)
    held = "held=1" in out_file.read_text()
    card = (W / f"graphics/nba/tonight/nba_tonight_{D}.png").exists()
    stand = (W / f"graphics/nba/standings/nba_standings_{D}.png").exists()
    res = {"exit": r.returncode, "held": held, "card_in_place": card, "standings_png": stand,
           "card_in_held": (W / f"graphics/nba/held/nba_tonight_{D}.png").exists(),
           "commit_would_add": [c for c in changed if c.startswith(("graphics/nba", "nba/data"))]}
    if r.returncode:
        print("   last lines:\n   " + "\n   ".join(log[-15:]))
    print("  ", json.dumps(res), flush=True)
    return res


def drop_game():
    f = W / "nba/data/schedule.csv"
    rows = f.read_text().splitlines(keepends=True)
    kept = [x for x in rows if not x.rstrip().endswith(f",{D},UTAH,DEN")]
    assert len(kept) == len(rows) - 1, "DEN at UTA not found once in schedule.csv"
    f.write_text("".join(kept))


if __name__ == "__main__":
    (TMP / "site").mkdir(parents=True, exist_ok=True)
    (TMP / "site" / "sitecustomize.py").write_text(SITECUSTOMIZE)
    BASE_ENV = dict(os.environ, OMP_NUM_THREADS="1", PYTHONPATH=str(TMP / "site"), ONENUM_RAW=str(raw()))
    want = sys.argv[1:] or ["A", "C", "D", "F", "FD", "G", "H"]
    spec = {"A": ({}, None), "C": ({"ONENUM_DOWN": "1"}, None), "D": ({"ONENUM_DOWN_FIRST": "3"}, None),
            "F": ({}, drop_game), "FD": ({"ONENUM_DOWN": "1"}, drop_game),
            "G": ({"ONENUM_SKEW": "0.3"}, None), "H": ({"ONENUM_CRASH": "1"}, None)}
    res = {k: scenario(k, *spec[k]) for k in want}
    expect = {"A": (0, False), "C": (0, False), "D": (0, False), "F": (0, False), "FD": (0, False),
              "G": (0, True), "H": (0, True)}
    bad = []
    for k, v in res.items():
        e, h = expect[k]
        ok = v["exit"] == e and v["held"] == h and v["standings_png"] and v["card_in_place"] == (not h) \
            and v["card_in_held"] == h and any(c.startswith("nba/data/sim_") for c in v["commit_would_add"])
        if not ok:
            bad.append(k)
    print("summary:", {k: (v["exit"], "held" if v["held"] else "card") for k, v in res.items()}, "FAILED: " + ",".join(bad) if bad else "all as expected")
    (TMP / "results.json").write_text(json.dumps(res, indent=1))
    sys.exit(1 if bad else 0)
