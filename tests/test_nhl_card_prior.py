"""A recap opens on the number the Tonight card posted (Eric, Dec 24 2026)."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "nhl" / "game"))
import card_prior as CP


def ledger(tmp_path, *rows):
    f = tmp_path / "l.csv"
    f.write_text("date,game,model,p_home,starters,logged_utc\n" + "".join(r + "\n" for r in rows))
    return f


def test_reads_the_posted_number(tmp_path):
    f = ledger(tmp_path, "2026-12-27,PHI@BOS,v3.1,0.4473,projected,x", "2026-12-27,NYR@NJD,v3.1,,projected,x")
    assert CP.card_pregame("2026-12-27", "PHI", "BOS", f) == 0.4473
    assert CP.card_pregame("2026-12-27", "NYR", "NJD", f) is None      # card had no number
    assert CP.card_pregame("2026-12-28", "PHI", "BOS", f) is None      # no row


def test_posted_recaps_do_not_move(tmp_path):
    f = ledger(tmp_path, "2026-12-20,PHI@BOS,v3,0.4473,projected,x")
    assert CP.card_pregame("2026-12-20", "PHI", "BOS", f) is None
