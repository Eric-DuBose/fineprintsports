// What a reader keeps on their own phone: teams they follow and their picks. Nothing leaves the device.
import AsyncStorage from "@react-native-async-storage/async-storage";
import { useSyncExternalStore } from "react";
import type { Sport } from "../theme";

export type Pick = { sport: Sport; id: string; date: string; home: string; away: string; p: number; model: number; at: string };
/** `calls`: finished games called blind, as [reader's home chance, model's home chance, home won]. */
type State = { teams: Partial<Record<Sport, string>>; picks: Record<string, Pick>; calls: Record<string, [number, number, boolean]>; welcomed: boolean };
const KEY = "fineprint.v1";
let state: State = { teams: {}, picks: {}, calls: {}, welcomed: false };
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
