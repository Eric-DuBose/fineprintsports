"""House rules for every post caption, all sports (Eric, Dec 8 2026, after a launch week of reposts).

A caption tells a simple story a casual fan gets in one read: who's on top, who's hot, what's at stake (standings and
previews), or what happened and the one thing worth opening the graphic for (recaps). No jargon, no model-internal
terms, no clever quips. The same words feed every caption writer (social/hook.py, the three write_story.py files)
and the Copy Editor gate (social/copyedit.py), so the writers and the editor work from one rulebook.
"""
import re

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
- Early season (Oct-Dec) playoff talk is positioning: "holds a playoff spot for now", never "clinched" or "lost the spot".
- Every number must come from the facts given. Never invent a stat, streak, record or name.
- Never say a team deserved to win or lose. No hashtags, no @mentions, no emoji in the story line."""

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
