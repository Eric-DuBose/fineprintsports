import { useNavigation } from "@react-navigation/native";
import React from "react";
import { ScrollView, View, useWindowDimensions } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import Svg, { Circle, ClipPath, Defs, G, Path, Polyline } from "react-native-svg";
import { C, PAD, type Sport } from "../theme";
import { Logo, Row, T, Tap } from "./base";
import { inkOf, record, team, type Game } from "../lib/data";

/** The lens mark, same drawing as site/public/brand/lens.svg. */
export const Lens = ({ size = 34, ring = C.ink, face = C.paper }: { size?: number; ring?: string; face?: string }) => (
  <Svg width={size} height={size} viewBox="-50 -50 100 100"><Circle r={44} fill={face} stroke={ring} strokeWidth={9} /><Defs><ClipPath id="lens"><Circle r={38} /></ClipPath></Defs>
    <G clipPath="url(#lens)"><Polyline points="-42,16 -26,12 -18,18 -8,4 2,8 8,-6 16,-2 22,-22 42,-26" fill="none" stroke={C.blue} strokeWidth={6} strokeLinejoin="round" strokeLinecap="round" /></G></Svg>
);

export function Back({ color = C.ink }: { color?: string }) {
  const nav = useNavigation();
  if (nav.getState()?.type === "tab" || !nav.canGoBack()) return null;   // tabs keep a history too, but they need no back arrow
  return <Tap label="Back" onPress={() => nav.goBack()} style={{ width: 44, height: 44, justifyContent: "center" }}><Svg width={26} height={26} viewBox="0 0 24 24"><Path d="M15 4L7 12l8 8" stroke={color} strokeWidth={2.6} fill="none" strokeLinecap="round" strokeLinejoin="round" /></Svg></Tap>;
}

/** A page: colored top bar under the status bar, a scrolling body no wider than a phone, room for the dock. */
export function Page({ title, top, bar = C.paper, fg = C.ink, children, foot, right }: { title?: string; top?: React.ReactNode; bar?: string; fg?: string; children: React.ReactNode; foot?: React.ReactNode; right?: React.ReactNode }) {
  const ins = useSafeAreaInsets(), { width } = useWindowDimensions();
  return (
    <View style={{ flex: 1, backgroundColor: C.paper, alignItems: "center" }}>
      <View style={{ width: "100%", backgroundColor: bar, paddingTop: ins.top, alignItems: "center" }}>
        <Row style={{ width: "100%", maxWidth: 560, minHeight: 50, paddingHorizontal: PAD - 6 }}>
          <Back color={fg} />
          <View style={{ flex: 1 }}>{title != null && <T w="b" size={19} c={fg} numberOfLines={1} accessibilityRole="header">{title}</T>}</View>
          {right}
        </Row>
      </View>
      <ScrollView style={{ width: "100%", maxWidth: 560 }} contentContainerStyle={{ paddingBottom: foot ? 32 : ins.bottom + 48 }} keyboardShouldPersistTaps="handled">
        {top}{children}
      </ScrollView>
      {foot && <View style={{ width, alignItems: "center", backgroundColor: C.ink, paddingBottom: ins.bottom }}><View style={{ width: "100%", maxWidth: 560 }}>{foot}</View></View>}
    </View>
  );
}

/** Two teams as two flat fields of their own color. The big numbers inside can change as a finger moves. */
export function Versus({ sport, g, left, right, leftSub, rightSub, note }: { sport: Sport; g: Pick<Game, "h" | "a" | "ink" | "s">; left: string; right: string; leftSub?: string; rightSub?: string; note?: string }) {
  const nav = useNavigation();
  const side = (t: string, v: string, sub: string | undefined, r: boolean) => (
    <Tap label={`${team(sport, t).n} team page`} onPress={() => nav.navigate("Team", { sport, team: t })} style={{ flex: 1, backgroundColor: inkOf(g, t), paddingHorizontal: PAD, paddingTop: 14, paddingBottom: 14, alignItems: r ? "flex-end" : "flex-start" }}>
      <View style={{ backgroundColor: C.paper, borderRadius: 30, width: 54, height: 54, alignItems: "center", justifyContent: "center" }}><Logo sport={sport} team={t} size={42} /></View>
      <T w="b" size={21} c={C.paper} style={{ marginTop: 8 }} numberOfLines={1} adjustsFontSizeToFit>{team(sport, t).n}</T>
      <T size={14} c={C.paper}>{record(sport, t)}</T>
      <T w="b" size={v.length > 3 ? 52 : 76} lh={v.length > 3 ? 64 : 84} c={C.paper}>{v}</T>
      {!!sub && <T w="s" size={17} c={C.paper}>{sub}</T>}
    </Tap>
  );
  return <View><View style={{ flexDirection: "row" }}>{side(g.a, left, leftSub, false)}{side(g.h, right, rightSub, true)}</View>{!!note && <View style={{ backgroundColor: C.ink, paddingHorizontal: PAD, paddingVertical: 9 }}><T w="m" size={15} c={C.paper} center>{note}</T></View>}</View>;
}

export const KV = ({ l, a, b, ca, cb, sa, sb, onPress, open }: { l: string; a: string; b: string; ca: string; cb: string; sa?: string; sb?: string; onPress?: () => void; open?: boolean }) => {
  const body = (
    <Row gap={6} style={{ paddingVertical: 9, minHeight: 48, borderBottomWidth: open ? 0 : 1, borderBottomColor: C.hair }}>
      <View style={{ flex: 1 }}><T w="b" size={18} c={ca}>{a}</T>{!!sa && <T size={13} c={C.mut}>{sa}</T>}</View>
      <T size={14} center style={{ flex: 1.25 }}>{l}</T>
      <View style={{ flex: 1 }}><T w="b" size={18} c={cb} right>{b}</T>{!!sb && <T size={13} c={C.mut} right>{sb}</T>}</View>
    </Row>);
  return onPress ? <Tap onPress={onPress} label={`${l}: ${a} against ${b}`}>{body}</Tap> : body;
};

export type Col<R> = { k: string; label: string; w?: number; get: (r: R) => number | string | null; show?: (r: R) => React.ReactNode; left?: boolean; asc?: boolean };
/** Rows you can sort by tapping a column. */
export function Table<R>({ rows, cols, sort, limit, onRow, id }: { rows: R[]; cols: Col<R>[]; sort: string; limit?: number; onRow?: (r: R) => void; id: (r: R) => string }) {
  const [s, setS] = React.useState<[string, boolean]>([sort, !!cols.find((c) => c.k === sort)?.asc]), [all, setAll] = React.useState(false);
  const sorted = React.useMemo(() => {
    const c = cols.find((x) => x.k === s[0])!;
    return [...rows].sort((x, y) => { const a = c.get(x), b = c.get(y); if (a == null) return 1; if (b == null) return -1; return (a < b ? -1 : a > b ? 1 : 0) * (s[1] ? 1 : -1); });
  }, [rows, s, cols]);
  const shown = limit && !all ? sorted.slice(0, limit) : sorted;
  const cell = (c: Col<R>) => (c.w ? { width: c.w } : { flex: 1 });
  return (
    <View>
      <Row gap={6} style={{ borderBottomWidth: 1.5, borderBottomColor: C.ink }}>
        {cols.map((c) => <Tap key={c.k} on={s[0] === c.k} label={`Sort by ${c.label}`} onPress={() => setS([c.k, s[0] === c.k ? !s[1] : !!c.asc || !!c.left])} style={[cell(c), { minHeight: 44, justifyContent: "flex-end", paddingBottom: 6 }]}><T w={s[0] === c.k ? "b" : "m"} size={13} c={s[0] === c.k ? C.red : C.ink} right={!c.left}>{c.label}</T></Tap>)}
      </Row>
      {shown.map((r) => {
        const body = <Row gap={6} style={{ minHeight: 46, borderBottomWidth: 1, borderBottomColor: C.hair, paddingVertical: 5 }}>{cols.map((c) => { const v = c.show ? c.show(r) : c.get(r); return <View key={c.k} style={cell(c)}>{typeof v === "string" || typeof v === "number" ? <T size={15} w={s[0] === c.k ? "b" : "r"} right={!c.left} numberOfLines={c.left ? 2 : 1}>{v}</T> : v}</View>; })}</Row>;
        return onRow ? <Tap key={id(r)} onPress={() => onRow(r)}>{body}</Tap> : <View key={id(r)}>{body}</View>;
      })}
      {!!limit && rows.length > limit && <Tap label={all ? "Show fewer" : "Show all"} onPress={() => setAll(!all)} style={{ minHeight: 48, justifyContent: "center" }}><T w="b" size={15} c={C.red}>{all ? "Show fewer" : `Show all ${rows.length}`}</T></Tap>}
    </View>
  );
}
