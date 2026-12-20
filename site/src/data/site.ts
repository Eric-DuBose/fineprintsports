// One place for the things that change: handles, contact, and the switches for money features.
export const SITE = {
  name: "The Fine Print",
  tagline: "The story behind the score",
  url: "https://fineprintsports.com",
  description:
    "Sports graphics with the fine print: schedules, previews, game breakdowns and season-long team pages for the NHL, NFL and NBA, with every model explained.",
  email: "editor@fineprintsports.com",
  x: { handle: "@FinePrintSports", url: "https://x.com/FinePrintSports" },
  bluesky: { handle: "@fineprintsports.bsky.social", url: "https://bsky.app/profile/fineprintsports.bsky.social" },
  // Newsletter: set `action` to the provider's form URL once Eric picks one (Buttondown, beehiiv, Kit...).
  newsletter: { action: "" as string, provider: "" as string },
  // Ads and sponsors stay off until Eric approves a network or a sponsor. PREVIEW_SLOTS=1 shows where they would go.
  ads: { enabled: false, preview: process.env.PREVIEW_SLOTS === "1" },
  sponsor: null as null | { name: string; url: string; line: string },
  credits: [
    { label: "NHL play-by-play, box scores and schedules: the NHL's public stats feed" },
    { label: "NHL standings history: Hockey-Reference, checked against the official standings" },
    { label: "NFL play-by-play, schedules, injury reports and betting lines: nflverse (open data)" },
    { label: "NBA play-by-play, box scores, schedules and injury reports: ESPN's public scoreboard feed" },
    { label: "Team names, logos and colors belong to their teams and leagues. They appear only to identify teams; The Fine Print is not affiliated with or endorsed by the NHL, the NFL, the NBA or any team." },
  ],
};

// Local preview switches (never set on the real build): PREVIEW_DRAFTS=1 shows unposted drafts and draft stories.
export const PREVIEW = { drafts: import.meta.env.DEV || process.env.PREVIEW_DRAFTS === "1" };
