"""FP-xG context: how the recorded data drifts by season. Goal rate and share of unblocked shots for the tags the
model relies on (shot type, rebound flag, rush flag as coded), plus the out-of-sample goals-over-xG ratio for each tag
by season. Writes /tmp/nhl-review/xg_drift.md.
"""
import common as C  # first: sets OMP_NUM_THREADS
import pandas as pd

sh = C.oos_shots()
sh = sh[~sh.empty_net]
rows = []
for s, d in sh.groupby("season"):
    r = dict(season=C.label(s), shots=len(d), goal_rate=d.goal.mean())
    for name, m in (("tip-in", d.shot_type == "tip-in"), ("snap", d.shot_type == "snap"), ("wrist", d.shot_type == "wrist"),
                    ("rebound", d.rebound == 1), ("rush (coded)", d.rush == 1)):
        r[f"{name} share"] = m.mean(); r[f"{name} goal rate"] = d.goal[m].mean(); r[f"{name} goals/xG"] = d.goal[m].sum() / d.xg[m].sum()
    rows.append(r)
T = pd.DataFrame(rows)
out = ["# FP-xG drift by season", "", __doc__.strip(), "", "Empty-net shots excluded. xG is out of sample for every season (common.oos_shots).", ""]
for tag in ("tip-in", "snap", "wrist", "rebound", "rush (coded)"):
    out += [f"## {tag}", "", C.md_table(T[["season", "shots", f"{tag} share", f"{tag} goal rate", f"{tag} goals/xG"]], "{:.3f}"), ""]
C.write("xg_drift.md", "\n".join(out))
