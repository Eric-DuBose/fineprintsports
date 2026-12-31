// What a reader keeps on their own phone: teams they follow and their picks. Nothing leaves the device.
import AsyncStorage from "@react-native-async-storage/async-storage";
import { useSyncExternalStore } from "react";
import type { Sport } from "../theme";

export type Pick = { sport: Sport; id: string; date: string; home: string; away: string; p: number; model: number; at: string };
/** `calls`: finished games called blind, as [reader's home chance, model's home chance, home won]. */
type State = { teams: Partial<Record<Sport, string>>; picks: Record<string, Pick>; calls: Record<string, [number, number, boolean]>; welcomed: boolean;
  /** Fantasy: six player ids by night, and the nights already played. */ lineups: Record<string, number[]>; played: string[];
  /** The reader's own model: how much each stat counts, 0 to 5, and how many times it has sat the exam season. */ model: { name: string; w: Record<string, number>; exams: number; sat?: string } | null;
  /** Eastern dates the reader played something. */ days: string[] };
const KEY = "fineprint.v1";
let state: State = { teams: {}, picks: {}, calls: {}, welcomed: false, lineups: {}, played: [], model: null, days: [] };
const subs = new Set<() => void>();
export async function loadStore() {
  try { const s = await AsyncStorage.getItem(KEY); if (s) state = { ...state, ...JSON.parse(s) }; } catch { /* first run, or storage blocked */ }
  subs.forEach((f) => f());
}
export function setStore(patch: Partial<State>) {
  state = { ...state, ...patch };
  AsyncStorage.setItem(KEY, JSON.stringify(state)).catch(() => {});
  subs.forEach((f) => f());
}
export const useStore = () => useSyncExternalStore((f) => { subs.add(f); return () => { subs.delete(f); }; }, () => state, () => state);
export const getStore = () => state;

const etDay = (t: number) => new Date(t).toLocaleDateString("en-CA", { timeZone: "America/New_York" });
/** Call after any play. One entry per Eastern day. */
export function playedToday() { const d = etDay(Date.now()); if (!state.days.includes(d)) setStore({ days: [...state.days, d].slice(-400) }); }
export const todayDone = (days: string[]) => days.includes(etDay(Date.now()));
/** Days in a row, still alive until the end of today. */
export function streak(days: string[], now = Date.now()) {
  const has = new Set(days), back = (n: number) => { const [y, m, d] = etDay(now).split("-").map(Number); return new Date(Date.UTC(y, m - 1, d - n)).toISOString().slice(0, 10); };
  let i = has.has(back(0)) ? 0 : 1, n = 0; while (has.has(back(i))) { n++; i++; } return n;
}
