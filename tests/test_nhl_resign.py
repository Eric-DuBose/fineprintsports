"""NHL re-sign cost: the signings file, the cap path, and what the card prints."""
import pathlib, sys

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
    assert resign.ceiling(2030, resign.NOW) == pytest.approx(127.5 * (95.5 / 39.0) ** (2 / 20))
    assert .04 < resign.GROW < .05, "the long-run rate, not the last few jumps"
    for summer, path in resign.KNOWN.items(): assert 2028 not in path, "the 2028-29 figure came out after these deals were signed"


def test_a_better_rank_never_prices_lower():
    s = resign.signings(); s = s[s.pos != "G"]; W = resign.weights(s); play = resign.snapshot("2026-07-01")[0]
    assert all((w > 0).all() for w in W.values()), "every part of a player's game should help his pay"
    r = resign.ranks(W, "2026-07-01"); real = resign.ranks
    try:
        for pos, age in (("C", 22.), ("C", 29.), ("D", 29.), ("L", 34.)):
            e = pd.DataFrame(dict(player_id=range(8), pos=pos, signed="2026-07-01", age=age, ufa=float(age >= 27), ahead=115., cap=113.5))
            resign.ranks = lambda w, on: pd.concat([real(w, on), pd.Series([1, 3, 6, 12, 25, 60, 120, 250], range(8))])
            assert pd.Series(resign.price(s, e)[0]).is_monotonic_decreasing
    finally: resign.ranks = real


def test_price_beats_a_refused_offer():
    assert resign.above(13.0, 15.0, .2) > 15 and resign.above(20.0, 5.0, .2) == pytest.approx(20.0, abs=.01)
    o = pd.read_csv(ROOT / "nhl/contracts/offers.csv")
    assert o.source.str.startswith("https://").all() and not o.duplicated(["player_id", "start", "reported"]).any()
    e = resign.estimate(8476453, "R", 2027); assert e["refused"] == 15.0 and e["market"] < 15 < e["aav"] and e["years"] >= 6
    assert resign.turned_down(8476453, 2027, "2026-06-30") is None, "an offer can't be used before it was reported"


MODEL = dict(aav=15.6, market=15.6, refused=None, years=7, share=.138, cap=113.5, start=2027, age=28.7, ufa=True, ufa_end=True, rank=3, miss=2.0, years_miss=1.9, tested=30, highest=20.0, limit=False, deals=440, cap_through=2028)


def test_signed_deals_are_priced_on_what_was_known():
    e = resign.estimate(8480069, "D", 2027, "2026-08-28", resign.path_at(2026, "2026-08-28")); s = resign.signings()
    assert e["deals"] == ((s.signed < "2026-08-28") & (s.pos != "G") & (s.player_id != 8480069)).sum()


def test_contract_table_shows_one_price():
    d = dict(start=2027, years=8, aav=20.4, end=2035, share=.18, cap=113.5, age=36, ufa=True)
    now = dict(d, start=2021, years=6, aav=9.0, end=2027, age=28)
    comp = dict(name="Evan Bouchard", summer=2025, signed=2025, start=2025, years=4, aav=10.5, share=.11, today=12.5, season=2027, age=25.7, rank=8)
    F = dict(contract=dict(cap_now=104.0, now=now, next=d, model=MODEL, comps=[comp] * 4)); t = card.deal(F)
    assert "8 x $20.4M" in t and "UFA at 28" in t and "range" not in t and " to $" not in t
    comp |= dict(deal=dict(start=2025, years=4, aav=10.5, end=2029, share=10.5 / 104), worth="$19.9M", worth_share=.192); L = lambda *c: card.likes(dict(goalie=False, contract=dict(comps=list(c))))
    t = L(*[comp] * 4); assert "<th>Bouchard</th>" in t and "4 x $10.5M<i>10.1% of cap</i>" in t and "$19.9M<i>19.2% of cap</i>" in t and "Expires</td><td>2029" in t
    t = L(comp, dict(comp, deal=dict(comp["deal"], start=2027), worth=None)); assert "10.1% in 2027" in t and "no games this season" in t
    assert card.second("VAN") == card.MUTE != card.second("FLA")
    assert "table" not in card.deal(dict(contract=dict(cap_now=104.0, now=None, next=None, model=None, comps=[])))


def test_years_left_replace_a_far_off_price():
    """Eric, Dec 26 2026: no next-deal price for a player with years left. Show his worth against the cap for each year he is signed."""
    g = resign.contract(8477404, "C", 2026); left = g["left"]; assert g["model"] is None and [y["season"] for y in left] == [2026, 2027, 2028, 2029, 2030] and abs(left[0]["share"] - 9 / 104) < 1e-9 and left[4]["share"] < left[0]["share"]
    m = resign.contract(8480069, "D", 2026); assert m["model"] is None and [y["paid"] for y in m["left"]] == [9.0] + [20.4] * 8      # a signed next deal carries on the same table
    k = resign.contract(8476453, "R", 2026); assert k["model"]["years"] and k["left"] == []                                        # up next summer: priced
    for y in left: y["worth"] = .1 * y["cap"]
    F = dict(goalie=False, pos="C", group="forwards", worth=dict(dollars=14.7, printed="$14.7M", at_max=False), contract=g); t = card.rest(F)
    assert t.count("10.0%") == 5 and "8.7%" in t and "<td>+$1.4M</td>" in t and "Average surplus, first 4 years" in card.spot(F) and "What we think he gets" not in card.spot(F) and "roughest after 2030" in card.fine(F) and "Share of cap" not in card.deal(F)
    for y in left: y["worth"] = None
    assert "Worth" not in card.rest(F) and "Paid" in card.rest(F) and card.spot(F) == ""                                             # goalies: no dollar worth yet


def test_card_is_held_without_his_current_deal():
    F = dict(name="Test Skater", goalie=False, line=dict(gp=10, g=4, a=5), last=[{}] * 10, contract=dict(now=None, next=None, model=None))
    with pytest.raises(SystemExit, match="not on file"): card.check(F)


def test_comparables_are_earlier_deals_at_his_position():
    c = resign.comparables(8476453, "R", 2027)
    assert len(c) == 4 and len({x["name"] for x in c}) == 4 and all(x["pos"] != "D" and x["name"] != "Nikita Kucherov" for x in c)
    assert all(x["today"] == pytest.approx(x["share"] * 113.5) for x in c)
    old = resign.comparables(8480069, "D", 2027, "2026-08-28", resign.path_at(2026, "2026-08-28"))
    s = resign.signings().set_index("name"); assert all(s.signed[x["name"]] < "2026-08-28" and x["pos"] == "D" for x in old)


def test_roles_come_from_shift_reports():
    import card_facts
    assert card_facts.split([0, .01, .02, .5, .55, .6]) == pytest.approx(.26)
    r, cuts = card_facts.roles()
    if not r: pytest.skip("no shift reports on file")
    assert r[8476453]["slot"] == "First line" and r[8476453]["kind"] == "scoring" and set(cuts) == {"forwards", "defensemen"}
    assert {v["line"] for v in r.values()} == {1, 2, 3, 4} and min(v["games"] for v in r.values()) >= 10


def test_cap_news_reaches_later_deals():
    assert 2025 not in resign.path_at(2024, "2025-01-30") and resign.path_at(2024, "2025-03-07")[2027] == 113.5
    assert 2028 not in resign.path_at(2026, "2026-08-28") and resign.path_at(2026, "2026-09-28")[2028] == 127.5


def test_cells_keep_every_shot():
    import card_facts
    z = pd.DataFrame(dict(depth=[1., 10., 10.1, 33.3, 55.], lat=[0., 5., 5.1, -20.2, 30.], goal=[1, 0, 1, 0, 1]))
    c = card_facts.cells(z)
    assert sum(x[2] for x in c) == 5 and sum(x[3] for x in c) == 3


def test_worth_is_separate_from_likely_pay():
    """Eric, Dec 25: what he is worth and what he is likely to be paid are two numbers, both at the top. Worth comes from nhl/worth, one
    number with no range, and never above 20% of the cap (Eric). Goalies have no worth figure yet (Model Reviewer)."""
    k = resign.estimate(8476453, "R", 2027); assert k["aav"] > k["market"] and k["refused"] == 15.0 and "worth" not in k
    w = dict(dollars=20.8, low=13.8, high=20.8, cap=104.0, printed="$20.8M", at_max=True)
    F = dict(contract=dict(cap_now=104.0, now=dict(start=2019, years=8, aav=9.5, ufa=True, age=34), next=None, model=k), worth=w); t = card.spot(F)
    assert "What he is worth" in t and "<b>$20.8M</b>" in t and "the most a deal can pay" in t and "range" not in t and "$14M" not in t
    assert "What we think he gets" in t and f"6 x ${k['aav']:.2f}M" in t and "2027 to 2033" in t and "Worth" not in card.deal(F)
    u = card.spot(dict(F, worth=dict(w, dollars=15.2, printed="$15.2M", at_max=False))); assert "<b>$15.2M</b>" in u and "About" not in u and "most a deal" not in u and "range" not in u
    for none in (None, dict(w, dollars=None, low=None, high=None)): assert "worth" not in card.spot(dict(F, worth=none)) and "What we think he gets" in card.spot(dict(F, worth=none))


def test_a_deal_whose_pay_was_never_reported_still_prints():
    now = resign.contract(8482518, "C", 2026)["now"]; assert now["aav"] is None and now["share"] is None and now["end"] == 2027
    t = card.deal(dict(contract=dict(cap_now=104.0, now=now, next=None, model=None))); assert "2 years" in t and "Pay not reported" in t and "$" not in t


def test_length_and_play_shrink_with_age():
    """Eric, Dec 26: a 4-year deal for a 38-year-old Carlson. Nobody on file signed for more than a year at 38 or older as a skater."""
    k = resign.estimate(8474590, "D", 2028); assert k["years"] <= 2 and k["rank_then"] > k["rank"]
    held = resign.estimate(8474590, "D", 2028, on="2026-12-23"); assert held["rank_then"] == held["rank"] and held["aav"] > k["aav"]     # a deal signed that day is priced on his play that day
    young = resign.estimate(8482684, "D", 2032); assert young["rank_then"] < young["rank"] and young["still"] > .9


def test_no_price_for_a_player_likely_gone():
    import later
    age = [later.still(later.spot(100, "D"), 1., a, 3) for a in (26, 32, 36, 39)]; assert age == sorted(age, reverse=True) and age[0] > .7 and age[-1] < .3
    assert later.still(later.spot(10, "F"), 0., 35, 2) > later.still(later.spot(300, "F"), 0., 35, 2) and later.change(0., 0., 33, 0.) == 0
    m = dict(MODEL, still=.11, age=40.1, start=2029); F = lambda m: dict(goalie=False, pos="D", group="defensemen", contract=dict(now=dict(aav=4.1), next=None, comps=[], model=m))
    s, f = card.spot(F(m)), card.fine(F(m)); assert "Likely out of the NHL" in s and "11% chance he plays at 40" in s and "$" not in s and "retired" not in (s + f)
    near = card.spot(F(dict(m, still=.55))); assert "55% chance he plays" in near and "$" in near
    assert "chance" not in card.spot(F(dict(m, still=.8)))


def test_goalie_prices_know_his_record_and_past_pay():
    """Eric, Dec 27: "What are we missing here?" One hurt season no longer wipes out a proven starter, and a deal only sees what was signed before it."""
    import goalies
    H = goalies.history(); D = goalies.deals(); assert len(H) > 250 and not D.duplicated(["player_id", "start"]).any() and D.aav.between(.4, 21).all()
    f = goalies.ability(8475683, "2026-07-02", 2026); assert f["career"] > 25 and f["past"] == pytest.approx((10 / 81.5) ** .5, abs=1e-3) and not f["entry"] and not f["unknown"]    # Sergei Bobrovsky
    assert goalies.ability(8475683, "2015-01-11", 2015)["work"] > .5, "a season under way before our game logs start is not missed time"
    e = resign.forward(True); assert (e.est - e.aav).abs().mean() < 1.0


def test_goalie_price_prints_with_its_miss():
    m = dict(MODEL, still=.98, aav=10.75, miss=2.0); F = dict(goalie=True, pos="G", group="goalies", worth=dict(dollars=None), contract=dict(now=dict(aav=3.4), next=None, comps=[], model=m))
    assert "$10.8M" in card.spot(F) or "$10.7M" in card.spot(F); assert "$2.0M a year on average" in card.fine(F)


def test_goalies_the_model_never_saw_get_the_usual_pay():
    """Mads Sogaard had 3 starts in three seasons on Dec 22 and the model, taught by starters, said $2.6M."""
    import goalies
    assert goalies.history().query("not ours").recent.min() >= goalies.FEW > goalies.history(True).recent.max()
    a, y = goalies.typical(8481544, "2026-12-23"); assert a * resign.ceiling(2027, resign.NOW) < 1.3 and y <= 2
    assert not goalies.deals().query("player_id == 8481544").empty, "a goalie whose only deal is in contracts.csv still has a last deal"
