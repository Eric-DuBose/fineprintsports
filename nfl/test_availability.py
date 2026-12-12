"""Tests for the Dec 12 2026 fixes from the Model Reviewer (docs/whitepapers/review/nfl-injuries-reviewer.md).

    OMP_NUM_THREADS=1 python -m pytest -q nfl/test_availability.py

Finding 1: a failed download keeps the good files, and the posting code says when the flat rule was used.
Finding 6: the posted pick record comes from frozen picks; a model change does not rewrite it.
No network: failing downloads go to a closed local port, successful ones to file:// URLs.
"""
import functools, json, os, pathlib, sys, time

import numpy as np, pandas as pd, pytest

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import availability as AV  # noqa: E402
import sim as S  # noqa: E402
import pick_record as PR  # noqa: E402

BAD = "http://127.0.0.1:9/nflverse"   # nothing listens on the discard port: every download fails at once
GAMES = ROOT / "raw/games.csv"
SEASON = 2026


def _files(season):
    return [pathlib.Path(AV.FILES[k].format(y=y)).name for y, ks in ((season, ("inj", "snap", "ros", "stats")),
                                                                      (season - 1, ("inj", "snap", "ros"))) for k in ks]


def _fill(d, season, text="old,good\n", age_h=48):
    d.mkdir(parents=True, exist_ok=True)
    for f in _files(season):
        p = d / f; p.write_text(text * 200)
        t = time.time() - age_h * 3600; os.utime(p, (t, t))


def test_failed_download_keeps_good_files(tmp_path):
    _fill(tmp_path, SEASON)
    before = {f: (tmp_path / f).read_text() for f in _files(SEASON)}
    st = AV.ensure(SEASON, data_dir=tmp_path, rel=BAD)
    assert sorted(st["failed"]) == sorted(_files(SEASON)[:4])          # this season's four were stale, all failed
    assert st["missing"] == []
    for f, txt in before.items():                                      # nothing deleted or truncated
        assert (tmp_path / f).read_text() == txt
    assert not list(tmp_path.glob("*.part"))                           # no half-written leftovers
    assert all(st["age_h"][f] >= 47 for f in _files(SEASON)[:4])


def test_successful_download_swaps_in_new_file(tmp_path):
    data, src = tmp_path / "data", tmp_path / "src"
    _fill(data, SEASON)
    for k, pat in AV.FILES.items():                                    # a fake release host on disk
        for y in (SEASON - 1, SEASON):
            p = src / pat.format(y=y); p.parent.mkdir(parents=True, exist_ok=True); p.write_text("new,data\n" * 200)
    st = AV.ensure(SEASON, data_dir=data, rel=f"file://{src}")
    assert st["failed"] == [] and st["missing"] == []
    for f in _files(SEASON)[:4]:
        assert (data / f).read_text().startswith("new,data")          # this season's stale files replaced
    for f in _files(SEASON)[4:]:
        assert (data / f).read_text().startswith("old,good")          # last season's are kept (not stale)


def test_failed_download_without_copy_reports_missing(tmp_path):
    st = AV.ensure(SEASON, data_dir=tmp_path, rel=BAD)
    assert sorted(st["missing"]) == sorted(_files(SEASON))


def test_load_availability_falls_back_and_says_so(tmp_path, monkeypatch):
    monkeypatch.setattr(AV, "ensure", functools.partial(AV.ensure, data_dir=tmp_path, rel=BAD))
    av, status = S.load_availability(SEASON)
    assert av is None and not S.avail_used(status) and "download failed" in status


def test_load_availability_uses_stale_copy_and_labels_it(monkeypatch):
    if not (AV.DATA / f"snap_counts_{SEASON}.csv").exists(): pytest.skip("no local availability files")
    real = AV.ensure
    def failing(season, **kw):   # the pull fails, the earlier copy is 30 hours old
        st = real(season, max_age_h=1e9)
        return {"failed": _files(season)[:1], "missing": [], "age_h": {**st["age_h"], _files(season)[0]: 30.0}}
    monkeypatch.setattr(AV, "ensure", failing)
    av, status = S.load_availability(SEASON)
    assert av is not None and S.avail_used(status) and "stale" in status and "30 hours" in status
    monkeypatch.setattr(AV, "ensure", lambda season, **kw: {"failed": _files(season)[:1], "missing": [], "age_h": {_files(season)[0]: 24 * 20.0}})
    av, status = S.load_availability(SEASON)
    assert av is None and "20 days old" in status


@pytest.mark.skipif(not GAMES.exists(), reason="no nfl/raw/games.csv")
def test_sim_run_and_weekly_label_the_fallback(monkeypatch, capsys):
    import weekly as WK
    monkeypatch.setattr(S, "AVAIL", True)
    monkeypatch.setattr(S, "load_availability", lambda season, **kw: (None, "download failed and no earlier copy of x.csv"))
    WK._SIM.clear(); WK.N_SIM = 200
    R = WK.sim_for(str(GAMES))
    out = capsys.readouterr().out
    assert "WARNING" in out and "flat" in out
    assert R["availability"].startswith("download failed")
    assert WK.fallback(R) and WK.model_note(R) == {"qb_rule": "flat", "availability": R["availability"], "fallback": True}
    monkeypatch.setattr(S, "AVAIL", False)   # the shipped setting: the flat rule is the posted line, not a fallback
    assert not WK.fallback(R)
    WK._SIM.clear()


@pytest.mark.skipif(not GAMES.exists(), reason="no nfl/raw/games.csv")
def test_pick_ledger_is_frozen(tmp_path, monkeypatch):
    G = pd.read_csv(GAMES, low_memory=False)
    L = PR.grade(PR.ledger(SEASON, weekly_dir=tmp_path, posted_dir=tmp_path), G)
    thru13 = PR.ledger_record(L[L.week <= 13])
    assert (thru13["su"], thru13["ats"]) == ("118-74", "93-83-7")      # the record printed on Dec 9
    assert set(L[L.week <= 13].source) == {"backtest"} and set(L[L.week == 14].source) == {"posted"}
    # a model change does not move a frozen pick
    monkeypatch.setattr(S, "QB_PTS", 30.0)
    L2 = PR.grade(PR.ledger(SEASON, weekly_dir=tmp_path, posted_dir=tmp_path), G)
    pd.testing.assert_frame_equal(L, L2)
    # a preview's own lines count only once it has actually posted
    wk = tmp_path / "weekly"; ps = tmp_path / "posted"; wk.mkdir(); ps.mkdir()
    row = {"season": SEASON, "week": 15, "game_id": "2026_15_DET_MIN", "away": "DET", "home": "MIN", "pick": "MIN",
           "win_pct": 55, "our_line": 1.5, "market_line": -1.0, "model": "flat quarterback rule"}
    (wk / "nfl_schedule_2026-12-16.json").write_text(json.dumps({"posted_picks": [row]}))
    assert "2026_15_DET_MIN" not in set(PR.ledger(SEASON, weekly_dir=wk, posted_dir=ps).game_id)
    (ps / "2026-12-16-nfl-schedule.json").write_text("{}")
    L3 = PR.ledger(SEASON, weekly_dir=wk, posted_dir=ps)
    assert L3[L3.game_id == "2026_15_DET_MIN"].iloc[0].source == "posted"


def test_ats_grading_matches_record():
    """The ledger's grading agrees with pick_record.record on the same lines."""
    P = pd.DataFrame({"line": [3.2, -1.1, 0.4, 6.0], "spread": [2.5, -1.0, 0.5, 6.0], "result": [7, -3, 1, 2]})
    L = pd.DataFrame({"game_id": list("abcd"), "home": "H", "away": "A", "pick": np.where(P.line > 0, "H", "A"),
                      "our_line": PR.half(P.line), "market_line": P.spread, "week": 1, "source": "backtest"})
    G = pd.DataFrame({"game_id": list("abcd"), "home_score": P.result.clip(lower=0), "away_score": (-P.result).clip(lower=0)})
    r1, r2 = PR.record(P), PR.ledger_record(PR.grade(L, G))
    assert (r1["su"], r1["ats"]) == (r2["su"], r2["ats"])
