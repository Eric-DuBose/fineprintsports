"""Leaguewide posts: the league tag plus every team of note that fits (Eric, Dec 27 2026)."""
import pathlib, sys
import pytest

pytest.importorskip("requests")
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "social"))
from post import add_league_tags as add   # noqa: E402

TAGS = ["NFL", "DawgPound", "ForeverNE", "HereWeGo", "RuleTheJungle", "BroncosCountry"]


def test_adds_the_league_and_teams_once():
    out = add("The Browns trail 20-6 in Baltimore.\n\n#DawgPound", TAGS)
    assert out == "The Browns trail 20-6 in Baltimore.\n\n#DawgPound #NFL #ForeverNE #HereWeGo #RuleTheJungle #BroncosCountry"
    assert add(out, TAGS) == out


def test_never_over_the_limit_and_keeps_the_words():
    t = "x" * 240 + ".\n\n#FinePrintSports"
    out = add(t, TAGS)
    assert out.startswith(t) and "#NFL" in out and len(out) <= 280
    full = "x" * 278 + "."
    assert add(full, TAGS) == full


def test_caption_with_no_tags():
    assert add("Bills lead the AFC.", ["NFL", "BillsMafia"]) == "Bills lead the AFC.\n\n#NFL #BillsMafia"
