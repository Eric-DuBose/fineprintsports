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
