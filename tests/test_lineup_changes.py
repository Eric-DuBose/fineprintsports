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


def test_newly_out_only_counts_who_dressed_last_game(tmp_path, monkeypatch):
    B = setup(tmp_path, monkeypatch, {}); g = {"MTL@TBL": 2}
    by = {"TBL": dict(out=[10, 55], back=[77], goalies_out=[99]), "MTL": dict(out=[], back=[], goalies_out=[])}
    assert V.newly_out(B, g, by) == {(2, 14): ({10, 55}, set(), {99})}   # 55 was already missing: he can't fill the hole either. Nobody is put back in
    assert V.newly_out(B, g, {"TBL": dict(out=[55])}) == {} and V.newly_out(B, g, by, started={(2, 14)}) == {}


def test_saved_report_stands_in(tmp_path, monkeypatch):
    import news as N
    monkeypatch.setattr(N, "SAVED", tmp_path); monkeypatch.setattr(N, "_get", lambda *a, **k: None)
    row = dict(team="TBL", name="Nikita Kucherov", status="Suspension", fantasy="OUT")
    (tmp_path / "news_2026-12-31.json").write_text(json.dumps(dict(injuries=[row], goalies={"TBL": dict(name="A", confirmed=False)})))
    r = N.fetch_report("2026-12-31"); assert r["injuries"] == [row] and "earlier pull" in r["source"]


def test_off_the_roster_is_out_too(tmp_path, monkeypatch):
    B = setup(tmp_path, monkeypatch, {}); g = {"MTL@TBL": 2}
    assert V.newly_out(B, g, {"TBL": dict(out=[], off=[11, 60])}) == {(2, 14): ({11, 60}, set(), set())}   # 60 can't be the spare who fills in
    assert V.newly_out(B, g, {"TBL": dict(out=[], off=[60])}) == {}


def test_two_players_one_name():
    import news as N
    people = {8480012: ("Elias Pettersson", {23}), 8483678: ("Elias Pettersson", {23})}
    assert N.match(23, "Elias Pettersson", people) == 8480012 and N.match(23, "Elias N. Pettersson", people) == 8483678


def test_one_team_has_no_unhandled_name_twins():
    """Two players with one name on one team match nobody on the injury report unless news.SAME_NAME tells them apart."""
    import news as N
    L = pd.concat([pd.read_csv(f, usecols=["team_id", "player_id"]) for f in sorted(V.DATA.glob("lineups_*.csv.gz"))[-1:]]).drop_duplicates()
    L["k"] = L.player_id.map(pd.read_csv(V.DATA / "players.csv").set_index("player_id").name).map(N.key)
    twins = L[L.duplicated(["team_id", "k"], keep=False)]
    assert not [(t, k) for t, k in zip(twins.team_id, twins.k) if (t, k) not in N.SAME_NAME]


def test_a_day_to_day_player_never_fills_in(tmp_path, monkeypatch):
    """Jan 1 2027: Luke Hughes, out of the last game and day-to-day, was put in for an injured Devils defenseman."""
    B = setup(tmp_path, monkeypatch, {}); g = {"MTL@TBL": 2}
    assert V.newly_out(B, g, {"TBL": dict(out=[10], doubtful=[11, 70])}) == {(2, 14): ({10, 70}, set(), set())}   # 11 dressed last game, so he stays in
    assert V.newly_out(B, g, {"TBL": dict(out=[], doubtful=[11, 70])}) == {}
