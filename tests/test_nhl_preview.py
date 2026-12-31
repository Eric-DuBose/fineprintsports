"""NHL game previews: which games post where and when, and the checks on the copy (Eric, Dec 22 2026)."""
import datetime as dt, json, pathlib, re, sys

import numpy as np
import pandas as pd
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "nhl/game"), str(ROOT / "social")]
import preview_thread as T, write_thread as WT   # noqa: E402

DAY, UTC = dt.date(2027, 1, 9), dt.timezone.utc
EVENING = dt.datetime(2027, 1, 10, 0, 0, tzinfo=UTC)   # 7 PM ET


@pytest.fixture
def slate(monkeypatch, tmp_path):
    """Twelve games at 7 PM and one at 10 PM; ids ending 01 to 05 are the featured ones. Records go to a scratch folder."""
    ids = [2026020700 + i for i in range(1, 14)]
    start = [pd.Timestamp(EVENING)] * 12 + [pd.Timestamp(EVENING) + pd.Timedelta(hours=3)]
    G = pd.DataFrame(dict(game_id=ids, away="AAA", home="BBB", state="FUT", start=start))
    monkeypatch.setattr(T, "games", lambda day: G)
    monkeypatch.setattr(T, "full_games", lambda day, *a: set(ids[:5]))
    monkeypatch.setattr(T, "ROOT", tmp_path)
    return ids


def built(root, gid, when, status="auto"):
    f = root / f"graphics/nhl/previews/{DAY}/{gid}.json"; f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(dict(status=status, built_utc=when.isoformat())))


def posted(root, gid, when, **done):
    f = root / f"graphics/posted/nhl-preview-{gid}.json"; f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(dict(updated_at=when.isoformat(), **done)))


def test_featured_on_both_the_rest_on_bluesky():
    own = {2026020701}
    assert T.platforms(2026020701, own) == ["x", "bluesky"]
    assert T.platforms(2026020702, own) == ["bluesky"]


@pytest.mark.parametrize("every", [15, 30])
def test_a_full_slate_all_posts_before_puck_drop(slate, tmp_path, every):
    now, seen = EVENING - dt.timedelta(minutes=T.OPEN_MIN), []
    while now < EVENING + dt.timedelta(hours=3):
        n = T.due(now)
        if n:
            ids, day = n.split(" "); assert day == str(DAY)
            ids = [int(i) for i in ids.split(",")]; assert len(ids) <= T.MAX_RUN
            for i in ids:
                built(tmp_path, i, now); posted(tmp_path, i, now, x_done=True, bluesky_done=True)
            seen += ids
        now += dt.timedelta(minutes=every)
    assert sorted(seen) == sorted(slate) and len(set(seen)) == len(seen)
    assert set(seen[:5]) == set(slate[:5])   # featured games first


def test_a_failed_game_waits_and_does_not_hold_up_the_rest(slate, tmp_path):
    now = EVENING - dt.timedelta(minutes=170)
    built(tmp_path, slate[0], now, status="failed")
    assert str(slate[0]) not in T.due(now + dt.timedelta(minutes=5))
    assert str(slate[0]) in T.due(now + dt.timedelta(minutes=26))


def test_one_platform_failed_is_due_again_right_away(slate, tmp_path):
    now = EVENING - dt.timedelta(minutes=170)
    built(tmp_path, slate[0], now); posted(tmp_path, slate[0], now + dt.timedelta(minutes=3), bluesky_done=True)
    assert not T.taken(slate[0], DAY, now + dt.timedelta(minutes=5))
    assert T.taken(slate[0], DAY, now + dt.timedelta(minutes=5), ["bluesky"])   # a Bluesky-only game is finished


def test_x_down_does_not_starve_the_bluesky_games(slate, tmp_path):
    """Dec 22 2026: X sign-in was down. The five featured games keep retrying X, and every other game still posts."""
    now, seen = EVENING - dt.timedelta(minutes=T.OPEN_MIN), set()
    while now < EVENING - dt.timedelta(minutes=T.CLOSE_MIN):
        for i in map(int, (T.due(now) or " ").split(" ")[0].split(",") if T.due(now) else []):
            seen.add(i); built(tmp_path, i, now); posted(tmp_path, i, now + dt.timedelta(minutes=2), bluesky_done=True)
        now += dt.timedelta(minutes=15)
    assert set(slate[:12]) <= seen


def draft():
    c = json.loads((ROOT / "nhl/game/previews/2026-12-12_PIT_at_TBL.thread.copy.json").read_text())
    return {**{k: c.get(k) or c[f"v2_{k}"] for k in WT.TEXT}, "little_keys": c["little_keys"], "post": c["post"]}


def test_copy_checks(monkeypatch):
    monkeypatch.setattr(WT, "known_numbers", lambda F: {str(i) for i in range(100)} | {"4.9"})
    assert WT.problems(draft(), {}) == []
    for text, why in (("Tampa Bay is the favorite tonight.", "names a pick"), ("Our model likes this one.", "process talk"),
                      ("Vasilevskiy has 555 saves.", "not in the facts"), ("Go #GoBolts tonight.", "no hashtags"),
                      ("Follow @someone tonight.", "no @"), ("", "is empty")):
        d = draft(); d["post"] = dict(text=text, text_bsky=text)
        assert any(why in p for p in WT.problems(d, {})), why


def backup_facts():
    """Facts with only what the backup copy reads: one hot team, one cold one."""
    def team(name, res, gf, ga, r):
        little = {k: dict(label=k, disp="9-5-2", rank=(r + 3 * i) % 32 + 1) for i, k in enumerate(WT.LITTLE)}
        metrics = {k: dict(season=21.5, last10=20.0, rank=(r * i) % 32 + 1) for i, k in enumerate(("gf", "ga", "xf", "xa", "pp", "pk"), 1)}
        return dict(name=name, pts=40, record="18-12-4", last10="5-4-1", little=little, metrics=metrics,
                    recent=[dict(date="2026-12-20", opp="X", home=True, gf=gf, ga=ga, result=x) for x in res])
    return dict(date="2026-12-22", away="CBJ", home="VGK", sim=dict(model_home_win=.55), listing=dict(time="7:00", tv="", venue="T-Mobile Arena"),
                teams=dict(CBJ=team("Columbus", "WWWLW", 5, 2, 4), VGK=team("Vegas", ["L", "OTL", "L", "L", "W"], 2, 3, 11)),
                goalies=dict(CBJ=dict(name="Cam Talbot", gsax=3.6, sv=.895), VGK=None))


def test_backup_copy_passes_the_checks_and_waits_until_puck_drop_is_near(tmp_path, monkeypatch):
    (tmp_path / "facts.json").write_text(json.dumps(backup_facts()))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("PLAIN_OK", "0")
    assert WT.write(tmp_path) == 1 and not (tmp_path / "copy.json").exists()
    monkeypatch.setenv("PLAIN_OK", "1")
    assert WT.write(tmp_path) == 0
    c = json.loads((tmp_path / "copy.json").read_text())
    assert c["written_by"] == "plain_copy" and "needs_review" not in c
    assert c["post"]["text"].startswith("Blue Jackets at Golden Knights, 7:00 PM ET at T-Mobile Arena. ")


def test_checked_preview_caption_stands_when_the_editor_is_down(monkeypatch):
    import copyedit, post
    text = "Flames at Stars, 8:00 PM ET. The Flames are winless in their last 4 games.\n#Flames #NHL"
    monkeypatch.setattr(copyedit, "ask", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no credit")))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    x, b, rep = post.copy_edit(text, "t", {"alt": "", "facts": {}}, None, "nhl-preview", text, keep_on_fail=True)
    assert "winless in their last 4" in x and "winless in their last 4" in b and rep["verdict"] == "UNCHECKED"


def test_a_goalie_with_too_few_games_to_rank_does_not_stop_the_preview():
    """Dec 22 2026: Detroit's starter had 6 games and no league rank, and the whole Toronto at Detroit preview failed."""
    from types import SimpleNamespace as NS
    from visual.phone import nhl_preview_cards as K
    F = backup_facts(); gk = dict(name="Michal Postava", sv=.948, gsax=7.5, rank=None, of=64, last10_gsax=7.5, ga=6, gp=6)
    for T in F["teams"].values():
        T["metrics"] = {k: dict(season=50.0, last10=50.0, rank=3, trend="up") for k, *_ in K.LADDER}
    p = NS(a="CBJ", h="VGK", T=F["teams"], G=dict(CBJ=gk, VGK={**gk, "rank": 4}), S=dict(top_finals=[dict(home=3, away=2, pct=6.1)]), wp=60.0, w="VGK", ink=dict(CBJ="#000", VGK="#111"))
    assert "too few games to rank" in K.alts(p, dict(little_keys=WT.LITTLE[:8]))["goalies"]
    page = K.goalies_card(p, dict(v2_goalies_title="T"), dict(goalies=dict(CBJ=[1.0] * 9, VGK=[2.0] * 9)), "")
    assert "None" not in page and "4th" in page


def test_top_finals_are_the_most_common_scores_of_either_team():
    """Eric, Dec 27: the card lists the three most likely finals with their chances, whoever wins them."""
    import preview
    games = [(3, 2)] * 5 + [(2, 3)] * 4 + [(4, 1)] * 3 + [(1, 0)] * 3 + [(5, 4)]
    hg, ag = (np.array(x) for x in zip(*games))
    assert preview.top_finals(hg, ag) == [(3, 2, 5), (2, 3, 4), (1, 0, 3)]
    assert preview.winner_final(hg, ag, .56) == "3-2" and preview.winner_final(hg, ag, .44) == "2-3"


def pick_page(wp=60.0):
    from types import SimpleNamespace as NS
    from visual.phone import nhl_preview_cards as K
    F = backup_facts(); T_ = F["teams"]
    S = dict(n=100, top_finals=[dict(home=3, away=2, pct=6.1), dict(home=2, away=3, pct=5.7), dict(home=4, away=3, pct=5.4)])
    p = NS(a="CBJ", h="VGK", T=T_, S=S, wp=wp, w="VGK", ink=dict(CBJ="#002654", VGK="#B4975A"), nm=lambda t: T_[t]["name"], col=lambda t, s: s)
    G = {2: {3: 6}, 3: {2: 6, 4: 5}, 0: {1: 2}}
    return K, p, K.pick_card(p, dict(when="Tonight · 7:00 PM ET", headline_card="H", v2_pick_line="L"), G, "")


def test_pick_card_marks_first_second_and_third_differently():
    K, p, page = pick_page()
    marks = [r for r in re.findall(r"<rect [^>]*>", page) if 'width="30"' in r]
    vgk = p.ink["VGK"]; first = [r for r in marks if K.tint(vgk, K.SHADE[0]) in r]; third = [r for r in marks if K.tint(vgk, K.SHADE[2]) in r]
    second = [r for r in marks if "dasharray" in r and p.ink["CBJ"] in r]   # the score the other team wins is in its color
    assert len(marks) == 3 and len(first) == len(second) == len(third) == 1
    assert f'stroke="{vgk}"' in first[0] and "dasharray" not in first[0] and 'fill="none"' in second[0] and "transparent" in third[0]
    at = [page.index(x) for x in ("VGK 3-2", "CBJ 3-2", "VGK 4-3")]
    assert at == sorted(at) and "6.1%" in page and "Projected final" not in page


def test_every_team_reads_on_its_own_shade():
    """The number stays legible on its shading. The Islanders' orange, 3.0 on plain paper, is the palest team color."""
    import itertools
    import build
    from visual.phone import nhl_preview_cards as K
    def lum(c):
        v = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        v = [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in v]
        return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]
    import pregame
    for a, h in itertools.permutations(sorted(pregame.ID.values()), 2):
        for ink in build.team_inks(a, h):
            assert (lum(K.tint(ink, K.SHADE[0])) + .05) / (lum(ink) + .05) >= 2.3, (a, h, ink)


def test_a_coin_flip_still_lists_the_likely_finals():
    _, _, page = pick_page(50.2)
    assert "Too close" in page and "VGK 3-2" in page
