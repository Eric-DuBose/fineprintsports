"""The NBA Tonight page is drawn again with the injury report published at post time (Dec 29 2026). No network."""
import datetime as dt, json, pathlib, shutil, sys
from zoneinfo import ZoneInfo

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "nba")]
import rebuild_nba_tonight as R  # noqa: E402
DAY = "2026-12-28"


@pytest.fixture
def desk(tmp_path, monkeypatch):
    for f in list(R.FILES) + ["nba/data/slate_{d}.csv"]:
        p = pathlib.Path(f.format(d=DAY)); (tmp_path / p).parent.mkdir(parents=True, exist_ok=True)
        if (ROOT / p).exists(): shutil.copy(ROOT / p, tmp_path / p)
        else: (tmp_path / p).write_text("{}")                       # rosters are saved from Dec 30 2026 on
    monkeypatch.setattr(R.rosters, "fetch", lambda: {"1": ["GS", "New Man"]})
    monkeypatch.setattr(R, "ROOT", tmp_path); monkeypatch.setattr(R, "started", lambda day: False)
    return tmp_path


def entries(d): return json.loads((d / f"nba/data/injuries_{DAY}.json").read_text())


def test_page_is_drawn_from_the_new_list_and_the_list_is_kept(desk, monkeypatch, capsys):
    new = [e for e in entries(desk) if e["name"] != "Stephen Curry"] + [dict(team="BOS", id="1", name="Jayson Tatum", status="Out", detail="")]
    monkeypatch.setattr(R, "report", lambda: new)
    def draw(day, out): assert entries(desk) == new; out.write_bytes(b"new page")      # the list is in place before the page is drawn
    monkeypatch.setattr(R, "draw", draw); R.main(DAY); said = capsys.readouterr().out
    assert (desk / f"graphics/nba/tonight/nba_tonight_{DAY}.png").read_bytes() == b"new page" and entries(desk) == new
    assert json.loads((desk / f"nba/data/rosters_{DAY}.json").read_text()) == {"1": ["GS", "New Man"]}
    assert "GSW Stephen Curry: Out -> not listed" in said and "BOS Jayson Tatum: not listed -> Out" in said


@pytest.mark.parametrize("why", ["no report", "drawing fails"])
def test_a_failure_puts_the_morning_back(desk, monkeypatch, why):
    was = {f: (desk / f.format(d=DAY)).read_bytes() for f in R.FILES}
    def boom(day, out, asof=None): (desk / f"nba/data/gotn_{DAY}.json").write_text("{}"); raise RuntimeError("no fonts")
    monkeypatch.setattr(R, "report", lambda: None if why == "no report" else entries(desk)[:-1]); monkeypatch.setattr(R, "draw", boom)
    with pytest.raises(SystemExit): R.main(DAY)
    assert was == {f: (desk / f.format(d=DAY)).read_bytes() for f in R.FILES}


def test_an_unreadable_report_prints_the_time_of_the_list_it_used(desk, monkeypatch):
    f = desk / f"nba/data/injuries_{DAY}.json"; f.write_text(json.dumps([{**e, "read_utc": "2026-12-28T11:41:05Z"} for e in entries(desk)])); was, seen = entries(desk), []
    monkeypatch.setattr(R, "report", lambda: None); monkeypatch.setattr(R, "draw", lambda day, out, asof=None: (seen.append(asof), out.write_bytes(b"page")))
    R.main(DAY); assert seen == ["6:41 AM ET"] and entries(desk) == was
    assert json.loads((desk / f"nba/data/tonight/nba_{DAY}.json").read_text())["asof"] == "Injury list as of 6:41 AM ET"


def test_never_after_the_first_tip():
    at = lambda h, m: dt.datetime(2026, 12, 28, h, m, tzinfo=ZoneInfo("America/New_York"))
    assert not R.started(DAY, at(17, 0)) and R.started(DAY, at(19, 30)) and R.started("2020-01-01")


def test_no_report_is_not_the_same_as_nobody_out():
    import importlib.util as iu      # by path: the NHL page is also called tonight.py
    sp = iu.spec_from_file_location("nba_tonight_page", ROOT / "nba/tonight.py"); T = iu.module_from_spec(sp); sp.loader.exec_module(T)
    T.REPORT[0] = False; assert "no injury report" in T.who_is_out({"name": "Boston"}, [], "#000")[2]
    T.REPORT[0] = True; assert "no key player out" in T.who_is_out({"name": "Boston"}, [], "#000")[2]


def test_the_posting_job_redraws_before_the_caption_and_the_cards_and_saves_the_list():
    y = (ROOT / ".github/workflows/nba-post.yml").read_text()
    i, j, k, l = (y.index(x) for x in ("scripts/rebuild_nba_tonight.py ${{", "python nba/caption.py --date", "python -m visual.phone.live", "python social/post.py"))
    assert i < j < k < l and "continue-on-error: true" in y[y.rindex("- name:", 0, i):i] and "git add nba/data/injuries_$D.json" in y[l:]
