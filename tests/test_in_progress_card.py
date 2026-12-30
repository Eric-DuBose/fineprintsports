"""The in-progress card (nhl/lookin/story.py): averages, overtime, and the opponent adjustment."""
import pathlib, sys
import numpy as np, pandas as pd, pytest
ROOT = pathlib.Path(__file__).resolve().parents[1]
for p in (ROOT / "nhl/lookin", ROOT / "nhl/game", ROOT): sys.path.insert(0, str(p))
import opponent, story  # noqa: E402

shot = lambda per, sec, team, xg, goal=0, en=False, **k: dict(period=per, sec=sec, team=team, type="goal" if goal else "shot-on-goal", xg=xg, goal=goal, empty_net=en, **k)


def facts(per, sec, through):
    return dict(game_id=1, home="TBL", away="NSH", period=per, sec=sec, through=through, teams={"TBL": dict(name="Lightning", score=1), "NSH": dict(name="Predators", score=0)})


def last(shots, n=5, **k):
    return dict(n=n, opp="OPP", shots=shots, blocks=[], turnovers=[], games=[], **k)


def test_average_divides_by_games_and_counts_overtime_for_neither_side():
    past = [shot(1, 60, "TBL", .2, 1), shot(3, 1100, "TBL", .1), shot(4, 30, "TBL", .5, 1)]
    now = [shot(2, 60, "TBL", .16), shot(3, 1190, "TBL", .3, 1, en=True), shot(4, 100, "TBL", .4, 1)]
    page, n = story.card(facts(4, 200, "Final (OT): x"), now, [], "TBL", last(past), "h", "d")
    assert n["last"]["goals"] == pytest.approx(1 / 5) and n["last"]["sog"] == pytest.approx(2 / 5) and n["last"]["xg"] == pytest.approx(.3 / 5)
    assert n["tonight"]["goals"] == 1 and n["tonight"]["sog"] == 2 and n["tonight"]["xg"] == pytest.approx(.16)      # empty net left out of xG only
    assert n["last"]["hq"] == pytest.approx(50) and n["tonight"]["hq"] == pytest.approx(100)
    assert "In regulation" in page


def test_adjustment_moves_xg_and_shots_only():
    past = [shot(1, 60, "TBL", .2, 1, fx=1.5, fs=2)]
    _, a = story.card(facts(3, 1200, "Through 20:00 of the 3rd: x"), [], [], "TBL", last([dict(s) for s in past]), "h", "d")
    for s in past: s.pop("fx"); s.pop("fs")
    page, b = story.card(facts(3, 1200, "Through 20:00 of the 3rd: x"), [], [], "TBL", last(past), "h", "d")
    a, b = a["last"], b["last"]
    assert a["xg"] == pytest.approx(1.5 * b["xg"]) and a["sog"] == pytest.approx(2 * b["sog"])
    assert (a["goals"], a["hq"]) == (b["goals"], b["hq"]) and "End of regulation" in page


def test_factors_recover_known_strengths():
    rng = np.random.default_rng(0); T = [f"T{i:02d}" for i in range(20)]; att, dfn = rng.normal(0, .2, 20), rng.normal(0, .2, 20); rows = []
    for gid in range(1200):
        h, a = rng.choice(20, 2, replace=False)
        for t, o, home in ((h, a, True), (a, h, False)):
            m = np.exp(1 + att[t] + dfn[o] + .1 * (.5 if home else -.5)); rows.append((gid, T[t], T[o], home, m * rng.gamma(20) / 20, rng.poisson(10 * m)))
    tg = pd.DataFrame(rows, columns=["game_id", "team", "opp", "home", "xg", "sog"])
    f = opponent.factors(tg, "T00", [(7, "T01", False)], "T02", True)[7]
    assert f["xg_for"] == pytest.approx(np.exp(dfn[2] - dfn[1] + .1), rel=.06) and f["sog_against"] == pytest.approx(np.exp(att[2] - att[1] - .1), rel=.06)
    same = opponent.factors(tg, "T00", [(7, "T01", True)], "T01", True)[7]
    assert all(v == pytest.approx(1) for v in same.values())      # same opponent, same rink: nothing changes


def test_a_game_with_no_shots_yet_does_not_stop_the_run(monkeypatch, tmp_path, capsys):
    import lookin
    feed = {1: [{"typeDescKey": "faceoff"}, {"typeDescKey": "blocked-shot"}], 2: [{"typeDescKey": "missed-shot"}]}
    monkeypatch.setattr(lookin, "game_ids", lambda a: [1, 2]); monkeypatch.setattr(lookin, "model", lambda: None); monkeypatch.setattr(lookin, "OUT", tmp_path)
    monkeypatch.setattr(lookin.fetch_pbp, "get", lambda u: {"plays": feed[int(u.split("/")[-2])]}); monkeypatch.setattr(lookin, "toi_report", lambda *a: {})
    monkeypatch.setattr(lookin, "build", lambda gid, *a: dict(shots=[], events=[], through=f"game {gid}"))
    lookin.main(["live", "--data"])
    assert "1 no shots yet" in capsys.readouterr().out and not (tmp_path / "1").exists() and (tmp_path / "2/facts.json").exists()
