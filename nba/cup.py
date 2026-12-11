"""The NBA Cup championship game: it does not count in the regular-season standings or stats (the quarterfinals and
semifinals do). It is played at a neutral site, so it gets no home-court edge.

2026 final: Friday Dec 11, 8 PM ET, Hinkle Fieldhouse, Indianapolis. Boston Celtics vs San Antonio Spurs
(ESPN event 401909456, listed with Boston as the nominal home team).

ESPN labels the game as an ordinary season-type-2 event, so everything that builds season tables, standings checks or the
remaining-schedule simulation drops it with is_cup_final(); the preview and recap still use it (cup_final_on / neutral).
"""
CUP_FINAL_IDS = {"401909456"}
CUP_FINALS = {"2026-12-11": frozenset({"BOS", "SA"})}   # ET date -> teams (ESPN codes)


def is_cup_final(ev):
    """ESPN scoreboard event -> True for the Cup championship game (known id, or a notes headline naming it)."""
    if str(ev.get("id")) in CUP_FINAL_IDS:
        return True
    notes = " ".join(n.get("headline", "") for c in ev.get("competitions", []) for n in c.get("notes", [])).lower()
    return "cup" in notes and "final" in notes and "semi" not in notes and "quarter" not in notes


def neutral(date, a, b):
    """True when the game on this ET date between teams a and b (ESPN or house codes) is the Cup final."""
    t = CUP_FINALS.get(str(date)[:10])
    if not t:
        return False
    norm = {"SAS": "SA", "SAN": "SA"}
    return {norm.get(a, a), norm.get(b, b)} == t


def cup_final_on(date, games):
    """The slate row (dict with away/home) that is the Cup final on this date, else None."""
    return next((g for g in games if neutral(date, g["away"], g["home"])), None)
