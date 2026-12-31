"""Standings and Tonight captions: nothing is said that the day's own tables don't confirm (Eric, Dec 29 2026). No network, no paid call."""
import json, pathlib, random, re, sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "social")]
import copycheck, day_check as D, signoff as S  # noqa: E402


def posted():
    """(kind, day, the words as they went out, Day) for every standings and Tonight post that keeps its words."""
    for f in sorted((ROOT / "graphics/posted").glob("*.json")):
        m = re.fullmatch(r"(2026-12-(?:0\d|1\d|2[0-8]))-(standings|tonight|nba-standings|nba-tonight)", f.stem)
        t = m and (json.loads(f.read_text()).get("copy_editor") or {}).get("after")
        if t:
            d = D.Day(D.KIND[m[2]], m[1])
            if D.head_ok(d, t.split("\n\n")[0]): yield m[2], m[1], t, d


ALL = list(posted())
def words(t): return [s for b in t.split("\n\n")[1:] if not b.startswith("#") and "Fine Print ⬇" not in b for s in D.sentences(b.replace("\n", " "))]


def test_every_past_caption_leaves_only_confirmed_sentences_and_fits():
    assert len(ALL) >= 70; ok = n = 0
    for kind, day, t, d in ALL:
        D.fresh(); n += len(words(t)); ok += sum(D.read(d, s)[0] == "ok" for s in words(t))
        out, cut = D.lock(t, d); D.fresh()
        assert all(D.read(d, s)[0] == "ok" for s in words(out)), (kind, day, out)
        assert not copycheck.problems(out), (kind, day, out)
    assert ok / n > .62      # confirmed wording is not thrown away


def test_the_automatic_sentence_is_confirmed_every_day():
    for f, kinds in (("graphics/captions", ("standings", "tonight")), ("graphics/nba/captions", ("nba-standings", "nba-tonight"))):
        for p in sorted((ROOT / f).glob("2026-12-*.json")):
            if p.stem > "2026-12-28": continue
            for k, c in json.loads(p.read_text()).items():
                if k not in kinds or not c.get("plain"): continue
                d = D.Day(D.KIND[k], p.stem)
                if "tonight" in k and not d.slate: continue
                head = c["headline"]; out, _ = D.lock(f"{head}\n\nNobody can check this.\n\n#NHL", d, c["plain"]); assert len(out) > len(head) + 40, (k, p.stem, out)


def test_planted_errors_are_caught():
    """One number, or one team's name, changed in each confirmed sentence."""
    rnd = random.Random(1); tried = through = 0; missed = []
    for kind, day, t, d in ALL:
        ss = words(t); D.fresh(); good = [D.read(d, s)[0] == "ok" for s in ss]
        for i, s in enumerate(ss):
            if not good[i]: continue
            bad = [s[:m.start()] + str(int(m[0]) + step) + s[m.end():] for m in re.finditer(r"(?<![\d:])\d+(?![\d:%])(?! points,? (?:and|the|with))", s) for step in (1, -1) if int(m[0]) + step > 0 and not re.search(D.W321, s[max(0, m.start() - 30):m.end() + 7], re.I)]
            here = [(n, k) for k, ns in d.names.items() for n in ns[:2] if re.search(rf"(?<!\w){re.escape(n)}(?!\w)", s)]
            for n, k in here[:2]:
                other = rnd.choice([x for x in d.names if x != k and x not in [q for _, q in here]]); bad.append(re.sub(rf"(?<!\w){re.escape(n)}(?!\w)", d.names[other][0], s))
            for b in bad:
                D.fresh()
                for x in ss[:i]: D.read(d, x)
                tried += 1
                if D.read(d, b)[0] == "ok": through += 1; missed.append((day, kind, b))
    print(tried, through, *missed[:40], sep="\n"); assert tried > 300 and through / tried < .05


@pytest.mark.parametrize("sport,day,wrong", [
    ("nhl", "2026-12-28", "San Jose has won 5 straight."), ("nhl", "2026-12-28", "Ottawa beat the Islanders 2-1."), ("nhl", "2026-12-28", "Florida visits Nashville at 8:00 ET."),
    ("nhl", "2026-12-28", "The Rangers are 3rd in the Metro."), ("nhl", "2026-12-28", "A Sabres win moves Buffalo into 4th in the Atlantic."), ("nhl", "2026-12-28", "Nashville visits Florida tonight."),
    ("nba", "2026-12-28", "Boston has won 12 straight."), ("nba", "2026-12-28", "The Timberwolves host the Nuggets at 10:30 ET."), ("nba", "2026-12-28", "Nikola Jokic is out tonight.")])
def test_wrong_or_uncheckable_sentences_are_cut(sport, day, wrong):
    d = D.Day(sport, day); D.fresh(); assert D.read(d, wrong)[0] != "ok"
    head = "NHL tonight: 7 games, Monday Dec 28" if sport == "nhl" else "NBA tonight: 4 games, Monday Dec 28"
    assert D.lock(f"{head}\n\n{wrong}\n\n#NHL", d)[0] == f"{head}\n\n#NHL"


def test_automatic_sentence_takes_the_place_of_what_was_cut():
    c = json.loads((ROOT / "graphics/captions/2026-12-28.json").read_text())["standings"]; d = D.Day("nhl", "2026-12-28")
    out, cut = D.lock("NHL standings through Dec 27\n\nSan Jose has won 5 straight.\n\nToday's Fine Print ⬇️\n#FinePrintSports #NHL", d, c["plain"])
    assert len(cut) == 1 and c["plain"] in out


def test_tables_missing_means_headline_only_and_a_wrong_headline_is_held():
    (out, _), note = D.last_look("standings", "2027-08-01", {}, ["NHL standings through Jul 31\n\nBoston leads.\n\n#NHL", None])
    assert out == "NHL standings through Jul 31\n\n#NHL" and "not readable" in note["tables"]
    with pytest.raises(D.Unreadable): D.last_look("tonight", "2026-12-28", {}, ["NHL tonight: 6 games, Monday Dec 28\n\n#NHL"])


def test_wired_in_after_the_last_edit_and_required_for_the_signature(tmp_path):
    src = (ROOT / "social/post.py").read_text(); one = src[src.index("def post_one("):src.index("def post_nfl(")]
    assert one.index("copy_edit(text") < one.index("add_league_tags(text") < one.index("day_check.last_look(") < one.index("signoff.sign(")
    S.start("p")
    for w in S.MUST: S.review("p", w, "pass")
    with pytest.raises(SystemExit) as e: S.sign("p", "standings", "2026-12-29", tmp_path / "a.png", {}, ["x"])
    assert "claim check" in str(e.value)


def test_dec_29_standings_wording_is_read_and_the_writers_words_come_before_the_automatic_line(capsys):
    """Two true sentences were cut from the Dec 29 NHL standings post ("won in OT", "in over Buffalo"), so a plain line went out."""
    d = D.Day("nhl", "2026-12-29"); cap = json.loads((ROOT / "graphics/captions/2026-12-29.json").read_text())["standings"]
    after = json.loads((ROOT / "graphics/posted/2026-12-29-standings.json").read_text())["copy_editor"]["after"]
    assert D.lock(after, d) == (after, [])
    for bad in ("Florida won in a shootout.", "Nashville won in OT.", "With regulation wins worth 3, Washington would be in over Boston."): D.fresh(); assert D.read(d, bad)[0] != "ok", bad
    (text, _), note = D.last_look("standings", "2026-12-29", cap, [after.replace("won in OT", "squeaked by"), None])
    assert "Florida beat Nashville 3-2" in text and note["went out as"] == text and note["cut"]


def test_a_record_goes_to_the_right_team_when_two_are_named():
    d = D.Day("nba", "2026-12-28"); n = 0
    rec = lambda t: "-".join(map(str, d.rec[t])); name = lambda t: d.names[t][0]
    for a, x, h, y, _ in d.last:
        w, o = (a, h) if x > y else (h, a)
        if d.rec[w] == d.rec[o]: continue
        for f in ("{w} rallied past {o} and is {r}.", "After beating {o}, {w} is {r}.", "{o} faces {w}, which is {r}."):      # Dec 31 2026: the last team named got it
            D.fresh(); assert D.read(d, f.format(w=name(w), o=name(o), r=rec(w)))[0] != "wrong", f
            D.fresh(); assert D.read(d, f.format(w=name(w), o=name(o), r=rec(o)))[0] == "wrong", f
            n += 1
    assert n >= 6
