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


def fumbles(pairs):
    """[(team the page says lost it, team of the player who fumbled)]."""
    return [f"a fumble is credited to {said}, but the player who fumbled plays for {real}"
            for said, real in pairs if isinstance(real, str) and real and said != real]
