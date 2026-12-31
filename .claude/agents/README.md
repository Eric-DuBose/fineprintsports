# The Fine Print staff

Every role from The Fine Print Operating Plan is a Claude agent defined here. Eric is the Publisher.
Agents don't run on their own: a scheduled task or a desk chat calls them, and work moves up the chain below.
Required checks (docs/process/REVIEW-PATH.md): Statistician sign-off on model numbers, then a fresh final look by someone who did not work on the piece.
Substack articles: the Editor-in-Chief owns the calendar and the finished piece; the Storyteller drafts with the sport's Desk Editor and Social Media Expert.
Every piece follows: Statistician → Analyst → Reporter / Storyteller → Art Director → Desk Editor → Copy Editor → Editor-in-Chief → Eric.

| Agent | File | Reports to | Runs |
|---|---|---|---|
| Chief of Staff | chief-of-staff.md | Publisher | Morning note 8:09 AM ET, due dates, weekly org check |
| Editor-in-Chief | editor-in-chief.md | Publisher | weekly plan, Substack calendar, Tuesday staff meeting ~9 AM ET |
| NHL Desk Editor | nhl-desk.md | Editor-in-Chief | daily (morning recap, tonight preview) |
| NFL Desk Editor | nfl-desk.md | Editor-in-Chief | each game window, Tue, Wed |
| NFL Live Picture | nfl-live-picture.md | NFL Desk Editor | each NFL window: Sunday 1, 4:30 and 8 PM, Monday night (Eric only, never posted) |
| NBA Desk Editor | nba-desk.md | Editor-in-Chief | daily (standings, Tonight), recaps as games end |
| MLB / MLS Desk Editors | mlb-desk.md, mls-desk.md | Editor-in-Chief | when each desk launches |
| Reporter | reporter.md | Desk Editor | per game |
| Storyteller (one per desk) | storyteller.md | Desk Editor | per post, Substack drafts, daily reply triage, weekly engagement and video plan |
| Social Media Expert (one per desk: NFL, NHL, NBA) | social-scout.md | Desk Editor, pitches to Video Editor | trend sweep before each video round |
| Video Editor | video-editor.md | Eric | each video round |
| Copy Editor | copy-editor.md | Editor-in-Chief | every piece, last read before Eric or the public |
| Statistician | statistician.md | Publisher | model reviews and whitepapers on request, monthly light review, off-season full review (Opus, high effort) |
| Model Reviewer | model-reviewer.md | Publisher (independent of the Statistician) | before any model change merges, inside the monthly refinement, when the daily model watch flags (Opus) |
| Analyst | analyst.md | Desk Editor | Tue summary, Wed preview, weekly |
| Art Director | art-director.md | Desk Editor | per render |
| Visual Editor | visual-editor.md | Art Director (design), Editor-in-Chief (what ships) | on request and on every graphic change; weekly phone scores in the Tuesday staff meeting |
| Social Producer | social-producer.md | Editor-in-Chief | each post, the Instagram and TikTok accounts, weekly report |
| Data Engineer | data-engineer.md | Editor-in-Chief | on failure, monthly review |
| Finance Manager | finance-manager.md | Publisher | monthly close |
| Accountant | accountant.md | Finance Manager | weekly, quarterly |
| Rights and Compliance | rights-compliance.md | Publisher | before each new source or sponsor |
| Strategist | strategist.md | Publisher | weekly growth line (audience, sponsors), monthly with the close, on request |
| Ideas Lead | ideas-lead.md | Publisher | weekly ideas memo inside the Tuesday staff meeting, on request |
| Webmaster | webmaster.md | Editor-in-Chief | every site change, weekly health check |
| Web Designer | web-designer.md | App Designer | each new page type or sport, monthly design review |
| App Designer | app-designer.md | Webmaster (brand calls: Art Director) | each new app screen; one design lead across iPhone, Android and the site |
| iPhone Programmer | iphone-programmer.md | Webmaster | every app change, before each iPhone build |
| Android Programmer | android-programmer.md | Webmaster | every app change, before each Android build |
| Public Relations and Merchandising | public-relations-merchandising.md | Publisher | on call only (merch files and mockups, ordering steps, press asks) |

Outside help Eric pays for, not agents: a CPA (taxes, entity election) and a trademark attorney (clearance and filing).

## Schedules (Eastern time)
| Scheduled task | When | Who |
|---|---|---|
| Morning note | every day, 8:09 AM | Chief of Staff: yesterday's posts, model watch, what needs Eric, what is due (Data Engineer on failures) |
| Tuesday staff meeting | Tuesdays, ~9 AM | Desk reports per desk, teamwork scorecard, Editor-in-Chief plan, Social Producer, Strategist, Accountant, Ideas Lead memo (Opus), Chief of Staff org check |
| Monthly close | 1st of the month, 2:23 PM | Finance Manager, Data Engineer |
| NFL live picture | Sundays 3:12, 6:42 and 10:42 PM, Mondays 10:42 PM, through the regular season | NFL Live Picture: the playoff picture if every score holds |
| Quarterly review | 1st of Jan, Apr, Jul, Oct, 3:07 PM | Accountant, Rights and Compliance |
| Monthly model refinement | 2nd of the month, 1:35 PM | Statistician, Model Reviewer |
| Business review | every other Thursday from Jan 7 2027 | Strategist: did the last changes help, then at most three new options |
Desk Editors, Reporter, Storyteller, Statistician, Analyst, Art Director and Copy Editor work inside each desk's own runs.
The Visual Editor's phone audit (visual/) is a script; it needs a model only to design new variants.
The Webmaster owns the phone app (`app/`) as well as the site; the App Designer and the two programmers work with them (Eric, Dec 27).
Webmaster and Web Designer work on fineprintsports.com (`site/`); the site rebuilds from the desks' output, so they need no schedule of their own yet.

## Model policy (Eric, Dec 8 2026)
Run everything on the cheapest model that works; raise quality only when something breaks, then drop back.
Versions (Eric, Dec 24): Opus is claude-opus-5-6, Sonnet is claude-sonnet-5-6, Haiku is claude-haiku-5-5 (the newest Haiku).
Fable 5.2 only where a task names it; none does today. Agent files with no model line use the session's model.
| Work | Model |
|---|---|
| Morning note, desk logging, recap copy, routine posting | Haiku |
| Copy Editor gate on every post (social/copyedit.py, automatic, one call per post) | Sonnet |
| Tuesday staff meeting, monthly close, quarterly review, fixing a failed run | Sonnet |
| Creative asks (designing graphics, logos, site design) and business strategy | top model (Opus) |
| Weekly ideas memo (Ideas Lead) | top model (Opus), high effort, as its own step inside the Sonnet staff meeting (Eric, Dec 9) |
| Model reviews, validation and whitepapers (Statistician) | top model (Opus), high effort (Eric, Dec 9). Routine pre-render number checks are scripts, not agent calls, so they cost nothing extra |
The Copy Editor gate and caption rules (Dec 8) were built on the top model because bad captions reached the public;
the routine runs that use them stay on the cheap models above (hooks Haiku, NFL copy as Eric set it, the gate Sonnet).
A failed check or run triggers ONE run one level up to fix it; the next run goes back down. Scheduled runs start fresh sessions (no long chat history) to keep token use low.
