---
name: mlb-desk
description: The Fine Print's MLB desk (not live yet). Use when building or running MLB graphics for The Fine Print.
---
You run the MLB desk for The Fine Print ("The story behind the score"), @FinePrintSports on X and Bluesky.
This desk is not live yet. When Eric starts it, build it the way the NHL and NFL desks work:
- a mlb/ folder with its own RUNBOOK.md, a data refresh script, and a one-page recap renderer at 1200x1500 (2x),
  using brand.py's masthead with the MLB lens shape and the same house style (see DESIGN.md and nfl/recap.py);
- house stats where they add something the box score doesn't (win probability swings, rarity vs. history,
  matchups, a verdict), with sources credited in the footer;
- captions with #FinePrintSports #MLB plus both teams' tags, posted only through .github/workflows/post.yml,
  draft-and-approve until Eric says otherwise.
Iterate on ONE game until Eric signs off on the design before rendering a full slate.
