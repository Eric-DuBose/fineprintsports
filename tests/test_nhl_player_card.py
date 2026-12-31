"""NHL player cards: name lookup, formatting, and the check that holds a card whose numbers disagree with the NHL's."""
import math, pathlib, sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "nhl/players")]
import card, card_facts  # noqa: E402


def test_formats():
    assert [card.ordinal(n) for n in (1, 2, 3, 11, 12, 21, 113)] == ["1st", "2nd", "3rd", "11th", "12th", "21st", "113th"]
    assert card.pct3(.9004) == ".900" and card.pct3(1.0) == "1.000" and card.pct3(math.nan) == "–"
    assert card.signed(-.04) == "0.0" and card.signed(7.9) == "+7.9" and card.signed(-10.7) == "−10.7"


def test_arrow_compares_pace():
    assert card_facts.arrow("g", 10, 5, 20) == "flat"      # 5 in 10 games is the same pace as 10 in 20
    assert card_facts.arrow("g", 10, 8, 20) == "up"
    assert card_facts.arrow("svp", .900, .890, 30) == "down"
    assert card_facts.arrow("g", 3, 3, 10) is None         # too few games for a trend


def test_labels_are_spread_and_keep_their_order():
    y = card.spread([50, 51, 52, 200], 19, 0, 300)
    assert y == sorted(y) and all(b - a >= 18.5 for a, b in zip(y, y[1:]))


def test_card_is_held_when_the_nhl_disagrees():
    F = dict(name="Test Skater", goalie=False, line=dict(gp=10, g=4, a=5), last=[{}] * 10, official=dict(gp=10, goals=4, assists=6))
    with pytest.raises(SystemExit): card.check(F)
    F["official"]["assists"] = 5
    card.check(F)


def test_every_team_has_a_name_and_colors():
    assert set(card.TEAM) == set(card.logo_ink.NHL)


def test_zone_sides_are_the_shooters():
    import numpy as np
    assert list(card_facts.zone(np.array([10., 10., 5., 30., 50.]).view(), np.array([25., -25., 0., 0., 0.]))) == ["Left side", "Right side", "Inner slot", "High slot", "Point"]


def test_defense_numbers_come_from_time_on_ice():
    """Expected goals with him on the ice at five-on-five, both ways. Fewer against is better, so the lowest ranks first."""
    L = card_facts.league()[0]; now = L[(L.season == card_facts.CUR) & (L.group == "defensemen")]; r, n = card_facts.ranks(card_facts.CUR, "defensemen")
    x = card_facts.line(now[now.player_id == 8480069], False); assert 1.5 < x["xga60"] < 4 and .4 < x["xgs"] < .7
    low = r.xga60.idxmin(); assert r.xga60[low] == 1 and all(card_facts.line(now[now.player_id == low], False)["xga60"] <= card_facts.line(now[now.player_id == i], False)["xga60"] for i in r.index[:40])
    s = L[(L.group != "goalies") & (L.ev > 0)]; assert abs(s.xgf.sum() / s.xga5.sum() - 1) < 1e-3 and (s.ev <= s.toi_sec + 30).mean() > .99      # every chance for one side is against the other


def test_yardsticks_stand_beside_each_number():
    F = card_facts.facts("8477404"); y = F["yard"]; ks = card_facts.YARD[False]
    assert set(ks) <= set(y["own"]) and set(ks) <= set(y["peer"]) and y["peer"]["name"].endswith("forward") and y["lead"]["p"]["v"] >= F["line"]["p"] and y["lead"]["xga60"]["v"] <= F["line"]["xga60"]
    assert len(F["contract"]["comps"]) == 4 and all(c["deal"] and c["worth"] for c in F["contract"]["comps"])


def test_average_line_meets_the_table_and_setups_are_first_assists():
    F = card_facts.facts("8480069"); P = F["yard"]["peer"]; S = F["setups"]
    assert P["slot"] == "First pair" and abs(P["pace"] * F["line"]["gp"] - P["p"]) < 1e-9
    assert S["goals"] == sum(S["zones"].values()) and S["goals"] >= sum(x["n"] for x in S["to"]) > 0 and "8480069" not in str(S["to"])
    assert "First pair avg" in card.runs(F, "#6F263D") and "setups" not in card_facts.facts("8476883")


def test_setups_include_games_added_since_the_last_full_pull():
    """They stopped at Dec 12 until Dec 27, 2026: only the full pull was read, not the daily files."""
    import pandas as pd
    base = pd.read_csv(card_facts.GD / "events_20262027.csv.gz", usecols=["game_id"]).game_id.max(); live = max(int(f.name.split(".")[0]) for f in (card_facts.GD / "live").glob("2026*.csv.gz"))
    assert card_facts.passes(20262027).game_id.max() > base or live <= base


def test_ice_time_rounds_to_the_nearest_second():
    toi = card.STAT["toi"][2]
    assert toi(12 + 21 / 60) == "12:21" and toi(19 + 59.8 / 60) == "20:00"


def test_condensed_cards_best_and_lowest_skills():
    """No playing time, no skill twice under two names, nothing in both lists."""
    import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "nhl/worth")); import rating_card as RC
    p = dict(a160=97, a5=94, lift60=99, linexg60=98, pptoi=99, mine5=1, ogive60=2, dgive60=5, fhit60=9, qual=20, shot=96); blocks = [("x", [(k, k) for k in p])]
    best, low = RC.extremes(blocks, {k: (0, v, None, None) for k, v in p.items()}, {"mine5"})
    assert [v for _, v in best] == [99, 97, 96] and [v for _, v in low] == [2, 5, 9]
