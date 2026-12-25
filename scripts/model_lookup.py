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


def nba_rows(R_end=None):
    """NBA Tonight cards Dec 13 on: availability_shadow.csv logs the version that posted ("posted") and both numbers."""
    S = pd.read_csv(ROOT / "nba/data/availability_shadow.csv")
    G = pd.read_csv(ROOT / "nba/data/games.csv")
    G["d"] = (pd.to_datetime(G.date) - pd.Timedelta(hours=5)).dt.strftime("%Y-%m-%d"); G = G[G.home_score.notna()]   # start times are UTC; slate date is Eastern
    fix = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}   # ESPN abbreviations to ours
    S["away"], S["home"] = S.away.replace({"WSH": "WAS"}), S.home.replace({"WSH": "WAS"})
    G["away"], G["home"] = G.away.replace(fix), G.home.replace(fix)
    res = {(r.d, r.away, r.home): f"{r.away} {int(r.away_score)}, {r.home} {int(r.home_score)}" for r in G.itertuples()}
    out = []
    for r in S.itertuples():
        p = r.p_v3 if r.posted == "v3" else r.p_v2
        out.append(dict(date=r.date, game=f"{r.away}@{r.home}", version=r.posted, p_home=round(float(p), 3),
                        shown=f"{round(100 * float(p))}% home", result=res.get((r.date, r.away, r.home), ""),
                        links=nba_links(r.date), basis="availability log (posted path)"))
    return out


def nba_links(date):
    f = ROOT / f"graphics/posted/{date}-nba-tonight.json"
    if not f.exists(): return {}
    d = json.load(open(f)); return {k: d.get(k) for k in ("x", "bluesky", "updated_at")}


def nfl_links(date):
    f = ROOT / f"graphics/posted/{date}-nfl-schedule.json"
    if not f.exists(): return {}
    d = json.load(open(f)); return {k: d.get(k) for k in ("x", "bluesky", "updated_at")}


def nfl_rows():
    """NFL Wednesday preview picks that were posted (Weeks 14 to 16), frozen in the pick ledger; results from nflverse
    (data/history is NHL; fetched at build time into /tmp, not committed)."""
    import urllib.request
    f = pathlib.Path("/tmp/nflverse_games.csv")
    if not f.exists():
        urllib.request.urlretrieve("https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv", f)
    G = pd.read_csv(f).set_index("game_id")
    out = []
    for r in csv.DictReader(open(ROOT / "nfl/data/pick_ledger_2026.csv")):
        if not r["posted"]: continue
        wk = int(r["week"]); ver = "v1.4" if wk == 14 else "v1.5"
        g = G.loc[r["game_id"]] if r["game_id"] in G.index else None
        res = ""
        if g is not None and pd.notna(g.home_score):
            res = f"{g.away_team} {int(g.away_score)}, {g.home_team} {int(g.home_score)}"
        out.append(dict(date=r["posted"], week=wk, game=f'{r["away"]}@{r["home"]}', version=ver, pick=r["pick"],
                        win_pct=r["win_pct"] or None, our_line=r["our_line"], result=res,
                        links=nfl_links(r["posted"]),
                        basis="frozen pick ledger", model_note=r["model"]))
    return out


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
    json.dump(dict(versions=versions(), games=out_rows, previews=out_prev, nba=nba_rows(), nfl=nfl_rows(),
                   gaps=["No model win chance was posted before Dec 8. This file covers Tonight cards and previews through Dec 22.",
                         "Dec 8 and 9 cards are v1.0. v1.1 was live only from Dec 9 14:03 ET to 15:01 ET (no card rendered then); whether a recap used it is unknown.",
                         "Recaps: the puck-drop chance on a recap swing chart comes from the older pregame.py (v2), not v3.1, so it can differ from that day's card. Recaps before Dec 9 15:01 ET used v1.",
                         "NBA: Tonight card win chances are logged from Dec 13 (availability log, posted path v3). Cards Dec 7 to 12 were not logged and are not in this file; version by time is v1 before Dec 9 3:01 PM ET and v2 after.",
                         "NFL: only the Wednesday preview picks that were posted (Weeks 14 to 16, frozen pick ledger) are covered. Weeks 1 to 13 in the ledger are a backtest and were never posted. NFL recap Deserve-to-win percentages are not in this file: Week 15 and earlier carry v2.1 numbers, Week 16 on carry v3.0 (nfl/data/deserve_posted_2026.json).",
                         "Preview rows use the pick printed on the post (the preview file), which matches that day's card number.",
                         "Dec 8 to 10 numbers were read off the posted graphics, not from a log.",
                         "Dec 11 ledger rows are v3 by time; ledger rows were labeled just v3 until Dec 24 and are re-derived here."]),
              open(out, "w"), indent=1)
    print(len(out_rows), "games ->", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "model_lookup.json")
