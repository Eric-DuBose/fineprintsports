"""The NHL Tonight page is redrawn with the starters published at post time (Dec 29 2026)."""
import pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts")]
import rebuild_tonight as R  # noqa: E402

G = lambda a, h, ga, gh: dict(away=dict(abbr=a), home=dict(abbr=h), box=dict(rows=[[ga, "", ""], [gh, "", ""]]))


def test_it_says_which_goalies_changed():
    old = dict(games=[G("TBL", "CAR", "Dennis Hildeby", "Pyotr Kochetkov"), G("NSH", "FLA", "Not announced", "Akira Schmid")])
    new = dict(games=[G("TBL", "CAR", "Andrei Vasilevskiy", "Pyotr Kochetkov"), G("NSH", "FLA", "Justus Annunen", "Akira Schmid")])
    assert R.changes(old, old) == []
    assert R.changes(old, new) == ["TBL at CAR: goalies Dennis Hildeby and Pyotr Kochetkov -> Andrei Vasilevskiy and Pyotr Kochetkov",
                                   "NSH at FLA: goalies Not announced and Akira Schmid -> Justus Annunen and Akira Schmid"]


def test_no_page_means_nothing_to_do(capsys):
    R.main("2020-01-01"); assert "nothing to rebuild" in capsys.readouterr().out


def test_the_posting_job_redraws_before_the_cards_and_never_blocks_on_it():
    y = (ROOT / ".github/workflows/post.yml").read_text()
    i, j, k = y.index("scripts/rebuild_tonight.py ${{"), y.index("python -m visual.phone.live"), y.index("python social/post.py")
    assert i < j < k and "continue-on-error: true" in y[y.rindex("- name:", 0, i):i]


def test_post_record_keeps_the_redraws_news_file_and_cannot_be_blocked_by_it():
    # Dec 30: the redraw rewrote nhl/game/data/news/news_D.json, the record step left it unstaged,
    # every `git pull --rebase` refused, and the posted marker never reached main (a second post was one run away)
    y = (ROOT / ".github/workflows/post.yml").read_text()
    rec = y[y.index("- name: Record what went out"):]
    rec = rec[:rec.index("\n      - name:", 1)]
    assert "nhl/game/data/news" in rec
    assert "git pull --rebase --autostash origin main" in rec
    assert "git pull --rebase origin main" not in rec
