# The Fine Print: posting and automation schedule

Every time below is Eastern Time, read from the workflow cron lines and the live scheduled tasks (last checked Dec 24, 2026).
GitHub runs its crons in UTC and ours are set for winter (EST, UTC-5), so from the March clock change they run an hour early until they are edited.
GitHub also runs crons a few minutes late, sometimes more. Catch-up runs do nothing if the first run already posted.
Nothing goes live unless the repo variable `POST_MODE` is `live`; otherwise every run is a dry run.
Every caption now goes through the copy check (`social/copycheck.py`) before posting.

## Daily, by sport

| Time (ET) | What | Sport | Workflow / task | Posts? |
|---|---|---|---|---|
| 6:30 AM | NBA data refresh, standings and tonight graphics built | NBA | `nba-daily.yml` | No |
| 7:15 AM | Model watch (grades every posted NHL, NBA and NFL win chance) | All | `model-watch.yml` | No |
| 8:09 AM | Morning note (yesterday's posts, model watch, what needs Eric, what is due) | Staff | Scheduled task "Morning note" | No (message to Eric) |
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

## Game previews (NHL)

| Sport | When | Workflow |
|---|---|---|
| NHL | One post per game with four phone cards (the pick, little things, where they rank, the goalies). Bluesky: every game. X: up to 5 featured games (any Lightning or Wild game, then Game of the Night and the next-ranked games) (Eric, Dec 22 2026). Each posts once, 10 minutes to 3 hours before puck drop, earliest start first; checks every 15 min, 10 AM to 9:45 PM. Team slogan hashtags plus #NHL. Copy tells the story; no pick, model or method talk | `nhl-preview.yml` |

## Game recaps (each game as it ends, one post per run, oldest first)

| Sport | Checks run | Workflow |
|---|---|---|
| NHL | Every 15 min (:07 :22 :37 :52), 2:07 PM to 2:52 AM | `nhl-live.yml` |
| NBA | Every 10 min, 2:00 PM to 3:50 AM | `nba-live.yml` |
| NFL | Every 10 min in game windows: Thu night 11 PM to 1:50 AM (Fri early morning); Sat and Sun 12 PM to 6:50 PM, and 7 PM to 8:50 PM; Sat, Sun and Mon nights 11 PM to 1:50 AM; Dec 25 12 PM to 6:50 PM | `nfl-live.yml` |

NHL and NBA recaps post four phone cards in one post (Eric, Dec 22 2026). NHL: Deserve to win, where they scored, the chances, every
shot in order. NBA: score and story, where the points came from, the biggest swings, Deserved to win. The full page is still built and
saved, and posts alone if a card fails its check.

A recap posts about 15 minutes after the game is final at the earliest (NFL waits for the play-by-play feed).

## Weekly

| When (ET) | What | Workflow / task | Posts? |
|---|---|---|---|
| Tuesday 6:40 AM | Audience scoreboard: views, likes, replies and followers by post type, X reads capped at $5 a month | `audience.yml` | No |
| Tuesday 8:55 AM | Staff meeting with cost look-back | Scheduled task "Tuesday staff meeting" | No (message to Eric) |
| Tuesday 11:00 AM | Model vs Eric: The Scorecard, regular season only (catch-ups 11:20 AM, 12:30 PM, 3:30 PM) | `nfl-scorecard.yml` | X + Bluesky |
| Tuesday 12:00 PM | NFL standings (catch-up 2:00 PM) | `daily-graphics.yml` | X + Bluesky |
| Wednesday 10:00 AM | NFL weekly schedule and preview, four phone cards; full pages on the website (catch-up 12:00 PM) | `daily-graphics.yml` | X + Bluesky |
| 80 minutes before kickoff | NFL single-game previews, after the inactives, with the model run again (Game of the Week, Thursday, Sunday and Monday night, Saturdays and holidays) | `nfl-game-cards.yml` | X + Bluesky |
| Thursday 4:00 PM | Who wins the Super Bowl? (phone card, regular season; catch-up about 4:40 PM) | `nfl-cards.yml` | X + Bluesky |
| Gamedays 11:00 AM | Who can clinch today (phone card, regular season, from Dec 25 2026; no post when nothing can be clinched; catch-up about 11:40 AM) | `nfl-cards.yml` | X + Bluesky |

## Monthly and quarterly (no posting)

| When (ET) | What | Task |
|---|---|---|
| 1st of the month, 2:23 PM | Monthly close: budget, cost per post, workflow health | "Monthly close" |
| Jan 1, Apr 1, Jul 1, Oct 1, 3:07 PM | Quarterly review: estimated-tax worksheet, data-source terms | "Quarterly review" |

## Not on a clock

- One-off reposts: merge a PR that adds or changes `graphics/nfl/repost/<date>-nfl-standings.json`, `graphics/nfl/repost/<date>-nfl-schedule.json`, `graphics/nba/repost/<date>-nba-standings.json` or `-nba-tonight.json`, and delete the matching file or platform entry in `graphics/posted/`.
- NFL single-game release: a PR adding `graphics/nfl/release/<game_id>.json`.
- Escalation: the morning note starts "Content problem fix" only when it finds a problem.
- Other runs that post nothing: `nba-data.yml`, `nhl-pbp.yml`, `key-check.yml`, `x-diag.yml`, `site.yml` (change-triggered or by hand).
- The website is live at a private address that only Eric can open, and rebuilds daily at 11 AM ET. It stays private until Eric says go.

## Platforms and rules

X and Bluesky only. Hashtags only, each team's official slogan hashtag where there is one, never an @-tag. Instagram and TikTok are not auto-posted.
