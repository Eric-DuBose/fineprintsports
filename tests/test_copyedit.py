"""The Copy Editor gate (social/copyedit.py) with the model call faked: every verdict path."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "social"))
import copyedit as C

NBA = ("NBA standings through Dec 7\n\nPhiladelphia (18-6) lead the East and San Antonio (19-5) the West, though "
       "Philadelphia's record is well ahead of its 13.2 margin figure.\n\n#FinePrintSports #NBA #MadeForThis #SanAntonio")
NHL = ("Game of the Night: Avalanche 2, Islanders 1 (SO)\n\nColorado beat New York 2-1 in a shootout and won the "
       "expected-goals battle 3.40 to 2.93.\n\nToday's Fine Print ⬇️\n#FinePrintSports #NHL #GoAvsGo #Isles")
FACTS = {"east_leader": ["Philadelphia", 18, 6], "west_leader": ["San Antonio", 19, 5], "hot": ["Boston", "W3"]}


def fake(verdict, story="", problems=()):
    return lambda *a: {"verdict": verdict, "story": story, "problems": list(problems)}


def test_split_keeps_layout():
    for t in (NBA, NHL):
        h, s, f = C.split(t)
        assert h and len(s) == 1 and f[-1].startswith("#FinePrintSports")
        assert C.assemble(t, h, s, f) == t


def test_pass():
    clean = NBA.replace(", though Philadelphia's record is well ahead of its 13.2 margin figure.", ".")
    out, rep = C.edit(clean, facts=FACTS, _ask=fake("PASS", "x"))
    assert out == clean and rep["verdict"] == "PASS"


def test_fix_accepted():
    s = "Philadelphia (18-6) lead the East and San Antonio (19-5) lead the West. Boston has won 3 straight."
    out, rep = C.edit(NBA, facts=FACTS, _ask=fake("FIX", s, ["jargon: margin figure"]))
    assert rep["verdict"] == "FIX" and s in out and out.endswith("#MadeForThis #SanAntonio")
    assert out.startswith("NBA standings through Dec 7\n\n")


def test_fix_with_invented_number_falls_back():
    s = "Philadelphia (18-6) lead the East. Boston has won 9 straight."  # 9 is in no source
    out, rep = C.edit(NBA, facts=FACTS, _ask=fake("FIX", s))
    assert rep["verdict"] == "FAIL" and out == "NBA standings through Dec 7\n\n#FinePrintSports #NBA #MadeForThis #SanAntonio"
    assert any("number 9" in p for p in rep["problems"])


def test_fix_with_jargon_falls_back():
    out, rep = C.edit(NHL, _ask=fake("FIX", "Colorado won the expected-goals battle in a shootout."))
    assert rep["verdict"] == "FAIL" and "expected" not in out and out.endswith("#GoAvsGo #Isles")


def test_fail_falls_back_to_headline():
    out, rep = C.edit(NHL, _ask=fake("FAIL", "", ["jargon"]))
    assert out == "Game of the Night: Avalanche 2, Islanders 1 (SO)\n\nToday's Fine Print ⬇️\n#FinePrintSports #NHL #GoAvsGo #Isles"


def test_hold():
    out, rep = C.edit(NHL, _ask=fake("HOLD", "", ["score on the graphic is 3-1"]))
    assert out is None and rep["verdict"] == "HOLD"


def test_api_error_falls_back():
    def boom(*a): raise RuntimeError("overloaded")
    out, rep = C.edit(NBA, _ask=boom)
    assert rep["verdict"] == "UNCHECKED" and out.startswith("NBA standings through Dec 7\n\n#FinePrintSports")


def test_no_key_falls_back(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    out, rep = C.edit(NBA)
    assert rep["verdict"] == "UNCHECKED" and "margin" not in out


def test_no_headline_uses_given_headline_or_holds():
    t = "New Jersey won its 8th straight.\n\nToday's Fine Print ⬇️\n#FinePrintSports #NHL #NJDevils"
    out, _ = C.edit(t, _ask=fake("FAIL"), headline="NHL standings through Dec 7")
    assert out.startswith("NHL standings through Dec 7\n\nToday's Fine Print")
    out, _ = C.edit(t, _ask=fake("FAIL"))
    assert out is None


def test_rounded_percent_allowed():
    t = "NFL standings through Week 13\n\nThe 49ers lead at 20.4% to win it all.\n\n#FinePrintSports #NFL #FTTB"
    out, rep = C.edit(t, _ask=fake("FIX", "The 49ers (11-1) have the best shot to win the Super Bowl, at 20%."))
    assert rep["verdict"] == "FAIL"  # 11 and 1 are not in the caption or facts
    out, rep = C.edit(t, facts={"sf": [11, 1]}, _ask=fake("FIX", "The 49ers (11-1) have the best shot to win the Super Bowl, at 20%."))
    assert rep["verdict"] == "FIX", rep


def test_retry_after_rejected_rewrite():
    calls = []
    def ask(*a):
        calls.append(a[-1])
        if len(calls) == 1:
            return {"verdict": "FIX", "story": "Boston has won 9 straight.", "problems": ["jargon"]}
        return {"verdict": "FIX", "story": "The 76ers (18-6) and Spurs (19-5) sit on top.", "problems": []}
    out, rep = C.edit(NBA, facts=FACTS, _ask=ask)
    assert rep["verdict"] == "FIX" and "Spurs (19-5) sit on top." in out
    assert calls[0] is None and "number 9" in "; ".join(calls[1][1])


def test_plain_story_is_the_fallback_before_headline_only():
    plain = "The 76ers (18-6) lead the East and the Spurs (19-5) lead the West."
    out, rep = C.edit(NBA, plain=plain, _ask=fake("FAIL"))
    assert out == "NBA standings through Dec 7\n\n" + plain + "\n\n#FinePrintSports #NBA #MadeForThis #SanAntonio"
    out, rep = C.edit(NBA, plain="the margin figure says 13-11.", _ask=fake("FAIL"))  # a bad plain line is skipped too
    assert out == "NBA standings through Dec 7\n\n#FinePrintSports #NBA #MadeForThis #SanAntonio"


def test_pass_with_jargon_gets_a_retry():
    calls = []
    def ask(*a):
        calls.append(a[-1])
        return ({"verdict": "PASS", "story": "", "problems": []} if len(calls) == 1 else
                {"verdict": "FIX", "story": "Colorado needed a shootout to get past New York.", "problems": []})
    out, rep = C.edit(NHL, _ask=ask)
    assert rep["verdict"] == "FIX" and "shootout to get past" in out and "jargon" in "; ".join(calls[1][1])


def test_fail_gets_a_retry_for_a_new_hook():
    n = []
    def ask(*a):
        n.append(1)
        return ({"verdict": "FAIL", "story": "", "problems": ["bad"]} if len(n) == 1 else
                {"verdict": "FIX", "story": "Colorado needed a shootout to get past New York.", "problems": []})
    out, rep = C.edit(NHL, _ask=ask)
    assert rep["verdict"] == "FIX" and len(n) == 2


THREAD = ("🧵 1/4\nBlues at Lightning, 7:00 PM ET in Tampa. St. Louis has won 3 straight, including 7-5 in Florida last night. "
          "Tampa Bay won 7-2 when these teams met Dec 13. Both have 44 points.\n#STLBlues #GoBolts #NHL")
LEAK = ("The Blues have won 3 straight, 7-5 in Florida last night. Tampa Bay won 7-2 when they met Dec 13. Both teams have 44 points."
        "\n\nRewrite below.\n\nSt. Louis is 14-0 when leading after two periods. Tampa Bay won 7-2 on Dec 13.")


def test_rewrite_with_a_note_and_two_versions_is_retried_then_refused():
    good = "St. Louis is 14-0 when leading after two periods. Tampa Bay won 7-2 on Dec 13."
    facts = {"led_after_2": "14-0"}
    answers = iter([fake("FIX", LEAK), fake("FIX", good)])
    out, rep = C.edit(THREAD, "nhl-preview", facts, _ask=lambda *a: next(answers)(*a))
    assert rep["verdict"] == "FIX" and good in out and "Rewrite" not in out and "44 points" not in out
    out, rep = C.edit(THREAD, "nhl-preview", facts, _ask=fake("FIX", LEAK))
    assert rep["verdict"] == "FAIL" and "Rewrite" not in out


def test_two_plain_paragraphs_from_a_one_paragraph_story_are_refused():
    out, rep = C.edit(THREAD, _ask=fake("FIX", "St. Louis has won 3 straight.\n\nBoth have 44 points."))
    assert rep["verdict"] == "FAIL" and any("one paragraph" in p for p in rep["problems"])


def test_thread_post_keeps_its_checked_words_when_the_editor_fails(monkeypatch):
    import post
    rep = {"verdict": "FAIL", "problems": [], "before": THREAD, "after": "🧵 1/4\n\n#NHL"}
    monkeypatch.setattr(C, "edit", lambda *a, **k: ("🧵 1/4\n\n#NHL", rep))
    assert post.copy_edit(THREAD, "t", {}, None, "nhl-preview", THREAD, keep_on_fail=True)[0] == THREAD
