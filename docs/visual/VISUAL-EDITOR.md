# Phone standard and the first full review (Dec 10, 2026)

## How a feed shows our graphics

Our graphics are designed 1200 px wide and saved at 2400 x 3000 (4:5). A phone draws them far smaller:

| Where | Width on a 393-pt phone | What it crops |
|---|---|---|
| X feed | about 313 pt | anything taller than 3:4 |
| X, tapped open | 393 pt | nothing |
| Instagram feed | 393 pt | anything taller than 3:4 (4:5 and 3:4 are both fine) |
| Instagram profile grid | 130 pt tiles | everything to 3:4, so a 4:5 image loses a sliver off each side |
| Bluesky feed | about 317 pt | only images taller than 1:2; files over ~976 KB are refused |

So the X feed shows our graphics at about 26% of their designed size. A 14 px label becomes 3.7 pt. Apple's smallest
standard text size is 11 pt, and nobody reads under about 8 pt without pinching.

Two-image posts on X and Bluesky put the images side by side, so each one gets half the width. A carousel helps on
Instagram (one slide at a time, full width; every slide takes the first slide's shape) and hurts on X and Bluesky.

Sources: Buffer's 2026 size guide; Bluesky's app code (AutoSizedImage.tsx: "max of 1:2 ratio in feeds"); social/post.py.

## The phone score

`python3 -m visual.audit <png>` reads every word on the image, works out its size on the phone, and reports the share
of the text a reader can see in the X feed without zooming (squinting counts half, and anything a feed crops off counts
as unseen). 0 to 100. `--sheet` adds a zoom map (red: must zoom, amber: squint) and the image as X, Instagram and
Bluesky draw it, at actual size. It works on any PNG, old ones included, and needs `tesseract`.

## Review of every graphic type

Latest render of each, scored Dec 10. Median text is the typical word on the X feed and when tapped open.

| Graphic | Phone score | Median text, feed / tapped open | Must zoom | Crop |
|---|---|---|---|---|
| NHL 3-2-1 standings | 4 | 3.7 / 4.6 pt | 94% | none |
| NHL tonight | 1 | 3.3 / 4.2 pt | 99% | none |
| NHL recap (Game of the Night) | 1 | 3.3 / 4.2 pt | 99% | 5% cut on X and Instagram (taller than 3:4) |
| NBA standings | 1 | 3.7 / 4.6 pt | 99% | none |
| NBA tonight | 0 | 3.3 / 4.2 pt | 99% | none |
| NBA recap | 1 | 3.5 / 4.4 pt | 98% | none |
| NFL standings (Tuesday) | 1 | 3.7 / 4.6 pt | 98% | none |
| NFL Wednesday preview, image 1 | 2 | 4.0 / 5.0 pt | 98% | none |
| NFL Wednesday preview, image 2 | 1 | 4.0 / 5.0 pt | 98% | none |
| NFL Week 14 split version | 1 to 2 | 4.0 / 5.0 pt | 98% | none |
| NFL recap | 1 | 3.0 / 3.8 pt | 98% | none |

Substack assets (banner, logo) are brand art with no small text and are fine as they are.

What this says:
1. Every data graphic needs zooming, even tapped open full screen. The big titles read; almost nothing else does.
2. The cause is the format, not any one graphic. A full newspaper page of 12 to 16 px type on a 1200 px canvas
   always lands at 3 to 4 pt on a phone. Shrinking or rearranging the same content can't fix it.
3. Splitting into two images (the NFL Week 14 test) only helps if each half is redesigned with bigger type. Cut the
   same page in half and the text stays the same size, because the width doesn't change.
4. NHL recaps run 2400 x 3280 to 3500. X and Instagram trim the top and bottom. They should end at 3:4 or shorter.

## The fix: phone-first cards, with the full graphic kept for depth

A phone card is 1080 x 1350 (4:5), or 1080 x 1440 (3:4) when a table needs the room, designed at 540 px wide:

- No text under 16 px; body text 20 px; headlines 30 to 38 px. On X that is about 9, 12 and 17 to 22 pt.
- One idea per card. About 12 table rows at most, 16 with 18 px type on a 3:4 card.
- Masthead is one line (logo, wordmark, eyebrow); handles go in the footer.
- `visual/cards.py` refuses any card with text under 16 px or anything past the edge, the same way the NFL
  renderer refuses overlaps.

How they post: NHL and NBA Tonight and the NHL, NBA and NFL standings cards are approved (Eric, Dec 22) and built by
`visual/phone/live.py` in the posting workflows, from the same numbers as the full page.
- X and Bluesky: `PHONE_MODE` in `social/post.py` decides. "reply": the first card alone in the post, the other cards and the
  full graphic in a reply. "album": all in one post, phone cards first. "cards": phone cards only.
  Eric chose "cards" on Dec 22 2026: the full page goes to the website and is not posted.
- If a card can't be built, the full graphic posts alone and the run shows a warning.
Still a suggestion, nothing wired up:
- Instagram: a carousel, phone cards first and the full graphic last, all in the same shape. JPEG files.
- Reels and TikTok: `visual.loop` also writes 9:16 frames with each card inside the safe area (the top 220 px and
  bottom 420 px are covered by app buttons). TikTok also covers the right and lower left edges: see .claude/agents/video-editor.md.

## First prototypes (Dec 10)

| Graphic | Now | Phone cards |
|---|---|---|
| NHL tonight: slate, Game of the Night, three numbers | 1 | 86, 63, 82 |
| NHL 3-2-1 standings: the story, East, West (3:4) | 4 | 86, 57, 57 |
| NBA recap lead cards: score and story, deserved to win | 1 | 86, 79 |

Same data as the posted graphics. Renders are in /mnt/project-files/visual-review/.

Next, by how often each one posts: NBA tonight and standings (daily), then NHL and NFL recaps, then the NFL Wednesday
preview (one card per window or per two games, Game of the Week on its own card), then NFL standings. Each goes
through the loop: prototype, Eric's call, then the desk wires it in.

## The loop

`python3 -m visual.loop run <kind>` renders a variant set, scores it, writes the before/after sheet and logs it to
docs/visual/loop.jsonl. `python3 -m visual.loop verdict <id> keep|change|drop "note"` records Eric's answer.
docs/visual/LOOP.md is the running table. The Visual Editor reads it before proposing anything new.
