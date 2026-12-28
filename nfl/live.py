"""Automatic game-end recaps: find games that just ended, build them, write the copy, queue them to post.
Run by .github/workflows/nfl-live.yml every 10 minutes during NFL game windows.

  python nfl/live.py candidates      prints game ids that kicked off 2h40m-18h ago and have no recap yet
  Rscript nfl/build_pbp.R <ids>      builds those games' play-by-play from the NFL feed -> raw/live_pbp.csv
  python nfl/live.py next-post       prints "<game_id> <gameday>" for the oldest built recap not yet posted
  python nfl/live.py publish         merges it into the season file, drafts each recap, has Claude write the
                                     copy, re-renders, checks the graphic, and marks it status "auto" (or "held: <why>")
"""
import datetime as dt, json, pathlib, subprocess, sys, re
from zoneinfo import ZoneInfo
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent
RAW = ROOT / "raw"
GFX = ROOT.parent / "graphics/nfl"
ET = ZoneInfo("America/New_York")
AUTO_FROM_WEEK = 14  # Eric (Dec 7 2026): fully automatic from Week 14; earlier weeks were reviewed by hand
# Pre-Week-14 games the live pipeline also builds and posts automatically.
# Dec 7 2026: Eric asked for Cowboys at Seahawks (Monday night, Week 13) within 15-30 min of the final and
# approved auto-posting it in chat.
EXTRA_GAMES = {"2026_13_DAL_SEA"}
sys.path.insert(0, str(ROOT))
import refresh  # noqa: E402


def games_csv():
    import tempfile, shutil
    if not refresh.get("https://github.com/nflverse/nfldata/raw/master/data/games.csv", RAW / "games.csv"):
        tmp = pathlib.Path(tempfile.mkdtemp())
        subprocess.run(["git", "clone", "-q", "--depth", "1", "https://github.com/nflverse/nfldata.git", str(tmp / "nd")], check=True)
        shutil.copy(tmp / "nd/data/games.csv", RAW / "games.csv")
    return pd.read_csv(RAW / "games.csv")


def candidates():
    g = games_csv()
    g = g[(g.season == refresh.SEASON) & ((g.week >= AUTO_FROM_WEEK) | g.game_id.isin(EXTRA_GAMES))].copy()
    now = dt.datetime.now(ET)
    ko = [dt.datetime.fromisoformat(f"{d} {t}").replace(tzinfo=ET) for d, t in zip(g.gameday, g.gametime)]
    g["since"] = [(now - k).total_seconds() / 3600 for k in ko]
    due = g[(g.since >= 2.67) & (g.since <= 18)]
    ids = [r.game_id for r in due.itertuples() if not (GFX / r.gameday / f"{r.game_id}.json").exists()]
    print(" ".join(ids))


def run(cmd):
    r = subprocess.run(cmd, cwd=ROOT.parent, capture_output=True, text=True)
    print(r.stdout[-1500:], r.stderr[-1500:], sep="\n")
    return r


def publish():
    live_f = RAW / "live_pbp.csv"
    if not live_f.exists():
        print("no live games built"); return
    live = pd.read_csv(live_f, low_memory=False)
    ids = sorted(live.game_id.unique())
    refresh.download()  # latest nightly release + rosters + games.csv
    season_f = RAW / f"pbp_{refresh.SEASON}.csv.gz"
    p = pd.read_csv(season_f, low_memory=False)
    p = pd.concat([p[~p.game_id.isin(ids)], live.reindex(columns=p.columns)], ignore_index=True)
    p.to_csv(season_f, index=False, compression="gzip")
    g = pd.read_csv(RAW / "games.csv")
    for gid in ids:  # games.csv scores can lag the feed: take the final score from the play-by-play
        last = live[live.game_id == gid].sort_values("play_id").iloc[-1]
        i = g.index[g.game_id == gid]
        hs, as_ = int(last.total_home_score), int(last.total_away_score)
        g.loc[i, ["home_score", "away_score", "result", "total"]] = [hs, as_, hs - as_, hs + as_]
    g.to_csv(RAW / "games.csv", index=False)
    g = g.set_index("game_id")

    ready = []
    for gid in ids:
        day = g.loc[gid, "gameday"]
        r = run([sys.executable, "nfl/run.py", "--game", gid, "--no-download", "--force"])
        if r.returncode:   # nothing was drafted, so nothing can post; the next run tries again (e.g. once the line is in)
            why = [x.split("HELD, ", 1)[1] for x in (r.stdout or "").splitlines() if x.startswith(f"{gid}: HELD, ")]
            if why:
                print(f"{gid}: HELD, {why[-1]}"); print(f"::error title=NFL recap held {gid}::{why[-1]}")
            else:
                print(f"{gid}: draft failed")
            continue
        if run([sys.executable, "nfl/write_story.py", gid]).returncode == 0:
            r = run([sys.executable, "nfl/run.py", "--game", gid, "--no-download", "--force"])
        else:
            print(f"{gid}: no Claude copy, posting with the automatic copy")
        cap_f = GFX / day / f"{gid}.json"
        if not cap_f.exists():
            print(f"{gid}: no caption file"); continue
        cap = json.loads(cap_f.read_text())
        png = GFX / day / cap["png"]
        ov = re.findall(r"overlap px: (-?[\d.]+)", r.stdout or "")
        checks = {
            "graphic exists": png.exists() and png.stat().st_size > 200_000,
            "fits on the page": not ov or float(ov[-1]) <= -6,
            "caption fits X": len(cap["text"]) + cap["text"].count("⬇") <= 280,
            "final score in caption": str(int(g.loc[gid, "home_score"])) in cap["text"] and str(int(g.loc[gid, "away_score"])) in cap["text"],
        }
        qcr = json.loads((RAW / f"facts/{gid}.json").read_text()).get("qc", {"pass": False, "fails": ["no QC result"]})
        checks["model QC (" + "; ".join(qcr["fails"])[:200] + ")" if qcr["fails"] else "model QC"] = qcr["pass"]
        for f_ in qcr["fails"]: print(f"::error title=NFL model QC {gid}::{f_}")
        bad = [k for k, ok in checks.items() if not ok]
        cap["status"] = "held: " + ", ".join(bad) if bad else "auto"
        cap_f.write_text(json.dumps(cap, indent=1, ensure_ascii=False) + "\n")
        if bad:
            print(f"{gid}: HELD, failed checks: {', '.join(bad)}"); continue
        ready.append(f"{gid} {day}")
    print("ready:", *ready, sep="\n  ") if ready else print("nothing ready")


def next_post():
    """The oldest auto-built recap not yet posted (one per run, so a busy window posts ~10 minutes apart)."""
    sys.path.insert(0, str(ROOT.parent / "social"))
    from fresh import finished, pick
    import held
    due = []
    for c in sorted(GFX.glob("*/*.json")):
        cap = json.loads(c.read_text())
        mk = ROOT.parent / f"graphics/posted/nfl-{c.stem}.json"
        try:
            done = json.loads(mk.read_text()) if mk.exists() else {}
        except json.JSONDecodeError:
            done = {}
        if cap.get("status") != "auto" or finished(done, c.parent.name):
            continue   # a recap missing one platform stays due (X only while it's current): post.py fills the missing one
        if dt.date.fromisoformat(c.parent.name) < dt.date.today() - dt.timedelta(days=3):
            continue
        if held.blocked(f"nfl-{c.stem}", c.parent / str(cap.get("png"))):   # held for its graphic: let the next game go
            continue
        due.append((bool(done), c.parent.name, c.stem))  # never-posted first; pick() also gives the others turns
    print("{2} {1}".format(*pick(due)) if due else "")


if __name__ == "__main__":
    {"candidates": candidates, "publish": publish, "next-post": next_post}[sys.argv[1]]()
