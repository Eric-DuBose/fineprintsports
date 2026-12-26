"""NHL re-sign cost: the signings file, the cap path, and what the card prints."""
import json, pathlib, sys

import pandas as pd
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "nhl/players"), str(ROOT / "nhl/contracts")]
pytest.importorskip("sklearn")
import card, resign  # noqa: E402

S = pd.read_csv(ROOT / "nhl/contracts/signings.csv")


def test_signings_are_clean():
    assert not S.duplicated(["player_id", "summer"]).any() and (S.signed <= S.start.astype(str) + "-10-31").all() and S.years.between(1, 8).all() and S.aav.between(.8, 21).all()
    assert (S.start - S.summer).isin([0, 1]).all()
    bios = pd.read_csv(ROOT / "nhl/players/data/bios.csv")
    assert S.player_id.isin(bios.dropna(subset=["birth_date"]).player_id).all()


def test_cap_path():
    assert resign.ceiling(2027, resign.NOW) == 113.5
    assert resign.ceiling(2030, resign.NOW) == pytest.approx(127.5 * 1.05 ** 2)
    for summer, path in resign.KNOWN.items(): assert 2028 not in path, "the 2028-29 figure came out after these deals were signed"


def test_ranges_hold_the_estimate():
    for r in json.loads((ROOT / "nhl/contracts/range.json").read_text()).values(): assert r["lo"] < 1 < r["hi"]


def test_contract_table_shows_a_signed_next_deal():
    d = dict(start=2027, years=8, aav=20.4, end=2035, share=.18, cap=113.5, age=36, ufa=True)
    m = dict(aav=15.6, lo=12.1, hi=22.7, years=7, share=.138, cap=113.5, start=2027, age=28.7, ufa=True, ufa_end=True, held=14, tested=31, deals=440)
    now = dict(d, start=2021, years=6, aav=9.0, end=2027, age=28)
    t = card.deal(dict(contract=dict(cap_now=104.0, now=now, next=d, model=m)))
    assert "$20.4M" in t and "last one" in t and "$12.1M to $22.7M" in t and "UFA at 28" in t
    assert "table" not in card.deal(dict(contract=dict(cap_now=104.0, now=None, next=None, model=None)))


def test_card_is_held_without_his_current_deal():
    F = dict(name="Test Skater", goalie=False, line=dict(gp=10, g=4, a=5), last=[{}] * 10, contract=dict(now=None, next=None, model=None))
    with pytest.raises(SystemExit, match="not on file"): card.check(F)


def test_goalies_get_no_price():
    d = dict(start=2020, years=8, aav=9.5, end=2028, share=.12, cap=81.5, age=33, ufa=True)
    t = card.deal(dict(contract=dict(cap_now=104.0, now=d, next=None, model=None)))
    assert "$9.5M" in t and "Model" not in t and "range" not in t


def test_cap_news_reaches_later_deals():
    assert 2025 not in resign.path_at(2024, "2025-01-30") and resign.path_at(2024, "2025-03-07")[2027] == 113.5
    assert 2028 not in resign.path_at(2026, "2026-08-28") and resign.path_at(2026, "2026-09-28")[2028] == 127.5


def test_cells_keep_every_shot():
    import card_facts
    z = pd.DataFrame(dict(depth=[1., 10., 10.1, 33.3, 55.], lat=[0., 5., 5.1, -20.2, 30.], goal=[1, 0, 1, 0, 1]))
    c = card_facts.cells(z)
    assert sum(x[2] for x in c) == 5 and sum(x[3] for x in c) == 3
