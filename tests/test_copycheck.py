import glob, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "social"))
from copycheck import problems, fix

ROOT = os.path.join(os.path.dirname(__file__), "..")
CUT = {
 "nfl_standings_1208": "NFL standings through Week 13\n\nAfter 10,000 sims through Week 13, the 11-1 49ers\n\n#FinePrintSports #NFL #FTTB #BillsMafia",
 "nba_standings_1208": "NBA standings through Dec 7\n\nPhiladelphia (18-6) top the East and San Antonio (19-5) the West,\n\n#FinePrintSports #NBA #MadeForThis #SanAntonio",
 "ellipsis": "Pacers 138, Heat 110\n\nIndiana led by 20 and then...\n\n#NBA",
 "over": "Title\n\n" + "word " * 70 + "end.\n\n#NFL",
 "paren": "Title\n\nThe Nets (18-6 won again.\n\n#NBA",
}

def captions():
    for f in glob.glob(os.path.join(ROOT, "graphics/**/*.json"), recursive=True):
        if "/posted/" in f or "/release/" in f: continue
        try: d = json.load(open(f))
        except Exception: continue
        for c in ([d] if isinstance(d, dict) and "text" in d else d.values() if isinstance(d, dict) else []):
            if isinstance(c, dict) and "text" in c:
                yield f, c["text"]; 
                if c.get("text_bsky"): yield f, c["text_bsky"]

def test_overlength_blocked_not_fixed():
    new, left = fix(CUT["over"])
    assert left  # no safe fallback line, so post.py stops instead of posting

def test_cutoffs_blocked():
    for k, t in CUT.items():
        if k == "over": continue
        assert problems(t), k
        new, left = fix(t)
        assert not left and not problems(new), (k, new, left)  # falls back to plain caption

def test_recent_captions():
    """Every committed caption either passes or is rescued by dropping its bad line (never posts as written)."""
    seen = 0
    for f, t in captions():
        seen += 1
        if problems(t):
            new, left = fix(t)
            assert not left, (f, left)
    assert seen > 30


def test_jargon_blocked():
    t = ("NBA standings through Dec 7\n\nPhiladelphia (18-6) lead the East and San Antonio (19-5) the West, though "
         "Philadelphia's record is well ahead of its 13.2 margin figure.\n\n#FinePrintSports #NBA #MadeForThis #SanAntonio")
    assert any("jargon" in p for p in problems(t))
    new, left = fix(t)
    assert not left and new.startswith("NBA standings through Dec 7\n\n#FinePrintSports")
    for ok in ("Denver has won 6 straight.", "Our model gives Boston a 62% chance tonight."):
        assert not problems("Headline\n\n" + ok + "\n\n#NBA"), ok


def test_ai_tells_blocked():
    from story_rules import tells, dedash
    for t in ["Denver won, not just the game but the West.", "Utah won — again.", "It's not about the score, it's about the streak.",
              "A pivotal win for Boston.", "The Rockets aren't just good, they're surging.", "Here's the thing: Houston is hot."]:
        assert tells(t), t
        assert problems("Title\n\n" + t + "\n\n#NBA"), t
    for t in ["Minnesota led 20–0 at the half.", "Houston has won six straight.", "The Spurs are 19-5."]:
        assert not tells(t), t
    assert dedash("Utah won — again, 20–0 – barely") == "Utah won, again, 20–0, barely"


def test_committed_captions_free_of_tells():
    from story_rules import tells
    bad = [(f, t) for f, t in captions() if tells(t)]
    assert not bad, bad[:3]


def test_win_chance_whole_percent_only():
    assert problems("Title\n\nCarolina has an 83.0% win chance tonight.\n\n#NHL")
    assert problems("Title\n\nCarolina 83.4% to win.\n\n#NHL")
    assert not problems("Title\n\nCarolina has an 83% win chance tonight.\n\n#NHL")
    assert not problems("Title\n\nDeserve to Win: Philadelphia 70.1%.\n\n#NHL")
    assert problems("Title\n\nCarolina is a 65.7% favorite.\n\n#NHL")
    assert problems("Title\n\nCarolina wins 83.4% of the time.\n\n#NHL")
    assert not problems("Title\n\nThe power play is at 22.7% this month.\n\n#NHL")


def test_fix_rounds_win_chance():
    from copycheck import fix
    t, left = fix("Title\n\nCarolina is a 65.7% favorite and Buffalo has a 20.4% chance to win the division.\n\n#NHL")
    assert not left and "66% favorite" in t and "20% chance" in t, t


# What went out on X and Bluesky on Dec 22 2026.
REWRITE_BELOW = ("🧵 1/4\n\nThe Blues have won 3 straight, 7-5 in Florida last night. Tampa Bay won 7-2 when they met Dec 13. "
                 "Both teams have 44 points.\n\nRewrite below.\n\nSt. Louis is 14-0 when leading after two periods. Tampa Bay won "
                 "7-2 on Dec 13.\n\n#STLBlues #GoBolts #NHL")


def test_editor_notes_hold_the_post():
    from copycheck import fix
    new, left = fix(REWRITE_BELOW)
    assert left and new == REWRITE_BELOW   # held, not patched: dropping the note would leave both versions in
    for note in ("Rewrite below.", "Revised version:", "Here's the revised story:", "Option 2:", "Story: Boston won.", "FIX",
                 "Note: kept the streak.", "I removed the jargon.", "New caption below:", "This is under 200 characters."):
        assert fix(f"NHL tonight\n\nBoston has won 3 straight.\n\n{note}\n\n#NHL")[1], note


def test_two_versions_hold_the_post():
    from copycheck import notes
    assert notes("🧵 1/4\n\nThe Blues have won 3 straight and Tampa Bay won 7-2 on Dec 13.\n\n"
                 "The Blues have won 3 straight. Tampa Bay beat them 7-2 on Dec 13.\n\n#NHL")
    for ok in ("Model pick: Chiefs 24, Patriots 17.\nMy pick: Chiefs 24, Patriots 20.",
               "Title\n\nBoston was below .500 and the Rangers sat above them.\n\n#NHL",
               "Title\n\nThe Kings made a new line of Kopitar and Byfield work.\n\n#NHL"):
        assert not notes(ok), ok


def test_committed_captions_have_no_notes():
    from copycheck import notes
    bad = [(f, t) for f, t in captions() if notes(t)]
    assert not bad, bad[:3]
