"""The NFL recap post carries Eric's four cards, in his order, and falls back to the full page when they are missing."""
import json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "social"))
import post  # noqa: E402
from visual.phone import nfl_recap_cards as NC  # noqa: E402


def test_erics_order():
    assert NC.PICKS == ("score", "matchups", "swing", "grid")


def test_post_carries_the_four_cards(tmp_path):
    names = [f"g_cards_{i}.png" for i in range(1, 5)]
    for n in names:
        (tmp_path / n).write_bytes(b"x")
    cap = {"cards": [{"png": n, "alt": n} for n in names]}
    assert "nfl-recap" in post.REPLY_TEXT
    lead, alt, more, reply = post.with_phone("nfl-recap", None, tmp_path / "full.png", "full", None, post.recap_cards(cap, tmp_path))
    assert [lead.name] + [p.name for p, _ in more] == names and reply == []


def test_missing_card_posts_the_full_page(tmp_path):
    cap = {"cards": [{"png": "nope.png", "alt": "a"}]}
    lead, alt, _, _ = post.with_phone("nfl-recap", None, tmp_path / "full.png", "full", None, post.recap_cards(cap, tmp_path))
    assert lead.name == "full.png" and alt == "full"


def test_failed_build_leaves_no_record(tmp_path):
    record = tmp_path / "g_cards.json"
    record.write_text("[]")
    NC.build({}, tmp_path, "g", record)
    assert not record.exists()


def test_a_tie_names_no_winner():
    """A tied game: both scores, how rare it is, and the biggest play from the side of the team it helped (Eric, Dec 26)."""
    d = dict(win="BAL", lose="PIT", nick={"BAL": "Ravens", "PIT": "Steelers"}, col={"BAL": "#241773", "PIT": "#000000"}, sc={"BAL": 13, "PIT": 13},
             rec={"BAL": "4-9-1", "PIT": "8-5-1"}, week=15, tie="Tied after overtime. The 2nd tie of 2026, and the 5th since 2022.",
             big={"text": "The Steelers converted 4th and 1.", "before": .44, "after": .15})
    key, page, alt = NC.cards(d)[0]
    assert key == "score" and "WEEK 15 · TIE" in page and "2nd tie of 2026" in page
    assert "Steelers’ chance to win" in page and "85%" in page and "from 56% to 85%" in alt and "It finished tied" in alt
    key, page, alt = NC.cards({**d, "tie": "", "sc": {"BAL": 16, "PIT": 13}})[0]
    assert "WEEK 15 FINAL" in page and "Ravens’ chance to win" in page and "tied" not in alt
