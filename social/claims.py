"""Claim checks: words a recap prints, tested against the game itself. Free (no model calls). A failed check holds the recap.

Each one is a mistake that went public, or nearly did: "never trailed" for a winner that had trailed (three NFL recaps,
Dec 2026), records without the game just played (17 NHL recaps), a fumble given to the wrong team (three NFL recaps).
"""
import re

_NEVER = re.compile(r"never (?:once )?trailed(?!\s+(?:by\s+)?more)|wire[- ]to[- ]wire", re.I)


def never_trailed(text, margins):
    """`margins`: the winner's lead at every scoring state. Returns the reasons the text can't print."""
    worst = min(margins, default=0)
    if worst < 0 and _NEVER.search(re.sub(r"<[^>]+>", " ", text or "")):
        return [f'says the winner never trailed, but they were behind by {int(-worst)}']
    return []


def goal_margins(teams_in_order, winner):
    """Winner's lead after each goal, from the scoring team of every goal in order."""
    lead, out = 0, []
    for t in teams_in_order:
        lead += 1 if t == winner else -1
        out.append(lead)
    return out


def record_counts_game(name, record, games_before):
    """A printed "W-L-OTL" after a game must add up to the games played before it plus one."""
    m = re.match(r"\s*(\d+)-(\d+)(?:-(\d+))?", record or "")
    if not m or games_before is None:
        return []
    played = sum(int(x) for x in m.groups() if x)
    if played != games_before + 1:
        return [f"{name} record {m[0].strip()} adds up to {played} games; it should be {games_before + 1} with this one"]
    return []


def fuller_record(printed, counted):
    """The record that counts more games. ESPN adds a final to a team's record minutes after the game ends (five NBA records went out one game
    short, Dec 2026); our own count of the season's finals has it at once, and matched ESPN on all 477 games through Dec 28."""
    n = lambda r: sum(int(x) for x in re.findall(r"\d+", r or ""))
    return counted if n(counted) > n(printed) else printed


def fumbles(pairs):
    """[(team the page says lost it, team of the player who fumbled)]."""
    return [f"a fumble is credited to {said}, but the player who fumbled plays for {real}"
            for said, real in pairs if isinstance(real, str) and real and said != real]


def preview_goalies(F, alt=None):
    """An NHL preview may only name the goalies its win chance assumes (Dec 28 2026: Hildeby on the card, Vasilevskiy in the
    win chance). F: facts.json; alt: the goalie card's alt text, None when that card was left out."""
    if alt is None:
        return []
    used, out = F.get("model_starters") or {}, []
    for t in (F["away"], F["home"]):
        g, m = (F.get("goalies") or {}).get(t) or {}, used.get(t) or {}
        if not m or g.get("pid") != m["pid"] or m["name"] not in alt:
            out.append(f"the goalie card has {g.get('name') or 'nobody'} for {t}, the win chance assumes {m.get('name') or 'no goalie'}")
    return out


def other_goalies(texts, F):
    """Goalies of these two teams (facts "roster_goalies") named in the copy who are not in facts "goalies"."""
    last = lambda n: n.split(" ", 1)[-1]
    shown = {last(g["name"]) for g in (F.get("goalies") or {}).values() if g}
    names = {last(n) for ns in (F.get("roster_goalies") or {}).values() for n in ns} - shown
    words = " ".join(t or "" for t in texts)
    return [f"names the goalie {n}, who is not in the facts" for n in sorted(names) if re.search(rf"\b{re.escape(n)}\b", words)]


def slate(games, schedule):
    """A Tonight page must match the league schedule: every game, who is home, and the start time (Dec 28 2026: all seven NHL
    games went out with home and away backwards, and the win chance gave home ice to the wrong team).
    games: [(away, home, "7:00")]; schedule: the same from the schedule file."""
    real, out = {(a, h): t for a, h, t in schedule}, []
    for a, h, t in games:
        if (a, h) in real:
            if t != real[(a, h)]: out.append(f"{a} at {h} is listed at {t}; the schedule says {real[(a, h)]} ET")
        elif (h, a) in real: out.append(f"{a} at {h} is backwards; the schedule has {h} at {a}")
        else: out.append(f"{a} at {h} is not on the schedule")
    on = {frozenset(g[:2]) for g in games}
    return out + [f"{a} at {h} is on the schedule but not on the page" for a, h in real if frozenset((a, h)) not in on]
