"""A held recap never keeps the ones behind it waiting, in any sport (Flyers at Kraken, Dec 30 2026: two runs picked the held game again)."""
import datetime as dt, importlib.util, json, pathlib, sys
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "social"))
import fresh, held  # noqa: E402


@pytest.mark.parametrize("src, label", [("nhl/game/live.py", "nhl-game-{}"), ("nfl/live.py", "nfl-{}"), ("nba/live.py", "nba-{}")])
def test_the_next_game_goes_when_one_is_held_for_its_cards(src, label, tmp_path, monkeypatch, capsys):
    monkeypatch.syspath_prepend(str((ROOT / src).parent))
    spec = importlib.util.spec_from_file_location("live_" + src.split("/")[0], ROOT / src); live = importlib.util.module_from_spec(spec); spec.loader.exec_module(live)
    day = tmp_path / "gfx" / dt.date.today().isoformat(); day.mkdir(parents=True)
    for g in ("test1", "test2"):
        for n in ("page", "card1", "card2"): (day / f"{g}_{n}.png").write_bytes(f"{g}{n}".encode())
        (day / f"{g}.json").write_text(json.dumps({"status": "auto", "png": f"{g}_page.png", "cards": [{"png": f"{g}_card1.png"}, {"png": f"{g}_card2.png"}]}))
    monkeypatch.setattr(live, "GFX", tmp_path / "gfx"); monkeypatch.setattr(held, "DIR", tmp_path / "held")
    monkeypatch.setitem(sys.modules, "held", held); monkeypatch.setitem(sys.modules, "fresh", fresh)
    monkeypatch.setattr(fresh, "pick", min)      # pick() takes turns by the clock; here always the first in the queue
    cap = json.loads((day / "test1.json").read_text())
    live.next_post(); assert "test1" in capsys.readouterr().out
    held.hold(label.format("test1"), held.shown(cap, day), ["a wrong number"]); capsys.readouterr()
    live.next_post(); assert "test2" in capsys.readouterr().out


def test_a_redrawn_nhl_page_is_described_with_its_own_numbers(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "nhl/game"))
    spec = importlib.util.spec_from_file_location("nhl_live", ROOT / "nhl/game/live.py"); live = importlib.util.module_from_spec(spec); spec.loader.exec_module(live)
    f = json.loads((ROOT / "graphics/nhl/recaps/2026-12-29/2026020635.json").read_text())["facts"]; alt = live.page_alt(f)
    assert "Philadelphia 52%" in alt and "Seattle 48%" in alt and "P. Grubauer 24 of 25" in alt and "100%" not in alt and len(alt) < 1000
