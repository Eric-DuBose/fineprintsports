"""The Wednesday NFL schedule phone cards (visual/phone/nfl_week.py): Eric's picks, in his order (Dec 22 2026)."""
import copy, json, pathlib, sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "nfl"), str(ROOT)]
from visual.phone import nfl_week as NW   # noqa: E402

D = json.loads((ROOT / "tests/fixtures/nfl_schedule_cards.json").read_text()); WK = D["facts"]["week"]


@pytest.fixture
def cards(): return copy.deepcopy(D["cards"])


def test_erics_order(cards):
    pages = [p for p, _ in NW.cards(WK, cards)]
    assert ["Game of the Week" in pages[0], "part 1" in pages[1].lower(), "part 2" in pages[2].lower(), "Who needs it most" in pages[3]] == [True] * 4
    assert len(pages) == 4   # a post holds four images


def test_every_game_is_on_a_card_once_with_the_saved_numbers(cards):
    alts = " ".join(a for _, a in NW.cards(WK, cards)[1:3])
    for g in cards["games"]:
        assert alts.count(f'{NW.N[g["away"]]} at {NW.N[g["home"]]}: {NW.N[g["pick"]]} {g["p"] * 100:.1f}%, {g["score"][0]}-{g["score"][1]}') == 1


def test_betting_line_carries_the_legal_line(cards):
    assert all(NW.LEGAL in p for p, _ in NW.cards(WK, cards)[:3])


def test_quiet_week_and_missing_data(cards):
    cards["need"] = cards["need"][:2]; cards["gotw"]["stats"] = None; cards["gotw"]["market"] = None
    c = NW.cards(WK, cards)
    assert len(c) == 3 and "Market" not in c[0][0] and "NFL rank" not in c[0][0]


def test_short_week_fits_one_slate_card(cards):
    cards["games"] = cards["games"][:8]
    assert len(NW.cards(WK, cards)) == 3 and "part 1 of 1" not in NW.cards(WK, cards)[1][0].lower()


def test_need_is_sorted_by_what_the_game_is_worth(cards):
    d = [r["win"] - r["loss"] for r in cards["need"]]
    assert d == sorted(d, reverse=True) and min(d) >= .02 and all(r["loss"] <= r["now"] <= r["win"] for r in cards["need"])
