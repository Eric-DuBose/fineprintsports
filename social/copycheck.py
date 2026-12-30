"""Copy quality gate for every post (all sports). post.py runs it on the final text just before posting.

problems(text) -> list of reasons the caption is not fit to publish (empty list = fine).
A cut-off hook is the classic failure: the model hits its token limit mid-sentence and the fragment still
passes a length check. We block: text over 280 (X) , a prose line that ends mid-sentence (no closing
punctuation, or ends on , ; : - or a dangling word like "the"/"and"), unbalanced quotes/brackets, "..." cut-offs,
leftover template braces or None/nan, empty text, an editor's note or two versions of the copy (notes()), and jargon/model terms (story_rules.JARGON: "margin figure",
"expected goals", "sims"...).
fix(text) -> (text, problems_left): drops each bad prose line (the hook), which leaves the plain
headline + tags; if that still fails, caller must not post.
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from story_rules import jargon, tells, led_after

LIMIT = 280
WINDEC = re.compile(r"\b\d{1,2}\.\d+%\s+(win chance|chance|to win|favou?rite|of the time)|(win chance|chance to win|modeled winner|wins)[^.\n%]{0,40}?\b\d{1,2}\.\d+%|\(\d{1,2}\.\d+%\)", re.I)
END_OK = ('.', '!', '?', '"', '”', "'", '’', ')')
DANGLING = {"the", "a", "an", "of", "and", "or", "but", "to", "in", "on", "at", "for", "with", "by", "from", "as", "is", "are",
            "was", "were", "has", "have", "had", "that", "than", "then", "its", "their", "his", "her", "over", "into", "vs", "vs."}
FOOTER = re.compile(r"^[^\w#]*(today'?s|tonight'?s|the)?\s*(nhl newspaper|fine print)[^\n]*$", re.I)


def _weighted_len(t):
    return len(t) + t.count("⬇")


def _is_tags(p):
    return all(w.startswith("#") for w in p.split())


def _is_footer(p):
    return "⬇" in p or bool(FOOTER.match(p.strip()))


def _lines(text):
    """Paragraph-ish units: split on blank lines, then on single newlines. Returns [(idx, str)]."""
    out = []
    for blk in re.split(r"\n\s*\n", text.strip()):
        for ln in blk.split("\n"):
            if ln.strip():
                out.append(ln.strip())
    return out


def line_problem(ln, first):
    """Reason this single line is bad, or None. A short first line is a headline (no final period needed)."""
    if _is_tags(ln) or _is_footer(ln):
        return None
    words = ln.split()
    last = re.sub(r"\W+$", "", words[-1]).lower() if words else ""
    if ln.endswith(("...", "…")):
        return f"cut off with an ellipsis: {ln[-40:]!r}"
    if ln[-1] in ",;:-–—/(":
        return f"ends mid-sentence ({ln[-1]!r}): {ln[-50:]!r}"
    if last in DANGLING and ln[-1] not in ".!?\"”":
        return f"ends on a dangling word ({last!r}): {ln[-50:]!r}"
    headline = first and len(words) <= 12 and ln[-1] not in ".!?" and ln.count(". ") == 0
    if not headline and ln[-1] not in END_OK and not ln[-1].isdigit() and ln[-1] != "%":
        return f"does not end like a finished sentence: {ln[-50:]!r}"
    if not headline and ln[-1].isdigit() and len(words) > 6:
        return f"long line ends on a bare number, likely cut off: {ln[-50:]!r}"
    if ln.count("(") != ln.count(")"):
        return f"unbalanced parentheses: {ln[-50:]!r}"
    if ln.count('"') % 2:
        return f"unbalanced quote: {ln[-50:]!r}"
    j = jargon(ln)
    if j:
        return f"jargon a casual fan won't get ({', '.join(j)}): {ln[:60]!r}"
    if led_after(ln):
        return ("minutes led are the whole game's total, so they can't come 'after' a moment in the game: "
                f"give the total in its own sentence: {ln[:60]!r}")
    t = tells(ln)
    if t:
        return f"sounds like an AI wrote it ({', '.join(t)}): {ln[:60]!r}"
    return None


# Working text from a writer or the Copy Editor (Eric, Dec 22 2026: "Rewrite below." and a second version of the story
# went out on X and Bluesky). One of these holds the post: dropping the note alone would leave both versions in.
NOTES = [re.compile(p, re.I | re.M) for p in (
    r"\b(?:re-?writ(?:e|ten)|revis(?:ed|ion)|corrected|edited|updated|new|original|clean|final) ?(?:story|version|caption|copy|text|hook|line|draft)? (?:is )?(?:below|above|follows)\b",
    r"\b(?:see|version|caption|story|draft|copy|text) (?:below|above)\b",
    r"\bhere(?:'s| is|’s) (?:the|a|an|my|your) (?:\w+ )?(?:rewrite|re-?written|revised|revision|corrected|edited|updated|draft|caption|version|story line|hook)\b",
    r"^\W*(?:rewrite|rewritten|revised|revision|corrected|edited?|fix(?:ed)?|draft|caption|story|hook|head|foot|note|editor'?s? note|verdict|problems?|original|before|after|(?:option|version|take|draft|attempt) ?(?:\d|[a-c]|one|two))\b(?: (?:story|version|caption|copy|text|hook|line))?\s*(?::|$)",
    r"\b(?:character (?:limit|count)|(?:under|over|within) \d+ characters|alt text|story line|copy editor|per the rules|as an AI|the facts (?:say|show|file|don't|do not)|(?:I|I've|I have) (?:rewrote|rewritten|revised|cut|removed|kept|changed|fixed))\b",
)] + [re.compile(r"^\W*(?:PASS|FIX|FAIL|HOLD|HEAD|STORY|FOOT)\W*$", re.M)]
_COMMON = {"the", "a", "an", "of", "and", "or", "but", "to", "in", "on", "at", "for", "with", "by", "from", "as", "is", "are", "was",
           "were", "has", "have", "had", "that", "their", "its", "his", "they", "when", "after", "this", "both", "it", "be"}


def _words(ln):
    return {w for w in re.findall(r"\d+(?:[-.]\d+)*|[a-z]+", re.sub(r"['’]s\b", "", ln.lower())) if w not in _COMMON}


def notes(text):
    """Editor's working text in a caption: a note about the copy, or the same story told twice. Empty list = clean."""
    out = []
    for r in NOTES:
        m = r.search(text or "")
        if m:
            out.append(f"editor's note in the caption: {m.group(0).strip()!r}")
            break
    prose = [ln for ln in _lines(text or "") if not _is_tags(ln) and not _is_footer(ln) and len(ln.split()) >= 6
             and not re.fullmatch(r"[^\d,.]+ \d+, [^\d,.]+ \d+(?: \((?:\d?OT|SO)\))?", ln.strip())   # the score line shares its team names with any sentence
             and not re.match(r"[A-Z][\w ]{2,24}: ", ln)]   # labeled lines ("Model pick: ...", "My pick: ...") are meant to look alike
    for i, a in enumerate(prose):
        for b in prose[i + 1:]:
            wa, wb = _words(a), _words(b)
            if len(wa & wb) >= 4 and len(wa & wb) >= 0.5 * min(len(wa), len(wb)):
                out.append(f"two versions of the same copy: {a[:50]!r} and {b[:50]!r}")
                return out
    return out


def problems(text):
    out = []
    if not text or not text.strip():
        return ["empty caption"]
    out += notes(text)
    if _weighted_len(text) > LIMIT:
        out.append(f"over length: {_weighted_len(text)} > {LIMIT}")
    if re.search(r"\{[^}]*\}|\bNone\b|\bnan\b|\bTODO\b", text):
        out.append("template leftovers (braces, None, nan or TODO)")
    if WINDEC.search(text):   # Model Reviewer, Dec 12: our win chances carry +-3 points of fit noise; whole percents only
        out.append("win chance with a decimal: use a whole-number percent")
    for i, ln in enumerate(_lines(text)):
        why = line_problem(ln, i == 0)
        if why:
            out.append(why)
    return out


def fix(text):
    """Round decimal win chances to whole percents, then drop prose lines that fail (the hook) and re-check.
    Returns (new_text, remaining_problems). Editor's notes or two versions of the copy are never patched: the post is held."""
    if notes(text):
        return text, problems(text)
    rounded = WINDEC.sub(lambda m: re.sub(r"\d{1,2}\.\d+%", lambda x: f"{round(float(x.group(0)[:-1]))}%", m.group(0)), text)
    if rounded != text:
        text = rounded
        if not problems(text):
            return text, []
    keep, dropped = [], False
    for i, ln in enumerate(_lines(text)):
        if line_problem(ln, i == 0) and i != 0:
            dropped = True
            continue
        keep.append(ln)
    if not dropped:
        return text, problems(text)
    new = "\n\n".join(keep)
    return new, problems(new)
