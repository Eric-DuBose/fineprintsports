"""The best-five and worst-five NHL tables: right teams, right order, a write-up for each, and no dashes in the copy."""
import json, pathlib, re, sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from nhl.rankings import cards   # noqa: E402

DAY = "2026-12-22"
D = json.loads((ROOT / f"nhl/rankings/data/{DAY}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("kind", list(cards.CARDS))
@pytest.mark.parametrize("end", ["best", "worst"])
def test_five_teams_in_order(kind, end):
    h = cards.page(kind, end, D, DAY)
    assert re.findall(r'class="n(?: wide)?">(\d+)<', h) == (["1", "2", "3", "4", "5"] if end == "best" else ["32", "31", "30", "29", "28"])
    assert "\u2014" not in h and "\u2013" not in h


@pytest.mark.parametrize("kind", list(cards.CARDS))
def test_rank_follows_score(kind):
    S = D["scores"][kind]; T = S["teams"]; order = sorted(T, key=lambda t: T[t]["rank"])
    scores = [T[t]["score"] for t in order]
    assert len(order) == 32 and scores == sorted(scores, reverse=kind != "defense")


def test_missing_write_up_stops_the_draw():
    d = json.loads(json.dumps(D)); d["scores"]["offense"]["teams"]["CAR"].pop("why")
    with pytest.raises(SystemExit):
        cards.page("offense", "best", d, DAY)
