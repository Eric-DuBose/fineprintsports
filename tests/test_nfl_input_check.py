"""The facts NFL odds are built from, against ESPN (nfl/input_check.py, Jan 1 2027)."""
import pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "nfl")]
import input_check as I  # noqa: E402


def row(wk, a, h, sa="", sh="", aq="Joe Backup", hq="Al Star", **k):
    return {"game_id": f"2026_{wk:02d}_{a}_{h}", "season": "2026", "game_type": "REG", "week": str(wk), "away_team": a, "home_team": h, "away_score": sa, "home_score": sh, "location": "Home",
            "gameday": "2027-01-03", "spread_line": "3", "away_qb_id": "a", "home_qb_id": "h", "away_qb_name": aq, "home_qb_name": hq, **k}


def espn(done=False, score=(0, 0), **k): return {"done": done, "score": score, "neutral": False, "line": 3.0, "day": "2027-01-03", **k}


ROWS = [row(1, "NYG", "DAL", "10", "20"), row(2, "DEN", "NE")]
REAL = {(1, "NYG", "DAL"): espn(True, (10, 20)), (2, "DEN", "NE"): espn()}
DEPTH = {"DEN": "Joe Backup", "NE": "Al Star Jr."}


def run(rows=ROWS, real=REAL, depth=DEPTH, **k): return I.compare(rows, real, depth, today=k.pop("today", "2027-01-02"), **k)


def test_clean_season_passes():
    assert run() == ([], [], [], {"games": 2, "finals": 1, "lines": 1, "qbs": 2})


def test_wrong_score_site_home_team_and_missing_game_are_caught():
    assert "10-20 on ours, 13-20" in run(real={**REAL, (1, "NYG", "DAL"): espn(True, (13, 20))})[0][0]
    assert "neutral" in run(real={**REAL, (2, "DEN", "NE"): espn(neutral=True)})[0][0]
    assert len(run(real={(1, "NYG", "DAL"): REAL[(1, "NYG", "DAL")], (2, "NE", "DEN"): espn()})[0]) == 1
    assert "missing from ours" in run(rows=ROWS[:1])[0][0]


def test_missing_final_is_wrong_from_the_next_day():
    real = {**REAL, (2, "DEN", "NE"): espn(True, (3, 0))}
    assert not run(real=real, today="2027-01-03")[0] and "no score on ours" in run(real=real, today="2027-01-04")[0][0]


def test_benched_starter_is_asked_about_until_a_person_settles_it():
    d = {**DEPTH, "DEN": "Bo Nix"}
    assert "Bo Nix first" in run(depth=d)[1][0]
    assert not run(depth=d, hurt={"bonix": "Out"})[1]   # the injured regular is still first on the chart
    assert run(depth=d, hurt={"bonix": "Questionable"})[1]
    assert not run(depth=d, hand=[{"game_id": "2026_02_DEN_NE", "team": "DEN", "qb_name": "Joe Backup"}])[1]
    assert "unchecked" in run(depth={"DEN": "Joe Backup"})[1][0]


def test_line_and_date_are_notes():
    w, a, n, _ = run(real={**REAL, (2, "DEN", "NE"): espn(line=-1.0, day="2027-01-02")})
    assert not w and not a and len(n) == 2


def test_espn_shapes():
    e = {"date": "2027-01-04T01:20Z", "season": {"type": 2}, "week": {"number": 17}, "competitions": [{"neutralSite": False, "status": {"type": {"completed": False}}, "odds": [{"spread": -3.5}],
         "competitors": [{"homeAway": "home", "team": {"abbreviation": "LAR"}}, {"homeAway": "away", "team": {"abbreviation": "WSH"}}]}]}
    g = I.board([e])[(17, "WAS", "LA")]; assert g["line"] == 3.5 and g["day"] == "2027-01-03" and not g["done"]
    assert I.depth_qb({"depthchart": [{"positions": {"lt": {}}}, {"positions": {"qb": {"athletes": [{"displayName": "A B"}]}}}]}) == "A B" and I.depth_qb({}) is None
