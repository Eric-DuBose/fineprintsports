# Auto-posting to X and Bluesky

GitHub Actions posts the daily graphics (`.github/workflows/post.yml`):

| What | When |
|---|---|
| Standings graphic | As soon as the morning run pushes it |
| Tonight preview | 4:30 PM ET; ~10:30 AM ET when the first game starts before 5 PM |
| NHL game previews: one post with four phone cards. Bluesky: every game. X: up to 5 featured games (Lightning and Wild always) | Each game, 10 minutes to 3 hours before puck drop (`nhl-preview.yml`) |
| Anything, on demand | Actions tab → **Post graphics** → **Run workflow** |

Post text and alt text come from `graphics/captions/D.json` (written by `captions.py`, editable by hand).
Every post is recorded in `graphics/posted/`, so nothing posts twice.

**Test mode is the default.** Until the repository variable `POST_MODE` is `live`, every run only signs in
and prints what it would post. Turn it on at Settings → Secrets and variables → Actions → **Variables** →
New repository variable → `POST_MODE` = `live`. Delete it (or set `dry`) to pause posting.

## Setup checklist (repository secrets)

Settings → Secrets and variables → Actions → **Secrets** → New repository secret.

| Secret | Where it comes from |
|---|---|
| `X_CLIENT_ID` | X developer portal → your app → Keys and tokens → OAuth 2.0 Client ID |
| `X_CLIENT_SECRET` | Same page → Client Secret |
| `X_REFRESH_TOKEN` | Run `python3 social/x_auth.py` once on your own computer (below) |
| `GH_PAT` | A GitHub fine-grained token that can update this repo's secrets (below) |
| `BSKY_HANDLE` | Your Bluesky handle, e.g. `fineprintsports.bsky.social` |
| `BSKY_APP_PASSWORD` | Bluesky → Settings → Privacy and security → App passwords → Add |

A platform whose secrets are missing is simply skipped.

### X sign-in (once)
X portal settings: **Read and write**; type **Web app, automated app or bot**; Callback URI
`http://127.0.0.1:8080/callback`. Then on your computer:

```
git clone https://github.com/Eric-DuBose/fineprintsports && cd fineprintsports
python3 social/x_auth.py
```

Sign in as the account that should post, click **Authorize**, and save the token it prints as `X_REFRESH_TOKEN`.
X replaces that token every time it's used; the workflow saves the new one automatically (that's what `GH_PAT`
is for). If X posting ever says the token is invalid, run `x_auth.py` again.

### GH_PAT (lets the workflow save X's rotating token)
GitHub → Settings → Developer settings → Personal access tokens → **Fine-grained tokens** → Generate new token.
Repository access: **Only select repositories** → `fineprintsports`. Permissions → Repository → **Secrets: Read and
write** and **Environments: Read and write** (the newest X token is kept in the `social-post` environment, which a job reads
when it starts, so two posting jobs in a row never use the same one). Expiration: up to 1 year (set a reminder to renew). Save it as the `GH_PAT` secret.

## Posting lineup (all times ET, winter; crons are UTC so they run an hour early in summer)
| Sport | What | When | Workflow |
|---|---|---|---|
| NHL | Standings | 10:15 AM (catch-up 11:15) | post.yml |
| NHL | Tonight preview | 4:30 PM (about 10:30 AM on early slates) | post.yml |
| NHL | Game recaps | Within ~15 min of each final, 2 PM to 3 AM | nhl-live.yml |
| NBA | Standings | 11:00 AM (catch-up 12:00) | nba-post.yml |
| NBA | Tonight | 5:00 PM (catch-up 6:00); noon on early-game days, first tip before 5 PM (catch-up 1:05) | nba-post.yml |
| NBA | Game recaps | Within ~10 min of each final | nba-live.yml |
| NFL | Standings | Tuesday 12:00 PM (catch-up 2:00), once Monday night is scored | daily-graphics.yml |
| NFL | Week preview + playoff scenarios | Wednesday 10:00 AM (catch-up 12:00) | daily-graphics.yml |
| NFL | Game recaps | Within ~10 min of each final, from Week 14 | nfl-live.yml |

Recap runs don't rely on GitHub's schedule alone, which can run 30 minutes late. `recap-clock.yml` (`social/recap_clock.py`) watches the
scoreboards from noon to 3 AM ET and starts the right recap run within about two minutes of a final. It posts nothing itself and makes no
paid calls. The scheduled runs stay on as the backup.

## Fact check and sign-off (every post, all sports, from Dec 29 2026)
Plain code, no paid call. In order, inside `social/post.py`:
1. **League check** (`social/league_check.py`): teams, home and away, date, start time, records, final scores, standings, published
   goalies and the "A at B" and win-streak words, against ESPN's feed read at that moment. A caption file may carry a "league" block
   (rows, seeds, streaks, slate, finals) and each key present is compared. A mismatch holds the post and it is checked again 20 minutes
   later. If ESPN can't be reached, or the check itself breaks, nothing posts.
2. **Copy Editor** and the mechanical checks, as before.
3. **Editor in Chief sign-off** (`social/signoff.py`): reads the final words against the league once more, refuses when a review is
   missing, and is saved in the post's record under "signoff". `x_post` and `bsky_post` will not send without it.
`python social/signoff.py 2026-12-29` lists the day's posts and who signed each. `python social/league_check.py --replay DAY ...`
reads back what went out on those days and posts nothing (workflow "League check").
A hand release (`"release": true` in the held file) lets through only the findings listed in that file; a new finding holds it again.

## Copy Editor gate (every post, all sports)
Before anything posts, `social/post.py` sends the caption, its facts, the alt text and the graphic to the Copy Editor
(`social/copyedit.py`, Claude Sonnet, roughly 1 to 2 cents a post; job description `.claude/agents/copy-editor.md`,
caption rules `social/story_rules.py`). It returns PASS (posts as written), FIX (rewrites the story line; code then
checks the rewrite for cut-offs, jargon, untraceable numbers and length, with one retry), FAIL (falls back to the
plain data line the caption writer built, then the headline and hashtags) or HOLD (headline or score doesn't match the
graphic: nothing posts, the run fails). The verdict and before/after are saved in the graphics/posted marker.
The mechanical checks (`social/copycheck.py`: cut-offs, over 280, leftovers, jargon terms) run after it on the final text.
A caption Eric approved word for word can carry `"copy_approved": "Eric, <date>"` to skip the model pass.
Samples on this week's captions: `docs/copy/COPY-EDITOR-SAMPLES.md` (`python scripts/copyedit_sample.py`).

## Models
Routine runs stay on cheap models (Eric's model policy, .claude/agents/README.md): standings/preview hooks and NBA/NHL
recap copy on claude-haiku-5-5, the Copy Editor gate on claude-sonnet-5-6, NFL copy on claude-opus-5-6 as Eric set it
on Dec 8. The caption rules and the gate were written on the top model after bad captions reached the public; that
doesn't change what the daily runs use.

Rules: hashtags only, never @mentions (`no_mentions` in post.py strips any, for every kind). Nothing posts to X unless the
image upload is confirmed. Markers in graphics/posted/ stop a second post. Hooks come from Claude when ANTHROPIC_API_KEY is
set (social/hook.py); NFL copy (standings, preview, recaps) uses claude-opus-5-6, NBA/NHL use claude-haiku-5-5; otherwise a plain data line is used. Everything is a dry run until the repo variable POST_MODE is "live".

## Safeguards against missed posts (Dec 22 2026)
- **X sign-in:** only a posting run on main can use it. The run first proves it can save (`save_x_token.sh --check`), then signs in and saves
  the new code before it posts anything. Pull requests, branches, tests and dry runs never sign in.
- **No writer, no problem:** NHL previews fall back to copy built from the facts (`nhl/game/plain_copy.py`) from 90 minutes before puck
  drop. Every other graphic already carries a plain caption or its headline.
- **After an X outage:** recaps go to X until noon ET the next day; older ones stay on Bluesky only (`social/fresh.py`). A recap that keeps
  failing can't hold up the others.
- **Paid calls:** none on pull requests (`tests/test_safeguards.py` checks every workflow). The caption test is by hand, 25 captions at most.
- **Post watch** (`social/watch.py`, every 15 minutes, and the moment a posting workflow fails): checks every scheduled post against what
  went out. From 9:20 AM ET (NBA from 8:30) it also reports a daily graphic that was not built, hours before it is due.
- **The alert** (`social/alert.py`): one GitHub issue, "Posts at risk or missing", assigned to Eric and naming him, so GitHub can send it to his
  phone and email. A comment goes out only for a new problem.
  The same line goes on the standing pull request "Post alerts (keep open, do not merge)", which wakes the Claude thread that tells Eric in the
  project. Closing or renaming that pull request cuts this off. It also lists a posting workflow whose latest run failed.
- **Pages that run off the bottom:** measured when they are drawn, not when they post. `visual/fit.py` (NBA and NFL standings, the NFL schedule,
  the Scorecard) draws a long page up to 10% smaller; the Tonight pages turn a full card into a row. A page that still can't fit is not saved.
- **Held NFL recaps:** `nfl/live.py recheck` looks again the next morning on corrected data (`nfl-recheck.yml`). One that passes waits for
  Eric's OK; it never posts by itself.
- **What the Copy Editor sees** (Eric, Dec 28 2026): the phone cards in the post, on one sheet no bigger than the page image it used to get, so it is
  still one paid call per post at the same price. The website page is checked by code, free (`visual/fit.py`); a flaw there is listed as WEBSITE
  in the alert and the post goes out.
- **Hung runs:** a stalled GitHub download is dropped after 30 seconds and tried again, and every posting job has a time limit.

## Instagram (by hand, Dec 26 2026)
`social/instagram.py` posts a draft from `graphics/instagram/` to fine.print.sports through `.github/workflows/instagram.yml`. There is no
schedule: Eric approves every post for the first two weeks. His approval is stored with a fingerprint of the caption, alt text and images,
so any later edit holds the post. Use 1080x1350 JPEGs, all one size; at most 10 images and 5 hashtags. The secret is `IG_ACCESS_TOKEN`
(Meta app "Fine Print Posting", portfolio "The Fine Print"). Run the workflow with `check` to test the sign-in; it posts nothing.

## Held for the graphic

If the Copy Editor finds a false statement, contradicting numbers or unreadable text on a graphic, nothing posts. The hold is
saved in `graphics/posted/held/<post>.json` with the reasons, the queue moves on to the next game, and the post watch flags it.
To post it anyway, add `"release": true` to that file. A rebuilt graphic gets a fresh look on its own.
Recaps also have code checks (`social/claims.py`): "never trailed", records and fumbles are compared with the game data.
