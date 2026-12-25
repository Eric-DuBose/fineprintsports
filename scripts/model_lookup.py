#!/usr/bin/env python3
"""Post -> model version lookup for Eric (Dec 24 2026). Builds one JSON file: every NHL win chance we posted, the exact model
version behind it, the result, and the link to the post. Marks anything it cannot establish as unknown.

    python3 scripts/model_lookup.py OUT.json

Rules: a graphic uses the version in force when it was RENDERED (ledger logged_utc, or the daily-graphics commit time),
never when it was posted. Nothing is rerun: numbers come from the ledger (Dec 11 on) or were read off the posted graphic
(data/models/nhl_pregame_pre_ledger.csv, Dec 8 to 10). Dates before Dec 8 had no model win chance on the card.
Output holds the version history and per-post lookup; keep it out of the public repo (write it to project files)."""
import csv, json, pathlib, subprocess, sys
import pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import model_watch as MW
ROOT = pathlib.Path(__file__).resolve().parents[1]


def versions():
    return [v for v in json.load(open(ROOT / "data/models/model_versions.json"))["versions"]
            if v["sport"] == "nhl" and v["model"] == "pregame"]


def version_at(ts_utc):
    """Version in force at an instant. None before the first win chance was posted."""
    cur = None
    for v in versions():
        if v["effective_utc"] <= ts_utc: cur = v["version"]
    return cur


def render_time(date):
    """UTC time the Tonight graphic for this date was last rendered (git commit of the png)."""
    out = subprocess.run(["git", "log", "-1", "--format=%cd", "--date=iso-strict-local", "--", f"graphics/tonight/tonight_{date}.png"],
                         cwd=ROOT, capture_output=True, text=True, env={"TZ": "UTC", "PATH": "/usr/bin:/bin"}).stdout.strip()
    return pd.Timestamp(out).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ") if out else None


def post_links(date):
    f = ROOT / f"graphics/posted/{date}-tonight.json"
    if not f.exists(): return {}
    d = json.load(open(f)); return {k: d.get(k) for k in ("x", "bluesky", "updated_at")}


def main(out):
    out_prev = []
    R = MW.results().rename(columns={"final": "result"})
    rows = []
    for r in csv.DictReader(open(ROOT / "data/models/nhl_pregame_pre_ledger.csv")):
        away, home = r["game"].split("@"); p = float(r["winner_pct"]) / 100
        rows.append(dict(date=r["date"], game=r["game"], version=r["model"], p_home=round(p if r["winner"] == home else 1 - p, 3),
                         shown=f'{r["winner"]} {r["winner_pct"]}%', basis="read from the posted graphic", rendered_utc=render_time(r["date"])))
    for r in csv.DictReader(open(ROOT / "data/models/nhl_pregame_ledger.csv")):
        v = r["model"] if r["model"] not in ("v3", "none") else version_at(r["logged_utc"])
        p = float(r["p_home"]) if r["p_home"] else None
        rows.append(dict(date=r["date"], game=r["game"], version=v or "unknown", p_home=p,
                         shown="" if p is None else f'{round(100 * p)}% home', basis="ledger (logged at render)",
                         rendered_utc=r["logged_utc"], starters=r["starters"]))
    for f in sorted((ROOT / "graphics/nhl/previews").glob("*/[0-9]*.json")):
        if len(f.stem) != 10: continue   # per-game files only (game ids); skips the date summary
        d = json.load(open(f)); pick = d.get("facts", {}).get("pick", "")
        if not pick or not d.get("built_utc"): continue
        out_prev.append(dict(date=d["date"], game=d["game"].replace(" at ", "@") if "@" not in d["game"] else d["game"], version=version_at(d["built_utc"]) or "unknown",
                             shown=pick, built_utc=d["built_utc"], game_id=d["game_id"], basis="preview file (pick shown on the post)"))
    D = pd.DataFrame(rows).merge(R[["date", "game", "hw", "result"]], on=["date", "game"], how="left")
    D["hw"] = D.hw.where(D.hw.notna(), None)
    D["links"] = D.date.map(lambda d: post_links(d))
    D["result"] = D.result.fillna("")
    out_rows = json.loads(D.sort_values(["date", "game"]).to_json(orient="records"))
    res = {(r.date, r.game): r.result for r in R.itertuples()}
    for q in out_prev: q["result"] = res.get((q["date"], q["game"]), "")
    json.dump(dict(versions=versions(), games=out_rows, previews=out_prev,
                   gaps=["No model win chance was posted before Dec 8. This file covers Tonight cards and previews through Dec 22.",
                         "Dec 8 and 9 cards are v1.0. v1.1 was live only from Dec 9 14:03 ET to 15:01 ET (no card rendered then); whether a recap used it is unknown.",
                         "Recaps: the puck-drop chance on a recap swing chart comes from the older pregame.py (v2), not v3.1, so it can differ from that day's card. Recaps before Dec 9 15:01 ET used v1.",
                         "Preview rows: 7 previews have no ledger row; their number is the pick shown on the post.",
                         "Dec 8 to 10 numbers were read off the posted graphics, not from a log.",
                         "Dec 11 ledger rows are v3 by time; ledger rows were labeled just v3 until Dec 24 and are re-derived here."]),
              open(out, "w"), indent=1)
    print(len(out_rows), "games ->", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "model_lookup.json")
