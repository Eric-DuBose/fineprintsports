"""The recap's pregame win chance is the number the Tonight card posted (Eric, Dec 24 2026), read from the ledger
tonight.py writes at render (data/models/nhl_pregame_ledger.csv). The live win probability model is unchanged; it only
starts from this number. Review: nhl/review/recap_prior_review.py."""
import csv, pathlib

LEDGER = pathlib.Path(__file__).resolve().parents[2] / "data" / "models" / "nhl_pregame_ledger.csv"
FROM = "2026-12-26"   # games before this keep the old number, so a rerender never moves a posted recap


def card_pregame(date, away, home, ledger=LEDGER):
    """Home win chance the card posted for this game, or None (before FROM, or no row: the caller falls back)."""
    if date < FROM or not pathlib.Path(ledger).exists():
        return None
    with open(ledger, newline="") as f:
        for r in csv.DictReader(f):
            if r["date"] == date and r["game"] == f"{away}@{home}" and r["p_home"]:
                return float(r["p_home"])
    return None
