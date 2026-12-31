"""The past-game test for layouts and models (scripts/recap_past_games.py): which games it takes and what it reads off the cards. The drawing itself
runs in .github/workflows/recap-past-games.yml."""
import pathlib, sys
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import recap_past_games as R


@pytest.mark.parametrize("sport", ["nba", "nhl", "nfl"])
def test_hard_games_cover_the_extremes(sport):
    G = R.games(sport); ids = R.hard(G); T = {i: G[i][0] for i in G}
    assert 7 <= len(ids) <= 9 and len(set(ids)) == len(ids) and not R.CUP & set(ids)
    if any(t["ot"] for t in T.values()): assert any(T[i]["ot"] for i in ids)
    if any(t["so"] for t in T.values()): assert any(T[i]["so"] for i in ids)
    assert max(ids) == max(G)


@pytest.mark.parametrize("sport,gid,home_pct", [("nhl", "2026020590", 68), ("nba", "401909097", None), ("nfl", "2026_16_ARI_NO", 96)])
def test_deserved_to_win_is_read_from_posted_cards(sport, gid, home_pct):
    t, f, alts = R.games(sport)[gid]; g = R.C.Game(t, f); v = R.deserve(alts, g)
    assert v == home_pct if home_pct else v in (65, 35)
