"""How the approved phone cards go out (social/post.py): one readable card leads, nothing from the full page is lost, and no
platform ever gets the same post twice."""
import json, pathlib, sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "social")); sys.path.insert(0, str(ROOT))
import post as P   # noqa: E402

LIVE_MODE, LIVE_ROOT = P.PHONE_MODE, P.ROOT

DAY = "2026-12-22"


@pytest.fixture
def desk(tmp_path, monkeypatch):
    sent = []; fail = set()
    monkeypatch.setattr(P, "ROOT", tmp_path)
    monkeypatch.setattr(P, "copy_edit", lambda text, *a, **k: (text, None, {"verdict": "PASS"}))
    (tmp_path / "out/phone").mkdir(parents=True)

    def sender(name):
        def send(png, text, alt, live, extra=None, reply_to=None, reply=None):
            who = name + ("_reply" if reply_to or reply else "")
            if who in fail: raise RuntimeError("down")
            sent.append((who, [pathlib.Path(png).name] + [pathlib.Path(p).name for p, _ in extra or []], alt))
            P.BSKY_LAST.update(uri="at://1", cid="c1")
            return f"https://{name}/status/{len(sent)}"
        return send
    monkeypatch.setattr(P, "x_post", sender("x")); monkeypatch.setattr(P, "bsky_post", sender("bluesky"))
    full = tmp_path / "full.png"; full.write_bytes(b"p"); mark = tmp_path / "posted/m.json"

    def cards(n, kind="tonight"):
        c = [{"png": f"out/phone/{DAY}-{kind}_{i + 1}.png", "alt": f"card {i + 1}"} for i in range(n)]
        for x in c: (tmp_path / x["png"]).write_bytes(b"p")
        (tmp_path / f"out/phone/{DAY}-{kind}.json").write_text(json.dumps(c))
    run = lambda live=True, kind="tonight": P.post_one(full, "Caption", "full page", mark, live, kind=kind, date=DAY)
    return dict(sent=sent, fail=fail, cards=cards, run=run, mark=mark)


@pytest.fixture(autouse=True)
def reply_mode(monkeypatch): monkeypatch.setattr(P, "PHONE_MODE", "reply")


def test_first_card_leads_and_the_rest_follow_in_a_reply(desk, monkeypatch):
    monkeypatch.setattr(P, "PHONE_MODE", "reply"); desk["cards"](3)
    assert desk["run"]() == []
    names = {w: imgs for w, imgs, _ in desk["sent"]}
    assert names["x"] == names["bluesky"] == [f"{DAY}-tonight_1.png"]
    assert names["x_reply"] == names["bluesky_reply"] == [f"{DAY}-tonight_2.png", f"{DAY}-tonight_3.png", "full.png"]
    assert next(a for w, _, a in desk["sent"] if w == "x") == "card 1"
    desk["run"](); assert len(desk["sent"]) == 4   # a second run sends nothing


def test_failed_reply_is_reported_and_only_the_reply_is_retried(desk, monkeypatch):
    monkeypatch.setattr(P, "PHONE_MODE", "reply"); desk["cards"](2); desk["fail"].add("bluesky_reply")
    assert desk["run"]() == ["bluesky reply"]
    desk["fail"].clear(); n = len(desk["sent"])
    assert desk["run"]() == [] and [w for w, *_ in desk["sent"][n:]] == ["bluesky_reply"]


def test_post_without_phone_cards_is_unchanged(desk):
    assert desk["run"]() == []
    assert [(w, i) for w, i, _ in desk["sent"]] == [("x", ["full.png"]), ("bluesky", ["full.png"])]
    desk["cards"](2); desk["run"](); assert len(desk["sent"]) == 2   # an older post never gets a late reply


@pytest.mark.parametrize("mode,images", [("album", [f"{DAY}-tonight_1.png", f"{DAY}-tonight_2.png", f"{DAY}-tonight_3.png", "full.png"]),
                                         ("cards", [f"{DAY}-tonight_1.png", f"{DAY}-tonight_2.png", f"{DAY}-tonight_3.png"])])
def test_other_modes(desk, monkeypatch, mode, images):
    monkeypatch.setattr(P, "PHONE_MODE", mode); desk["cards"](3); desk["run"]()
    assert [i for _, i, _ in desk["sent"]] == [images, images]


def test_dry_run_records_nothing(desk):
    desk["cards"](2); desk["run"](live=False)
    assert not desk["mark"].exists() and not [w for w, *_ in desk["sent"] if w.endswith("reply")]


def test_reply_words_pass_the_caption_gate():
    for k, t in P.REPLY_TEXT.items(): assert P.guard_copy(t, k) == t


def test_long_slates_leave_no_single_game_card():
    from visual.phone.live import split
    for n in range(0, 16):
        parts = split(list(range(n)))
        assert sum(map(len, parts)) == n and all(len(p) <= 10 for p in parts) and (len(parts) < 2 or min(map(len, parts)) > 1)


def test_eric_chose_phone_cards_only():
    assert LIVE_MODE == "cards"   # Dec 22 2026; the full page goes to the website


def test_nfl_schedule_posts_its_four_cards_and_not_the_full_pages(desk, monkeypatch, tmp_path):
    monkeypatch.setattr(P, "PHONE_MODE", "cards"); desk["cards"](4, "nfl-schedule")
    page2 = tmp_path / "full_2.png"; page2.write_bytes(b"p")
    P.post_one(tmp_path / "full.png", "Caption", "full page", desk["mark"], True, extra=[(page2, "page 2")], kind="nfl-schedule", date=DAY)
    assert desk["sent"][0][1] == [f"{DAY}-nfl-schedule_{i}.png" for i in (1, 2, 3, 4)]


# ---- recaps: the caption file lists its own cards (visual/phone/recap_cards.py)
def recap(tmp_path, n, missing=False):
    from visual.phone import recap_cards
    drafts = tmp_path / "drafts"; drafts.mkdir(); man = drafts / "g.json"
    for i in range(n): (drafts / f"g_{i + 1}.png").write_bytes(b"p")
    if n: man.write_text(json.dumps([{"png": f"g_{i + 1}.png", "alt": f"card {i + 1}"} for i in range(n)]))
    cap = {"text": "Caption", "alt": "full page", "cards": recap_cards.publish(man, tmp_path, "g")}
    if missing: (tmp_path / "cards/g_2.png").unlink()
    return cap


@pytest.mark.parametrize("kind", ["nhl-recap", "nba-recap"])
@pytest.mark.parametrize("n,missing,want", [(4, False, ["g_1.png", "g_2.png", "g_3.png", "g_4.png"]), (0, False, ["full.png"]), (4, True, ["full.png"])])
def test_recap_posts_its_four_cards_or_the_full_page(desk, monkeypatch, tmp_path, kind, n, missing, want):
    monkeypatch.setattr(P, "PHONE_MODE", LIVE_MODE); cap = recap(tmp_path, n, missing)
    assert P.post_one(tmp_path / "full.png", cap["text"], cap["alt"], desk["mark"], True, cap=cap, kind=kind) == []
    assert [(w, i) for w, i, _ in desk["sent"]] == [("x", want), ("bluesky", want)]
    assert desk["sent"][0][2] == ("card 1" if len(want) == 4 else "full page")


def test_a_failed_card_never_stops_the_recap(tmp_path, capsys):
    from visual.phone import recap_cards
    man = tmp_path / "g.json"; man.write_text("[]")
    recap_cards.attempt(lambda R: 1 / 0, {}, man)
    assert not man.exists() and "::warning title=Phone cards not built::g: ZeroDivisionError" in capsys.readouterr().out
    assert recap_cards.publish(man, tmp_path, "g") == []


def test_every_nba_team_has_a_logo():
    import re, pandas as pd, tonight_page as TP
    for t in set(pd.read_csv(ROOT / "nba/data/games.csv").home):
        f = re.search(r'src="file://([^"]+)"', TP.logo("nba", t, 30, 24))[1]
        assert pathlib.Path(f).exists(), t


def test_a_one_off_takes_the_standings_slot(desk, monkeypatch, tmp_path):
    """Christmas wishes, Dec 25 2026: trees card alone, the four divisions in a reply, no standings graphic, never twice."""
    d = tmp_path / "graphics/nhl/special"; d.mkdir(parents=True); (tmp_path / "graphics/standings").mkdir(parents=True)
    (tmp_path / f"graphics/standings/nhl_321_{DAY}.png").write_bytes(b"p")
    for n in "abcde": (d / f"{n}.png").write_bytes(b"p")
    (d / f"{DAY}.json").write_text(json.dumps(dict(what="Wishes", png="a.png", alt="trees", text="Caption", reply_text="The full list.", reply=[[f"{n}.png", n] for n in "bcde"])))
    monkeypatch.setattr(sys, "argv", ["post.py", "--kind", "standings", "--date", DAY, "--mode", "live"])
    desk["fail"].add("x_reply")
    with pytest.raises(SystemExit): P.main()
    desk["fail"].clear(); P.main(); P.main()
    assert [(w, i) for w, i, _ in desk["sent"]] == [("x", ["a.png"]), ("bluesky", ["a.png"]), ("bluesky_reply", ["b.png", "c.png", "d.png", "e.png"]), ("x_reply", ["b.png", "c.png", "d.png", "e.png"])]


def test_the_christmas_post_is_ready():
    f = LIVE_ROOT / "graphics/nhl/special/2026-12-25.json"; c = json.loads(f.read_text())
    import copycheck
    assert copycheck.problems(c["text"]) == [] and copycheck.problems(c["reply_text"]) == []
    assert "@" not in c["text"] and len(c["reply"]) == 4 and all((f.parent / p).exists() for p in [c["png"], *(p for p, _ in c["reply"])])


def test_the_copy_editor_reads_the_descriptions_of_the_images_it_is_shown(desk, monkeypatch):
    """Dec 31 2026: it got the full page's description beside the phone cards and reported a column and stars "missing" from the graphic."""
    got = {}
    monkeypatch.setattr(P, "PHONE_MODE", "cards"); desk["cards"](2)
    monkeypatch.setattr(P, "copy_edit", lambda text, label, cap, *a, **k: (got.update(cap), (text, None, {"verdict": "PASS"}))[1])
    assert desk["run"]() == []
    assert got["alt"] == "First image: card 1\nSecond image: card 2" and "full page" in got["facts"].values()
    assert [a for w, _, a in desk["sent"] if w == "x"] == ["card 1"]


def test_a_post_without_phone_cards_keeps_its_own_description():
    assert P.described("full", [("a.png", "full")], {"n": 1}) == {"alt": "full"} == P.described("full", [("a.png", None)], None)


def test_full_page_descriptions_name_only_what_the_page_shows():
    """Dec 31 2026, checked against the pages by eye: no luck column on NBA standings, no projected score on NBA Tonight, no Eric's record on NFL standings."""
    nba, nfl = (LIVE_ROOT / "nba/caption.py").read_text(), (LIVE_ROOT / "nfl/weekly.py").read_text()
    assert "margin predicts" not in nba and "projected score" not in nba and "eq_alt" not in nfl
