"""Starters ruled out after the schedule file was last updated (nfl/qb_starters.py; McCarthy's thumb, Dec 29 2026)."""
import csv, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "nfl")]
import qb_starters as Q  # noqa: E402


def game(wk, away, home, aq, hq, done=True):
    s = "1" if done else ""
    return {"game_id": f"2026_{wk:02d}_{away}_{home}", "season": "2026", "week": str(wk), "game_type": "REG", "away_team": away, "home_team": home, "away_score": s, "home_score": s,
            "away_qb_id": "id" + Q.key(aq) if aq else "", "home_qb_id": "id" + Q.key(hq) if hq else "", "away_qb_name": aq, "home_qb_name": hq}


def season():
    return [game(w, "NYG", "DAL", "J.J. McCarthy", "Dak Prescott") for w in (1, 2, 3)] + [game(4, "NYG", "DAL", "J.J. McCarthy", "Dak Prescott", False), game(5, "PHI", "NYG", "", "", False)]


def test_out_starter_is_no_longer_listed_and_finished_games_stay():
    R = season(); ch, ask = Q.correct(R, [], {"jjmccarthy": "Out"})
    assert [r["away_qb_id"] for r in R] == ["idjjmccarthy"] * 3 + ["out:idjjmccarthy", ""] and len(ch) == 1 and not ask
    for st in ("Questionable", "Doubtful", ""):
        R = season(); assert Q.correct(R, [], {"jjmccarthy": st}) == ([], []) and R == season()


def test_hand_row_counts_only_while_the_file_is_behind():
    h = [{"game_id": "2026_04_NYG_DAL", "team": "NYG", "qb_id": "idw", "qb_name": "Jameis Winston", "file_had": "JJ McCarthy", "source": "x"}]
    R = season(); Q.correct(R, h, {"jjmccarthy": "Out"}); assert (R[3]["away_qb_id"], R[3]["away_qb_name"]) == ("idw", "Jameis Winston")
    R = season(); R[3]["away_qb_name"], R[3]["away_qb_id"] = "Jaxson Dart", "idd"; Q.correct(R, h, {}); assert R[3]["away_qb_id"] == "idd"


def test_healthy_usual_starter_on_the_bench_is_asked_about():
    R = season(); R[3]["away_qb_name"], R[3]["away_qb_id"] = "Jameis Winston", "idw"
    assert len(Q.correct(R, [], {"other": "Out"})[1]) == 1 and not Q.correct(R, [], {"jjmccarthy": "Out"})[1] and not Q.correct(R, [], {})[1]


def test_the_model_takes_the_points_off():
    import pandas as pd, sim
    R = season(); Q.correct(R, [], {"jjmccarthy": "Out"}); d = pd.DataFrame(R)
    U = sim.usual_qb(d[d.home_score != ""]); assert sim.qb_change(U, "NYG", R[3]["away_qb_id"]) == 1 and sim.qb_change(U, "DAL", R[3]["home_qb_id"]) == 0


def test_hand_file_reads():
    for h in csv.DictReader(open(Q.HAND, newline="")):
        assert h["team"] in h["game_id"] and h["qb_id"] and h["qb_name"] and h["file_had"] and h["source"] and Q.key(h["qb_name"]) != Q.key(h["file_had"])
