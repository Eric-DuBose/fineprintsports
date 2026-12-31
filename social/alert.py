"""Tell Eric when a post is held, late, missing or at risk. Used by .github/workflows/post-watch.yml. Free: GitHub's own token only.

    python social/alert.py REPORT.md      REPORT.md is what social/watch.py --report wrote. Exits 1 while anything is listed.

Adds the posting workflows whose latest run failed, then keeps one open GitHub issue, "Posts at risk or missing". The issue is assigned to
Eric and names him, and so does each comment, because a mention is what GitHub sends to the phone app and by email. A comment goes out only for a
line that was not there before, so a long outage is one message and not one every 15 minutes. The issue closes when everything is out.
"""
import datetime as dt, json, os, pathlib, subprocess, sys, tempfile

TITLE = "Posts at risk or missing"
RELAY = "Post alerts (keep open, do not merge)"   # a standing pull request: a comment on it wakes the Claude thread that watches it, which tells Eric in the project
# Workflow file: how many failed runs in a row before it is reported. The ones that run every few minutes try again by themselves,
# and a post they hold is reported by social/watch.py at once.
WORKFLOWS = {"post.yml": 1, "nba-post.yml": 1, "daily-graphics.yml": 1, "nfl-cards.yml": 1, "nfl-scorecard.yml": 1, "nba-daily.yml": 1,
             "nhl-daily-data.yml": 1, "nhl-cards.yml": 1, "nfl-game-cards.yml": 2, "nhl-preview.yml": 2, "nba-live.yml": 2, "nhl-live.yml": 2, "nfl-live.yml": 2}
LOOK_H = 24


def gh(path, *args, body=None):
    """One GitHub call; the JSON answer."""
    cmd = ["gh", "api", f"repos/{os.environ['GITHUB_REPOSITORY']}/{path}", *args]
    with tempfile.NamedTemporaryFile("w", suffix=".json") as f:
        if body is not None:
            json.dump(body, f); f.flush(); cmd += ["--input", f.name]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if r.returncode: raise RuntimeError(f"{path}: {r.stderr.strip()[:200]}")
    return json.loads(r.stdout or "null")


def failing(now, call=gh):
    """Lines for the posting workflows whose latest runs on main failed or were stopped partway."""
    out = []
    for f, need in WORKFLOWS.items():
        try:
            runs = call(f"actions/workflows/{f}/runs?branch=main&per_page=10")["workflow_runs"]
            if runs and runs[0]["status"] != "completed" and runs[0]["event"] == "workflow_dispatch": continue   # its own retry is running
            bad, name = [], f
            for r in (r for r in runs if r["status"] == "completed"):
                if now - dt.datetime.fromisoformat(r["created_at"].replace("Z", "+00:00")) > dt.timedelta(hours=LOOK_H): break
                if r["conclusion"] == "cancelled" and not call(f"actions/runs/{r['id']}/jobs")["total_count"]: continue   # replaced while it waited in line
                if r["conclusion"] not in ("failure", "timed_out", "cancelled", "startup_failure"): break
                bad.append(r); name = r["name"]
                if len(bad) == need: break
            if len(bad) >= need:
                what = "was stopped before it finished" if bad[0]["conclusion"] == "cancelled" else "failed"
                out.append(f"- FAILED: {name}, the latest run {what}: https://github.com/{os.environ['GITHUB_REPOSITORY']}/actions/workflows/{f}")
        except Exception as e:  # noqa: BLE001  never lose the rest of the alert over one unread workflow
            print(f"::warning::{f}: runs not read ({type(e).__name__}: {str(e)[:150]})")
    return out


def relay(text, call=gh):
    """The same news on the standing pull request. The GitHub issue is already written, so a failure here is only a warning."""
    try:
        pr = next((p["number"] for p in call("pulls?state=open&per_page=100") if p["title"] == RELAY), None)
        if pr is None: print(f'::warning::no open pull request titled "{RELAY}", so Claude was not told; the GitHub issue still was'); return
        call(f"issues/{pr}/comments", body={"body": text})
    except Exception as e:  # noqa: BLE001
        print(f"::warning::Claude was not told ({type(e).__name__}: {str(e)[:150]}); the GitHub issue still was")


def tell(lines, call=gh):
    """Open, update or close the issue. Returns what it did."""
    owner = os.environ["GITHUB_REPOSITORY_OWNER"]
    issue = next((i for i in call("issues?state=open&creator=github-actions%5Bbot%5D&per_page=100") if i["title"] == TITLE), None)
    n = issue and issue["number"]
    if not lines:
        if not issue: return "nothing to report"
        call(f"issues/{n}/comments", body={"body": "All clear: everything due is out."})
        call(f"issues/{n}", "-X", "PATCH", body={"state": "closed"}); relay("All clear: everything due is out.", call); return "closed"
    body = "\n".join(lines) + f"\n\n@{owner}"
    if not issue:
        call("issues", body={"title": TITLE, "body": body, "assignees": [owner]}); relay("\n".join(lines), call); return "opened"
    old = (issue["body"] or "").replace("\r", "").split("\n"); new = [x for x in lines if x not in old]
    if [x for x in old if x.startswith("- ")] != lines: call(f"issues/{n}", "-X", "PATCH", body={"body": body})
    if not new: return "no new line, no message"
    call(f"issues/{n}/comments", body={"body": "\n".join(new) + f"\n\n@{owner}"}); relay("\n".join(new), call); return "commented"


def main():
    lines = [x for x in pathlib.Path(sys.argv[1]).read_text().splitlines() if x.startswith("- ")]
    lines += failing(dt.datetime.now(dt.timezone.utc))
    print(f"alert: {tell(lines)}"); print(*lines, sep="\n")
    return 1 if lines else 0   # a red run too, so it is never missed


if __name__ == "__main__":
    sys.exit(main())
