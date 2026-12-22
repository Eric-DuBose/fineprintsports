"""The record under each team must include the game just played, even when the NHL standings feed is late."""
import ast, json, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = (ROOT / "nhl/game/recap.py").read_text()
FN = "".join(ast.get_source_segment(SRC, n) + "\n\n" for n in ast.parse(SRC).body if isinstance(n, ast.FunctionDef) and n.name in ("_records", "record", "points"))


def after(gid, date, a, h, sa, sh, outcome):
    env = dict(json=json, HERE=ROOT / "nhl/game", ROOT=ROOT, GAME_ID=gid, A=a, H=h,
               F=dict(date=date, outcome=outcome, A=dict(score=sa), H=dict(score=sh)))
    exec(FN, env)
    return env["record"](a), env["points"](a), env["record"](h), env["points"](h)


def test_late_feed_still_counts_the_game():   # the feed still showed 34 and 38 games played
    assert after(2026020587, "2026-12-21", "CBJ", "PHI", 4, 3, "OT") == ("17-17-1", 35, "15-17-7", 37)


def test_feed_on_time():
    assert after(2026020585, "2026-12-21", "WSH", "TOR", 3, 0, "REG") == ("19-15-0", 38, "12-20-6", 30)


def test_late_feed_regulation():
    w = after(2026020571, "2026-12-19", "STL", "WSH", 5, 2, "REG")
    assert w == ("19-14-4", 42, "18-15-0", 36)
