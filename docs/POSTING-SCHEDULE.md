# The Fine Print: posting and automation schedule

Every time below is Eastern Time, read from the workflow cron lines and the live scheduled tasks on Dec 8, 2026.
GitHub runs its crons in UTC and ours are set for winter (EST, UTC-5), so from the March clock change they run an hour early until they are edited.
GitHub also runs crons a few minutes late, sometimes more. Catch-up runs do nothing if the first run already posted.
Nothing goes live unless the repo variable `POST_MODE` is `live`; otherwise every run is a dry run.
Every caption now goes through the copy check (`social/copycheck.py`) before posting.

## Daily, by sport

| Time (ET) | What | Sport | Workflow / task | Posts? |
|---|---|---|---|---|
| 6:30 AM | NBA data refresh, standings and tonight graphics built | NBA | `nba-daily.yml` | No |
| 7:55 AM | Daily content check (confirms yesterday's posts, logs desk actions) | Staff | Scheduled task "Daily content check" | No |
| 8:45 AM | NHL daily graphics run (recap and tonight preview built; each run schedules the next) | NHL | Scheduled task chain "NHL daily graphics" | No (graphics are pushed) |
| 10:15 AM | NHL standings | NHL | `post.yml` | X + Bluesky |
| 10:30 AM | NHL tonight preview, early-slate days only | NHL | `post.yml` | X + Bluesky |
| 11:00 AM | NBA standings | NBA | `nba-post.yml` | X + Bluesky |
| 11:15 AM | NHL standings catch-up (skips if posted) | NHL | `post.yml` | Only if missed |
| 12:00 PM | NBA standings catch-up | NBA | `nba-post.yml` | Only if missed |
| 12:05 PM | NBA tonight preview, early-game days only (first tip before 5 PM) | NBA | `nba-post.yml` | X + Bluesky |
| 1:05 PM | NBA early-game tonight catch-up | NBA | `nba-post.yml` | Only if missed |
| 4:30 PM | NHL tonight preview | NHL | `post.yml` | X + Bluesky |
| 5:00 PM | NBA tonight preview | NBA | `nba-post.yml` | X + Bluesky |
| 6:00 PM | NBA tonight catch-up | NBA | `nba-post.yml` | Only if missed |

## Game preview threads (NHL, X and Bluesky)

| Sport | When | Workflow |
|---|---|---|
| NHL | Each game once, 10 minutes to 3 hours before puck drop; checks every 15 min (:00 :15 :30 :45), 10 AM to 9:45 PM; one thread per run, earliest start first, Game of the Night first among games that start together. Every game. Each post is one image with two cards: pick + little things, ladder + special teams, goals vs. expected + shots to goals, finishing by month + goalies. Full 4-post thread for any Lightning or Wild game plus the best of the rest (Game of the Night first, then most combined points) up to 3 a night; every other game gets the first 2 posts. Both team slogan hashtags plus #NHL on every post. The 4:30 PM tonight graphic shares the posting queue, so a preview due at the same minute waits its turn | `nhl-preview.yml` |

## Game recaps (each game as it ends, one post per run, oldest first)

| Sport | Checks run | Workflow |
|---|---|---|
| NHL | Every 15 min (:07 :22 :37 :52), 2:07 PM to 2:52 AM | `nhl-live.yml` |
| NBA | Every 10 min, 2:00 PM to 3:50 AM | `nba-live.yml` |
| NFL | Every 10 min in game windows: Thu night 11 PM to 1:50 AM (Fri early morning); Sat and Sun 12 PM to 6:50 PM, and 7 PM to 8:50 PM; Sat, Sun and Mon nights 11 PM to 1:50 AM; Dec 25 12 PM to 6:50 PM | `nfl-live.yml` |

A recap posts about 15 minutes after the game is final at the earliest (NFL waits for the play-by-play feed).

## Weekly

| When (ET) | What | Workflow / task | Posts? |
|---|---|---|---|
| Tuesday 8:55 AM | Staff meeting with cost look-back | Scheduled task "Tuesday staff meeting" | No (message to Eric) |
| Tuesday 12:00 PM | NFL standings (catch-up 2:00 PM) | `daily-graphics.yml` | X + Bluesky |
| Wednesday 10:00 AM | NFL weekly schedule and preview (catch-up 12:00 PM) | `daily-graphics.yml` | X + Bluesky |

## Monthly and quarterly (no posting)

| When (ET) | What | Task |
|---|---|---|
| 1st of the month, 2:23 PM | Monthly close: budget, cost per post, workflow health | "Monthly close" |
| Jan 1, Apr 1, Jul 1, Oct 1, 3:07 PM | Quarterly review: estimated-tax worksheet, data-source terms | "Quarterly review" |

## Not on a clock

- One-off reposts: merge a PR that adds or changes `graphics/nfl/repost/<date>-nfl-standings.json`, `graphics/nfl/repost/<date>-nfl-schedule.json`, `graphics/nba/repost/<date>-nba-standings.json` or `-nba-tonight.json`, and delete the matching file or platform entry in `graphics/posted/`.
- NFL single-game release: a PR adding `graphics/nfl/release/<game_id>.json`.
- Escalation: the daily content check starts "Content problem fix" only when it finds a problem.
- Other runs that post nothing: `nba-data.yml`, `nhl-pbp.yml`, `key-check.yml`, `x-diag.yml`, `site.yml` (change-triggered or by hand).
- The Fine Print site is not deployed; nothing is posted there.

## Platforms and rules

X and Bluesky only. Hashtags only, each team's official slogan hashtag where there is one, never an @-tag. Instagram and TikTok are not auto-posted.
