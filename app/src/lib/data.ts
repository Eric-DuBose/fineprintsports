// The numbers. Today they ship inside the app as a snapshot (scripts/pack.py). When a data address exists, `refresh`
// is the one place that will fetch newer files; no screen reads anything except through this module.
import type { Sport } from "../theme";
import type { Night } from "./play";

export type Metric = { v: number; rank: number; l10: number | null; trend: "up" | "down" | "flat" | null };
export type Game = {
  s: Sport; id: string; d: string; t?: string; et?: string; wk?: number; h: string; a: string; hs?: number; as_?: number; x?: string;
  pre?: number; dtw?: number; ink?: Record<string, string>; page?: boolean; pv?: boolean; far?: boolean; wp?: number[];
};
export type Team = { n: string; p: string; ink: string; g: string; c: string };
type Core = {
  through: Record<Sport, string>; today: string; teams: Record<Sport, Record<string, Team>>; games: Game[];
  labels: Record<Sport, Record<string, { label: string; hi: boolean }>>; metrics: Record<Sport, Record<string, Record<string, Metric>>>;
  race: { nhl: Record<string, [string, number, number, number, number, number][]>; nfl: Record<string, [number, number, number][]>; nba: Record<string, [string, number, number][]> };
  nba_rating: Record<string, [string, number, number][]>;
  nhl_table: Record<string, { gp: number; w: number; l: number; otl: number; rw: number; pts: number; p321: number; l10: string; streak: string; xpts: number; gf: number; ga: number }>;
  nba_table: Record<string, { w: number; l: number; home: string; away: string; ppg: number; opp: number; streak: string; l10: string; proj: number[]; rating: number }>;
  nfl_rows: Record<string, NflRow>; nfl_odds: { wk: number; t: Record<string, NflRow> }[]; nfl_week: number; ot_home: number;
};
export type NflRow = { w: number; l: number; t: number; pf: number; pa: number; diff: number; streak: string; divrank: number; seed: number; odds: { proj_mean: number; playoffs: number; division: number; seed1: number; conf: number; sb: number } };

/* eslint-disable @typescript-eslint/no-require-imports */
export const core = require("../data/core.json") as Core;
const files = {
  nhl: () => require("../data/nhl_games.json") as Record<string, any>,
  nfl: () => require("../data/nfl_games.json") as Record<string, any>,
  nba: () => require("../data/nba_games.json") as Record<string, any>,
};
export const gameFile = (s: Sport, id: string) => files[s]()[id];
export const previewFile = (s: "nhl" | "nfl", id: string) => (require("../data/previews.json") as any)[s]?.[id];
export const teamFile = (s: Sport, t: string) => (require("../data/teams.json") as any)[s]?.[t];
export const seasonFile = () => require("../data/season.json") as any;
export const playersFile = () => require("../data/players.json") as any;

export type PlayFile = { fantasy: { nights: Night[] }; model: { stats: { k: string; n: string; w: string }[]; practice: string[]; exam: string; seasons: Record<string, number[][]>; now: any[][]; next: any[][] } };
export const playFile = () => require("../data/play.json") as PlayFile;

export const team = (s: Sport, t: string): Team => core.teams[s][t] ?? { n: t, p: t, ink: "#1A1612", g: "", c: "" };
export const gameById = (id: string) => byId.get(id);
const byId = new Map(core.games.map((g) => [g.id, g]));
export const inkOf = (g: { s: Sport; ink?: Record<string, string> }, t: string) => g.ink?.[t] ?? team(g.s, t).ink;
export const recent = (s: Sport) => (s === "nfl" ? "last 4" : "last 10");
export const record = (s: Sport, t: string) => {
  if (s === "nhl") { const r = core.nhl_table[t]; return r ? `${r.w}-${r.l}-${r.otl}` : ""; }
  if (s === "nba") { const r = core.nba_table[t]; return r ? `${r.w}-${r.l}` : ""; }
  const r = core.nfl_rows[t]; return r ? `${r.w}-${r.l}${r.t ? "-" + r.t : ""}` : "";
};
/** Every player number: its name and how it prints, as on the site's player pages. */
const one = (v: number) => v.toFixed(1), two = (v: number) => v.toFixed(2), whole = (v: number) => v.toFixed(0), sv = (v: number) => v.toFixed(3).replace(/^0/, ""), share = (d: number) => (v: number) => `${(100 * v).toFixed(d)}%`, plus = (d: number) => (v: number) => (v > 0 ? "+" : "") + v.toFixed(d);
const PLAYER: Record<string, [string, (v: number) => string]> = {
  gp: ["Games", whole], g: ["Goals", whole], a: ["Assists", whole], p: ["Points", whole], ixg: ["Expected goals", one], fin: ["Goals above expected", plus(1)], p60: ["Points per 60 minutes", two], toi: ["Minutes a game", (v) => `${Math.floor(Math.round(v * 60) / 60)}:${String(Math.round(v * 60) % 60).padStart(2, "0")}`],
  xga60: ["Expected goals against per 60, 5-on-5", two], xgs: ["Share of expected goals, 5-on-5", share(1)], sog: ["Shots on goal", whole], ixg5: ["Expected goals, 5-on-5", one], gs: ["Game Score", two], pm: ["Plus-minus", plus(0)], blk: ["Blocked shots", whole], hits: ["Hits", whole], pim: ["Penalty minutes", whole], fo: ["Faceoffs won", (v) => `${v.toFixed(1)}%`],
  gsax: ["Goals saved above expected", plus(1)], svp: ["Save percentage", sv], hqsv: ["Save percentage, best chances", sv], strong: ["Good starts", share(0)], gaa: ["Goals against average", two], sa: ["Shots faced", whole],
};
export const playerStat = (k: string) => PLAYER[k]?.[0] ?? k;
export const fmtPlayer = (k: string, v: number) => (PLAYER[k]?.[1] ?? one)(v).replace("-", "\u2212");
/** Decimal places and sign for each team number, as the site prints them. */
export function fmtMetric(s: Sport, k: string, v: number | null | undefined) {
  if (v == null) return "\u2013";
  const minus = (x: string) => x.replace("-", "\u2212");
  if (s === "nfl") return minus(k === "pf" || k === "pa" ? v.toFixed(1) : /epa/.test(k) ? (v > 0 ? "+" : "") + v.toFixed(3) : k === "to" || k === "st" ? (v > 0 ? "+" : "") + v.toFixed(2) : (v * 100).toFixed(1) + "%");
  if (s === "nba") return minus(["efg", "tovr", "orbr", "ftr"].includes(k) ? (Math.abs(v) <= 1.5 ? v * 100 : v).toFixed(1) + "%" : (["net", "fpm"].includes(k) && v > 0 ? "+" : "") + v.toFixed(1));
  if (k === "svp") return (v > 1 ? v / 100 : v).toFixed(3).replace(/^0/, "");
  if (k === "gsax") return minus((v > 0 ? "+" : "") + v.toFixed(1));
  return minus(["gf", "ga", "xf", "xa"].includes(k) ? v.toFixed(2) : ["sf", "sa"].includes(k) ? v.toFixed(1) : v.toFixed(1) + "%");
}
