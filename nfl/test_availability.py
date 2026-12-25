"""Tests for the Dec 12 2026 fixes from the Model Reviewer (docs/whitepapers/review/nfl-injuries.md and
nfl-injuries-rereview.md).

    OMP_NUM_THREADS=1 python -m pytest -q nfl/test_availability.py

Finding 1: a failed download keeps the good files, and the posting code says when the flat rule was used.
Finding 6: the posted pick record comes from frozen picks; a model change does not rewrite it.
Re-review R1: posted picks are write-once. A re-render of a posted date, a repost after Thursday's game and a run with
  the model switched on leave every locked week of the ledger byte for byte; a render that never posts locks nothing.
Re-review R3: the shadow's pull has a time limit, so a host that hangs cannot hold up the post.
Re-review R4: a download must pass a header, season and row-count check before it replaces a good file.
No network: failing downloads go to a closed local port or a local server that never answers, successful ones to
file:// URLs. The ledger tests build a throwaway git repository under the test's temporary folder.
"""
import functools, json, os, pathlib, shutil, socket, subprocess, sys, threading, time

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


def _key(name):
    return next(k for k, pat in AV.FILES.items() if pathlib.Path(pat.format(y=0)).name.split("_0")[0] == name.rsplit("_", 1)[0])


def _csv(key, season, rows=200, tag="old"):
    """A small file in the shape of an nflverse release file: the columns Avail reads, every row from `season`."""
    cols = AV.REQUIRED[key] + ["note"]
    line = ",".join(str(season) if c == "season" else (tag if c == "note" else "1") for c in cols)
    return ",".join(cols) + "\n" + (line + "\n") * rows


def _fill(d, season, age_h=48, rows=200):
    d.mkdir(parents=True, exist_ok=True)
    for f in _files(season):
        y = int(f.rsplit("_", 1)[1][:4])
        p = d / f; p.write_text(_csv(_key(f), y, rows))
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
            p = src / pat.format(y=y); p.parent.mkdir(parents=True, exist_ok=True); p.write_text(_csv(k, y, 210, "new"))
    st = AV.ensure(SEASON, data_dir=data, rel=f"file://{src}")
    assert st["failed"] == [] and st["missing"] == []
    for f in _files(SEASON)[:4]:
        assert (data / f).read_text().rstrip().endswith(",new")          # this season's stale files replaced
    for f in _files(SEASON)[4:]:
        assert (data / f).read_text().rstrip().endswith(",old")          # last season's are kept (not stale)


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
def test_pick_ledger_is_frozen(monkeypatch):
    G = pd.read_csv(GAMES, low_memory=False)
    L = PR.grade(PR.ledger(SEASON), G)
    thru13 = PR.ledger_record(L[L.week <= 13])
    assert (thru13["su"], thru13["ats"]) == ("118-74", "93-83-7")      # the record printed on Dec 9
    assert set(L[L.week <= 13].source) == {"backtest"} and set(L[L.week == 14].source) == {"posted"}
    assert len(L[L.week == 14]) == 15
    # a model change does not move a frozen pick
    monkeypatch.setattr(S, "QB_PTS", 30.0)
    L2 = PR.grade(PR.ledger(SEASON), G)
    pd.testing.assert_frame_equal(L, L2)


# ---------------------------------------------------------------- R1: posted picks are write-once
DATES = ("2026-12-16", "2026-12-23")
TEAMS = ["DET", "MIN", "KC", "LV", "BUF", "NE", "PHI", "WAS", "SF", "SEA", "MIA", "NYJ", "PIT", "BAL", "LAC", "DEN",
         "GB", "CHI", "DAL", "NYG", "LA", "ARI", "TB", "NO", "CIN", "CLE", "HOU", "IND", "JAX", "TEN", "ATL", "CAR"]


def _picks(week, shift=0.0, model="flat quarterback rule", drop_first=False):
    """A preview's "posted_picks" for a 16-game week; shift moves every line, as a model change or new data would."""
    rows = []
    for i in range(16):
        a, h = TEAMS[2 * i], TEAMS[2 * i + 1]
        line = (i % 7) - 3 + 0.5 + shift
        rows.append({"season": SEASON, "week": week, "game_id": f"{SEASON}_{week}_{a}_{h}", "away": a, "home": h,
                     "pick": h if line > 0 else a, "win_pct": 50 + min(abs(round(line * 3)), 45), "our_line": line,
                     "market_line": float((i % 5) - 2), "model": model})
    return rows[1:] if drop_first else rows


def _git(repo, *a):
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *a],
                          check=True, capture_output=True, text=True).stdout


@pytest.fixture
def repo(tmp_path):
    """A throwaway clone-like tree: the real ledger file, one commit, and helpers that act like weekly.py (render),
    post.py --mode live (post: a marker with a URL) and the workflow's Record step (commit)."""
    if shutil.which("git") is None: pytest.skip("no git")
    r = tmp_path / "repo"
    for d in ("graphics/nfl/weekly", "graphics/posted", "nfl/data"): (r / d).mkdir(parents=True)
    rows = (PR.SEED.parent / f"pick_ledger_{SEASON}.csv").read_text().splitlines(True)   # through Week 14: the tests post Weeks 15 and 16
    (r / "nfl/data" / f"pick_ledger_{SEASON}.csv").write_text("".join(x for x in rows if x.split(",")[1] in ("week", *map(str, range(1, 15)))))
    _git(r, "init", "-q"); _git(r, "add", "-A"); _git(r, "commit", "-qm", "start")

    class T:
        root = r
        csv = r / "nfl/data" / f"pick_ledger_{SEASON}.csv"
        def render(self, date, picks): (r / f"graphics/nfl/weekly/nfl_schedule_{date}.json").write_text(json.dumps({"posted_picks": picks}))
        def post(self, date, url="https://x.com/i/status/1"):
            (r / f"graphics/posted/{date}-nfl-schedule.json").write_text(json.dumps({"x": url}))
        def unpost(self, date): (r / f"graphics/posted/{date}-nfl-schedule.json").unlink()
        def commit(self, msg="posted"): _git(r, "add", "-A"); _git(r, "commit", "-qm", msg)
        def lock(self, **kw): return PR.lock_posted(SEASON, path=self.csv, weekly_dir=r / "graphics/nfl/weekly",
                                                    posted_dir=r / "graphics/posted", repo=r, quiet=True, **kw)
        def week(self, w): return PR.ledger(SEASON, seed=self.csv).query("week == @w")
    return T()


def test_ledger_lock_appends_once(repo):
    before = repo.csv.read_bytes()
    repo.render(DATES[0], _picks(15)); repo.post(DATES[0]); repo.commit()
    assert list(repo.lock()) == [DATES[0]]
    after = repo.csv.read_bytes()
    assert after.startswith(before)                                      # Weeks 1-14 byte for byte
    w = repo.week(15)
    assert len(w) == 16 and set(w.source) == {"posted"} and set(w.posted) == {DATES[0]}
    assert repo.lock() == {} and repo.csv.read_bytes() == after          # a second lock changes nothing


def test_rerender_of_posted_date_keeps_locked_week(repo):
    """Reviewer case C: the Dec 9 preview re-rendered today. Week 14 is in the file; the new JSON does not reach it."""
    before = repo.csv.read_bytes()
    repo.render("2026-12-09", _picks(14, shift=3.5)); repo.post("2026-12-09"); repo.commit()
    assert repo.lock() == {} and repo.csv.read_bytes() == before
    # the same after a later week is locked and its date is re-rendered, committed or not
    repo.render(DATES[0], _picks(15)); repo.post(DATES[0]); repo.commit(); repo.lock()
    locked = repo.csv.read_bytes()
    repo.render(DATES[0], _picks(15, shift=2.0)); repo.lock()
    repo.commit("re-render"); repo.lock()
    assert repo.csv.read_bytes() == locked


def test_repost_after_thursday_keeps_whole_week(repo):
    """Reviewer case A: a repost after Thursday's game is final has 15 games, not 16. The week stays as first posted."""
    repo.render(DATES[0], _picks(15)); repo.post(DATES[0]); repo.commit(); repo.lock()
    locked = repo.csv.read_bytes()
    repo.unpost(DATES[0]); repo.commit("repost: delete the marker")      # how a repost PR works (daily-graphics.yml)
    repo.render(DATES[0], _picks(15, shift=1.0, drop_first=True)); repo.post(DATES[0], "https://x.com/i/status/2"); repo.commit()
    assert repo.lock() == {} and repo.csv.read_bytes() == locked
    assert len(repo.week(15)) == 16


def test_model_switched_on_does_not_rewrite_posted_week(repo):
    """Reviewer case B: a run with sim.AVAIL on re-renders a posted date, here before the ledger workflow has locked it.
    The lock reads the JSON as first posted (git), not the re-render, and posted_record counts the same rows."""
    first = _picks(15)
    repo.render(DATES[0], first); repo.post(DATES[0]); repo.commit()
    repo.render(DATES[0], _picks(15, shift=-2.5, model="player availability"))   # local re-render, not committed
    pend = repo.lock(dry=True)[DATES[0]]
    assert list(pend.our_line) == [x["our_line"] for x in first] and set(pend.model) == {"flat quarterback rule"}
    repo.commit("re-render with the model on")                            # even once that re-render is committed
    repo.lock()
    w = repo.week(15)
    assert list(w.sort_values("game_id").our_line) == [x["our_line"] for x in sorted(first, key=lambda x: x["game_id"])]
    locked = repo.csv.read_bytes()
    repo.render(DATES[0], _picks(15, shift=-2.5, model="player availability")); repo.post(DATES[0], "https://x.com/i/status/3"); repo.commit()
    assert repo.lock() == {} and repo.csv.read_bytes() == locked


def test_render_that_never_posts_locks_nothing(repo):
    """A dry run or local render writes the JSON but no marker (post.py writes one only in live mode, with a URL)."""
    before = repo.csv.read_bytes()
    repo.render(DATES[0], _picks(15)); repo.commit("dry run")
    assert repo.lock() == {}
    (repo.root / f"graphics/posted/{DATES[0]}-nfl-schedule.json").write_text("{}"); repo.commit("empty marker")
    assert repo.lock() == {}
    repo.render(DATES[1], _picks(16)); repo.post(DATES[1])                  # live marker, not committed yet
    assert repo.lock(dry=True) and repo.csv.read_bytes() == before        # dry: reported, nothing written
    assert list(repo.lock()) == [DATES[1]]
    assert len(repo.week(15)) == 0 and len(repo.week(16)) == 16


def test_lock_without_git_history_uses_working_tree(repo):
    """A shallow clone or no git: the working tree is read (the CI backstop before the ledger workflow runs)."""
    repo.render(DATES[0], _picks(15)); repo.post(DATES[0])
    assert list(repo.lock(use_git=False)) == [DATES[0]] and len(repo.week(15)) == 16


@pytest.mark.skipif(not GAMES.exists(), reason="no nfl/raw/games.csv")
def test_posted_record_counts_pending_week_without_writing(repo, monkeypatch):
    """weekly.py's record: a posted week not yet locked counts, from its first-posted lines, and no file is written."""
    G = pd.read_csv(GAMES, low_memory=False)
    wk = G[(G.season == SEASON) & (G.week == 13) & (G.game_type == "REG")]
    gids = set(PR.ledger(SEASON).query("week == 13").game_id)
    # pretend Week 13 was never in the file but posted live on Dec 2, then re-rendered with other lines
    keep = [l for l in repo.csv.read_text().splitlines(True) if ",13,2026_13_" not in l]
    repo.csv.write_text("".join(keep)); repo.commit("ledger without week 13")
    rows = PR.ledger(SEASON).query("week == 13")
    pk = [{k: (None if pd.isna(v) else v) for k, v in r.items() if k not in ("source", "posted")} for r in rows.to_dict("records")]
    repo.render("2026-12-02", pk); repo.post("2026-12-02"); repo.commit()
    repo.render("2026-12-02", [dict(r, our_line=-r["our_line"], pick=r["away"] if r["pick"] == r["home"] else r["home"]) for r in pk])
    monkeypatch.setattr(PR, "SEED", repo.csv.parent / "pick_ledger_{season}.csv")
    monkeypatch.setattr(PR, "WEEKLY", repo.root / "graphics/nfl/weekly"); monkeypatch.setattr(PR, "POSTED", repo.root / "graphics/posted")
    monkeypatch.setattr(PR, "REPO", repo.root)
    monkeypatch.setattr(PR, "lock_posted", functools.partial(PR.lock_posted, weekly_dir=repo.root / "graphics/nfl/weekly",
                                                             posted_dir=repo.root / "graphics/posted", repo=repo.root, quiet=True))
    before = repo.csv.read_bytes()
    rec = PR.posted_record(G, SEASON, 14)
    assert (rec["all"]["su"], rec["all"]["ats"]) == ("118-74", "93-83-7") and repo.csv.read_bytes() == before
    assert len(gids) == len(wk)


def test_ats_grading_matches_record():
    """The ledger's grading agrees with pick_record.record on the same lines."""
    P = pd.DataFrame({"line": [3.2, -1.1, 0.4, 6.0], "spread": [2.5, -1.0, 0.5, 6.0], "result": [7, -3, 1, 2]})
    L = pd.DataFrame({"game_id": list("abcd"), "home": "H", "away": "A", "pick": np.where(P.line > 0, "H", "A"),
                      "our_line": PR.half(P.line), "market_line": P.spread, "week": 1, "source": "backtest"})
    G = pd.DataFrame({"game_id": list("abcd"), "home_score": P.result.clip(lower=0), "away_score": (-P.result).clip(lower=0)})
    r1, r2 = PR.record(P), PR.ledger_record(PR.grade(L, G))
    assert (r1["su"], r1["ats"]) == (r2["su"], r2["ats"])


def test_spread_result():
    """Home favored by 9.5: a predicted 10-point home win takes the home side."""
    assert [PR.spread_result(m, 9.5, r) for m, r in ((10, 10), (10, 9), (7, 9), (7, 10))] == ["W", "L", "W", "L"]
    assert PR.spread_result(3, 3, 6) == "" and PR.spread_result(4, 3, 3) == "P"


@pytest.mark.skipif(not GAMES.exists(), reason="no nfl/raw/games.csv")
def test_week_15_matches_the_scorecard():
    """The preview's record and Model vs Eric: The Scorecard print the same model record (Eric, Dec 22 2026)."""
    r = PR.posted_record(pd.read_csv(GAMES, low_memory=False), SEASON, 16)["last"]
    assert (r["su"], r["ats"]) == ("11-4", "7-8-0")


# ---------------------------------------------------------------- R3: a time limit on the shadow's pull
@pytest.fixture
def hung_host():
    """A local server that accepts every connection and never answers, like a host that hangs."""
    srv = socket.socket(); srv.bind(("127.0.0.1", 0)); srv.listen(16); held = []
    def serve():
        while True:
            try: held.append(srv.accept()[0])
            except OSError: return
    threading.Thread(target=serve, daemon=True).start()
    yield f"http://127.0.0.1:{srv.getsockname()[1]}/nflverse"
    srv.close(); [c.close() for c in held]


def test_pull_stops_at_time_limit_and_keeps_files(tmp_path, hung_host):
    _fill(tmp_path, SEASON)
    before = {f: (tmp_path / f).read_bytes() for f in _files(SEASON)}
    t0 = time.monotonic()
    st = AV.ensure(SEASON, data_dir=tmp_path, rel=hung_host, budget_s=3, tries=1)
    took = time.monotonic() - t0
    assert took < 8, f"pull took {took:.1f} s against a 3 s limit"
    assert st["timed_out"] and sorted(st["failed"]) == sorted(_files(SEASON)[:4]) and st["missing"] == []
    assert all(v == "time limit reached" for v in st["why"].values())
    assert all((tmp_path / f).read_bytes() == b for f, b in before.items()) and not list(tmp_path.glob("*.part"))


def test_shadow_uses_short_budget_and_labels_fallback(tmp_path, hung_host, monkeypatch):
    seen = {}
    real = AV.ensure
    def ensure(season, **kw):
        seen.update(kw)
        return real(season, data_dir=tmp_path, rel=hung_host, **{**kw, "budget_s": 2})
    monkeypatch.setattr(AV, "ensure", ensure)
    t0 = time.monotonic()
    sh = S.shadow_margins(pd.DataFrame(), SEASON, pd.DataFrame(), pd.DataFrame())
    assert time.monotonic() - t0 < 8
    assert seen == {"budget_s": S.SHADOW_BUDGET_S, "tries": 1}            # one try, the shadow's own short limit
    assert f"time limit of {S.SHADOW_BUDGET_S} s reached" in sh["status"] and "no earlier copy" in sh["status"]   # falls back, says why
    assert S.SHADOW_BUDGET_S <= 60


# ---------------------------------------------------------------- R4: check a download before it replaces a good file
@pytest.mark.parametrize("bad,why", [
    ("<!DOCTYPE html><html><body>" + "rate limited " * 200 + "</body></html>\n", "header lacks"),   # 200 with an HTML page
    ("cut", "rows against"),                                                                         # fewer rows than on disk
    ("partial", "incomplete"),                                                                       # cut off mid-line
    ("season", "season other than"),                                                                 # last year's file
])
def test_bad_download_never_replaces_good_file(tmp_path, bad, why):
    data, src = tmp_path / "data", tmp_path / "src"
    _fill(data, SEASON)
    before = {f: (data / f).read_bytes() for f in _files(SEASON)}
    for k, pat in AV.FILES.items():
        p = src / pat.format(y=SEASON); p.parent.mkdir(parents=True, exist_ok=True)
        good = _csv(k, SEASON, 210, "new")
        p.write_text({"cut": _csv(k, SEASON, 60, "new"), "partial": good[:-7],
                      "season": _csv(k, SEASON - 1, 210, "new")}.get(bad, bad))
    st = AV.ensure(SEASON, data_dir=data, rel=f"file://{src}", tries=1)
    assert sorted(st["failed"]) == sorted(_files(SEASON)[:4])
    assert all(why in v for v in st["why"].values()), st["why"]
    assert all((data / f).read_bytes() == b for f, b in before.items()) and not list(data.glob("*.part"))


def test_check_download_passes_real_files():
    f = AV.DATA / f"injuries_{SEASON}.csv"
    if not f.exists(): pytest.skip("no local availability files")
    for k, pat in AV.FILES.items():
        for y in (SEASON - 1, SEASON):
            p = AV.DATA / pathlib.Path(pat.format(y=y)).name
            assert AV.check_download(p, k, y, old=p) is None
