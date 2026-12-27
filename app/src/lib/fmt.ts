export const ord = (n?: number | null) => (n == null ? "" : n + (n % 100 >= 11 && n % 100 <= 13 ? "th" : ({ 1: "st", 2: "nd", 3: "rd" } as Record<number, string>)[n % 10] || "th"));
/** A chance as a whole percent. Never prints 0% or 100% for something still open. */
export const pc = (p?: number | null) => (p == null ? "" : p <= 0 ? "0%" : p >= 1 ? "100%" : p < 0.01 ? "<1%" : p > 0.99 ? ">99%" : Math.round(p * 100) + "%");
/** Home chance as [away, home], rounded so the two always add to 100%. */
export const pair = (p: number): [string, string] => { const h = pc(p); return [/^\d+%$/.test(h) ? 100 - parseInt(h, 10) + "%" : pc(1 - p), h]; };
export const pc1 = (p?: number | null) => (p == null ? "" : (p * 100).toFixed(1) + "%");
export const sg = (x: number, d = 1) => { const r = Math.abs(x).toFixed(d); return (Number(r) === 0 ? "" : x > 0 ? "+" : "\u2212") + r; };
export const num = (v: number | null | undefined, d = 2) => (v == null ? "\u2013" : v.toFixed(d).replace("-", "\u2212"));
export const plural = (n: number, w: string, p = w + "s") => `${n.toLocaleString("en-US")} ${n === 1 ? w : p}`;
const day = (s: string) => { const [y, m, d] = s.split("-").map(Number); return new Date(Date.UTC(y, m - 1, d)); };
export const fmtDay = (s: string, o: Intl.DateTimeFormatOptions = { weekday: "short", month: "short", day: "numeric" }) => day(s).toLocaleDateString("en-US", { ...o, timeZone: "UTC" });
/** Eastern start time from a UTC stamp. */
export const etTime = (u?: string | null) => (!u ? "" : new Date(/Z$/.test(u) ? u : u + "Z").toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit", timeZone: "America/New_York" }) + " ET");
export const etClock = (hm?: string | null) => { if (!hm) return ""; const [h, m] = hm.split(":").map(Number); return `${((h + 11) % 12) + 1}:${String(m).padStart(2, "0")} ${h >= 12 ? "PM" : "AM"} ET`; };
const mmss = (m: number) => { const s = Math.round(m * 60); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; };
/** Game clock: hockey counts up in its period, basketball counts down. Input is minutes played. */
export function clock(sport: "nhl" | "nba", m: number, end: number) {
  if (sport === "nhl") {
    if (m >= end && end <= 60) return "Final";
    const p = Math.min(3, Math.floor(m / 20));
    return `${["1st", "2nd", "3rd", "OT"][p]} ${mmss(m - p * 20)}`;
  }
  if (m >= end) return "Final";
  if (m < 48) { const q = Math.floor(m / 12); return `${["1st", "2nd", "3rd", "4th"][q]} ${mmss((q + 1) * 12 - m)}`; }
  const o = Math.floor((m - 48) / 5); return `${o ? o + 1 : ""}OT ${mmss(48 + (o + 1) * 5 - m)}`;
}
export const lineTxt = (x: number) => { const h = Math.round(Math.abs(x) * 2) / 2; return h === 0 ? "even" : String(h).replace(".5", "\u00bd").replace(/^0\u00bd/, "\u00bd"); };
