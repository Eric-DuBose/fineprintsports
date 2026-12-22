# House style — "Press Box"

Every graphic in this project (NHL and, later, MLB) uses this look. The source of truth is
`templates/style.css` + `templates/pressbox.css`; this page is the summary for anyone (or any agent)
building a new chart.

The list of every graphic, with its script and whether Eric has locked the layout, is in
[docs/asset-library/README.md](docs/asset-library/README.md).

## Palette
| Token | Hex | Use |
|---|---|---|
| Paper | `#F4EFE6` | Page and panel background (cream newsprint) |
| Ink | `#1A1612` | Headlines, rules, primary text |
| Muted | `#6E655A` | Labels, column headers, footnotes |
| Accent red | `#B4361B` | The "what-if" metric (3-2-1), kicker line, ★ flags, slip arrows |
| Navy tint | `#1F3A5F14` | Background band behind the official points (PTS) column |
| Navy | `#1F3A5F` | The "official" metric (PTS) |
| Green | `#1E7A4C` | Climb arrows / positive change |
| Out shade | `#1A16120B` + 3px `#1A161299` left edge | Teams outside a playoff spot (official) |

Team names: each team's primary color, darkened in HSL only until it reaches 4.5:1 contrast on Paper
(`team_ink()` in `build.py`). Black/white primaries fall back to the secondary color.
Two teams on one graphic never print in lookalike colors: `team_colors.py` swaps one or both to another brand color, a brighter
shade or black, and `tests/test_team_colors.py` checks every NHL, NBA and NFL matchup.

## Type
- **Display serif:** Lora 700 — headline, division names, team names. Leaders and the hero name in *italic*.
- **Body sans:** Inter — kicker, numbers, labels, footer. Tabular numerals for every stat column.
- Kicker: Inter 800, letter-spaced caps in Accent red, phrased as a question ("What if…?").
- Headline pattern: `<Real thing> vs <What-if>` with the what-if in Accent red, "vs" in muted italic serif.

## Structure
- 4:5 portrait, 1200×1500 CSS px rendered at 2× (2400×3000) — fits X, Bluesky, Instagram uncropped.
- Header: kicker → headline left; date (serif) + "Games through …" right; double rule underneath.
- Panels: no boxes or rounded corners — a 4px Ink rule on top, thin rules between rows.
- Panel header: group name left, leader name right at the same size, stat line under the leader.
- Team logos (NFL first; Eric accepted the trademark risk, Dec 12 2026) sit beside the team name, never replacing it, at 22-28 px in tables. Files: assets/logos/nfl/ (nflverse squared_logos). No other icons. Set FP_LOGOS=0 to render without them. NHL and NBA logos (official league files) were added Dec 12 to standings and tonight graphics via `brand.team_logo(sport, abbr, px)`; files in assets/logos/nhl and assets/logos/nba. NFL, NHL and NBA recaps carry them in the record line under the headline.
- Footer: legend/method on the left, column key + data source on the right, small muted Inter.
