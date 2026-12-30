"""Golden Knights at Blackhawks, Dec 29 2026: a long name in the goals table pushed the full page past its margin and held the post,
and "Golden Knights shots" was cut off on the rink card."""
import math, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parents[1]
RECAP, LIVE = (ROOT / "nhl/game/recap.py").read_text(), (ROOT / "nhl/game/live.py").read_text()


def label_size(k, fs, away, home):
    """The two lines in rink4() that size the team labels, run as written."""
    assert "blue = 75 * k" in RECAP
    src = re.search(r"^    room_ = .*\n    fs = .*$", RECAP, re.M)[0]
    env = dict(math=math, blue=75 * k, k=k, fs=fs, AN=away, HN=home)
    exec(re.sub(r"^    ", "", src, flags=re.M), env)
    return env["fs"], env["room_"]


def test_long_team_names_fit_the_rink_card():
    for away, home in (("Golden Knights", "Blackhawks"), ("Kings", "Golden Knights"), ("Maple Leafs", "Blue Jackets")):
        fs, room = label_size(2.44, 17, away, home)
        assert 11 <= fs <= 17 and .53 * fs * (len(max(away, home, key=len)) + 6) <= room + .1


def test_short_names_and_the_full_page_keep_their_size():
    assert label_size(2.44, 17, "Kings", "Wild")[0] == 17
    assert label_size(3.5, 15, "Golden Knights", "Blackhawks")[0] == 15


def test_goals_table_shrinks_to_its_panel():
    assert 'querySelector(".sw4")' in RECAP and "t.offsetWidth>p.clientWidth" in RECAP


def test_a_flaw_on_the_full_page_alone_does_not_hold_the_cards():
    names = re.search(r"^PAGE_LAYOUT = \((.+?)\)", LIVE, re.M)[1]
    for n in re.findall(r'"([^"]+)"', names): assert f'"{n}":' in LIVE      # still checked, and reported
    assert "for k in PAGE_LAYOUT if cards else ():" in LIVE                  # no cards: it still holds
