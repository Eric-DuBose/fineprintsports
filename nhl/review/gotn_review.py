"""Model 11 review: Game of the Night score (gotn.py). Writes /tmp/nhl-review/gotn.md.

1. Recompute every archived night (configs/tonight_D.py + data/scenarios/D.json) and compare the top three totals with
   the daily log (logs/D.md). Configs that call the pregame model (Dec 8 on) are loaded with that model stubbed out,
   which is exactly what happens when nhl/game/data/xg_model.pkl is missing (tonight.py:51-59): the games keep no win
   chance and gotn.py gives every game the 'no line' closeness of 5.
2. Component bounds on every archived game.
3. What the closeness term can do with the shipped pregame model vs a calibrated one (pregame_review.py cache).
"""
import common as C  # first: sets OMP_NUM_THREADS before numpy/sklearn load
import json, pathlib, re, sys, types
import numpy as np, pandas as pd
import common as C

stub = types.ModuleType("pregame")
def _missing(*a, **k): raise FileNotFoundError("xg_model.pkl (stubbed: model unavailable)")
stub.team_stats = stub.table = stub.ratings = stub.fit = stub.win_prob = _missing
stub.ID = {}
sys.modules["pregame"] = stub
import gotn, build, daylog  # noqa: E402

out = ["# Game of the Night review", "", __doc__.strip(), ""]
rows, bounds_bad, n_games = [], 0, 0
for cfg in sorted((C.ROOT / "configs").glob("tonight_*.py")):
    d = cfg.stem.split("_")[1]
    scen = C.ROOT / f"data/scenarios/{d}.json"
    log = C.ROOT / f"logs/{d}.md"
    if not scen.exists(): continue
    try:
        r = gotn.main(str(cfg.relative_to(C.ROOT)), str(scen.relative_to(C.ROOT)), quiet=True)
    except SystemExit as e:
        rows.append(dict(date=d, note=str(e)[:80])); continue
    m = daylog.load_cfg(cfg)
    model_cfg = "import pregame" in cfg.read_text()
    hp_none = sum(1 for g in m.GAMES if g[4] is None)
    for k, s in r:
        n_games += 1
        for c, mx in gotn.W.items():
            bounds_bad += not (0 <= s[c] <= mx + 1e-9)
    logged = re.findall(r"^- (.+?): \*\*([\d.]+)\*\*", log.read_text(), re.M) if log.exists() else []
    ours = [f"{s['total']:.1f}" for _, s in r[:3]]
    rows.append(dict(date=d, games=len(r), model_cfg=model_cfg, games_without_chance=hp_none, our_top=r[0][0], our_totals=" / ".join(ours),
                     logged_totals=" / ".join(t for _, t in logged[:3]), match=(" / ".join(ours) == " / ".join(t for _, t in logged[:3]))))
T = pd.DataFrame(rows)
out += ["## 1. Archived nights recomputed", "", C.md_table(T.fillna("")), "",
        f"## 2. Bounds", "", f"{n_games} game scores; components outside [0, max]: {bounds_bad}.", ""]
try:
    S = pd.read_pickle(C.CACHE / "pregame_wf.pkl")
    S = S[S.season == C.CUR]
    clo = lambda p: 10 * np.clip(1 - np.abs(100 * p - 50) / 25, 0, 1)
    a, b = clo(S.p_prod), clo(S.p_multi)
    out += ["## 3. Closeness term with the shipped vs a calibrated pregame model (2026-27 scored games)", "",
            f"Shipped model: closeness points mean {a.mean():.2f}, SD {a.std():.2f}, share of games scoring 8+ of 10: {100 * np.mean(a >= 8):.0f}%. "
            f"Calibrated 'multi' model: mean {b.mean():.2f}, SD {b.std():.2f}, 8+: {100 * np.mean(b >= 8):.0f}%.", ""]
except FileNotFoundError:
    pass
C.write("gotn.md", "\n".join(out))
