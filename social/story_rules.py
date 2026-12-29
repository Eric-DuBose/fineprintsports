"""House rules for every post caption, all sports (Eric, Dec 8 2026, after a launch week of reposts).

A caption tells a simple story a casual fan gets in one read: who's on top, who's hot, what's at stake (standings and
previews), or what happened and the one thing worth opening the graphic for (recaps). No jargon, no model-internal
terms, no clever quips. The same words feed every caption writer (social/hook.py, the three write_story.py files)
and the Copy Editor gate (social/copyedit.py), so the writers and the editor work from one rulebook.
"""
import re

# Humanizer rules (Eric, Dec 9 2026). Distilled from the humanizer skill so unattended runs (GitHub Actions calling the
# API) follow them too. Full rule set and examples: docs/voice/HOUSE-STYLE.md.
HUMAN_RULES = """
Write like a person, not a chatbot (applies to every caption, hook, headline, newsletter line and alt text):
- State the point. No "not X but Y" or "not just X, it's Y", and no "This isn't about X" rebuttals of things nobody said.
- No one-line closers that repeat the point ("That's the real story.", "Let that sink in."), no staged openers
  ("Here's the thing", "Let's dive in", "Honestly?"), no fragment rows ("No heart. No answer. No chance.").
- No sayings that sound deep ("the real question is", "at its core", "the language of").
- No forced lists of three. Use the number of items there really are.
- No em dashes or en dashes in prose. Use a period, comma or colon. (A score like 20-0 is fine.)
- Plain verbs: "is", "has", "beat", not "serves as", "boasts", "marks".
- None of these words: pivotal, crucial, testament, showcase, delve, landscape, vibrant, robust, underscore, tapestry,
  meticulous, enduring, additionally, "it's worth noting". No hype or sales language (stunning, thrilling, electric).
- Don't hint at significance a stat doesn't show ("a sign of things to come", "the future looks bright").
- Vary sentence openings and length. Don't start three sentences with the same word.
- Keep specifics: names, numbers, the one odd detail. Never add a fact to sound livelier."""

STORY_RULES = """Caption rules (The Fine Print, all sports):
- Tell one simple story a casual fan gets in one read. Standings: who's on top, who's hot, what's at stake.
  Previews: the game to watch, why it matters, when it starts. Recaps: what happened, then the one thing in the graphic
  worth opening it for.
- Plain words a sports fan uses at a bar. Records like 18-6, streaks, scores, a win chance as a whole-number percent.
- No jargon or model terms: never "margin figure", "expected goals", "expected points", "xG", "EPA", "WPA",
  "simulations"/"sims", "Pythagorean", "regression", "luck", "leverage", "unblocked shot attempts", "net rating".
  Our models can be mentioned plainly ("our model gives Denver a 20% chance") but never explained in a caption.
- Every post gets its own hook: the one surprising true thing in today's numbers, said so a casual fan gets it at a
  glance and wants to open the graphic. A light, confident touch is good. Puns, wordplay, rhetorical questions,
  "though/but" twists that need a second read, and hype adjectives are not.
- Short sentences. Each sentence makes one point. No sentence over 25 words.
- Don't repeat the score or the headline in the story line.
- Playoff talk scales with the calendar (Eric's rule). Oct-Dec is positioning: "holds a playoff spot for now",
  "would be in if the season ended today". Never "clinched", "lost the spot", "gets in", "drops out", or a bare
  "in"/"out" that reads as settled. This covers the 3-2-1 line too: "the Rangers would be in", not "get in".
  Jan-Feb is the race (gaps, games in hand, who's gaining). Mar-Apr is full stakes (last spot, clinch, elimination).
- A move ("moved into 3rd", "dropped to 4th") is checkable when the facts' division_moves list it. Keep it if it's there.
- Every number must come from the facts given. Never invent a stat, streak, record or name.
- Never say a team deserved to win or lose. No hashtags, no @mentions, no emoji in the story line.
""" + HUMAN_RULES
# Terms that never belong in a post caption. Mechanical check (social/copycheck.py): a line that uses one is dropped.
JARGON = [
    r"\bmargin (?:figure|says|suggests|predicts|implies|number)\b", r"\bexpected[- ](?:goals?|points?)\b", r"\bxG\b",
    r"\bEPA\b", r"\bWPA\b", r"\bsims?\b", r"\bsimulations?\b", r"\bpythag\w*", r"\bregress\w*", r"\bunblocked\b",
    r"\bcorsi\b", r"\bfenwick\b", r"\bPDO\b", r"\bleverage\b", r"\bnet rating\b", r"\bwin probability added\b",
    r"\bthe fine print:", r"\bluck(?:y|iest)?\b",
]
_JARGON_RE = [re.compile(p, re.I) for p in JARGON]


def jargon(text):
    """The jargon terms found in text (empty list = clean)."""
    return [m.group(0) for r in _JARGON_RE for m in [r.search(text or "")] if m]


# Mechanical backstop for the humanizer rules: patterns a careful writer would almost never use on purpose.
# Kept narrow so a good caption is never held. A line that trips one is dropped (copycheck.fix) like jargon.
TELLS = [
    (r"—", "em dash"),
    (r"(?<!\d)–|–(?!\d)", "en dash outside a score"),
    (r"\s--\s", "double-hyphen dash"),
    (r"\bnot (?:just|only|merely|simply)\b[^.!?]{0,60}\bbut\b", "not just X but Y"),
    (r"\b(?:aren't|isn't|wasn't|weren't|didn't|doesn't) (?:just|only|merely)\b[^.!?]{0,60}[,;] (?:they're|it's|he's|she's|they|it|he|she)\b", "isn't just X, it's Y"),
    (r"\b(?:it|this|that)(?:'s| is| isn't| is not) not\b[^.!?]{0,60}[,;] (?:it's|it is|but)\b", "it's not X, it's Y"),
    (r"\b(?:pivotal|crucial|testament|showcas\w+|delve\w*|tapestry|vibrant|robust|underscor\w+|meticulous\w*|"
     r"enduring|breathtaking|must-watch)\b", "stock AI word"),
    (r"\b(?:let's dive|here's the thing|here's what you need|let that sink in|read that again|the real question|"
     r"at its core|it's worth noting|that's the real|the future looks bright)\b", "stock AI phrase"),
]
_TELL_RE = [(re.compile(p, re.I), why) for p, why in TELLS]


def tells(text):
    """AI-writing tells found in text (empty list = clean)."""
    return [why for r, why in _TELL_RE if r.search(text or "")]


# "Trailed by 5 in the second, then led for 42 of 48 minutes": the 42 is the whole game's total, not what came after.
# Dec 28 2026: held on the Suns recap, posted on the Raptors recap, and written once by the Copy Editor itself.
_M = r"\d+ of (?:the |its |their )?\d+ min\w*"
_WHEN = r"(?:then|after|afterward|since|from there|from then on|rest of the way)"
LED_AFTER = re.compile(rf"\b{_WHEN}\b[^.;]*?\b(?:led|leading|ahead)\b[^.;]*?{_M}"
                       rf"|\bled\b[^.;]*?{_M}[^.;]*?\b{_WHEN}\b"
                       rf"|\bwent on to lead\b[^.;]*?{_M}", re.I)


def led_after(text):
    """True when a whole-game minutes-led total is told as if it came after a moment in the game."""
    return bool(LED_AFTER.search(text or ""))


def dedash(text):
    """Swap em dashes and non-score en dashes for commas: a safe automatic repair for model output."""
    t = re.sub(r"\s*(?:—|--)\s*", ", ", text or "")
    return re.sub(r"\s*(?:(?<!\d)–|–(?!\d))\s*", ", ", t)
