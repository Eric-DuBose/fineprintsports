"""No written sentence goes out unless the game itself confirms it (Eric, Dec 29 2026: "This stops today"). Free: no network, no paid call."""
import json, pathlib, re, sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "social"), str(ROOT / "scripts")]
import card_check as K, claim_check as C, claim_past_games as P, copycheck, fact_lock as F, post, signoff as S  # noqa: E402

GAMES = {f"{s}-{g}": (t, a, tr, f) for s, g, t, a, tr, f in P.games()}


def look(key, text, facts=None):
    _, _, tr, f = GAMES[key]; return [r.status for r in C.check(text, tr, f if facts is None else facts)]


@pytest.mark.parametrize("key,wrong", [      # each of these went out, and each was wrong
    ("nhl-2026020493", "Nashville led 5-3 on a 65% win chance early, then lost."),
    ("nhl-2026020566", "Vegas outshot New York 38-30 and had a 59% win chance late in the third."),
    ("nba-401910158", "Indiana trailed in the third, then closed on a 9-0 run from 4:28 to 1:35 of the fourth."),
    ("nba-401910161", "Orlando led by 10 only after a 16-0 run in the third quarter."),
    ("nba-401910173", "Charlotte's win chance bottomed out at 31% early in the first quarter, then the Hornets led for 45 of 48 minutes."),
    ("nba-401910183", "The Pacers then led by as many as 26 with 5:00 left."),
    ("nba-401910199", "Milwaukee is 5-27."),
    ("nba-401937117", "Our model gave Houston a 26% chance before tip."),
    ("nba-401937117", "Trailing 116-98 with under five minutes left, Houston outscored the Clippers 15-11 to win."),
    ("nba-401910142", "Our model gave the Lakers a 62% chance before tip."),
    ("nba-401910144", "Chicago trailed 105-108 after Norman Powell's three with 49 seconds left and won 111-107."),
    ("nhl-2026020490", "Four different Hurricanes scored in the blowout."),
    ("nba-401910090", "A 14-0 run in the fourth quarter turned a 125-91 lead into a rout."),
    ("nba-401910185", "Caleb Martin's 9-0 run put the Mavericks up 5, and he finished with 26 points."),
])
def test_the_errors_we_published_no_longer_get_through(key, wrong):
    assert "ok" not in look(key, wrong)
    text = GAMES[key][0]; head = text.split("\n\n")[0]
    out, cut = F.caption(f"{head}\n\n{wrong}\n\nThe Fine Print ⬇️\n\n#NBA", *GAMES[key][2:])
    assert cut and wrong not in out and out.startswith(head) and out.endswith("#NBA")


def test_past_games_all_three_sports():
    """Every recap of the season so far: after the lock nothing unconfirmed is left, everything fits, and planted errors are caught."""
    c = P.run(); total = through = 0
    for s in ("nhl", "nba", "nfl"):
        assert c[s, "captions"] >= 55 and c[s, "still unconfirmed after the lock"] == 0 and c[s, "too long after the lock"] == 0
    for (s, k), v in c.items():
        if k.startswith("planted"):
            if k.endswith("let through"): through += v
            else: total += v
    assert total > 2000 and through / total < .085
    assert c["nba", "sentences ok"] >= 255 and c["nhl", "sentences ok"] >= 340 and c["nfl", "sentences ok"] >= 120      # good sentences are not thrown away


def test_what_the_lock_leaves_is_fit_to_post():
    for key, (text, _, tr, f) in GAMES.items():
        out, _ = F.caption(text, tr, f); assert not copycheck.problems(out), (key, out)


def test_code_built_sentences_are_checked_too():
    for key, (_, _, tr, f) in GAMES.items():
        for s in F.plain_sentences(tr, f): assert look(key, s) == ["ok"], (key, s)


def test_no_game_record_means_the_score_line_only():
    out, cut = F.caption("Game of the Night\n\nRockets 127, Clippers 113\n\nHouston never trailed.\n\nThe Fine Print ⬇️\n\n#NBA", None)
    assert out == "Game of the Night\n\nRockets 127, Clippers 113\n\nThe Fine Print ⬇️\n\n#NBA" and len(cut) == 1


def test_a_sentence_that_leaned_on_a_cut_one_goes_too():
    _, _, tr, f = GAMES["nba-401910118"]
    out, _ = F.lock("Charlotte trailed by 9 late in the second quarter. Then the Hornets ripped off a 19-0 run.", tr, f); assert out == ""


def test_story_file_is_cleaned_before_the_graphic_is_drawn():
    _, _, tr, f = GAMES["nba-401937117"]
    d, cut = F.story("nba", {"deck": "Our model gave Houston a 26% chance before tip.", "kicker": "Durant's 33 points and late threes sealed it", "post": "Kevin Durant scored 33."}, tr, f)
    assert "26%" not in d["deck"] and "never trailed" in d["deck"] and "kicker" not in d and d["post"] == "Kevin Durant scored 33." and len(cut) == 2


def test_last_look_cuts_words_and_leaves_off_a_wrong_card(monkeypatch, capsys):
    _, _, tr, f = GAMES["nba-401937117"]; monkeypatch.setattr(F, "truth", lambda *a: tr)
    good, bad = "Rockets 127, Clippers 113. Best games: Kevin Durant 33 pts, 4 reb, 8 ast.", "Rockets 127, Clippers 113. Best games: Kevin Durant 35 pts, 4 reb, 8 ast."
    n = tr["players"]["Kevin Durant"]["stats"]; good = good.replace("4 reb, 8 ast", f"{n['rebounds']} reb, {n['assists']} ast")
    t = "Rockets 127, Clippers 113\n\nHouston trailed 116-98 in the fourth.\n\nThe Fine Print ⬇️\n\n#NBA"
    (x, b), cards, note = F.last_look("nba-recap", "nba-401937117", "2026-12-10", {"facts": f}, [t, None], [("1.png", bad), ("2.png", good)])
    assert "116-98" not in x and b is None and cards == [("2.png", good)] and note["cards left off"] == ["1.png"]
    assert "Card left off" in capsys.readouterr().out
    assert F.last_look("tonight", "p", "2026-12-10", {}, [t, None], [("1.png", bad)])[2] is None      # recaps only


def test_wired_in_after_the_last_edit_and_required_for_the_signature(tmp_path, monkeypatch):
    src = (ROOT / "social/post.py").read_text(); one = src[src.index("def post_one("):src.index("def post_nfl(")]
    assert one.index("copy_edit(text") < one.index("add_league_tags(text") < one.index("fact_lock.last_look(") < one.index("signoff.sign(")
    assert '"social/fact_lock.py", "nba"' in (ROOT / "nba/live.py").read_text() and '"social/fact_lock.py", "nhl"' in (ROOT / "nhl/game/live.py").read_text()
    S.start("p")
    for w in S.MUST: S.review("p", w, "pass")
    with pytest.raises(SystemExit) as e: S.sign("p", "nba-recap", "2026-12-29", tmp_path / "a.png", {}, ["x"])
    assert "claim check" in str(e.value)


def test_nhl_power_plays_are_the_leagues():
    sys.path.insert(0, str(ROOT / "nhl/game")); import gamedata as G
    assert G.official_power_plays({"teamGameStats": [{"category": "sog", "awayValue": 30, "homeValue": 20}, {"category": "powerPlay", "awayValue": "1/4", "homeValue": "0/3"}]}, 1, 2) == ({1: 3, 2: 4}, {1: 0, 2: 1})
    assert G.official_power_plays(None, 1, 2) is None and G.official_power_plays({"teamGameStats": [{"category": "powerPlay", "awayValue": "", "homeValue": None}]}, 1, 2) is None


def test_the_scorecard_is_not_a_game_and_still_posts_signed(tmp_path, monkeypatch):
    """Dec 29 2026: the real week 16 Scorecard, sent through post_one with only the senders and the paid edit replaced. It crashed in home_of."""
    import post, signoff
    d = ROOT / "graphics/nfl/2026-12-29"; cap = json.loads((d / "2026_16_scorecard.json").read_text()); sent = []; mark = tmp_path / "nfl-2026_16_scorecard.json"
    monkeypatch.setattr(post, "x_too_old", lambda day: False)   # as on the day it posted; X takes a recap until noon the next day
    monkeypatch.setattr(post, "ROOT", tmp_path)
    monkeypatch.setattr(post, "copy_edit", lambda text, label, *k, **kw: signoff.review(label, "copy check", "pass") or (text, None, {"verdict": "PASS"}))
    for n in ("x_post", "bsky_post"): monkeypatch.setattr(post, n, lambda png, text, *k, **kw: sent.append(text) or "https://x")
    assert post.post_one(d / cap["png"], cap["text"], cap["alt"], mark, True, cap=cap, kind="nfl-recap") == []
    assert len(sent) == 2 and json.loads(mark.read_text())["signoff"]["editor_in_chief"] == "signed"


def test_every_recap_posted_is_covered_and_only_the_scorecard_is_not():
    import fact_lock
    names = [f.stem for f in (ROOT / "graphics/posted").glob("*.json") if re.match(r"(nba-\d|nhl-game-|nfl-\d)", f.stem) and not f.stem.endswith("_preview")]
    out = [n for n in names if not fact_lock.covers(("nhl" if n.startswith("nhl") else n[:3]) + "-recap", n)]
    assert len(names) > 300 and out and all(n.endswith("_scorecard") for n in out)
    assert not fact_lock.covers("nfl-preview", "nfl-2026_16_NYG_DET_preview")


def test_nobody_is_at_100_or_0_before_the_end():
    """Tampa Bay at "100%" with 6 seconds left, then lost (Dec 29 2026). Refused in every sport, even when the saved numbers say so."""
    for sport, words in (("nhl", "win chance hit"), ("nba", "win chance hit"), ("nfl", "win chance fell to")):
        key = next(k for k in GAMES if k.startswith(sport)); text, _, tr, f = GAMES[key]; g = C.Game(tr, f)
        nick = F.nick(g, g.lose); f = {**f, "loser_peak_win_chance": {"pct": 100, "when": "0:06 left"}}
        for n in (100, 0): assert "ok" not in look(key, f"{nick[4:]}' {words} {n}% with 6 seconds left.", f), (key, n)
    src = (ROOT / "nhl/game/recap.py").read_text(); ns = {}; i = src.index("def wpct"); exec(src[i:src.index("\n\n\n", i)], ns); w = ns["wpct"]
    assert [w(v) for v in (.9957, .9999, .004, .5, 1.0, 0.0)] == [99, 99, 1, 50, 100, 0]


def test_a_rewrite_that_loses_a_sentence_gives_way_to_the_writers_own_words():
    n = 0
    for key, (text, _, tr, f) in GAMES.items():
        if F.lock(text, tr, f)[1] or not key.startswith("nhl"): continue
        blocks = text.split("\n\n")
        if len(blocks) < 3: continue
        edited = "\n\n".join([blocks[0], "Somebody still tied it with 77 saves."] + blocks[2:])
        assert F.own_words(edited, {"text": text}, tr, f).split("\n\n")[1] == blocks[1]; n += 1
        if n == 5: break
    assert n == 5 and F.own_words(edited, {"text": edited}, tr, f) is None


def test_every_printer_stops_at_99_and_1():
    for f in ("nfl/recap.py", "visual/phone/nfl_recap_cards.py"):
        src = (ROOT / f).read_text(); ns = {}; i = src.index("def wpc"); exec(src[i:src.index("\n\n", i)], ns)
        assert [ns["wpc"](v) for v in (.9999, .001, .5, 1.0, 0.0)] == [99, 1, 50, 100, 0], f


def test_true_sentences_it_used_to_cut():
    """Dec 29 2026: true lines were cut from the Nashville and Vegas recaps because of how they were worded. Each has a false twin that still fails."""
    for key, true, false in (
            ("nhl-2026020528", "New York outshot the Blue Jackets 32-22.", "The Blue Jackets outshot New York 32-22."),
            ("nhl-2026020500", "Cutter Gauthier still tied it in the third.", "Beckett Sennecke still tied it in the third."),
            ("nhl-2026020522", "Utah scored two shorthanded goals in the second.", "Utah scored three shorthanded goals in the second."),
            ("nhl-2026020486", "Vegas had 4.11 expected goals (xG) to 5.45.", "Vegas had 4.41 expected goals (xG) to 5.45.")):
        assert look(key, true) == ["ok"], true
        assert "ok" not in look(key, false), false
