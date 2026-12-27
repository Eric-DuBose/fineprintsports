// Deserve to win on the phone. Same rule as the house models: every shot goes in with its own expected-goal chance.
export type Rng = () => number;
export function rng(seed: number): Rng {
  let a = seed >>> 0;
  return () => { a = (a + 0x6d2b79f5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
/** Exact chance of each goal total from a list of shot chances (Poisson binomial). */
export function totals(xgs: number[]): number[] {
  let f = [1];
  for (const p of xgs) { const g = new Array(f.length + 1).fill(0); f.forEach((v, i) => { g[i] += v * (1 - p); g[i + 1] += v * p; }); f = g; }
  return f;
}
/** Home side's chance to win the replay; level games go to `otHome`, the league's home share past regulation. */
export function deserve(home: number[], away: number[], otHome: number) {
  const h = totals(home), a = totals(away); let win = 0, tie = 0;
  h.forEach((x, i) => a.forEach((y, j) => { if (i > j) win += x * y; else if (i === j) tie += x * y; }));
  return win + tie * otHome;
}
export type HockeyDraw = { h: number; a: number; homeWon: boolean; past: boolean; went: boolean[] };
/** One replay, shot by shot. `went[i]` says whether shot i scored this time. */
export function replayShots(shots: { xg: number; home: boolean }[], otHome: number, r: Rng): HockeyDraw {
  let h = 0, a = 0;
  const went = shots.map((s) => { const g = r() < s.xg; if (g) { if (s.home) h++; else a++; } return g; });
  const past = h === a, homeWon = past ? r() < otHome : h > a;
  return { h, a, homeWon, past, went };
}
/** Draw from a published list of [value, share]. Shares need not add to 1. */
export function drawFrom<T>(list: [T, number][], r: Rng): T {
  const tot = list.reduce((s, x) => s + x[1], 0); let u = r() * tot;
  for (const [v, p] of list) { u -= p; if (u < 0) return v; }
  return list[list.length - 1][0];
}
/** Brier score: squared miss of a stated chance. Lower is better, 0.25 is a coin flip. */
export const brier = (p: number, won: boolean) => (p - (won ? 1 : 0)) ** 2;
