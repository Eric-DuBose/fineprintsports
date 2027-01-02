"""Jan 1 2027: the alert on a held NHL preview stayed up all day after the corrected preview had posted."""
import datetime as dt, json, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "social"))
import watch  # noqa: E402

NOW = dt.datetime(2027, 1, 1, 20, tzinfo=dt.timezone.utc)


def holds(tmp_path, monkeypatch, went):
    for d in ("graphics/posted/held", "graphics/nhl/previews/2027-01-01"): (tmp_path / d).mkdir(parents=True)
    put = lambda f, d: (tmp_path / f).write_text(json.dumps(d))
    put("graphics/posted/held/FLA-NSH-post-1.json", dict(held_at="2027-01-01T16:12:01+00:00", problems=["records disagree"]))
    put("graphics/nhl/previews/2027-01-01/2026020650.json", dict(game="FLA@NSH"))
    if went: put("graphics/posted/nhl-preview-2026020650.json", dict(x=["u"], bluesky=["u"], updated_at=went))
    monkeypatch.setattr(watch, "ROOT", tmp_path); return watch.graphic_holds(NOW)


def test_ends_when_the_corrected_preview_is_out(tmp_path, monkeypatch):
    assert holds(tmp_path, monkeypatch, "2027-01-01T17:37:08+00:00") == []


def test_stays_while_nothing_has_gone_out(tmp_path, monkeypatch):
    assert "FLA-NSH-post-1" in holds(tmp_path, monkeypatch, None)[0]


def test_a_post_from_before_the_hold_does_not_end_it(tmp_path, monkeypatch):
    assert holds(tmp_path, monkeypatch, "2027-01-01T15:00:00+00:00")
