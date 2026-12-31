"""Every made three says "three" on the recap's swings card (Trail Blazers at Nets lost that card, Dec 30 2026)."""
import pathlib, re, sys
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nba"))
import play_text  # noqa: E402


def test_every_made_three_this_season_says_three_and_nothing_else_changes():
    p = pd.read_csv(ROOT / "nba/data/plays.csv.gz", low_memory=False); q = play_text.say_three(p)
    made = (q.scoring.astype(str) == "True") & q.text.astype(str).str.contains(" makes ")
    assert q[made & (q.value == 3)].text.str.contains("three", case=False).all()
    ch = p.text.astype(str) != q.text.astype(str); assert ch.sum() >= 1248 and (q[ch].value == 3).all()
    assert (q[ch].text.str.replace("three point ", "") == p[ch].text).all()


def test_wording():
    src = (ROOT / "nba/recap.py").read_text(); ns = {"re": re}
    for f in ("told", "short"): exec(re.search(rf"^def {f}\(t\):.*?(?=^\S)", src, re.S | re.M)[0], ns)
    w = "Danny Wolf makes 22-foot three point running jump shot"
    assert ns["told"](w).replace("‑", "-") == "Danny Wolf made a 22-foot running three"
    assert ns["short"](w).replace("‑", "-") == "Danny Wolf makes 22-foot three running jumper"
    assert ns["told"]("A B makes 25-foot three point running pullup jump shot").replace("‑", "-") == "A B made a 25-foot running pull-up three"
    assert ns["told"]("A B makes 25-foot three point jump bank shot").replace("‑", "-") == "A B made a 25-foot bank three"
    assert ns["told"]("A B makes 25-foot three point fade away jump shot").replace("‑", "-") == "A B made a 25-foot fadeaway three"
