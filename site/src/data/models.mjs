// The model library, organized by sport, then by depth.
//
// Each sport has an overview (src/content/model-guides/<sport>.md: how the numbers fit together, notation, how we
// test, validation at a glance) and one page per model at /<sport>/models/<slug>/. A model page shows the short
// public explanation (src/content/methods/<short>.md, when there is one) and then the full technical paper, read
// straight from docs/whitepapers/<paper>.md at build time, so the paper in the repo stays the single source.
// Review papers (docs/whitepapers/review/) and the changelog are working notes: they stay in the repo and get no page (PUBLIC below),
// and remarkPapers leaves the working sections (errors found, improvements, how to reproduce, version history) out of each paper.
//
// Old /methods/<id>/ URLs redirect to the page that now carries them (see `redirects`).

export const TIERS = {
  core: { name: "The core models", blurb: "The numbers every graphic leans on: shot or play value, win chances before and during a game, and the replay that says who deserved it." },
  detail: { name: "Game details", blurb: "The smaller measures inside a game page: player ratings, player credit, how rare a game was, and the checks behind a recap." },
  season: { name: "Standings and the slate", blurb: "How the standings, projections, season odds and the Game of the Night are built." },
  review: { name: "Reviews and validation", blurb: "The full audits: every model checked line by line and tested on games it never saw, with the fixes and what is still open." },
};

export const MODELS = {
  nhl: [
    { slug: "expected-goals", tier: "core", paper: "nhl-expected-goals", short: "nhl-expected-goals", title: "FP-xG: expected goals", dek: "The chance that an unblocked shot becomes a goal, from where and how it was taken.", feeds: ["Game pages: running xG, shot maps", "Team pages: heat maps, xG share", "Previews: matchup and simulation"] },
    { slug: "pregame-win-chance", tier: "core", paper: "nhl-pregame-win-chance", short: "nhl-win-probability", title: "Pregame win chance", dek: "Each team's chance to win before puck drop, from 5-on-5 expected goal share, the likely goalies, special teams, lineup, rest and home ice.", feeds: ["Today: modeled winner", "Previews: win chance and score grid", "Game pages: pregame chance"] },
    { slug: "live-win-probability", tier: "core", paper: "nhl-live-win-probability", short: null, title: "Live win probability", dek: "The win chance after every goal and penalty, from the score, the clock, the skater edge, pulled goalies and the pregame chance.", feeds: ["Game pages: How it swung"] },
    { slug: "deserve-to-win", tier: "core", paper: "nhl-deserve-to-win", short: "deserve-to-win", title: "Deserve to Win: the shot replay", dek: "Every unblocked shot replayed at its expected-goal chance, solved exactly, to say how often each team wins.", feeds: ["Game pages: Deserve to win", "Team pages: results against the play", "Standings: wins against deserved wins"] },
    { slug: "goalie-gsax", tier: "core", paper: "nhl-goalie-gsax", short: null, title: "Goals saved above expected", dek: "Expected goals faced minus goals allowed, and how one night compares with every start this season.", feeds: ["Game pages: In goal", "Team pages: goalies", "Previews: likely starters"] },
    { slug: "game-score", tier: "detail", paper: "nhl-game-score", short: "nhl-game-score", title: "Game Score and the three stars", dek: "One number for one player's night, and how we pick our three stars from it.", feeds: ["Game pages: Three stars"] },
    { slug: "faceoff-value", tier: "detail", paper: "nhl-faceoff-value", short: "nhl-faceoff-value", title: "What a faceoff is worth", dek: "Expected goals in the 20 seconds after a draw, and how many wins it takes to make a goal.", feeds: ["Game pages: Faceoffs"] },
    { slug: "zone-time", tier: "detail", paper: "nhl-zone-time", short: null, title: "Offensive-zone time", dek: "Estimating time in the attacking zone from the gaps between recorded events.", feeds: ["Game pages: the box (OZ%)"] },
    { slug: "season-simulation", tier: "season", paper: "nhl-season-simulation", short: null, title: "Season simulation and playoff odds", dek: "The rest of the season and all four playoff rounds, 10,000 times, from the pregame model, with the NHL's tiebreakers and a backtest on four past seasons.", feeds: ["Playoffs: odds, trends, rooting guide, what-if", "Team pages: playoff odds, schedule win chances"] },
    { slug: "fine-print-metrics", tier: "detail", paper: "nhl-fine-print-metrics", short: null, title: "Fine Print metrics", dek: "Six team numbers of our own: Escapes, Lead Holds, Answer Back, Short-Handed Danger, After the Icing and Third-Period Push.", feeds: ["Metrics: every team", "Team pages: Fine Print metrics, head to head"] },
    { slug: "player-stats", tier: "detail", paper: "nhl-player-stats", short: null, title: "Player pages: what each number is", dek: "The numbers on every player card and page: expected goals, finishing, five-on-five play, goals saved and Game Score, and how ranks and trends are set.", feeds: ["Players", "Team pages: roster and leaders"] },
    { slug: "321-standings", tier: "season", paper: "nhl-321-standings", short: "nhl-321-standings", title: "3-2-1 standings", dek: "What the NHL table would look like if every game were worth three points.", feeds: ["Standings: official and 3-2-1", "Team pages: rank over time"] },
    { slug: "tonight-scenarios", tier: "season", paper: "nhl-tonight-scenarios", short: null, title: "Tonight scenarios", dek: "Every combination of tonight's results, played through both tables, to say what can and cannot change.", feeds: ["Posted tonight graphics"] },
    { slug: "game-of-the-night", tier: "season", paper: "nhl-game-of-the-night", short: "nhl-game-of-the-night", title: "Game of the Night score", dek: "How we pick the one NHL game to watch each night, with a formula anyone can check.", feeds: ["Posted tonight graphics"] },
    { slug: "review-findings", tier: "review", paper: "review/nhl-findings", short: null, title: "NHL model review: findings", dek: "The December 9 audit of every NHL model: errors found, fixes shipped and the ranked list of improvements.", feeds: [] },
    { slug: "review-pregame-v3", tier: "review", paper: "review/nhl-pregame-v3", short: null, title: "Pregame v3: the proposal", dek: "Goalies, special teams, lineup and rest added to the pregame model, tested walk-forward.", feeds: [] },
    { slug: "review-pregame-v3-reviewer", tier: "review", paper: "review/nhl-pregame-v3-reviewer", short: null, title: "Pregame v3: the reviewer's report", dek: "The independent model review of pregame v3.", feeds: [] },
    { slug: "review-pregame-v3-retest", tier: "review", paper: "review/nhl-pregame-v3-retest", short: null, title: "Pregame v3: the retest", dek: "The retest run after the reviewer's conditions.", feeds: [] },
    { slug: "review-injuries", tier: "review", paper: "review/nhl-injuries", short: null, title: "Injuries and lineups", dek: "Whether injury news adds to the pregame chance, measured in shadow.", feeds: [] },
    { slug: "review-season-sim", tier: "review", paper: "review/nhl-season-sim-backtest", short: null, title: "Season simulation: the backtest", dek: "Sixteen past mornings rerun with only the games before them, against how each season ended.", feeds: [] },
    { slug: "review-moneypuck", tier: "review", paper: "review/nhl-moneypuck", short: null, title: "FP-xG against a public model", dek: "How our expected goals compare with a widely used public model on the same shots.", feeds: [] },
  ],
  nfl: [
    { slug: "expected-points", tier: "core", paper: "nfl-expected-points", short: "nfl-expected-points", title: "Expected points, EPA and field goals", dek: "What a down, distance and spot are worth in points, how much each play changed it, and how makeable each kick was.", feeds: ["Game pages: EPA everywhere", "Team pages: offense and defense EPA", "Previews: matchups by rank"] },
    { slug: "win-probability", tier: "core", paper: "nfl-win-probability", short: "nfl-win-probability-clutch", title: "FP-WP: win probability", dek: "The offense's chance to win before every snap, from the score, the clock, expected points and the spread.", feeds: ["Game pages: How it swung, swing plays"] },
    { slug: "deserve-to-win", tier: "core", paper: "nfl-deserve-to-win", short: "deserve-to-win", title: "Deserve to Win: the play replay", dek: "Every play of the game dealt again, 20,000 times, with field goal and fumble luck evened out, to say how often each team wins.", feeds: ["Game pages: Deserve to win, The Verdict", "Team pages: results against the play"] },
    { slug: "season-simulation", tier: "core", paper: "nfl-season-simulation", short: "nfl-season-simulation", title: "Ratings, picks and the season simulation", dek: "The team ratings behind every pick and line, and 10,000 runs of the rest of the season for records, seeds and odds.", feeds: ["This week: picks and lines", "Previews: score grid, what's on the line", "Standings: odds", "Team pages: power rating"] },
    { slug: "player-credit", tier: "detail", paper: "nfl-player-credit", short: null, title: "Player credit and Player of the Game", dek: "How each play's EPA and win probability added are split among the players named in it.", feeds: ["Game pages: Who won it, the verdict"] },
    { slug: "rarity-upsets-scorigami", tier: "detail", paper: "nfl-rarity-upsets-scorigami", short: "rarity-upsets-scorigami", title: "Rarity: upsets, comebacks and scorigami", dek: "We only call it a comeback or a thriller when the counts say it was one.", feeds: ["Game pages: Rarity meter, the box"] },
    { slug: "recap-qc", tier: "detail", paper: "nfl-recap-qc", short: "nfl-recap-qc", title: "Recap quality control", dek: "The automatic checks every NFL recap must pass before it can post.", feeds: ["Every game page"] },
    { slug: "review-findings", tier: "review", paper: "review/nfl-findings", short: null, title: "NFL model review: findings", dek: "The December 9 audit of every NFL model: errors found, fixes shipped and what is still open.", feeds: [] },
    { slug: "review-injuries", tier: "review", paper: "review/nfl-injuries", short: null, title: "Injuries and availability", dek: "Valuing missing players, quarterbacks first, tested on past seasons.", feeds: [] },
    { slug: "review-injuries-reviewer", tier: "review", paper: "review/nfl-injuries-reviewer", short: null, title: "Injuries: the reviewer's report", dek: "The independent model review of the availability proposal.", feeds: [] },
    { slug: "review-injuries-rereview", tier: "review", paper: "review/nfl-injuries-rereview", short: null, title: "Injuries: the re-review", dek: "The second review, after the proposal was revised.", feeds: [] },
  ],
  nba: [
    { slug: "power-ratings", tier: "core", paper: "nba-power-ratings", short: "nba-ratings", title: "The team rating and pregame win chance", dek: "One rating per team from recency-weighted margins, and the win chance it gives for any game.", feeds: ["Today and previews: modeled winner", "Team pages: house rating", "Standings: rating rank"] },
    { slug: "game-prediction", tier: "core", paper: "nba-game-prediction", short: null, title: "Game prediction: winner and projected score", dek: "The rating plus home court, rest and tonight's absences, turned into a winner, a margin and a score.", feeds: ["Today and previews: modeled winner, projected score"] },
    { slug: "in-game-win-probability", tier: "core", paper: "nba-in-game-win-probability", short: "nba-in-game", title: "In-game win probability and WPA", dek: "The win chance after every play, and how much each player moved it.", feeds: ["Game pages: How it swung, win % added"] },
    { slug: "shot-quality", tier: "core", paper: "nba-shot-quality", short: null, title: "Shot quality and expected points", dek: "An expected make rate for every shot, summed into the points each team's shots were worth.", feeds: ["Game pages: shot chart, points against expected", "Team pages: shot-quality margin"] },
    { slug: "season-simulation", tier: "core", paper: "nba-season-simulation", short: "nba-season-simulation", title: "Season simulation: projected records", dek: "The rest of the season played 10,000 times from the shared rating.", feeds: ["Standings: projected record", "Team pages: projection"] },
    { slug: "four-factors", tier: "detail", paper: "nba-four-factors", short: null, title: "The four factors in points", dek: "Shooting, turnovers, offensive rebounds and free throws, each turned into points of margin.", feeds: ["Game pages: The four factors"] },
    { slug: "game-score", tier: "detail", paper: "nba-game-score", short: null, title: "Hollinger Game Score", dek: "One number for a player's box-score line.", feeds: ["Game pages: Every player"] },
    { slug: "swing-rarity", tier: "detail", paper: "nba-swing-rarity", short: null, title: "Swing and comeback rarity", dek: "How far the winner fell and how much the game moved, ranked against every final this season.", feeds: ["Game pages: How rare was it"] },
    { slug: "pythagorean-fpr", tier: "season", paper: "nba-pythagorean-fpr", short: null, title: "Expected wins and the Fine Print Rating", dek: "Pythagorean expected wins and a shrunk scoring margin.", feeds: ["Posted standings graphics"] },
    { slug: "game-of-the-night", tier: "season", paper: "nba-game-of-the-night", short: null, title: "Game of the Night score", dek: "How the tonight card ranks the slate, and what the score does and does not predict.", feeds: ["Today: Game of the Night"] },
    { slug: "review-findings", tier: "review", paper: "review/nba-findings", short: null, title: "NBA model review: findings", dek: "The December 9 audit of every NBA model: errors found, fixes shipped and what is still open.", feeds: [] },
    { slug: "review-injuries", tier: "review", paper: "review/nba-injuries", short: null, title: "Injuries and availability", dek: "Correcting past margins for missing players and charging tonight's absences once.", feeds: [] },
    { slug: "review-injuries-reviewer", tier: "review", paper: "review/nba-injuries-reviewer", short: null, title: "Injuries: the reviewer's report", dek: "The independent model review of the availability proposal.", feeds: [] },
    { slug: "review-injuries-rereview", tier: "review", paper: "review/nba-injuries-rereview", short: null, title: "Injuries: the re-review", dek: "The second review, after the proposal was revised.", feeds: [] },
  ],
};

export const SPORTS_WITH_MODELS = Object.keys(MODELS);

/** The models that get a page. */
export const PUBLIC = Object.fromEntries(Object.entries(MODELS).map(([s, list]) => [s, list.filter((m) => m.tier !== "review")]));

/** Where each docs/whitepapers file is published: paper path (no .md) -> site URL. */
export const PAPER_URL = Object.fromEntries(
  Object.entries(PUBLIC).flatMap(([s, list]) => list.map((m) => [m.paper, `/${s}/models/${m.slug}/`])),
);

/** Old /methods/<id>/ pages -> their new home. */
export const redirects = {
  "deserve-to-win": "/nhl/models/deserve-to-win/",
  "rarity-upsets-scorigami": "/nfl/models/rarity-upsets-scorigami/",
  "nhl-expected-goals": "/nhl/models/expected-goals/",
  "nhl-win-probability": "/nhl/models/pregame-win-chance/",
  "nhl-game-score": "/nhl/models/game-score/",
  "nhl-faceoff-value": "/nhl/models/faceoff-value/",
  "nhl-321-standings": "/nhl/models/321-standings/",
  "nhl-game-of-the-night": "/nhl/models/game-of-the-night/",
  "nfl-expected-points": "/nfl/models/expected-points/",
  "nfl-win-probability-clutch": "/nfl/models/win-probability/",
  "nfl-season-simulation": "/nfl/models/season-simulation/",
  "nfl-recap-qc": "/nfl/models/recap-qc/",
  "nba-ratings": "/nba/models/power-ratings/",
  "nba-in-game": "/nba/models/in-game-win-probability/",
  "nba-season-simulation": "/nba/models/season-simulation/",
};

const WORKING = /^(Errors found|Improvements|How to reproduce|Reproduce|Version history|Changelog|Player availability|Review$|Numbers already posted)/;

/** Remark plugin for the papers: leave out the working sections, link sibling papers to their pages, show other repo paths as plain text, and keep house style (no em or en dashes in prose). */
export function remarkPapers() {
  return (tree, file) => {
    const p = String(file.path || (file.history && file.history[0]) || "");
    const m = p.match(/docs\/(whitepapers\/(?:review\/)?[^/]+|models\/[^/]+)\.md$/);
    if (!m) return;
    const here = m[1].replace(/^whitepapers\//, "");
    const dir = here.includes("/") ? here.slice(0, here.lastIndexOf("/") + 1) : "";
    if (!/CHANGELOG/i.test(here)) {
      let skip = 0;   // the depth of the section being left out, until a heading at that depth or above
      tree.children = tree.children.filter((n) => { if (n.type === "heading" && (!skip || n.depth <= skip)) skip = WORKING.test(n.children.map((c) => c.value || "").join("")) ? n.depth : 0; return !skip; });
    }
    const walk = (n) => {
      if (n.type === "link" && n.url && !/^(https?:|mailto:|#)/.test(n.url)) {
        const [u, hash] = n.url.split("#");
        let key = (dir + u).replace(/\.md$/, "").replace(/^(\.\/)+/, "");
        while (/(^|\/)[^/]+\/\.\.\//.test(key)) key = key.replace(/(^|\/)[^/]+\/\.\.\//, "$1");
        key = key.replace(/^\.\.\//, "");
        if (PAPER_URL[key]) n.url = PAPER_URL[key] + (hash ? "#" + hash : "");
        else { n.type = "emphasis"; delete n.url; }
      }
      if (n.type === "text" && n.value) n.value = n.value.replace(/\s*—\s*/g, ", ").replace(/(\d)–(\d)/g, "$1 to $2").replace(/\s*–\s*/g, ", ");
      if (n.children) n.children.forEach(walk);
    };
    walk(tree);
  };
}
