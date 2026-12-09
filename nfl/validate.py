"""Standing validation for the NFL recap models. Writes nfl/VALIDATION.md; exits 1 if any gate fails.

    python nfl/validate.py              # gates on the saved out-of-sample results, the saved FP-WP on this season's
                                        # games so far, and the season QC sweep
    python nfl/validate.py --retrain    # refit FP-WP and deserve-to-win first (off-season, or after a model change)
    python nfl/validate.py --no-sweep   # model gates only (fast)

What it checks (every number on the NFL Methods pages comes from here):
  1. FP-WP, house win probability (wp_model.py), held-out seasons: Brier within 0.005 of nflverse's
     market-informed WP, AUC >= 0.83, every calibration bin with 1,000+ snaps within 0.08 of the observed rate.
  2. Deserve-to-win possession replay (dtw_model.py), held-out seasons: AUC >= 0.85, the team the model
     favored lost no more than 25% of games.
  3. Season QC sweep: every decided game of the current season runs through recap.py with NO_RENDER=1 and
     the recap QC gate (qc.py). At least 98% must pass, and every failure is listed. A failing game is held
     from posting automatically; this sweep is how we catch a model problem before the next game window.
Run it before merging any change to nfl/models.py, wp_model.py, dtw_model.py, credit.py, qc.py or recap.py,
and weekly (Tuesday) during the season.
"""
import json, os, pathlib, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd

HERE = pathlib.Path(__file__).parent
DATA, RAW = HERE / "data", HERE / "raw"
sys.path.insert(0, str(HERE))
args = set(sys.argv[1:])
SEASON = 2026

if "--retrain" in args:
    import wp_model, dtw_model
    wp_model.train(); dtw_model.train()

if "--no-sweep" not in args:
    # rescore the season with the current models and rebuild this season's game-table rows, as run.py does before every
    # recap; the tracked data/game_table.pkl is put back as it was when the sweep ends (a validation run changes no
    # tracked file except VALIDATION.md)
    import refresh
    import atexit
    gt_f = DATA / "game_table.pkl"; gt_bytes = gt_f.read_bytes()
    atexit.register(gt_f.write_bytes, gt_bytes)   # restored on any exit, a crash included
    refresh.game_table(refresh.score())

out = ["# NFL recap models: validation", "",
       "Written by `python nfl/validate.py`. Model numbers are out of sample: each season is scored by a model fit without it.", ""]
fails = []

# ---------- 1. FP-WP ----------
wp = json.load(open(DATA / "wp_validation.json"))
out += ["## FP-WP, house win probability", "",
        "| Season tested | Trained on | Snaps | House Brier | nflverse Brier | House AUC | Worst calibration gap | Gate |",
        "|---|---|---|---|---|---|---|---|"]
for s, r in sorted((k, v) for k, v in wp.items() if isinstance(v, dict)):
    h, n = r["house"], r["nflverse_vegas"]
    gap = max((abs(p - y) for p, y, c in h["calibration"] if c >= 1000), default=0)
    ok = h["brier"] <= n["brier"] + 0.005 and h["auc"] >= 0.83 and gap <= 0.08
    if not ok: fails.append(f"FP-WP {s}: Brier {h['brier']:.4f} vs {n['brier']:.4f}, AUC {h['auc']:.3f}, calibration gap {gap:.3f}")
    out.append(f"| {s} | {r.get('trained_on', '')} | {h['n']:,} | {h['brier']:.4f} | {n['brier']:.4f} | {h['auc']:.3f} | {gap:.3f} | {'pass' if ok else 'FAIL'} |")
# the saved model on this season's decided games so far (from data/pbp_2026_house.pkl, rescored by every refresh)
hp = DATA / "pbp_2026_house.pkl"
if hp.exists():
    import wp_model
    P = pd.read_pickle(hp)
    fin = P.loc[P.desc.astype(str).str.contains("END GAME"), "game_id"].unique()
    P = P[P.game_id.isin(fin) & P.home_wp_h.notna() & P.vegas_home_wp.notna() & (P.home_score != P.away_score)]
    if len(P):
        off_home = (P.posteam == P.home_team).values   # offense's view, as wp_model.train scores the held-out seasons
        y = np.where(off_home, P.home_score > P.away_score, P.home_score < P.away_score).astype(float)
        h = wp_model.metrics(y, P.wp_h.values)
        n = wp_model.metrics(y, np.where(off_home, P.vegas_home_wp.values, 1 - P.vegas_home_wp.values))
        gap = max((abs(p_ - y_) for p_, y_, c in h["calibration"] if c >= 1000), default=0)
        ok = h["brier"] <= n["brier"] + 0.005 and h["auc"] >= 0.83 and gap <= 0.08
        if not ok: fails.append(f"FP-WP {SEASON} to date: Brier {h['brier']:.4f} vs {n['brier']:.4f}, AUC {h['auc']:.3f}, calibration gap {gap:.3f}")
        out.append(f"| {SEASON} to date, saved model ({P.game_id.nunique()} games) | 2016-2025 | {h['n']:,} | {h['brier']:.4f} | {n['brier']:.4f} | {h['auc']:.3f} | {gap:.3f} | {'pass' if ok else 'FAIL'} |")
out += ["", f"Kickoff expected points (state before every kickoff): {wp['ko_ep']:.3f}.", ""]

# ---------- 2. Deserve to win ----------
dt = json.load(open(DATA / "dtw_validation.json"))
out += ["## Deserve to win, possession replay", "",
        "| Season tested | Games | AUC | Brier | Favored team lost | Gate |", "|---|---|---|---|---|---|"]
for s, r in sorted(dt.items()):
    ok = r["auc"] >= 0.85 and r["lower_dtw_won"] <= 0.25
    if not ok: fails.append(f"DTW {s}: AUC {r['auc']:.3f}, favored team lost {r['lower_dtw_won']:.0%}")
    out.append(f"| {s} | {r['games']} | {r['auc']:.3f} | {r['brier']:.3f} | {r['lower_dtw_won']:.0%} | {'pass' if ok else 'FAIL'} |")
out.append("")

# ---------- 3. Season QC sweep ----------
if "--no-sweep" not in args:
    g = pd.read_csv(RAW / "games.csv", low_memory=False)
    ids = g[(g.season == SEASON) & g.result.notna() & (g.result != 0)].game_id.tolist()   # ties get no recap
    env = {**os.environ, "NO_RENDER": "1", "OMP_NUM_THREADS": "1"}

    def one(gid):
        r = subprocess.run([sys.executable, str(HERE / "recap.py"), gid], env=env, capture_output=True, text=True, cwd=HERE.parent)
        f = RAW / "facts" / f"{gid}.json"
        if r.returncode or not f.exists():
            return gid, None, (r.stderr or r.stdout).strip().splitlines()[-1:] or ["no output"]
        q = json.load(open(f)).get("qc", {})
        return gid, q.get("pass"), q.get("fails", []) + ["warn: " + w for w in q.get("warns", [])]

    first = one(ids[0])   # builds the shared caches once before the parallel runs read them
    with ThreadPoolExecutor(max(1, (os.cpu_count() or 2) - 1)) as ex:
        res = [first] + list(ex.map(one, ids[1:]))
    ok = [r for r in res if r[1]]
    bad = [r for r in res if not r[1]]
    rate = len(ok) / max(1, len(res))
    if rate < 0.98: fails.append(f"QC sweep: {len(ok)} of {len(res)} games pass ({rate:.1%}, gate 98%)")
    out += ["## Season QC sweep", "", f"{SEASON} season, {len(res)} decided games: **{len(ok)} pass, {len(bad)} held** "
            f"({rate:.1%}; gate 98%). A held game is never posted.", ""]
    if bad:
        out += ["| Game | Why it was held |", "|---|---|"]
        out += [f"| {gid} | {'; '.join(x for x in why if not x.startswith('warn')) or 'recap crashed'} |" for gid, _, why in bad]
        out.append("")
    nw = sum(any(x.startswith("warn") for x in r[2]) for r in ok)
    out += [f"Passing games with a warning (review, not a hold): {nw}.", ""]

out += ["## Result", "", "**PASS**" if not fails else "**FAIL**", ""] + [f"- {f}" for f in fails]
(HERE / "VALIDATION.md").write_text("\n".join(out) + "\n")
print("\n".join(out))
sys.exit(1 if fails else 0)
