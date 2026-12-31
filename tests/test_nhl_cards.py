"""The nightly NHL rating cards: pay only from documents about the player, tracking kept private, nothing published unless the set is whole."""
import datetime as dt, json, pathlib, subprocess, sys

import pandas as pd, pytest, yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT / d) for d in ("nhl/players", "nhl/contracts", "nhl/game", "social")]
import alert, deals, edge, nightly   # noqa: E402

FLOW = yaml.safe_load((ROOT / ".github/workflows/nhl-cards.yml").read_text()); STEPS = FLOW["jobs"]["cards"]["steps"]; SITE = yaml.safe_load((ROOT / ".github/workflows/site-live.yml").read_text())["jobs"]["build"]["steps"]


def claims(**k):
    base = dict(claim_id="c1", player_id=1, player_name="Cutter Gauthier", contract_type="standard", start_season="2026-27", term_years=2, cap_hit_usd=None, aav_usd=None, total_usd=None, confidence_tier="A", published_at="2026-07-01", signed_at="2026-07-01", source_id="forge:x", source_url="https://www.nhl.com/news/cutter-gauthier-signs")
    return pd.DataFrame([base | k])


@pytest.mark.parametrize("change,pay", [
    (dict(aav_usd=13.5e6), 13.5),
    (dict(aav_usd=18e6, source_url="https://www.nhl.com/news/leo-carlsson-signs"), None),      # a story about a teammate
    (dict(aav_usd=13.5e6, source_url="https://puckpedia.com/player/cutter-gauthier"), None),
    (dict(aav_usd=13.5e6, source_id="bsky:puckpedia"), None),
    (dict(total_usd=27e6), 13.5),                                                             # "two years, $27 million"
    (dict(total_usd=4.75e6, term_years=1), None),                                             # one year: the total can hold bonuses
    (dict(aav_usd=13.5e6, total_usd=20e6), None),                                             # the numbers don't agree
    (dict(aav_usd=1.8e6, contract_type="ELC"), None)])                                        # entry-level pay with bonuses in it
def test_pay_comes_only_from_a_document_about_him(change, pay):
    merged = pd.DataFrame(dict(claim_ids=["none"], player_id=[9], start_season=["2020-21"], term_years=[1], contract_type=["standard"], signed_at=[""])); k = deals.clean(claims(**change), merged, {1})
    assert list(k.aav) == ([] if pay is None else [pay])


@pytest.mark.skipif(not deals.OUT.exists(), reason="the pay file is pulled at night, never committed")
def test_every_deal_on_file_has_an_allowed_source():
    d = pd.read_csv(deals.OUT); assert d.source.notna().all() and not d.source.str.contains("puckpedia|capwages|spotrac", case=False).any(); assert d.aav.between(.5, 21).all() and not d.duplicated(["player_id", "start"]).any()


def test_tracking_numbers_are_read_as_given_and_gaps_stay_gaps():
    main = dict(player=dict(gamesPlayed=33), skatingSpeedDetails=dict(maxSkatingSpeed=dict(imperial=23.0251), bursts20To22=69, burstsOver22=3), shotSpeedDetails=dict(avgShotSpeed=dict(imperial=66.586)))
    zone = dict(zoneTimeDetails=[dict(strengthCode="all", offensiveZonePctg=.4468), dict(strengthCode="es", offensiveZonePctg=.4099)]); dist = dict(skatingDistanceDetails=[dict(strengthCode="es", distancePer60=dict(imperial=10.1181))])
    assert edge.read(main, zone, dist) == dict(games=33, stats=dict(speed=23.0251, bursts=72, shot=66.586, oz=40.99, miles60=10.1181))
    assert edge.read(main, None, dict(skatingDistanceDetails=[]))["stats"].keys() == {"speed", "bursts", "shot"} and edge.read(None, None, None) is None


def test_last_nights_late_games_are_waited_for():
    g = lambda i, d, s: dict(game_id=str(i), date=d, state=s); games = [g(1, "2026-12-29", "OFF"), g(2, "2026-12-30", "FINAL"), g(3, "2026-12-30", "LIVE"), g(4, "2026-12-31", "FUT"), g(5, "2026-12-30", "FUT")]
    assert nightly.open_games(games, {1}, dt.date(2026, 12, 31)) == ([2], [3])


# ---------- this repo is public
def test_no_card_or_tracking_file_is_committed():
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split("\n")
    assert not [f for f in files if "beta/nhl/cards/data" in f or "data/private" in f or f.endswith(("edge.json", "league_deals.csv")) or f.startswith("app/src/data/")]
    for f in (ROOT / "nhl/players/data").glob("rating_*.json"): assert "edge" not in json.loads(f.read_text()), f.name


def test_only_the_locked_file_is_uploaded_and_the_lock_is_checked_first():
    up = [s for s in STEPS if "upload-artifact" in s.get("uses", "")]; assert [s["with"]["path"] for s in up] == ["${{ runner.temp }}/cards.enc"]
    names = [s.get("name") for s in STEPS]; assert names.index("The code of the build that is live, with its lock") < names.index("Publish") < names.index("Shut to visitors")
    for n in ("The code of the build that is live, with its lock", "Publish", "Shut to visitors"): assert STEPS[names.index(n)]["if"] == "env.GO == 'true'"
    assert "continue-on-error" not in json.dumps(STEPS) and "refs/heads/main" in FLOW["jobs"]["cards"]["env"]["GO"]


def test_the_daily_build_puts_the_cards_back_after_its_public_upload():
    at = lambda f: next(i for i, s in enumerate(SITE) if f(s)); up = at(lambda s: "upload-artifact" in s.get("uses", "")); put = at(lambda s: "cards.sh latest" in s.get("run", "")); go = at(lambda s: s.get("name") == "Deploy to Cloudflare Pages"); assert up < put < go


def test_a_failed_night_reaches_eric(): assert alert.WORKFLOWS["nhl-cards.yml"] == 1


def test_locked_and_opened_again(tmp_path):
    d = tmp_path / "new"; (d / "nhl/cards/data/p").mkdir(parents=True); (d / "app").mkdir(); (d / "app/index.html").write_text("app"); (d / "pay").mkdir(); (d / "pay/league_deals.csv").write_text("pay"); (d / "nhl/cards/data/index.json").write_text("{}")
    for i in range(600): (d / f"nhl/cards/data/p/{i}.json").write_text('{"name":"secret"}')
    sh = lambda key, *a: subprocess.run(["bash", str(ROOT / "site/scripts/cards.sh"), *map(str, a)], env={"PATH": "/usr/bin:/bin", "CF_TOKEN": key}, capture_output=True).returncode; enc = tmp_path / "c.enc"
    assert sh("k", "lock", d, enc) == 0 and b"secret" not in enc.read_bytes() and sh("other", "put", enc, tmp_path / "x") != 0 and not (tmp_path / "x").exists()
    assert sh("k", "put", enc, tmp_path / "dist") == 0 and (tmp_path / "dist/beta/nhl/cards/data/p/7.json").read_text() == '{"name":"secret"}' and not (tmp_path / "dist/beta/pay").exists()
    assert sh("k", "pay", enc, tmp_path / "pay.csv") == 0 and (tmp_path / "pay.csv").read_text() == "pay"
    (d / "nhl/cards/data/p/5.json").unlink(); assert sh("k", "lock", d, enc) == 0 and sh("k", "put", enc, tmp_path / "dist") != 0 and (tmp_path / "dist/beta/nhl/cards/data/p/5.json").exists()   # a short set never replaces a full one


def test_pay_file_missing_for_a_moment_is_tried_again(monkeypatch):
    """The dataset's owner deletes and re-uploads each file, so a 404 can be over in a minute (Dec 31 2026)."""
    import io, sys, pathlib, urllib.error; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "nhl/contracts")); import deals, pytest
    calls = []
    def serve(up):                                                                       # up(n, url): is the file there on the nth ask
        def ask(req, timeout):
            calls.append(req.full_url.rsplit("/", 1)[-1])
            if not up(len(calls), calls[-1]): raise urllib.error.HTTPError(req.full_url, 404, "Not Found", None, None)
            return io.BytesIO(b"a,b\n1,\n" if calls[-1].endswith(".csv") else b'[{"a": 1, "b": null}]')
        calls.clear(); monkeypatch.setattr(deals.urllib.request, "urlopen", ask); return deals.fetch("claims.csv", waits=(0,))
    whole = serve(lambda n, f: True); assert calls == ["claims.csv"]
    assert serve(lambda n, f: n > 2).equals(whole) and calls == ["claims.csv", "claims.json", "claims.csv"]
    assert serve(lambda n, f: f.endswith(".json")).equals(whole) and calls == ["claims.csv", "claims.json"]      # only the .csv is gone: no waiting
    def gone(req, timeout): raise urllib.error.HTTPError(req.full_url, 404, "Not Found", None, None)
    monkeypatch.setattr(deals.urllib.request, "urlopen", gone)
    with pytest.raises(SystemExit): deals.fetch("claims.csv", waits=(0,))
