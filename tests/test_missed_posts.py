"""Missed posts, Dec 22 to 28 2026: the causes that came back, and telling Eric right away."""
import datetime as dt, json, pathlib, re, sys

import pytest
import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "social"), str(ROOT)]
import alert, post, watch   # noqa: E402
from visual import fit   # noqa: E402

FLOWS = {f.name: yaml.safe_load(f.read_text()) for f in (ROOT / ".github/workflows").glob("*.yml")}
ET = watch.ET
NOW = dt.datetime(2026, 12, 28, 22, 5, tzinfo=dt.timezone.utc)


# ---------- pages that run off the bottom
def page(tmp_path, extra):
    f = tmp_path / "p.html"
    f.write_text(f'<!doctype html><html><head><style>*{{margin:0}}html,body,.card{{width:1200px;height:1500px}}.card{{display:flex;flex-direction:column}}'
                 f'p{{flex:none}}</style></head><body><div class="card"><p style="height:{1400 + extra}px">Top</p><p style="height:60px;font-size:40px">Bottom</p></div></body></html>')
    return f


def test_a_page_that_fits_is_drawn_as_it_is_and_a_long_one_a_little_smaller(tmp_path):
    from PIL import Image
    out = tmp_path / "p.png"
    assert fit.shot(page(tmp_path, 0), out) == 1 and Image.open(out).size == (2400, 3000)
    assert .9 <= fit.shot(page(tmp_path, 130), out) < 1 and Image.open(out).size == (2400, 3000)


def test_a_page_that_cannot_fit_is_never_saved(tmp_path):
    with pytest.raises(SystemExit, match="runs off the bottom"):
        fit.shot(page(tmp_path, 900), tmp_path / "p.png")
    assert not (tmp_path / "p.png").exists()


def test_the_unmeasured_pages_use_it():
    for f in ("nba/standings.py", "nfl/weekly.py", "nfl/scorecard.py"):
        assert "fit.shot(" in (ROOT / f).read_text() and "--screenshot" not in (ROOT / f).read_text(), f


# ---------- hours of warning
@pytest.fixture
def day(monkeypatch, tmp_path):
    monkeypatch.setattr(watch, "ROOT", tmp_path); (tmp_path / "graphics/posted").mkdir(parents=True)
    d = dt.date(2026, 12, 28); tip = {"h": 19}
    monkeypatch.setattr(watch, "nhl_games", lambda x: [])
    monkeypatch.setattr(watch, "nba_games", lambda x: [("NOP at TOR", dt.datetime(x.year, x.month, x.day, tip["h"], 30, tzinfo=ET))])
    return d, tip, lambda h, m=0: dt.datetime(2026, 12, 28, h, m, tzinfo=ET)


def test_a_graphic_that_was_not_built_is_reported_in_the_morning(day, tmp_path):
    d, _, at = day
    out = watch.unbuilt(at(8, 30), d)
    assert "AT RISK: nba tonight graphic for 2026-12-28 is not built yet, and it has to be out by 17:30 ET" in out and len(out) == 2
    for k in ("standings", "tonight"):
        f = tmp_path / watch.BUILT[f"nba-{k}"][1].format(d=d); f.parent.mkdir(parents=True); f.write_bytes(b"x")
    assert watch.unbuilt(at(8, 30), d) == [] and watch.unbuilt(at(7), d) == []


def test_a_missing_post_is_reported_half_an_hour_after_its_time(day):
    d, tip, at = day
    kind = lambda t: [x for x in watch.daily(t, d) if "nba tonight" in x]
    assert not kind(at(17, 20)) and "due by 17:30 ET" in kind(at(17, 31))[0]
    tip["h"] = 13
    assert "due by 12:35 ET" in kind(at(12, 40))[0]


def test_a_held_recap_is_reported_as_soon_as_it_is_held():
    kick = dt.datetime(2026, 12, 27, 20, 20, tzinfo=ET); look = lambda cap: watch.recap("NFL", "JAX at DAL", kick, kick.date(), None, cap, kick + dt.timedelta(hours=3.5))
    assert look({"status": "held: model QC"}) == ["HELD: NFL recap JAX at DAL (2026-12-27): held: model QC"] and look({}) == []


def test_one_bad_answer_from_github_is_not_an_alarm(monkeypatch):
    import pandas as pd
    calls = []
    def read_csv(url, **k):
        calls.append(url)
        if len(calls) < 4: raise OSError("HTTP Error 503: Backend.max_conn reached")
        return "games"
    monkeypatch.setattr(pd, "read_csv", read_csv); monkeypatch.setattr(watch.time, "sleep", lambda s: None); watch.nfl_schedule.cache_clear()
    assert watch.nfl_schedule() == "games" and len(set(calls)) == 2
    watch.nfl_schedule.cache_clear()


# ---------- the alert
@pytest.fixture
def github(monkeypatch):
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r"); monkeypatch.setenv("GITHUB_REPOSITORY_OWNER", "Eric-DuBose")
    sent, state = [], {"issues": [], "pulls": []}
    def call(path, *args, body=None):
        if path.startswith("issues?"): return state["issues"]
        if path.startswith("pulls?"): return state["pulls"]
        sent.append((path, body))
    return call, sent, state


def test_the_alert_names_eric_and_speaks_once_per_problem(github):
    call, sent, state = github
    assert alert.tell(["- HELD: a"], call) == "opened"
    assert sent[0][1]["assignees"] == ["Eric-DuBose"] and "@Eric-DuBose" in sent[0][1]["body"]
    state["issues"] = [{"title": alert.TITLE, "number": 7, "body": sent[0][1]["body"]}]; sent.clear()
    assert alert.tell(["- HELD: a"], call) == "no new line, no message" and sent == []
    assert alert.tell(["- HELD: a", "- MISSING: b"], call) == "commented"
    said = sent[-1][1]["body"]
    assert "MISSING: b" in said and "HELD: a" not in said and "@Eric-DuBose" in said   # only what is new
    state["issues"][0]["body"] = "- HELD: a\r\n- MISSING: b\r\n\r\n@Eric-DuBose"; sent.clear()
    assert alert.tell(["- MISSING: b"], call) == "no new line, no message" and len(sent) == 1   # the list shrinks quietly
    sent.clear(); assert alert.tell([], call) == "closed" and sent[-1][1] == {"state": "closed"}


def test_each_new_problem_also_wakes_claude_in_the_project(github):
    call, sent, state = github; told = lambda: [b["body"] for p, b in sent if p == "issues/40/comments"]
    state["pulls"] = [{"title": "Something else", "number": 39}, {"title": alert.RELAY, "number": 40}]
    alert.tell(["- HELD: a"], call); assert told() == ["- HELD: a"]
    state["issues"] = [{"title": alert.TITLE, "number": 7, "body": "- HELD: a\n\n@Eric-DuBose"}]; sent.clear()
    alert.tell(["- HELD: a"], call); assert told() == []
    alert.tell(["- HELD: a", "- MISSING: b"], call); assert told() == ["- MISSING: b"]
    def down(path, *a, **k):
        if path.startswith("pulls?"): raise RuntimeError("503")
        return call(path, *a, **k)
    state["issues"] = []; assert alert.tell(["- HELD: c"], down) == "opened"   # the GitHub issue never depends on it
    assert FLOWS["post-watch.yml"]["permissions"]["pull-requests"] == "write"


def runs(**by_file):
    """Fake GitHub: conclusion lists, newest first."""
    def call(path, *a, **k):
        if "/jobs" in path: return {"total_count": 0 if "/999/" in path else 1}
        f = path.split("/")[2]
        out = []
        for i, c in enumerate(by_file.get(f.removesuffix(".yml").replace("-", "_"), ["success"])):
            out.append(dict(id=999 if c == "replaced" else i, name=f, status="completed" if c != "retry" else "queued", event="workflow_dispatch" if c == "retry" else "schedule",
                            conclusion={"replaced": "cancelled", "hung": "cancelled"}.get(c, c), created_at=(NOW - dt.timedelta(minutes=20 * i + 5)).isoformat()))
        return {"workflow_runs": out}
    return call


def test_failed_runs_are_reported_but_not_the_ones_that_fix_themselves(github):
    f = lambda **k: alert.failing(NOW, runs(**k))
    assert f() == []
    assert "FAILED: nba-post.yml, the latest run failed" in f(nba_post=["failure", "success"])[0]
    assert f(nba_live=["failure", "success"]) == [] and len(f(nba_live=["failure", "failure"])) == 1   # tries again every 10 minutes
    assert f(nba_post=["retry", "failure"]) == []                                                     # the X clash retry is on its way
    assert f(nba_post=["replaced", "success"]) == [] and "stopped before it finished" in f(nba_post=["hung", "success"])[0]


def test_every_posting_workflow_reports_a_failure_at_once():
    named = FLOWS["post-watch.yml"][True]["workflow_run"]["workflows"]
    assert {FLOWS[f]["name"] for f in alert.WORKFLOWS} == set(named)
    for f, w in FLOWS.items():
        text = (ROOT / ".github/workflows" / f).read_text()
        if "social/post.py" in text and "schedule" in (w[True] or {}): assert f in alert.WORKFLOWS, f


# ---------- hung downloads, X clashes, Bluesky errors
def test_a_hung_download_cannot_stop_posting():
    """Dec 28 2026: a checkout hung for 80 minutes. In a posting job it would have held the one posting lock for GitHub's limit of six hours."""
    for f in alert.WORKFLOWS:
        w = FLOWS[f]
        assert w["env"]["GIT_HTTP_LOW_SPEED_TIME"] == "120", f   # 30 cut off healthy downloads (Dec 31 2026)
        for name, j in w["jobs"].items(): assert j.get("timeout-minutes", 999) <= 100, (f, name)
        if "post" in w["jobs"]: assert w["jobs"]["post"]["timeout-minutes"] <= 30, f


def test_every_scheduled_poster_goes_again_after_an_x_clash():
    for f in alert.WORKFLOWS:
        t = (ROOT / ".github/workflows" / f).read_text()
        if "social/post.py" not in t: continue
        assert f"gh workflow run {f}" in t and FLOWS[f]["permissions"]["actions"] == "write", f


def test_bluesky_server_errors_are_tried_again(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    R = lambda c: type("R", (), {"status_code": c})()
    seq = [R(502), R(502), R(200)]; assert post.bsky_send(lambda: seq.pop(0)).status_code == 200
    seq = [R(400), R(200)]; assert post.bsky_send(lambda: seq.pop(0)).status_code == 400
    src = (ROOT / "social/post.py").read_text()
    assert not re.search(r"bsky_send\([^\n]*createRecord", src)   # the post itself is sent once


# ---------- held NFL recaps
def test_a_held_nfl_recap_is_looked_at_again_and_waits_for_eric(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(ROOT / "nfl")); import live
    if not hasattr(live, "to_recheck"): sys.modules.pop("live"); import live   # another sport's live.py was loaded first
    gfx = tmp_path / "graphics/nfl"; (gfx / "2026-12-27").mkdir(parents=True); (gfx / "weekly").mkdir(); (tmp_path / "graphics/posted").mkdir()
    monkeypatch.setattr(live, "GFX", gfx); monkeypatch.setattr(live, "ROOT", tmp_path / "nfl")
    c = gfx / "2026-12-27/2026_16_JAX_DAL.json"; put = lambda **k: c.write_text(json.dumps(k))
    today = dt.date(2026, 12, 28)
    put(status="held: model QC (Dak Prescott: house EPA +5.3 vs. nflverse -1.7)"); assert [g for g, _ in live.to_recheck(today)] == ["2026_16_JAX_DAL"]
    assert live.to_recheck(today + dt.timedelta(days=5)) == []
    put(status="held: fits on the page"); assert live.to_recheck(today) == []
    put(status="draft", rechecked="2026-12-28T12:41:00+00:00", png="x.png"); assert live.to_recheck(today) == []
    monkeypatch.syspath_prepend(str(ROOT / "social")); live.next_post()   # a draft is never picked up by the automatic queue
    monkeypatch.setattr(watch, "ROOT", tmp_path)
    kick = dt.datetime(2026, 12, 27, 20, 20, tzinfo=ET)
    line = watch.recap("NFL", "JAX at DAL", kick, today - dt.timedelta(days=1), "nfl-2026_16_JAX_DAL", json.loads(c.read_text()), kick + dt.timedelta(hours=13))
    assert line[0].startswith("READY: NFL recap JAX at DAL") and "game 2026_16_JAX_DAL" in line[0]


def test_the_recheck_posts_nothing_and_pays_for_nothing():
    t = (ROOT / ".github/workflows/nfl-recheck.yml").read_text()
    assert "secrets." not in t and "post.py" not in t
