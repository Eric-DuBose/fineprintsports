"""The morning check's totals by sport: date-named and scheduled posts used to be counted as NHL (Dec 29 2026)."""
import ast, pathlib, re

import pytest

SRC = (pathlib.Path(__file__).resolve().parents[1] / "scripts/content_check.py").read_text()
ns = {"re": re}   # the script runs on import, so only the function is loaded
exec(compile(ast.Module([f for f in ast.parse(SRC).body if isinstance(f, ast.FunctionDef) and f.name == "sport"], []), "content_check", "exec"), ns)


@pytest.mark.parametrize("name, want", [
    ("2026-12-29-standings", "NHL"), ("2026-12-29-tonight", "NHL"), ("2026-12-25-nhl-special", "NHL"), ("nhl-game-2026020626", "NHL"),
    ("nhl-preview-2026020636", "NHL"), ("scheduled-nhl-hiller-2026-12-27", "NHL"), ("scheduled-substack-nhl-xmas-1-atlantic", "NHL"),
    ("2026-12-29-nba-standings", "NBA"), ("2026-12-29-nba-tonight", "NBA"), ("nba-401910207", "NBA"), ("scheduled-nba-davis-trade", "NBA"),
    ("2026-12-29-nfl-standings", "NFL"), ("2026-12-23-nfl-schedule", "NFL"), ("2026-12-24-nfl-odds", "NFL"), ("nfl-2026_16_scorecard", "NFL"),
    ("nfl-2026_16_NYG_DET", "NFL"), ("scheduled-playoff-race", "NFL"), ("promo-nfl-wk16-no1-pick", "NFL"),
    ("promo-packers-playoff-path-2026-12-25", "Other")])
def test_sport(name, want):
    assert ns["sport"](name) == want
