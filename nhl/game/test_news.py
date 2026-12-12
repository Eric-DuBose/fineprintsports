"""Unit tests for the pregame news parsers and the lineup projection (python3 -m pytest nhl/game/test_news.py).
The injury feed shape is ESPN's (the same feed nba/predict.py reads); the roster and boxscore shapes are the NHL API's."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import news as N
import availability as AV

INJ = {"injuries": [
    {"displayName": "Montréal Canadiens", "injuries": [
        {"status": "Injured Reserve", "athlete": {"displayName": "Kirby Dach", "team": {"abbreviation": "MTL"}},
         "shortComment": "long text", "details": {"fantasyStatus": {"description": "IR"}}},
        {"status": "Day-To-Day", "athlete": {"displayName": "Juraj Slafkovský"}}]},
    {"displayName": "St. Louis Blues", "injuries": [{"status": "Out", "athlete": {"displayName": "Jordan Kyrou"}}]},
    {"displayName": "", "injuries": [{"status": "Suspension", "athlete": {"displayName": "X Y", "team": {"abbreviation": "TB"}}}]},
    {"displayName": "Nowhere Nine", "injuries": [{"status": "Out", "athlete": {"displayName": "A B"}}]},
]}


def test_parse_injuries():
    r = N.parse_injuries(INJ)
    assert [(x["team"], x["name"]) for x in r] == [("MTL", "Kirby Dach"), ("MTL", "Juraj Slafkovský"), ("STL", "Jordan Kyrou"), ("TBL", "X Y")]
    assert r[0]["fantasy"] == "IR" and "detail" in r[0]
    assert N.parse_injuries(None) == [] and N.parse_injuries({"injuries": None}) == []


def test_is_out():
    for s in ("Out", "Injured Reserve", "IR", "LTIR", "Suspension", "out (upper body)"):
        assert N.is_out(s), s
    for s in ("Day-To-Day", "Questionable", "", "Probable", "Without"):
        assert not N.is_out(s), s


def test_roster_and_starters():
    ro = {"forwards": [{"id": 1, "firstName": {"default": "A"}, "lastName": {"default": "B"}, "positionCode": "C"}],
          "defensemen": [{"id": "2", "firstName": {"default": "C"}, "lastName": {"default": "D"}}], "goalies": [{"id": None}]}
    assert N.parse_roster(ro) == {1: ("A B", "C"), 2: ("C D", "")}
    box = {"homeTeam": {"id": 6}, "awayTeam": {"id": 10}, "playerByGameStats": {
        "homeTeam": {"goalies": [{"playerId": 11, "starter": True}, {"playerId": 12, "starter": False}]},
        "awayTeam": {"goalies": [{"playerId": 21, "starter": True}, {"playerId": 22, "starter": True}]}}}
    assert N.parse_nhl_starters(box) == {6: 11}           # two flagged starters: not trusted
    assert N.parse_nhl_starters({}) == {}


def test_match():
    people = {1: ("Juraj Slafkovsky", {8}), 2: ("Kirby Dach", {8}), 3: ("Kirby Dach", {16}), 4: ("Alex Smith", {8}), 5: ("Adam Smith", {8})}
    assert N.match(8, "Juraj Slafkovský", people) == 1
    assert N.match(8, "Kirby Dach", people) == 2
    assert N.match(8, "A. Smith", people) is None          # two candidates
    assert N.match(8, "Nobody Here", people) is None


def test_project_lineup():
    pos = {f"f{i}": 0 for i in range(14)} | {f"d{i}": 1 for i in range(8)}
    last = [f"f{i}" for i in range(12)] + [f"d{i}" for i in range(6)]
    recent = [last] * 9 + [[f"f{i}" for i in range(1, 13)] + [f"d{i}" for i in range(6)]]
    # f0 out: the most used spare forward (f12) dresses
    ids, reps = AV.project_lineup(last, recent, out={"f0"}, pos=pos)
    assert "f0" not in ids and "f12" in ids and len(ids) == 18 and reps == 0
    # d6 back from injury: the least used defenseman sits
    ids, reps = AV.project_lineup(last, recent, back=["d6"], pos=pos)
    assert "d6" in ids and sum(pos[p] for p in ids) == 6 and len(ids) == 18
    # three defensemen out and only two spares in the last 10: one replacement call-up
    recent2 = [last + ["d6"]] * 1 + [last] * 9
    ids, reps = AV.project_lineup(last, recent2, out={"d0", "d1"}, pos=pos)
    assert reps == 1 and len(ids) == 17
