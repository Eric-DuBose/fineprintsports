"""Jan 1 2027: the first tip was 5:00 PM ET and the NBA Tonight post was due at 5:00, so it would have gone out after the game started."""
import datetime as dt, pathlib, re, subprocess, sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "social")]
import wait_for_report as W  # noqa: E402


def plan(cron, tip, tmp_path):
    """The kind the workflow's own plan step picks for this cron and first tip."""
    y = yaml.safe_load((ROOT / ".github/workflows/nba-post.yml").read_text())
    run = next(s["run"] for s in y["jobs"]["post"]["steps"] if s.get("id") == "plan")
    for a, b in (("github.event.schedule", cron), ("github.event_name", "schedule"), ("inputs.date", "2027-01-01"), ("vars.POST_MODE || 'dry'", "dry")): run = run.replace("${{ " + a + " }}", b)
    run = re.sub(r"\$\{\{.*?\}\}", "", run)
    (tmp_path / "nba/data").mkdir(parents=True, exist_ok=True); (tmp_path / "nba/data/slate_2027-01-01.csv").write_text(f"away,home,time_et\nSAS,WAS,{tip}\nBOS,UTA,9:30\n")
    out = tmp_path / "o"; out.write_text("")
    subprocess.run(["bash", "-e", "-c", run], cwd=tmp_path, env={"GITHUB_OUTPUT": str(out), "PATH": "/usr/bin:/bin:/usr/local/bin"}, check=True, capture_output=True)
    return dict(x.split("=", 1) for x in out.read_text().split())["kind"]


def test_each_first_tip_has_one_send_before_it(tmp_path):
    for tip, sends in (("1:00", "5 17"), ("4:30", "5 17"), ("5:00", "0 21"), ("5:30", "0 21"), ("7:00", None)):
        got = [c for c in ("5 17", "0 21") if plan(c + " * * *", tip, tmp_path) == "nba-tonight"]
        assert got == ([sends] if sends else []), tip


def test_the_wait_for_the_report_ends_before_a_five_pm_tip():
    first = dt.datetime(2027, 1, 1, 17, tzinfo=W.ET); at, until = W.deadline("nba", "2027-01-01", first)
    assert at.hour == 16 and until == first - dt.timedelta(minutes=20)
