"""The Tonight page never runs off its own bottom edge (Dec 28 2026: four long NBA games were cut off and the post was held)."""
import json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import tonight_page as TP  # noqa: E402

GAMES = json.load(open(ROOT / "nba/data/tonight/nba_2026-12-28.json"))["games"]


def draw(tmp_path, monkeypatch, games):
    monkeypatch.setattr(TP, "saved", lambda lg, day: tmp_path / "saved.json")
    _, f = TP.render(tmp_path / "t.png", "nba", "basketball", "TONIGHT", "Games", "Dec 28, 2026", "Dec 27",
                     [("1", "one"), ("2", "two"), ("3", "three")], games, "foot<br>foot", "right<br>right")
    page = f.read_text()
    return f, page.count('<div class="card'), page.count('<div class="row">')


def test_long_four_game_night_fits(tmp_path, monkeypatch):
    f, cards, rows = draw(tmp_path, monkeypatch, GAMES)
    assert TP.page_end(f, 1500) <= 1500
    assert (cards, rows) == (3, 1)


def test_night_that_fits_keeps_every_card(tmp_path, monkeypatch):
    f, cards, rows = draw(tmp_path, monkeypatch, GAMES[:3])
    assert (cards, rows) == (3, 0)
