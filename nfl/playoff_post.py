"""Two NFL phone cards, approved by Eric Dec 22 2026. Run by .github/workflows/nfl-cards.yml.

  odds     "Who wins the Super Bowl?"   Thursdays, 4:00 PM ET, regular season
  clinch   "Who can clinch today"       every regular-season gameday, 11:00 AM ET, from Dec 25 2026; nothing on a day that can settle nothing

    python nfl/playoff_post.py due odds|clinch     # prints the date to build and post, or nothing
    python nfl/playoff_post.py build odds|clinch <date>
    python nfl/playoff_post.py preview             # both cards from the newest data, into out/ (pull request check, never posts)

The odds card prints the chances Tuesday's standings page printed. Every clinching claim, and every team shown as already in, is
checked a second time by nfl/clinch_check.py, which shares no code with the finder. One counterexample stops the post.
"""
import datetime as dt, json, os, pathlib, sys, zoneinfo

ROOT = pathlib.Path(__file__).resolve().parents[1]
for p in (ROOT / "social", ROOT / "nfl", ROOT): sys.path.insert(0, str(p))
GAMES = ROOT / "nfl/raw/games.csv"
WEEKLY = ROOT / "graphics/nfl/weekly"
CLINCH_FROM = "2026-12-25"
ET = zoneinfo.ZoneInfo("America/New_York")
ASK = "Which team is too low?"


def schedule(games):
    import weekly as W
    return W.load(games)


def standings_pair(date, root=WEEKLY):
    """(this week's, last week's) posted standings JSON for a Thursday, or a clear error."""
    fs = sorted(f for f in root.glob("nfl_standings_*.json") if f.stem[-10:] <= date)
    J = [json.loads(f.read_text()) for f in fs[-2:]]
    if len(J) < 2: sys.exit("HELD: need this week's and last week's standings pages")
    was, now = J; age = (dt.date.fromisoformat(date) - dt.date.fromisoformat(fs[-1].stem[-10:])).days
    if age > 6: sys.exit(f"HELD: newest standings page is {age} days old ({fs[-1].name}); Tuesday's page did not build")
    if now["facts"]["week"] != was["facts"]["week"] + 1: sys.exit(f"HELD: standings pages are weeks {was['facts']['week']} and {now['facts']['week']}, not back to back")
    for j, f in zip(J, fs[-2:]):
        o = j.get("title_odds") or {}
        if len(o) != 32 or not 97 <= sum(o.values()) <= 103: sys.exit(f"HELD: {f.name} has no complete set of Super Bowl chances")
    return now, was


def posted(kind, date):
    f = ROOT / f"graphics/posted/{date}-nfl-{kind}.json"; d = json.loads(f.read_text()) if f.exists() else {}
    return bool(d.get("x") and d.get("bluesky"))


def due(kind, now, games=GAMES):
    date = now.date().isoformat(); g = schedule(games); left = g[~g.done]
    if posted(kind, date) or not len(left): return None   # already out, or the regular season is over
    if kind == "odds": return date if now.weekday() == 3 and len(g[g.done]) else None
    today = left[left.gameday == date]
    if date < CLINCH_FROM or not len(today): return None
    late = left[left.gameday < date]
    if len(late): sys.exit(f"HELD: no final score yet for {', '.join(late.game_id)}, so nobody's clinching math is right")
    first = min(today.gametime)
    if now.strftime("%H:%M") >= first: sys.exit(f"HELD: today's first game kicked off at {first} ET; the card would be out of date")
    return date


# ---------------------------------------------------------------- captions (templates: every number and claim comes from the card's data)
def tags(teams):
    from run import TAG
    return " ".join(["#FinePrintSports", "#NFL", *(f"#{TAG[t]}" for t in teams)])


def of_note(teams):
    """"league_tags" for a leaguewide post: #NFL, then these teams, most important first. social/post.py adds as many as fit."""
    from run import TAG
    return ["NFL", *dict.fromkeys(TAG[t] for t in teams)]


def odds_caption(now, was, rec, week):
    import weekly as W
    a, b = sorted(now, key=lambda t: -now[t])[:2]; pc = lambda x: W.pc(x / 100); who = lambda t: f"The {W.NICK[t]} ({W.wl(rec[t])})"
    move = {-1: f", down from {pc(was[b])} last week", 0: ", the same as last week", 1: f", up from {pc(was[b])} last week"}
    d = round(now[b]) - round(was[b])
    s = (f"Our model gives {who(a).replace('The', 'the', 1)} the best chance at {pc(now[a])}. "
         f"{who(b)} are next at {pc(now[b])}{move[(d > 0) - (d < 0)]}.")
    return f"Super Bowl odds, Week {week}\n\n{s}\n\n{ASK}\n\n{tags([a, b])}", s


def clinch_caption(D, order):
    from visual.phone import nfl_playoffs as V
    import weekly as W
    name = lambda k: W.NICK[k]
    today = [t for t in order if any(i["now"] for i in D["items"][t])]
    lead = (today or order)[0]; it = next((i for i in D["items"][lead] if i["now"]), D["items"][lead][0])
    way = V.sentence(lead, {**it, "ways": it["ways"][:1]}, D, name).rsplit(" for ", 1)[0].replace("vs. the", "against the")
    s = f"The {name(lead)} clinch {V.GOAL[it['goal']].format(div=W.DIV_OF[lead])} with {way}."
    more = [name(t) for t in today if t != lead]; n = len(more)
    words = "Three Four Five Six Seven Eight Nine Ten Eleven Twelve".split()
    if n: s += f" The {' and '.join(more)} can clinch today too." if n <= 2 else f" {words[n - 3] if n < 15 else n} other teams can clinch today too."
    return f"Who can clinch today\n\n{s}\n\n{tags([lead] + [t for t in today if t != lead][:2])}", s


# ---------------------------------------------------------------- build
def verify(D, P, games):
    """Every claim on the card, checked by the separate tiebreaker code."""
    import clinch_check as K
    k = K.Checker(games); bad = []; n = 0
    claims = [(t, i["goal"], sc) for t, its in D["items"].items() for i in its for sc in i["ways"]] + [(t, "berth", ()) for t in D["in"]]
    for t, goal, sc in claims:
        n += 1
        if k.counterexample(t, goal, sc): bad.append(f"{t} {goal} {' + '.join(' '.join(x) for x in sc) or 'already in'}")
    if bad: sys.exit("HELD: the second check found a finish that breaks these claims: " + "; ".join(bad))
    print(f"second check: {n} claims, no counterexample"); return n


def odds(date, games):
    import league_block as LB, weekly as W
    from visual.phone import nfl_playoffs as V
    from visual.platforms import CARD
    now, was = standings_pair(date); wk = now["facts"]["week"]; g = schedule(games); rec = W.records(g[g.week <= wk]); o, p = now["title_odds"], was["title_odds"]
    text, plain = odds_caption(o, p, rec, wk + 1); top = sorted(o, key=lambda t: -o[t])[:10]
    alt = (f"The Fine Print: who wins the Super Bowl? The ten teams with the best chance entering NFL Week {wk + 1}, from 10,000 simulations: "
           + ", ".join(f"{W.NICK[t]} {W.pc(o[t] / 100)}" for t in top) + ". Each row also shows the team's record and the change since last week.")
    facts = {"week": wk + 1, "top_ten": {W.NICK[t]: {"record": W.wl(rec[t]), "chance": W.pc(o[t] / 100), "last_week": W.pc(p[t] / 100)} for t in top}, "of_note": top[:5],
             "league": LB.block(g[g.week <= wk], top)}
    return [V.odds_card(o, p, rec, wk + 1)], CARD, text, plain, [alt], facts, f"Super Bowl odds, Week {wk + 1}"


def clinch(date, games):
    import league_block as LB, weekly as W
    from visual.phone import nfl_playoffs as V
    from visual.platforms import CARD_TALL
    P = V.paths(games); D = V.clinch_data(date, games, P); sg = W.load(games)
    if not D: return None
    verify(D, P, games)
    pages = V.clinch_cards(D, games); order = [t for _, pg in pages for t in pg]
    if len(pages) > 4: sys.exit(f"HELD: {len(pages)} cards; a post holds four")
    say = lambda t: f"{W.NICK[t]}: " + "; ".join(V.sentence(t, i, D, lambda k: W.NICK[k]) for i in D["items"][t])
    day = f"{dt.date.fromisoformat(date):%A, %B} {int(date[-2:])}"
    alts = [(f"The Fine Print: who can clinch today, NFL, {day}{f', card {n} of {len(pages)}' if len(pages) > 1 else ''}. " + ". ".join(map(say, pg)) + ".")[:1000]
            for n, (_, pg) in enumerate(pages, 1)]
    text, plain = clinch_caption(D, order)
    facts = {"date": day, "week": D["week"], "can_clinch": {W.NICK[t]: {"record": W.wl(D["rec"][t]), "ways": say(t), "settled_by_todays_games": any(i["now"] for i in D["items"][t])} for t in order},
             "already_in": [W.NICK[t] for t in D["in"]], "of_note": [t for t in order if any(i["now"] for i in D["items"][t])] or order,
             "league": {"rows": {t: W.wl(D["rec"][t]) for t in order}, "slate": LB.slate(sg[(sg.gameday == date) & ~sg.done])}}
    return [h for h, _ in pages], CARD_TALL, text, plain, alts, facts, "Who can clinch today"


RULES = {"odds": f"Eric asked for this as a conversation starter: keep the closing question '{ASK}' exactly as written.",
         "clinch": "Clinching claims are proven for these exact results. Never change a result ('win or tie' is not 'win'), an opponent, or what is clinched."}


def build(kind, date, games=GAMES, out=WEEKLY):
    from PIL import Image
    from visual.cards import render
    import copycheck
    stem = out / f"nfl_{kind}_{date}"; mark = ROOT / f"graphics/posted/{date}-nfl-{kind}.json"
    if out == WEEKLY and mark.exists() and stem.with_suffix(".json").exists(): print("one platform is already out: keeping its card and caption"); return True
    r = (odds if kind == "odds" else clinch)(date, str(games))
    if not r: print(f"nothing can be settled on {date}: no card"); return False
    pages, size, text, plain, alts, facts, headline = r
    bad = copycheck.problems(text)
    if bad: sys.exit(f"HELD: caption: {'; '.join(bad)}\n{text}")
    pngs = render(pages, stem, size=size)   # strict: text cut off, too small or past the edge stops here
    for p in pngs:
        if Image.open(p).size != (size["w"] * size["scale"], size["h"] * size["scale"]): sys.exit(f"HELD: {p.name} is the wrong size")
    note = facts.pop("of_note"); league = facts.pop("league")
    cap = {"text": text, "league_tags": of_note(note), "alt": alts[0], "png": pngs[0].name, "more": [[p.name, a] for p, a in zip(pngs[1:], alts[1:])], "headline": headline, "plain": plain,
           "facts": {"rules": RULES[kind], **facts},
           "league": league}   # for social/league_check.py
    stem.with_suffix(".json").write_text(json.dumps(cap, indent=1, ensure_ascii=False) + "\n")
    print(text); return True


def preview():
    """Pull request check: draw both cards from the newest data. The clinch card takes the next gameday."""
    out = ROOT / "out/nfl-cards"; out.mkdir(parents=True, exist_ok=True); g = schedule(GAMES); left = g[~g.done]
    if not len(left): print("the regular season is over: nothing to draw"); return
    last = max(f.stem[-10:] for f in WEEKLY.glob("nfl_standings_*.json"))
    build("odds", last, out=out); build("clinch", min(left.gameday), out=out)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "due": print(due(a[1], dt.datetime.now(ET)) or "")
    elif a[0] == "build":
        made = build(a[1], a[2])
        if os.environ.get("GITHUB_OUTPUT"): open(os.environ["GITHUB_OUTPUT"], "a").write(f"made={'1' if made else ''}\n")
    else: preview()
