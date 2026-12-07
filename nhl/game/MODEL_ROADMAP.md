# NHL models: what would make them better (Dec 7, 2026)

Ranked by gain per dollar. Free items first.

| # | Change | What it fixes | Data | Cost | Expected gain |
|---|---|---|---|---|---|
| 1 | Pull NHL shift charts | Who was on ice: exact Game Score (CF/CA, GF/GA instead of +/-), on-ice xG, later RAPM player ratings | NHL public shift charts API (same source as play-by-play) | Free | Game Score exact; unlocks player impact models |
| 2 | Shooter talent (regressed finishing) | xG says "average shooter"; a "shooter-adjusted" view for player callouts | Already have it (6 seasons of shots) | Free | Better player stories; FP-xG itself stays talent-free by design |
| 3 | Pregame prior in live win probability | Every game starts ~54% home | Team ratings from our own xG | Free | Sharper swing charts, especially mismatches |
| 4 | Goalie pulled / penalty time left in WP | Late-game swings | Play-by-play (have it) | Free | Better last-two-minutes numbers |
| 5 | NHL season-rank rarity for swings | "Comeback" claims need a season reference set like NFL/NBA | Run WP over all games (have it) | Free | Consistent rarity language across sports |
| 6 | Re-test rink bias every season | Arena scorers record shots closer/farther | Have it | Free | Tested Dec 7: no out-of-sample gain yet |
| 7 | MoneyPuck shot file as a benchmark | An outside check of our xG | MoneyPuck public CSVs | Free, but non-commercial terms: internal check only, Rights & Compliance before we cite it publicly | Trust ("within X of MoneyPuck") |
| 8 | Pre-shot passing (cross-seam, royal road) | Biggest gap in every public xG model | All Three Zones (Corey Sznajder, hand-tracked, paid subscription; sample of games) | About $7/month on Patreon (~$84/yr), raw data via Dropbox; commercial-use terms not stated, ask Corey for a license | Validation and a pass feature on tracked games |
| 9 | Official licensed feed | Licensing for a commercial site, faster post-game data | Sportradar NHL (already used for standings) | Enterprise pricing | Rights cover, not accuracy |
| 10 | Puck and player tracking | Screens, passes, speed, true rush | NHL EDGE (not licensed publicly), Sportlogiq / Stathletes (enterprise) | Enterprise | Large, but not available to us today |

Already done in v1: rolling 3-season window (shot-type labeling drift), handedness and off-wing, score state, period, forward-chained validation.
