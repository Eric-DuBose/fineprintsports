"""Every possible matchup must print in two colors a reader can tell apart, and both must read on paper."""
import itertools, pathlib, sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "nba"), str(ROOT / "nfl")]
import build, inks, team_colors as C, teams   # noqa: E402

NFL = sorted(set(inks.TC.index) - {"ARZ", "BLT", "CLV", "HST", "LAR", "OAK", "SD", "STL"})   # old codes for current teams
LEAGUES = {"nhl": (build.team_inks, sorted(build.COLORS)), "nba": (teams.team_inks, sorted(teams.COLORS)), "nfl": (inks.game_inks, NFL)}


@pytest.fixture(autouse=True)
def on_paper(monkeypatch):
    monkeypatch.setattr(build, "PANEL_BG", C.PAPER)


@pytest.mark.parametrize("league", LEAGUES)
def test_no_matchup_clashes(league):
    f, ts = LEAGUES[league]
    assert len(ts) in (30, 32)
    bad = []
    for a, h in itertools.permutations(ts, 2):
        ca, ch = f(a, h)
        if C.clash(ca, ch) or min(C.contrast(ca), C.contrast(ch)) < 4.4:
            bad.append((a, h, ca, ch, round(C.diff(ca, ch))))
    assert not bad


def test_known_lookalikes_are_flagged():
    assert C.clash("#003E7E", "#002868")   # Maple Leafs, Lightning
    assert C.clash("#B72B35", "#6F263D")   # Hurricanes, Avalanche
    assert C.clash("#111111", "#041E42")   # Kings, Panthers


def test_teams_keep_their_usual_colors_when_they_can():
    assert build.team_inks("DAL", "DET") == (build.team_ink("DAL"), build.team_ink("DET"))
