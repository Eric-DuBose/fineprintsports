"""A player known to be out of one game is taken out of that game's lineup, and nothing else changes (Kucherov, Dec 31 2026)."""
import json, pathlib, sys
import pytest
pd = pytest.importorskip("pandas"); pytest.importorskip("sklearn")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "nhl" / "game"))
import pregame_v3 as V


def setup(tmp_path, monkeypatch, change):
    f = tmp_path / "c.json"; f.write_text(json.dumps({"2": {"TBL": change}})); monkeypatch.setattr(V, "CHANGES", f)
    G = pd.DataFrame([dict(gid=1, season=1, day=pd.Timestamp("2026-12-29"), h=14, a=18, hw=0.0),
                      dict(gid=2, season=1, day=pd.Timestamp("2026-12-31"), h=14, a=8, hw=float("nan"))])
    LU = pd.DataFrame(dict(game_id=[1] * 3, team_id=[14] * 3, player_id=[10, 11, 99], pos=["C", "D", "G"]))
    return dict(G=G, LU=LU)


def test_swap(tmp_path, monkeypatch):
    B = setup(tmp_path, monkeypatch, {"out": [10], "in": [12]})
    assert V.lineup_changes(B, [2]) == {(2, 14): [11, 12]} and V.lineup_changes(B, [3]) == {}


def test_wrong_size_stops(tmp_path, monkeypatch):
    B = setup(tmp_path, monkeypatch, {"out": [10]})
    with pytest.raises(ValueError, match="skaters"): V.lineup_changes(B, [2])
