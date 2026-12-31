# Live game pages: what limits us and what we can improve

A running list for the pages that follow a game while it is on. NHL first; NBA and NFL later. Each item has what we saw and what
to do next. Add to it after every night we watch. The check that fills it: run the workflow "Live page check"
(`site/scripts/live_check.py`), which compares the page with our recap code and says what the NHL changed. Last updated Dec 31, 2026.

## What limits us

**1. The NHL changes a game's record, during it and after it.**
In one four-minute watch of seven games on Dec 29, 18 shots got a new xG because the league moved or retyped something, 5 were added
late and 4 vanished or changed time. It goes on after the final. Our Dec 28 recap gave Washington 4.67 xG from the record it read
minutes after the horn. By the next evening the league had added two of that game's shots, dropped two and changed one, and
Washington's xG was 4.20. The other six recaps from that night moved by 0.01 or less for this reason.
On Dec 30 (checked the next day) three of five games had changed since the recap. Washington moved most again: five shots got a new xG and two were
added across the game, and its total went from 4.28 to 4.60. The other nine team totals were within 0.08.
*Next:* the check now names the shots that changed after each recap. Read a week of it, then decide if recaps should wait a few minutes longer.

**2. The numbers run behind the ice.**
The NHL's copy refreshes about every 20 seconds, our relay keeps it up to 20 more, and the page asks every 30. A shot can take about a
minute to show, longer when the scorer is slow to write it up. A goal on television comes first.
*Next:* time a period against a broadcast once the page is up.

**3. The page and our posted recap can differ by a little.**
The page uses the model from that morning's build. The recap fits its own that night. On the seven games of Dec 28, thirteen of fourteen
team totals were within 0.12 xG of the posted number (most within 0.05); Washington is the fourteenth, explained in item 1.
*Next:* save the model file with each night's recaps so both use the same one.

**4. Ice time comes after the shift.**
Lines and pairs come from the league's ice time report, which lists a shift only once it ends. The five on the ice now are always missing.
*Next:* the live feed lists who is on the ice right now (`summary.iceSurface`), which finished games don't have. Test it as a "now" line.

**5. It has to stay private.**
The NHL's terms bar unauthorized automated use. Every read goes through our relay, and the relay answers only people signed in to the site.
*Next:* Eric's decision before the site opens: ask the NHL, pay for a licensed feed, or keep live numbers private.

**6. The free plan has a ceiling.**
Cloudflare's free plan allows 100,000 relay reads a day. One open page makes about four a minute, or about 650 over a game, so that is
roughly 150 full-game viewers a day. For a private site it is far more than we need.
*Next:* nothing until the site is public. Reading ice time every two minutes would cut the count by a quarter.

**7. Players new to our data shoot without a left or right hand.**
The model knows which way each player shoots from a list built each morning. A call-up in his first game counts as unknown, which moves his
shots' xG slightly until the next build.
*Next:* count how many shots a week this touches before fixing it.

**8. Some moments haven't been seen for real yet.**
On Dec 29 the check saw live play and first intermissions from the real feed. Overtime, a shootout, the few minutes between the last horn
and the official final, and a postponed game are built from finished games' records and the feed's own labels, and tested on replays.
The Dec 30 Buffalo at Florida shootout read correctly the next day, after it was final.
*Next:* run the check during a late overtime, and look at the first real shootout.

**9. The league's shot total can lag its own shot list.**
On Dec 29 the league listed 13 Dallas shots while its total said 12. A game that has just started has no total at all.
It can last past the final: a day later the league's totals had one more shot than its own list for Washington (39 to 38) and Edmonton (29 to 28) on Dec 30.
*Next:* nothing to fix. The page counts the list, and says so when the total disagrees.

**10. Two computers can score one shot differently.**
Our model runs in Python on rented machines, and their processors round the last digit of an angle differently. When a shot's angle sits
exactly on one of the model's cut points, it can land on either side. We saw one shot move by 0.003 xG this way, and on saved games it
touches 29 of 190, usually one shot each. The page always agrees with the machine that fitted the model.
*Next:* tell the Modeler. Rounding angles in `xg.py` before fitting would end it, but that changes posting code, so it needs past-game testing.

## What we can improve

**1. A win chance during the game.** We have no tested model for a game in progress, so the page shows none.
*Next:* the Modeler's call. Every past game's play-by-play is on file to build and test one.

**2. One sentence on what is happening.** The finished page has a written verdict. The live page has numbers only.
*Next:* try simple rules first ("Florida has 85% of the xG and leads 3-0") and test them on past games before showing them.

**3. Who is on the ice, and power plays with time left.** The live feed carries both (`summary.iceSurface`, `situation`).
*Next:* watch those fields for a week, then add them to the top of the page.

**4. NBA and NFL.** The relay and the timer work for any league. Each needs its own page and its own model in the browser.
*Next:* NBA first needs a cleared source: the NBA's terms bar a live account of its games, so it would run on ESPN's feed.

**5. Alerts.** A phone notice when a team we follow pulls far ahead on chances.
*Next:* wait for the phone app; it can read the same relay.

**6. The full breakdown sooner.** The finished page arrives with the 11 AM build. Until then the live page stays up, marked final.
*Next:* see if anyone misses it overnight before changing the build.
