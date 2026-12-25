# Changing things safely on game days

Set Dec 24, 2026 (Eric approved it in the business review). On Dec 22, 45 pull requests merged in one day, and a test that
evening used up the live X sign-in.

## The 3 PM rule

On a day with NHL, NBA or NFL games, no change that affects posting merges after 3:00 PM ET. It waits until the next morning.
In season that is nearly every day, so plan posting changes for the morning.

A change affects posting when it touches any of these:
- `social/` (except `watch.py` and the audience scoreboard, which post nothing), `visual/`, `brand.py`, `tonight*.py`, `build.py`, `templates/`
- the render, caption or model code a post uses, in `nhl/`, `nba/` or `nfl/`
- a workflow that posts or builds a post
- `.claude/agents/copy-editor.md`, which is the live Copy Editor's instructions

The one exception is a live break: a post is missing, wrong or about to be. Fix only that, and start the pull request title with
"Live fix:". Automatic commits from the posting workflows are not changes and carry on as usual.

Docs, tests, logs, the website and the morning reports can merge at any hour.

## Tests

Every pull request runs every test (`.github/workflows/tests.yml`). Merge only when the run is green. A test is never skipped or
removed to get there.
