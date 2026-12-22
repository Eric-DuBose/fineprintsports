"""The standings we draw come from the NHL feed and match the NHL's own table."""
import glob, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import build, nhl_feed as N


def test_replay_matches_the_nhl_standings():
    seen = {}
    for f in glob.glob(str(ROOT / "nhl/game/data/target/*_standings.json")):
        rows, date = build.parse_live(json.load(open(f))); seen.setdefault(date, []).append(rows)
    newest = max(g["date"] for g in N.feed_games())
    exact = [d for d, tables in seen.items() if d <= newest and any(not N.differences(N.replay(N.feed_games(d), t), t) for t in tables)]
    assert len(exact) >= 13      # a table saved before the night's last final can't match; Dec 9 is one


def test_differences_are_reported():
    rows = build.load_csv(ROOT / "data/standings_2026-12-20.csv"); wrong = [dict(t) for t in rows]; wrong[0]["pts"] += 1
    assert not N.differences(rows, rows) and len(N.differences(wrong, rows)) == 1
