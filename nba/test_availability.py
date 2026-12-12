"""Checks for the return dates the season simulation reads from ESPN's injury report (availability.py), from the Model
Reviewer's Dec 12 2026 finding F1. Uses the reports the daily run saved in nba/data.

  python nba/test_availability.py        (or pytest nba/test_availability.py)
"""
import datetime as dt, json, pathlib, sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import availability as AV  # noqa: E402

DATA = ROOT / "data"


def _report(d):
    return json.loads((DATA / f"injuries_{d}.json").read_text())


def test_unchanged_comment_keeps_its_return_date():
    """A comment on both the Dec 8 and the Dec 12 report gives the same sure-out end date on both runs."""
    a, b = "2026-12-08", "2026-12-12"
    last = AV._last_played(b)
    old = {AV._ledger_key(e): e for e in _report(a)}
    n = 0
    for e in _report(b):
        k = AV._ledger_key(e)
        if k not in old or AV.return_days(e["detail"]) is None:
            continue
        pid = str(e.get("id") or "")
        if last.get(pid, "") >= a:                       # he played in between: the comment is stale on Dec 12
            assert AV.sure_out_until(e, b, last.get(pid)) is None, e["name"]
            continue
        ua = AV.sure_out_until(old[k], a, AV._last_played(a).get(pid))
        ub = AV.sure_out_until(e, b, last.get(pid))
        assert ua == ub, (e["name"], ua, ub)
        n += 1
    assert n >= 10, n


def test_news_date_from_comment():
    e = {"team": "OKC", "name": "Taurean Prince", "status": "Out",
         "detail": "Prince underwent arthroscopic right knee surgery Nov. 18 and will be re-evaluated in four weeks"}
    assert AV.news_date(e, "2026-12-12", ledger={}) == dt.date(2026, 11, 18)
    assert AV.sure_out_until(e, "2026-12-12", ledger={}) == "2026-12-16"
    w = {"team": "ATL", "name": "X", "status": "Out", "detail": "X underwent surgery Tuesday and will miss two weeks"}
    assert AV.news_date(w, "2026-12-12", ledger={}) == dt.date(2026, 12, 8)      # Dec 12 2026 is a Saturday
    s = dict(w, since="2026-12-05")
    assert AV.news_date(s, "2026-12-12", ledger={}) == dt.date(2026, 12, 5)


def test_no_sure_out_after_a_game_played():
    """Nobody is held out for sure after he has played since the news."""
    d = "2026-12-12"
    last, led = AV._last_played(d), AV.report_ledger(d)
    for e in _report(d):
        u = AV.sure_out_until(e, d, last.get(str(e.get("id") or "")), led)
        if u is not None:
            assert last.get(str(e.get("id") or ""), "") < AV.news_date(e, d, led).isoformat(), e["name"]


def test_markkanen_comment_is_stale():
    """Lauri Markkanen: 'sidelined for at least one month' on the Dec 8 report, played Dec 10."""
    e = next(x for x in _report("2026-12-08") if "Markkanen" in x["name"])
    last = AV._last_played("2026-12-12")
    pid = str(e.get("id") or "") or next(p for p, n in AV.names().items() if n == e["name"])
    assert last.get(pid, "") >= "2026-12-10"
    assert AV.sure_out_until(e, "2026-12-12", last.get(pid)) is None


def _out_long(d):
    """Listed-Out players on the date's report with 5+ straight missed team games: (team, player id, entry, end date)."""
    V, _ = AV.prepared(d)
    last, led = AV._last_played(d), AV.report_ledger(d)
    inj = _report(d); out = []
    for T in sorted(set(V.team)):
        R = AV.roster(V, T, d); k = AV._streaks(T, d, R)
        for p, (st, det, ent) in AV._report_status(T, R, inj).items():
            if "out" in st.lower() and k[p] >= AV.LONG_K:
                out.append((T, p, ent, AV.sure_out_until(ent, d, last.get(p), led)))
    return out


def test_out_with_future_return_date_counts_one():
    """Model Reviewer C2 (Dec 12 2026): Out with a return date still ahead (or season-ending news) counts 1 on the card
    and in every season-sim game before the date; open-ended Out after 5+ missed games counts Q_OUT_LONG."""
    d = "2026-12-12"
    rows = _out_long(d)
    dated = [r for r in rows if r[3] is not None and r[3] > d]
    open_ = [r for r in rows if not (r[3] is not None and r[3] > d)]
    assert len(dated) >= 8 and open_, (len(dated), len(open_))
    for T, p, ent, until in dated:
        assert AV._dated(("Out", "", ent), AV.LONG_K, d, p), ent["name"]
        assert AV._chance_out("Out", AV.LONG_K, AV._dated(("Out", "", ent), AV.LONG_K, d, p)) == AV.Q_OUT
    for T, p, ent, until in open_:
        assert not AV._dated(("Out", "", ent), AV.LONG_K, d, p), ent["name"]
    # the season sim: before his date a dated player counts Q_OUT, so the gap does not depend on Q_OUT_LONG; once the
    # date passes he fades from the open-ended chance
    T, p, ent, until = min((r for r in dated if r[3] != "9999" and r[3] > "2026-12-20"), key=lambda r: r[3])
    days = [(dt.date.fromisoformat(d) + dt.timedelta(days=i)).isoformat() for i in range(0, 90, 2)]
    games = [(x, T, "LAL" if T != "LAL" else "BOS") for x in days]
    keep = AV.Q_OUT_LONG
    try:
        a = AV.future(d, [ent], games)[T]
        AV.Q_OUT_LONG = 0.5
        b = AV.future(d, [ent], games)[T]
    finally:
        AV.Q_OUT_LONG = keep
    before = np.array([x < until for x in days])
    assert before.any() and (~before).any()
    assert np.allclose(a[before], b[before], atol=1e-12), (a[before], b[before])
    # the card's chance tonight equals the sim's first game
    g, _ = AV.tonight(T, d, [ent])
    assert abs(g - a[0]) < 1e-12, (g, a[0])
    print("  ", len(dated), "dated Out-long players held at 1 until their dates;", len(open_), "open-ended at",
          AV.Q_OUT_LONG, "; checked", ent["name"], "until", until)

if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f(); print("ok", k)
