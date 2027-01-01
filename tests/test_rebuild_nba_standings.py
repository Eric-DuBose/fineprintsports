"""The NBA standings page is redrawn from the injury report at posting time, and a failure puts the morning page back."""
import json, pathlib, sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "nba")]
import rebuild_nba_standings as S  # noqa: E402

D, REP = "2027-01-02", [dict(team="BOS", name="Jayson Tatum", status="Out")]


@pytest.fixture
def day(tmp_path, monkeypatch):
    for d in ("nba/data", "graphics/nba/standings"): (tmp_path / d).mkdir(parents=True)
    (tmp_path / "nba/data/standings_2027-01-01.csv").write_text("x"); (tmp_path / f"nba/data/injuries_{D}.json").write_text("[]")
    png = tmp_path / f"graphics/nba/standings/nba_standings_{D}.png"; png.write_bytes(b"morning")
    monkeypatch.setattr(S, "ROOT", tmp_path); monkeypatch.setattr(S.R, "report", lambda: REP); monkeypatch.setattr(S.R.rosters, "save", lambda *a: None)
    return tmp_path, png


def test_page_is_drawn_from_the_report_at_posting_time(day, monkeypatch):
    root, png = day
    def draw(cmd, **k):
        assert json.loads((root / f"nba/data/injuries_{D}.json").read_text()) == REP and cmd[cmd.index("--through") + 1] == "2027-01-01"
        pathlib.Path(cmd[-1]).write_bytes(b"new")
    monkeypatch.setattr(S.subprocess, "run", draw); S.main(D)
    assert png.read_bytes() == b"new"


def test_a_failure_keeps_the_morning_page(day, monkeypatch):
    root, png = day
    def boom(*a, **k): raise RuntimeError("no")
    monkeypatch.setattr(S.subprocess, "run", boom)
    with pytest.raises(SystemExit): S.main(D)
    assert png.read_bytes() == b"morning" and (root / f"nba/data/injuries_{D}.json").read_text() == "[]"


def test_workflow_redraws_before_the_caption_and_cards():
    y = (ROOT / ".github/workflows/nba-post.yml").read_text()
    i = [y.index(x) for x in ("scripts/rebuild_nba_standings.py ${{", "python nba/caption.py --date", "python -m visual.phone.live", "python social/post.py")]
    assert i == sorted(i)
