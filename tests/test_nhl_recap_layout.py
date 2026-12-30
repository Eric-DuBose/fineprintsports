"""Golden Knights at Blackhawks, Dec 29 2026: a long name in the goals table pushed the full page past its margin and held the post,
and "Golden Knights shots" was cut off on the rink card."""
import math, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parents[1]
RECAP, LIVE = (ROOT / "nhl/game/recap.py").read_text(), (ROOT / "nhl/game/live.py").read_text()


def label(k, fs, away, home):
    """What follows each team's name on the rink, from the two lines in rink4() run as written, and the room there is."""
    assert "blue = 75 * k" in RECAP
    src = re.search(r"^    room_ = .*\n    shots_ = .*$", RECAP, re.M)[0]
    env = dict(math=math, blue=75 * k, k=k, fs=fs, AN=away, HN=home)
    exec(re.sub(r"^    ", "", src, flags=re.M), env)
    return env["shots_"], env["room_"]


def test_team_names_fit_the_rink_card():
    names = ["Golden Knights", "Blue Jackets", "Maple Leafs", "Hurricanes", "Blackhawks", "Red Wings", "Kings", "Wild"]
    for away in names:
        for home in names:
            word, room = label(2.44, 17, away, home)
            assert .53 * 17 * len(max(away, home, key=len) + word) <= room


def test_short_names_and_the_full_page_keep_the_word():
    assert label(2.44, 17, "Kings", "Wild")[0] == " shots"
    assert label(3.5, 15, "Golden Knights", "Blackhawks")[0] == " shots"


def test_goals_table_shrinks_to_its_panel():
    assert 'querySelector(".sw4")' in RECAP and "t.offsetWidth>p.clientWidth" in RECAP


def test_a_flaw_on_the_full_page_alone_does_not_hold_the_cards():
    names = re.search(r"^PAGE_LAYOUT = \((.+?)\)", LIVE, re.M)[1]
    for n in re.findall(r'"([^"]+)"', names): assert f'"{n}":' in LIVE      # still checked, and reported
    assert "for k in PAGE_LAYOUT if cards else ():" in LIVE                  # no cards: it still holds


def test_power_play_share_uses_the_count_printed_beside_it():
    """Flyers at Kraken, Dec 29 2026: "2 for 4" sat beside 33% of 3 goals, because the share left out a power-play goal into an empty net."""
    src = re.search(r'            got, of = .*\n', RECAP)[0].strip()
    env = dict(k="ppg", t=55, F={"ppg": {55: 2, 4: 0}, "goals": [{"team": 55}, {"team": 55}, {"team": 4}, {"team": 55}]}, v=None)
    exec(src, env)
    assert (env["got"], env["of"]) == (2, 3)
