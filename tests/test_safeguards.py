"""Eric, Dec 22 2026: "This can never happen again." No test, pull request or branch may use the live X sign-in, no pull request
may make a paid call, X never gets old recaps, and the post watch notices anything missing."""
import datetime as dt, json, pathlib, re, sys

import pytest, yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "social"), str(ROOT / "nhl/game")]
import fresh, post, watch   # noqa: E402

UTC = dt.timezone.utc
FLOWS = sorted((ROOT / ".github/workflows").glob("*.yml"))
PAID = ("ANTHROPIC_API_KEY", "ODDS_API_KEY")


def triggers(w):
    on = w.get("on", w.get(True))   # YAML reads a bare "on" as true
    return {on} if isinstance(on, str) else set(on)


def envs(w):
    """(job, every env mapping in it)"""
    for name, job in w["jobs"].items():
        for e in [w.get("env"), job.get("env")] + [s.get("env") for s in job.get("steps", [])]:
            if e: yield job, e


@pytest.mark.parametrize("f", FLOWS, ids=lambda f: f.name)
def test_pull_requests_make_no_paid_calls(f):
    w = yaml.safe_load(f.read_text())
    if not triggers(w) & {"pull_request", "pull_request_target"}: return
    for job, e in envs(w):
        for k in PAID:
            if k not in e: continue
            assert "event_name != 'pull_request'" in str(e[k]) + str(job.get("if", "")), f"{f.name}: {k} reaches pull requests"


@pytest.mark.parametrize("f", FLOWS, ids=lambda f: f.name)
def test_every_job_that_signs_in_to_x_can_save_the_new_code(f):
    w = yaml.safe_load(f.read_text())
    for job, e in envs(w):
        if "X_REFRESH_TOKEN" in e:
            assert {"X_SAVE_GH_TOKEN", "NEW_REFRESH_FILE", "CAN_SAVE_TOKEN"} <= set(e), f.name
            assert any("save_x_token.sh" in str(s.get("run")) for s in job["steps"]), f.name


def sign_in(monkeypatch, tmp_path, check=True, **env):
    calls = []
    base = dict(X_CLIENT_ID="i", X_CLIENT_SECRET="s", X_REFRESH_TOKEN="old", CAN_SAVE_TOKEN="1", NEW_REFRESH_FILE=str(tmp_path / "rt"),
                X_SAVE_GH_TOKEN="t", GITHUB_ACTIONS="true", GITHUB_REF="refs/heads/main", GITHUB_EVENT_NAME="schedule")
    for k, v in {**base, **env}.items(): monkeypatch.setenv(k, v)
    monkeypatch.delenv("X_REFRESH_TOKEN_FRESH", raising=False)
    class R:
        status_code = 200
        def json(self): return {"access_token": "acc", "refresh_token": "next"}
    monkeypatch.setattr(post, "_X_ACCESS", None)
    monkeypatch.setattr(post, "save_token", lambda *a: calls.append("check" if a == ("--check",) else "save") or check)
    monkeypatch.setattr(post.requests, "post", lambda *a, **k: calls.append("sign in") or R())
    return post.x_token(), calls


def test_sign_in_is_proved_then_used_then_saved(monkeypatch, tmp_path):
    (at, err), calls = sign_in(monkeypatch, tmp_path)
    assert at == "acc" and calls == ["check", "sign in", "save"]


@pytest.mark.parametrize("env", [dict(GITHUB_REF="refs/heads/claude/x"), dict(GITHUB_EVENT_NAME="pull_request"), dict(X_SAVE_GH_TOKEN="")])
def test_no_sign_in_from_a_branch_a_pull_request_or_without_a_way_to_save(monkeypatch, tmp_path, env):
    (at, err), calls = sign_in(monkeypatch, tmp_path, **env)
    assert at is None and "not used" in err and "sign in" not in calls


def test_no_sign_in_when_the_test_save_fails(monkeypatch, tmp_path):
    (at, err), calls = sign_in(monkeypatch, tmp_path, check=False)
    assert at is None and calls == ["check"]


def test_a_dry_run_never_signs_in(monkeypatch, tmp_path):
    monkeypatch.setattr(post, "x_token", lambda: pytest.fail("signed in"))
    assert post.x_post(tmp_path / "a.png", "t", "a", live=False) is None


def test_x_gets_current_recaps_only():
    day = dt.date(2026, 12, 21)
    assert not fresh.x_too_old(day, dt.datetime(2026, 12, 22, 16, 59, tzinfo=UTC))   # 11:59 AM ET the next day
    assert fresh.x_too_old(day, dt.datetime(2026, 12, 22, 17, 0, tzinfo=UTC))
    late = dt.datetime(2026, 12, 22, 18, 0, tzinfo=UTC)
    assert fresh.finished({"bluesky": "u"}, day, late) and not fresh.finished({}, day, late) and not fresh.finished({"bluesky": "u"}, "2026-12-22", late)


def test_a_stuck_recap_never_blocks_the_line():
    due = [(False, "d", "stuck"), (False, "d", "zeta"), (True, "d", "half")]
    t0 = dt.datetime(2026, 12, 22, tzinfo=UTC)
    seen = {fresh.pick(due, t0 + dt.timedelta(minutes=10 * i))[2] for i in range(9)}
    assert seen == {"stuck", "zeta", "half"}


@pytest.fixture
def board(monkeypatch, tmp_path):
    """One NHL game at 7 PM ET on Dec 22, on both platforms."""
    monkeypatch.setattr(watch, "ROOT", tmp_path); (tmp_path / "graphics/posted").mkdir(parents=True)
    start = dt.datetime(2026, 12, 23, 0, 0, tzinfo=UTC)
    monkeypatch.setattr(watch, "nhl_games", lambda day: [(1, "BOS at NYI", start, ["x", "bluesky"])] if day == dt.date(2026, 12, 22) else [])
    def put(name, **d): (tmp_path / f"graphics/posted/{name}.json").write_text(json.dumps(d))
    return put, start


def test_watch_warns_before_puck_drop_and_after(board):
    put, start = board; day = dt.date(2026, 12, 22); before = start - dt.timedelta(minutes=45)
    assert watch.previews(start - dt.timedelta(minutes=90), day) == []
    assert watch.previews(before, day)[0].startswith("AT RISK: NHL preview BOS at NYI (7:00 PM ET) is not on X and Bluesky")
    put("nhl-preview-1", bluesky_done=True)
    assert "not on X yet" in watch.previews(before, day)[0] and watch.previews(start, day)[0].startswith("MISSING")
    put("nhl-preview-1", bluesky_done=True, x_done=True)
    assert watch.previews(before, day) == []


def test_watch_flags_a_missing_recap_and_an_x_outage(board):
    put, start = board; night = start + dt.timedelta(hours=4.5); day = dt.date(2026, 12, 22)
    assert watch.recap("NHL", "BOS at NYI", start, day, "nhl-game-1", {}, night) == ["MISSING: NHL recap BOS at NYI (2026-12-22) is not on X and Bluesky. It was never built"]
    for i in (1, 2): put(f"nhl-game-{i}", bluesky="u", updated_at=(night - dt.timedelta(minutes=10 * i)).isoformat())
    assert "not X" in watch.health(night)[0]
    for i in (1, 2): put(f"nhl-game-{i}", bluesky="u", x_skipped="too old for X", updated_at=(night - dt.timedelta(minutes=10 * i)).isoformat())
    assert watch.health(night) == []   # late recaps left off X on purpose are not an outage


def test_watch_flags_an_empty_api_balance(board):
    put, start = board
    put("nhl-game-1", x="u", bluesky="u", updated_at=start.isoformat(), copy_editor=dict(verdict="UNCHECKED", problems=["Your credit balance is too low"]))
    assert "out of credit" in watch.health(start + dt.timedelta(hours=1))[0]


def test_the_caption_test_is_manual_and_capped():
    w = yaml.safe_load((ROOT / ".github/workflows/copyedit-samples.yml").read_text())
    assert triggers(w) == {"workflow_dispatch"}
    src = (ROOT / "scripts/copyedit_sample.py").read_text()
    assert "MAX = 25 " in src and "min(n, MAX)" in src


@pytest.mark.parametrize("sport", ["nhl", "nba", "nfl"])
def test_a_queued_recap_run_starts_from_the_newest_main(sport):
    """Dec 22 2026: a run that waited in line rebuilt two recaps the run before it had just built, and its commit was refused."""
    w = yaml.safe_load((ROOT / f".github/workflows/{sport}-live.yml").read_text())
    first = next(s for s in w["jobs"]["build"]["steps"] if "checkout" in str(s.get("uses")))
    assert "'main'" in first["with"]["ref"]


def test_watch_expects_a_one_off_instead_of_standings(board, tmp_path):
    put, _ = board
    day = dt.date(2026, 12, 23); noon = dt.datetime(2026, 12, 23, 17, tzinfo=dt.timezone.utc)   # noon ET, a game the night before
    assert any("standings graphic" in x for x in watch.daily(noon, day))
    (tmp_path / "graphics/nhl/special").mkdir(parents=True); (tmp_path / f"graphics/nhl/special/{day}.json").write_text("{}")
    assert [x for x in watch.daily(noon, day) if "NHL" in x or x.startswith("MISSING: standings")] == [f"MISSING: the one-off NHL post for {day} is not on X and Bluesky and X (the reply) and Bluesky (the reply) (due by 10:45 ET)"]
    put(f"{day}-nhl-special", x="u", bluesky="u", x_reply="u", bluesky_reply="u")
    assert not [x for x in watch.daily(noon, day) if "NHL" in x or x.startswith("MISSING: standings")]


def test_a_held_nba_recap_is_tried_again_and_turns_the_run_red(monkeypatch, tmp_path):
    """Dec 23 2026: Jazz at Knicks and Rockets at 76ers were held once at 10:12 PM (ESPN's play-by-play was short), never tried again,
    and every run after that was green."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("nba_live", ROOT / "nba/live.py"); live = importlib.util.module_from_spec(spec)
    monkeypatch.syspath_prepend(str(ROOT / "nba")); spec.loader.exec_module(live)
    monkeypatch.setattr(live, "GFX", tmp_path); day = dt.date(2026, 12, 23); (tmp_path / str(day)).mkdir()
    put = lambda gid, **d: (tmp_path / f"{day}/{gid}.json").write_text(json.dumps(d))
    put("1", status="held: play-by-play final does not match the official final", detail="short by 4"); put("2", status="auto")
    put("3", status="held: caption fits X")
    assert [live.has_recap(g, str(day)) for g in "1234"] == [False, True, True, False]
    assert [x[:12] for x in live.held(day)] == ["1 2026-12-23", "3 2026-12-23"] == [x[:12] for x in live.held(day + dt.timedelta(days=1))]
    assert live.held(day + dt.timedelta(days=2)) == []
    w = yaml.safe_load((ROOT / ".github/workflows/nba-live.yml").read_text())["jobs"]
    assert "exit 1" in w["alarm"]["steps"][0]["run"] and w["post"]["needs"] == "build"   # red, but the other games still post


def test_the_daily_check_reads_the_post_watch():
    src = (ROOT / "scripts/content_check.py").read_text()
    assert "Posts at risk or missing" in src and '"post watch"' in src


def test_missing_nba_plays_are_added_only_when_they_make_the_final_right(monkeypatch):
    """Jazz at Knicks, Dec 23 2026: ESPN's feed lacked a three and a free throw."""
    monkeypatch.syspath_prepend(str(ROOT / "nba")); import parse
    row = dict(game_id="401910178", home="NY", away="UTAH", home_score=0, away_score=6)
    play = lambda seq, v: dict(game_id="401910178", seq=seq, team="UTAH", scoring=True, value=v, x=1, y=1)
    short = [play("117", 1), play("189", 1)]
    fixed = parse.fix_plays(row, short)
    assert [p["seq"] for p in fixed] == ["117", "118", "189", "190"] and fixed[1]["x"] == ""
    assert parse.fix_plays(row, fixed) is fixed                                  # ESPN caught up: nothing added twice
    assert parse.fix_plays({**row, "away_score": 9}, short) is short             # still not right: stays held
    assert parse.fix_plays({**row, "game_id": "1"}, short) is short


def test_watch_covers_the_weekly_nfl_cards(board, tmp_path):
    pd = pytest.importorskip("pandas")
    G = pd.DataFrame([dict(season=2026, game_type="REG", week=w, gameday=d) for w, d in ((15, "2026-12-21"), (16, "2026-12-24"), (16, "2026-12-28"))])
    at = lambda d, h, m=0: dt.datetime(2026, 12, d, h, m, tzinfo=watch.ET)
    look = lambda t: watch.nfl_cards(t, t.date(), G)
    put = lambda n, **k: (tmp_path / f"graphics/posted/{n}.json").write_text(json.dumps(k))
    assert look(at(24, 16, 30)) == [] and "Super Bowl odds card for 2026-12-24" in look(at(24, 17, 30))[0]
    put("2026-12-24-nfl-odds", x="u", bluesky="u"); assert look(at(24, 17, 30)) == []
    assert "Scorecard, Week 15," in look(at(22, 13, 5))[0] and look(at(22, 12)) == []
    put("nfl-2026_15_scorecard", bluesky="u"); assert "not on X" in look(at(22, 13, 5))[0]
    assert look(at(28, 12)) == []   # nothing to clinch, so no card was built
    (tmp_path / "graphics/nfl/weekly").mkdir(parents=True); (tmp_path / "graphics/nfl/weekly/nfl_clinch_2026-12-28.json").write_text("{}")
    assert "built but not on X and Bluesky" in look(at(28, 12))[0]


def test_every_posting_workflow_is_in_the_daily_check():
    """A workflow that posts (it signs in to X or Bluesky) must be one the morning check looks at."""
    src = (ROOT / "scripts/content_check.py").read_text()
    words = re.findall(r'"([^"]+)"', src.split("POSTING = (")[1].split(")")[0])
    for f in FLOWS:
        t = f.read_text(); name = re.search(r"^name: (.+)$", t, re.M)[1].lower()
        if "environment: social-post" in t and "schedule:" in t: assert any(w in name for w in words), name


def test_watch_runs_before_last_nights_standings_exist(monkeypatch):
    """Dec 26 2026: after midnight the standings file for yesterday isn't written yet, and 17 watch runs failed on it."""
    import preview_thread as T
    day = dt.date(2026, 12, 26)
    def missing(*a, **k):
        raise FileNotFoundError("data/standings_2026-12-25.csv")
    monkeypatch.setattr(T, "full_games", missing)
    games = watch.nhl_games(day)
    assert games and all(("x" in w) == bool(set(who.split(" at ")) & T.ALWAYS_FULL) for _, who, _, w in games)


def test_the_daily_check_does_not_cry_wolf(tmp_path, monkeypatch):
    """Dec 28 2026: cards Eric posts on X by hand, and the post watch going red over its own open issue, both read as problems."""
    import datetime as dt, json, shutil, subprocess, sys
    (tmp_path / "scripts").mkdir(); (tmp_path / "graphics/posted").mkdir(parents=True); (tmp_path / "bin").mkdir()
    shutil.copy(ROOT / "scripts/content_check.py", tmp_path / "scripts")
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    (tmp_path / "graphics/posted/promo-card.json").write_text(json.dumps({"x": "by hand (Eric)", "bluesky": "https://b", "updated_at": now}))
    gh = tmp_path / "bin/gh"
    gh.write_text(f"""#!{sys.executable}
import sys
if "/issues" in sys.argv[2]: print("- HELD: NFL recap A at B")
else: print("Post watch\\tfailure\\t{now}\\tmain\\tschedule")
""")
    gh.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}:/usr/bin:/bin")
    r = subprocess.run([sys.executable, "-I", "scripts/content_check.py"], cwd=tmp_path, capture_output=True, text=True)
    assert r.returncode == 1 and "HELD: NFL recap A at B" in r.stdout
    assert "by hand" not in r.stdout and "note: workflow 'Post watch'" in r.stdout
    assert " - workflow 'Post watch'" not in r.stdout
