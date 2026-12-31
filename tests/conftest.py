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
    if request.path.name != "test_fact_lock.py":   # the claim check reads the game from ESPN; its own tests use saved games
        import fact_lock
        monkeypatch.setattr(fact_lock, "wrong_cards", lambda *a: [])
        monkeypatch.setattr(fact_lock, "last_look", lambda kind, label, day, cap, texts, cards: (texts, cards, {"why": []}))
    if request.path.name != "test_day_check.py":   # made-up captions, no tables behind them
        import day_check
        monkeypatch.setattr(day_check, "last_look", lambda kind, day, cap, texts: (texts, {"cut": []}))
