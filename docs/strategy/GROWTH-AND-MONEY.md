# The Fine Print: growth and money plan (Dec 8, 2026)

Owner: Strategist. Inputs: Social Producer, Growth and Partnerships, Finance Manager. Eric decides everything.
Numbers marked (est.) are planning ranges from public benchmarks, not promises. Re-check each at the monthly close.

## The one idea
Free = the result. Paid = the reasoning and the tools. Every post stays free, complete and shareable. Money comes from depth, never from hiding a game.
Nothing about a game's outcome, standings or recap is ever paywalled. That protects the brand and the audience.

## What stays free vs. what becomes premium
| Free (X, Bluesky, Instagram, site) | Premium (later, site + email) |
|---|---|
| Daily standings, tonight graphic, every recap | Full model tables: xG and win-probability by game, season-long trend sheets |
| One headline model callout per post | Downloadable CSVs of the house models |
| The Methods pages (builds trust, brings search traffic) | Interactive game pages (shot maps, WPA curve, what-if sims) |
| Weekly NFL playoff picture | Weekly deep-dive email per sport; custom team alerts |
Rule: nothing premium until free email list passes ~2,000 and the site has ~60 days of archive.

## Cadence by platform (don't dilute)
- X: the workhorse. Keep current lineup (standings, tonight, recaps). Add 1 text-only "one number" post per day, no extra graphics. Never more than ~6 posts/day per sport on game nights.
- Bluesky: same posts, same time. Sports analytics people are there; low effort, good replies.
- Instagram (fine.print.sports): standings + best recap of the day only, 1 to 2 posts/day, plus 2 to 3 Reels/week (30 to 45 sec: "the number that decided the game"). Not every graphic.
- Site: every posted graphic archived automatically; the home for search and email signup.
- Email (first thing to build): one weekly digest per sport in season. This is the only audience you own.
- Dilution guard: one voice, one look, one font, no bar/pie charts. A sport joins the daily lineup only when it can match NHL quality. MLB/MLS wait for spring.

## Platform roles and the link problem (Eric, Dec 13, 2026)
Each platform gets its own version of a story. The website, and later an app, holds the depth and the volume.
Both will have a free and a paid tier, like the Substack, under the free/paid line above.

| Where | Its job | Format |
|---|---|---|
| X | Discovery, daily habit | Phone-first hook card, breakdown cards in replies, no links in automated posts |
| Bluesky | Same audience type, links are free | Same cards; the real link can go in the last reply |
| Instagram | Discovery, visual | Carousel of the same cards (JPEG, 4:5), Reels |
| Threads | Discovery, conversation | Short text plus one card; links are fine here |
| Substack | The list we own, Eric's voice | Weekly issue, Saturday anchor |
| Website, then app | Everything: archive, interactive game pages, tools | Free and paid tiers |

Why links stay out of X posts:
- X's API charges $0.015 a post and $0.20 a post with a URL (since Apr 20, 2026; docs.x.com pricing). A bare
  domain in the text gets auto-linked. Posts made by hand in the X app cost nothing.
- X ranks by engagement and a link sends people away, so link posts tend to get less reach even after X said in
  July 2026 it no longer penalizes them. Nieman Lab (Apr 2026, 18 publishers): Fox News links in 9% of posts and had
  the third-best engagement; the NYT links in 88% and got a median of 383 engagements on 53M followers.

What we do:
1. Every automated post is complete on its own (the graphic is the value) and carries no link.
2. fineprintsports.com goes in the image footer once the site is public; the bio link and a pinned post carry the
   click. "Link in bio" in the copy.
3. Eric posts the few posts that must link (the Saturday Substack issue) by hand from the X app.
4. One deep piece becomes a week of native posts (chart, hook card, thread), each pointing to the bio.
5. Links go where they are free: Bluesky, Threads, Substack Notes, the newsletter.
6. Traffic that doesn't depend on social: search on the public site, cross-recommendations with other sports Substacks.

## Stage plan with realistic numbers (est.)
Eric must approve each step that spends money or posts.

**Stage 0, now to ~Feb: build audience, spend ~$0 extra.**
- Deploy the site (host steps below), add email signup (free tier), keep posting.
- Goal: 1,000 X followers, 300 email signups. Revenue: $0.
- Cost today is mostly X API credits and Claude (about 1 to 2 cents per recap hook).

**Stage 1, ~Mar to Jun: low-friction income.**
- Tip jar / "Support The Fine Print" (Ko-fi or Buy Me a Coffee): maybe $20 to $100/mo.
- Founding-member tier ($5/mo) on Substack or Beehiiv for early premium extras. Typical free-to-paid conversion is about 3% (median) and 5% is already good. 1,000 email subs gives ~30 payers ≈ $150/mo.
- Sponsor slot in the email: sports newsletters with a few thousand readers commonly sell $50 to $300 per issue (est.). Do not expect this before ~2,000 subscribers.
- Realistic total: $100 to $500/mo.

**Stage 2, fall 2027 (new NFL and NHL seasons): the real test.**
- 5,000 email subs and 10,000+ followers: premium tier ~$6 to $8/mo at 3 to 4% ≈ $1,000 to $2,000/mo, plus 1 to 2 recurring sponsors at $300 to $800/mo each.
- Display ads on the site (Mediavine and similar need ~50k monthly sessions, so later): $10 to $25 per 1,000 visits.
- Realistic total: $1,500 to $4,000/mo. A creator in this lane with a real data product (HockeyStats.com claims ~$200K/year, unverified) shows the ceiling is high but takes a year or more.

**Stage 3: licensing and B2B.** Model data and graphics for podcasts, local media, fantasy sites, small teams: $200 to $2,000 per deal (est.). Only after Rights clears each data source.

## Money paths ranked
1. Email newsletter + paid tier (best fit; you own it; analytics readers pay for depth).
2. Sponsorships (works once the audience is niche and loyal; pitch only after Rights and LLC are done).
3. Site ads (small until traffic grows).
4. X creator payouts: needs X Premium, 500 followers, ~5M impressions in 3 months. Graphic posts will not hit that soon. Treat as bonus (~$8 to $12 per million views, est. from a promotional source; confirm in the X Creator Dashboard).
5. Licensing/B2B (Stage 3).
6. Sportsbook affiliate: **avoid for now.** Reports in 2026 say X banned paid gambling partnerships; it also cuts against a neutral brand and needs state licensing and disclosures. Rights and Compliance must clear before any talk of it.

## Costs to plan for
Domain (owned), hosting $0 on Cloudflare Pages or Netlify free tier, newsletter free until a few thousand subs then ~$40 to $100/mo, X API credits and Claude already running. Keep monthly cost per post in the Finance Manager's close.

## Hosting, in plain words (for the Webmaster to execute with Eric's OK)
- You own the domain fineprintsports.com. A host is just where the built site files live. Cloudflare Pages (free) reads the GitHub repo, builds `site/`, and publishes it.
- Steps: (1) Eric creates a free Cloudflare account. (2) Connect the repo, build command `npm run build`, folder `site/`. (3) Point the domain to it (Cloudflare gives two lines to paste at the registrar, or one click if the domain moves to Cloudflare). (4) HTTPS is automatic. (5) Add the email signup form.
- It can be done in about 30 minutes with the Webmaster walking Eric through each click. site/README.md has the go-live steps. Nothing is live until Eric says go.

## Decisions for Eric
1. OK to deploy the site on a free host and start the email list? (Recommend yes, this week.)
2. Pick the newsletter platform: Beehiiv (growth tools, ads network) or Substack (simplest, 10% fee). Recommend Beehiiv.
3. Premium comes after Stage 0 numbers are hit, not before. Agree?
4. Rule out sportsbook affiliate for now?

## Sources checked
Dec 13: docs.x.com/x-api/getting-started/pricing; gigazine.net (Apr 22 2026, link price change); niemanlab.org (Apr 2026, links and publishers); ppc.land (Jul 2026, Musk on link penalty).
Substack paid conversion median ~3% (reallygoodbusinessideas.com); X revenue-share eligibility (coingate.com summary, unverified, check X's Creator Dashboard); X gambling-partnership ban (headlines, Feb 2026; pages did not load for me); HockeyStats revenue claim (starterstory.com, unverified). Everything else is judgment and should be re-checked.
