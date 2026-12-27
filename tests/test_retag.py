"""A caption the Copy Editor rewrote carries the hashtags of exactly the teams it names."""
import pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from captions import TEAM_TAGS, NICKNAMES, retag, xlen  # noqa: E402

FOOT = "Today's Fine Print ⬇️\n#FinePrintSports #NHL"


def test_drops_unnamed_and_adds_named_in_order():
    text = f"NHL standings through Dec 17\n\nThe Capitals would pass Montreal.\n\n{FOOT} #LetsGoFlyers #LetsGoPens"
    assert retag(text).endswith("#NHL #ALLCAPS #GoHabsGo")


def test_wild_card_is_not_minnesota():
    assert "#MNWild" not in retag(f"Wild card race: Boston leads.\n\n{FOOT}")
    assert "#MNWild" in retag(f"The Wild lead.\n\n{FOOT}")


def test_never_goes_over_the_limit():
    text = f"{'x' * 160} Boston Buffalo Calgary Carolina Chicago Colorado.\n\n{FOOT}"
    assert xlen(retag(text)) <= 280


def test_every_team_but_the_two_new_york_ones_has_a_nickname():
    assert set(TEAM_TAGS) - set(NICKNAMES) == {"Islanders", "Rangers"}
