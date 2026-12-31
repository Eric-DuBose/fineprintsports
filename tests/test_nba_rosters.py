"""Traded players count for their new team as soon as ESPN lists them there (nba/rosters.py). Dec 29 2026: Anthony Davis was still a Wizard to the model."""
import json, pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "nba"))
import rosters as RO  # noqa: E402

LAST = {"1": ("WSH", "2026-12-27"), "2": ("GS", "2026-12-27"), "3": ("GS", "2026-12-28")}
NAMES = {"1": "Ann Star", "2": "Bo Guard", "3": "Cy Wing"}
key = lambda s: s.lower()


def lists(tmp, **files):
    for f, x in files.items():
        kind, d = f.split("_", 1); (tmp / f"{kind}_{d.replace('_', '-')}.json").write_text(json.dumps(x))
    return lambda asof: RO.moves(LAST, asof, NAMES, key, tmp, start="2026-01-01")


def test_either_list_moves_him_and_the_first_day_is_kept(tmp_path):
    m = lists(tmp_path, injuries_2026_12_29=[{"team": "GS", "id": "1", "name": "Ann Star"}, {"team": "WSH", "id": "", "name": "Bo Guard"}],
              rosters_2026_12_30={"1": ["GS", "Ann Star"], "2": ["WSH", "Bo Guard"], "3": ["GS", "Cy Wing"]})
    assert m("2026-12-30") == {"1": ("GS", "2026-12-29"), "2": ("WSH", "2026-12-29")}
    assert m("2026-12-28") == {}                                   # nothing from the future


def test_one_list_behind_the_other_and_a_trade_called_off(tmp_path):
    m = lists(tmp_path, injuries_2026_12_29=[{"team": "GS", "id": "1", "name": "Ann Star"}], rosters_2026_12_29={"1": ["WSH", "Ann Star"]},
              rosters_2026_12_31={"1": ["WSH", "Ann Star"]})
    assert m("2026-12-29") == {"1": ("GS", "2026-12-29")} and m("2026-12-31") == {}


def test_a_list_from_before_his_last_game_says_nothing(tmp_path):
    assert lists(tmp_path, injuries_2026_12_27=[{"team": "GS", "id": "1", "name": "Ann Star"}])("2026-12-30") == {}


def test_a_half_read_list_is_not_saved(monkeypatch):
    monkeypatch.setattr(RO.time, "sleep", lambda s: None)
    monkeypatch.setattr(RO.urllib.request, "urlopen", lambda *a, **k: (_ for _ in ()).throw(OSError("down")))
    assert RO.fetch() is None
    assert RO.parse({"athletes": [{"items": [{"id": 5, "displayName": "X"}]}, {"id": "6", "displayName": "Y"}]}, "GS") == {"5": ["GS", "X"], "6": ["GS", "Y"]}


def test_the_davis_trade_and_his_missed_games():
    """The real Dec 29 report: Davis and Green change teams on Dec 30 and nobody else; no Dec 29 number moves; he hasn't 'missed' the Warriors' season."""
    code = ("import sys; sys.path.insert(0, 'nba'); import availability as AV, models as M\n"
            "M.GAMES = M.GAMES[M.GAMES.date_et < '2026-12-29']\n"
            "M.TB, M.PB = (t[t.game_id.isin(M.GAMES.game_id)] for t in (M.TB, M.PB))\n"   # box scores stop at the same day, however many games come later
            "import rosters as RO; L = RO.lists; RO.lists = lambda a, d=None: L(min(a, '2026-12-29'), d)\n"
            "assert AV.moves('2026-12-29') == {}\n"
            "assert AV.moves('2026-12-30') == {'6583': ('GS', '2026-12-29'), '6589': ('WSH', '2026-12-29')}, AV.moves('2026-12-30')\n"
            "V, _ = AV.prepared('2026-12-30'); R = AV.roster(V, 'GS', '2026-12-30')\n"
            "assert '6583' in R.index and '6589' not in R.index\n"
            "assert AV._streaks('GS', '2026-12-30', R)['6583'] <= 3\n")
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]
