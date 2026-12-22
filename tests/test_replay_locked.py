"""A finished game's Deserved to win number never moves (Eric, Dec 22 2026). If one of these fails, a change moved numbers
that are already public: that needs Eric's OK and an entry in docs/models/CHANGELOG.md before the values here change."""
import csv, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "nba"))
import pytest
import models as M

# game: (home side's share of replays won, {team: expected points})
LOCKED = {
    "401910154": (0.5839, {"ATL": 110.97, "OKC": 108.08}),
    "401909977": (0.2863, {"DET": 140.61, "WSH": 131.95}),
    "401910158": (0.5303, {"LAC": 116.93, "IND": 115.8}),
    "401937111": (0.8175, {"MIA": 117.32, "CLE": 104.13}),
    "401937099": (0.2664, {"NY": 105.39, "WSH": 114.21}),
}


def check(gid):
    share, pts = LOCKED[gid]
    assert M.replay_margin(gid, M.GAMES.set_index("game_id").home[gid])[2] == pytest.approx(share, abs=5e-4)
    assert M.replay_points(gid) == pytest.approx(pts, abs=.05)


@pytest.mark.parametrize("gid", LOCKED)
def test_number_is_locked(gid):
    check(gid)


def test_other_games_cannot_move_it(monkeypatch):
    """The same numbers come out when these are the only games of the season."""
    keep = set(LOCKED); pl = M.plays()
    monkeypatch.setattr(M, "_PL", pl[pl.game_id.isin(keep)]); monkeypatch.setattr(M, "PB", M.PB[M.PB.game_id.isin(keep)])
    for c in ("_SH", "_CH", "_XFG", "_FTP"): monkeypatch.setattr(M, c, None)
    for gid in LOCKED: check(gid)


def test_tonight_card_uses_the_recap_number():
    rows = {r["game_id"]: float(r["xm"]) for r in csv.DictReader(open(M.DATA / "xmargin.csv"))}
    for g in M.GAMES.itertuples():
        if g.game_id in rows:
            e = M.replay_points(g.game_id); assert rows[g.game_id] == pytest.approx(e[g.home] - e[g.away], abs=1e-6), g.game_id
