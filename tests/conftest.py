"""No test asks the league feed over the network: posts under test pass the league check unless the test is about that check."""
import pathlib, sys

import pytest

sys.path.append(str(pathlib.Path(__file__).resolve().parents[1] / "social"))


@pytest.fixture(autouse=True)
def _no_league_feed(request, monkeypatch):
    if request.module.__name__.endswith(("test_league_check", "test_signoff")): return
    import league_check, signoff
    monkeypatch.setattr(league_check, "gate", lambda kind, date, label, *a, **k: signoff.review(label, "league check", "pass"))
    monkeypatch.setattr(league_check, "words", lambda *a, **k: [])
