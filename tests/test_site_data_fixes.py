"""A page-only site build corrects the listed text, and stops when it isn't there (Dec 31 2026)."""
import pathlib, sys
import pytest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "site" / "scripts"))
import data_fixes as F


def test_fix(tmp_path, monkeypatch):
    monkeypatch.setattr(F, "FIXES", {"1": [("a.json", "2 takeaways", "1 takeaway")]})
    f = tmp_path / "a.json"; f.write_text('{"t":"3 sacks, 2 takeaways."}')
    F.apply(tmp_path, 1); assert f.read_text() == '{"t":"3 sacks, 1 takeaway."}'
    with pytest.raises(SystemExit): F.apply(tmp_path, 1)
    F.apply(tmp_path, 2)
