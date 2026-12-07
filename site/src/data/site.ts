// One place for the things that change: handles, contact, and the switches for money features.
export const SITE = {
  name: "The Fine Print",
  tagline: "The story behind the score",
  url: "https://fineprintsports.com",
  description:
    "Sports graphics with the fine print: NHL 3-2-1 standings and nightly previews, a story-of-the-game recap for every NFL game, and more sports on the way.",
  email: "editor@fineprintsports.com",
  x: { handle: "@FinePrintSports", url: "https://x.com/FinePrintSports" },
  bluesky: { handle: "@fineprintsports.bsky.social", url: "https://bsky.app/profile/fineprintsports.bsky.social" },
  // Newsletter: set `action` to the provider's form URL once Eric picks one (Buttondown, beehiiv, Kit...).
  newsletter: { action: "" as string, provider: "" as string },
  // Ads and sponsors stay off until Eric approves a network or a sponsor. PREVIEW_SLOTS=1 shows where they would go.
  ads: { enabled: false, preview: process.env.PREVIEW_SLOTS === "1" },
  sponsor: null as null | { name: string; url: string; line: string },
  credits: [
    { label: "NHL results: Hockey-Reference and Sportradar, validated against official standings" },
    { label: "NFL play-by-play: nflverse" },
  ],
};

// Local preview switches (never set on the real build): PREVIEW_DRAFTS=1 shows unposted drafts and draft stories.
export const PREVIEW = { drafts: import.meta.env.DEV || process.env.PREVIEW_DRAFTS === "1" };
