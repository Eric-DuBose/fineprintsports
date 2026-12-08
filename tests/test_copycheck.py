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
    seen = bad = 0
    for f, t in captions():
        seen += 1
        if problems(t):
            bad += 1
            assert f.endswith(("nfl_standings_2026-12-08.json", "captions/2026-12-08.json")), (f, problems(t))
    assert seen > 30 and bad >= 2
