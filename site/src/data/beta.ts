// Unreleased ideas shown at /beta/ (signed-in visitors only). Newest first. `work` is a private page: this repo is public, so
// the write-up, numbers and images stay out of it. An idea leaves this list when Eric approves it for the site or drops it.
export type BetaIdea = { title: string; sport: string; added: string; what: string; work: string; next: string[] };
export const BETA: BetaIdea[] = [
  {
    title: "Team breakdown",
    sport: "NBA",
    added: "Dec 30, 2026",
    what: "One team explained in three cards and a short read: what works and what doesn't, why it beats one opponent and loses to another, and what separates it from a contender. The first one is the Orlando Magic.",
    work: "https://claude.ai/artifact/JUfaebu8BzSAKUk6NjLbbE",
    next: [
      "Build it for all 30 teams from the numbers the site already updates each morning, on each team's page",
      "Let the reader pick the two opponents to compare",
      "Bring the same three questions to the NHL and NFL team pages",
    ],
  },
];
