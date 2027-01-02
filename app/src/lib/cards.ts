// The player rating cards (nhl/players/cards.py). The same files the website's cards page reads, so the two never disagree.
// The hosted app (/beta/app/ on the private site) fetches them, so last night's 3 AM ET refresh is there with no new app.
// A phone build has no way to sign in to the private site yet: it carries whatever scripts/pack.py --cards put in src/data/cards.json.
import { Platform } from "react-native";

export type Stat = [string, number | null, number | null]; // as printed, percentile, rank
export type Part = { goals: string; pct?: number; rank?: number; third?: number };
export type Money = [number, number, number | null, number | null, string | null]; // year the season ended, cap, worth, paid (all $M), where the pay came from
export type Card = {
  id: number; name: string; team: string; pos: string; G: "F" | "D" | "G"; age: number | null; job: string; pay: string | null; through: string; group: string; n: number; rated: boolean;
  st: Record<string, Stat>; of: Record<string, number>; all?: [number, number]; need: [number, number, string]; total?: string; parts?: Record<string, Part>; tiles?: [string, string][];
  line: [string, string][]; nine: [string, [string, string][]][]; ex: Record<string, string>; plain: string[]; years?: [number, Record<string, number>][]; war?: [number, number | null][]; saved?: [number, number][]; money: Money[];
};
export type Listed = [id: number, name: string, team: string, pos: string, G: "F" | "D" | "G", pct: number | null, rank: number | null, use: string | null, age: number | null];
export type Index = { through: string; n: Record<string, number>; teams: Record<string, { name: string; ink: string }>; words: { all: string[]; part: Record<string, string>; tile: Record<string, string>; line: Record<string, string> }; players: Listed[] };
export type League = { n: number; st: Record<string, Record<string, [string, number, number]>>; parts: Record<string, Record<string, [string, number, number]>> };

const BASE = Platform.OS === "web" ? process.env.EXPO_PUBLIC_CARDS : undefined;
/* eslint-disable-next-line @typescript-eslint/no-require-imports */
const packed = () => require("../data/cards.json") as Record<string, unknown>;
const held: Record<string, Promise<unknown>> = {};
function read<X>(name: string): Promise<X> {
  held[name] ??= (BASE ? fetch(`${BASE}${name}.json`).then((r) => { if (!r.ok) throw new Error(`${name}: ${r.status}`); return r.json(); }) : Promise.resolve(packed()[name] ?? Promise.reject(new Error(`${name} is not in this build`)))).catch((e) => { delete held[name]; throw e; });
  return held[name] as Promise<X>;
}
export const cardIndex = () => read<Index>("index");
export const cardOf = (id: string | number) => read<Card>(`p/${Number(id)}`);
export const league = (G: string) => read<League>(G);

/** Shades of the team's color, darkest at 99, with white text wherever that is easy to read. Same rule as rating_card.py. */
export function ramp(hex: string) {
  const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)), lin = (v: number) => (v / 255 <= 0.04045 ? v / 255 / 12.92 : ((v / 255 + 0.055) / 1.055) ** 2.4);
  return (p: number): [string, string] => { const a = 0.07 + (0.93 * p) / 99, m = c.map((v) => Math.round(v * a + 255 * (1 - a))), y = 0.2126 * lin(m[0]) + 0.7152 * lin(m[1]) + 0.0722 * lin(m[2]); return [`rgb(${m.join(",")})`, 1.05 / (y + 0.05) > 3.8 ? "#FFFFFF" : "#1A1612"]; };
}
const r1 = (v: number) => Math.round(v * 10 + 1e-7) / 10;
/** Worth minus pay from the figures as printed, so the subtraction on the card adds up. In $M and as a share of that year's cap. */
export function surplus([, cap, worth, paid]: Money) {
  if (worth == null || paid == null) return null;
  const share = (v: number) => (100 * v) / cap, gap = (a: number, b: number) => Math.round((r1(a) - r1(b)) * 10) / 10;
  return { worth: r1(worth), paid: r1(paid), gap: gap(worth, paid), worthPc: r1(share(worth)), paidPc: r1(share(paid)), gapPc: gap(share(worth), share(paid)) };
}
/** Names that start with what was typed, accents and periods ignored. */
export const plain = (s: string) => s.normalize("NFKD").replace(/[\u0300-\u036f.]/g, "").toLowerCase();
export const matches = (name: string, typed: string) => { const n = plain(name), s = plain(typed.trim()); return !!s && [n, ...n.split(/[\s-]/)].some((w) => w.startsWith(s)); };
