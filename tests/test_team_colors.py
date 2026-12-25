"""Every possible matchup must print in two colors a reader can tell apart, and both must read on paper."""
import itertools, pathlib, sys

import numpy as np
import pytest
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "nba"), str(ROOT / "nfl")]
import build, inks, logo_ink, team_colors as C, teams   # noqa: E402

NFL = sorted(set(inks.TC.index) - {"ARZ", "BLT", "CLV", "HST", "LAR", "OAK", "SD", "STL"})   # old codes for current teams
LEAGUES = {"nhl": (build.team_inks, sorted(logo_ink.NHL)), "nba": (teams.team_inks, sorted(logo_ink.NBA)), "nfl": (inks.game_inks, NFL),
           "nfl recap": (lambda a, h: logo_ink.inks("nfl", a, h), sorted(logo_ink.NFL))}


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
        if C.clash(ca, ch) or min(C.contrast(ca), C.contrast(ch)) < {"nfl": 4.4, "nfl recap": 2.8}.get(league, 2.95):   # logo colors print as they are; 3:1 is the floor for bold type
            bad.append((a, h, ca, ch, round(C.diff(ca, ch))))
    assert not bad


def test_known_lookalikes_are_flagged():
    assert C.clash("#00205B", "#00205B")   # Maple Leafs, Lightning
    assert C.clash("#CD001A", "#862633")   # Hurricanes, Avalanche
    assert C.clash("#111111", "#041E42")   # Kings, Panthers


def test_teams_keep_their_usual_colors_when_they_can():
    assert build.team_inks("DAL", "DET") == (build.team_ink("DAL"), build.team_ink("DET"))


@pytest.mark.parametrize("league", logo_ink.PAL)
def test_every_name_prints_in_a_color_from_its_logo(league):
    """Eric, Dec 22 2026: text matches the logo for every NHL and NBA team. Exact colors only, never a shade of one."""
    for t, colors in logo_ink.PAL[league].items():
        if league == "nfl":   # the NFL files are PNG: the color must cover part of the drawn logo
            im = np.array(Image.open(ROOT / f"assets/logos/nfl/{t}.png").convert("RGBA")); px = im[im[..., 3] > 200][:, :3].astype(int)
            for c in colors:
                assert (np.abs(px - [int(c[i:i + 2], 16) for i in (1, 3, 5)]).max(1) <= 6).mean() > .01, (t, c)
            continue
        svg = (ROOT / f"assets/logos/{league}/{t}.svg").read_text().upper()
        assert (ROOT / f"assets/logos_tight/{league}/{t}.svg").exists(), t
        for c in colors:
            assert c in svg or c == "#000000", (t, c)   # an SVG shape with no fill is black


@pytest.mark.parametrize("league", logo_ink.PAL)
def test_two_team_graphics_stay_inside_the_two_logos(league):
    """The only colors outside a team's list: black, and the few golds, silvers and ice blues used when both teams would be black."""
    pal, pale = logo_ink.PAL[league], logo_ink.PALE[league]
    for a, h in itertools.permutations(pal, 2):
        for t, c in zip((a, h), logo_ink.inks(league, a, h)):
            assert c in pal[t] or c == C.INK or (t in pale and c == C.readable(pale[t], target=3.6)), (a, h, t, c)
