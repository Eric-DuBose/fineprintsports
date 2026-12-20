// The sports registry. To open a new desk, flip its status to "live" and add its graphics to scripts/sync.mjs.
export type Sport = {
  slug: string;
  name: string;
  mark: string; // file in public/brand/
  status: "live" | "soon";
  accent: string;
  desk: string;
  blurb: string;
  kinds: { kind: string; label: string }[];
  /** Live data pages (Today, Previews, Games, Teams, Standings) built by scripts/build_live.py. */
  app?: { today: string };
};

export const SPORTS: Sport[] = [
  {
    slug: "nhl",
    name: "NHL",
    mark: "hockey",
    status: "live",
    accent: "#1F3A5F",
    desk: "The 3-2-1 desk",
    blurb:
      "What if a regulation win were worth 3 points? Every morning, the real standings next to 3-2-1 standings (3 for a regulation win, 2 for an overtime or shootout win, 1 for an overtime or shootout loss). Every evening, what tonight's games do to the race.",
    kinds: [
      { kind: "standings", label: "Morning standings" },
      { kind: "tonight", label: "Tonight preview" },
    ],
    app: { today: "Today" },
  },
  {
    slug: "nfl",
    name: "NFL",
    mark: "football",
    status: "live",
    accent: "#1E5E3F",
    desk: "Story of the game",
    blurb:
      "One page per game, as each one goes final: the win-probability swings, the plays that decided it, how rare the result was, and which units won their matchups.",
    kinds: [{ kind: "recap", label: "Game recaps" }],
    app: { today: "This week" },
  },
  {
    slug: "nba",
    name: "NBA",
    mark: "basketball",
    status: "live",
    accent: "#B4361B",
    desk: "Every game, every shot",
    blurb:
      "Tonight's slate with the modeled winner and projected score, a page for every game this season (the win-chance swings, every shot against what it was worth, the runs, the rotation) and every team's season to date.",
    kinds: [],
    app: { today: "Tonight" },
  },
  { slug: "mlb", name: "MLB", mark: "baseball", status: "soon", accent: "#8A2432", desk: "Desk opening soon", blurb: "The MLB desk is in the works.", kinds: [] },
  { slug: "mls", name: "MLS", mark: "soccer", status: "soon", accent: "#2B6B7F", desk: "Desk opening soon", blurb: "The MLS desk is in the works.", kinds: [] },
];

export const sport = (slug: string) => SPORTS.find((s) => s.slug === slug)!;
export const liveSports = SPORTS.filter((s) => s.status === "live");
