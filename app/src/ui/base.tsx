import React, { createContext, useContext, useMemo, useRef, useState } from "react";
import { Image, Modal, PixelRatio, Pressable, ScrollView, StyleSheet, Text, View, type StyleProp, type TextProps, type TextStyle, type ViewStyle } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import Svg, { Path } from "react-native-svg";
import { C, F, PAD, logoOf, type Sport } from "../theme";
import { tick } from "../lib/haptics";
import { TERMS, type TermKey } from "../lib/terms";

/** Same-width digits for a bare number only: in Lora that setting also stretches the spaces between words. */
const even = (c: React.ReactNode) => typeof c === "number" || (typeof c === "string" && !c.includes(" "));
type TProps = TextProps & { w?: keyof typeof F; size?: number; c?: string; center?: boolean; right?: boolean; lh?: number };
export function T({ w = "r", size = 15, c = C.ink, center, right, lh, style, ...p }: TProps) {
  return <Text {...p} style={[{ fontFamily: F[w], fontSize: size, lineHeight: lh ?? Math.round(size * (size > 24 ? 1.12 : 1.36)), color: c, fontVariant: even(p.children) ? ["lining-nums", "tabular-nums"] : ["lining-nums"], textAlign: center ? "center" : right ? "right" : "left" }, style as StyleProp<TextStyle>]} />;
}
export const Row = ({ style, gap = 8, children }: { style?: StyleProp<ViewStyle>; gap?: number; children: React.ReactNode }) => <View style={[{ flexDirection: "row", alignItems: "center", gap }, style]}>{children}</View>;

export function Logo({ sport, team, size = 26, on }: { sport: Sport; team: string; size?: number; on?: string }) {
  const src = logoOf(sport, team);
  if (!src) return on ? null : <View style={{ width: 4, height: size * 0.8, marginRight: 2 }} />;
  return <Image source={{ uri: src }} style={{ width: size, height: size }} resizeMode="contain" accessibilityIgnoresInvertColors accessible={false} />;
}

export function Tap({ onPress, style, children, label, on, disabled }: { onPress?: () => void; style?: StyleProp<ViewStyle>; children: React.ReactNode; label?: string; on?: boolean; disabled?: boolean }) {
  return (
    <Pressable accessibilityRole="button" accessibilityLabel={label} accessibilityState={{ selected: on, disabled }} disabled={disabled} onPress={() => { tick(); onPress?.(); }}
      style={({ pressed }) => [style, pressed && { opacity: 0.6 }]}>{children}</Pressable>
  );
}

/** Segmented choice. Scrolls sideways when it runs out of room. */
export function Seg<K extends string>({ opts, value, onChange, dark }: { opts: [K, string][]; value: K; onChange: (k: K) => void; dark?: boolean }) {
  const fg = dark ? C.paper : C.ink, bg = dark ? C.ink : C.paper;
  return (
    <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ flexGrow: 0 }} contentContainerStyle={{ gap: 18, paddingRight: 20 }}>
      {opts.map(([k, l]) => (
        <Tap key={k} on={k === value} onPress={() => onChange(k)} label={l} style={{ minHeight: 44, justifyContent: "center", borderBottomWidth: 3, borderBottomColor: k === value ? fg : bg }}>
          <T w={k === value ? "b" : "m"} size={16} c={fg}>{l}</T>
        </Tap>
      ))}
    </ScrollView>
  );
}

export function Btn({ children, onPress, fill = C.ink, ghost, style, disabled }: { children: string; onPress: () => void; fill?: string; ghost?: boolean; style?: StyleProp<ViewStyle>; disabled?: boolean }) {
  return (
    <Tap onPress={onPress} label={children} disabled={disabled} style={[{ minHeight: 48, paddingHorizontal: 18, borderRadius: 6, alignItems: "center", justifyContent: "center", backgroundColor: ghost ? "transparent" : fill, borderWidth: 1.5, borderColor: fill, opacity: disabled ? 0.45 : 1 }, style]}>
      <T w="b" size={16} c={ghost ? fill : C.paper}>{children}</T>
    </Tap>
  );
}

export const Arrow = ({ t }: { t?: string | null }) => (!t ? null : <T size={12} w="b" c={t === "up" ? C.up : t === "down" ? C.down : C.mut} accessibilityLabel={t === "up" ? "better lately" : t === "down" ? "worse lately" : "steady lately"}>{t === "up" ? "▲" : t === "down" ? "▼" : "–"}</T>);

/** Section on a page: heavy rule on top, title, an optional plain-words link that opens the fine print on a number. */
export function Section({ title, sub, term, children, bleed }: { title: string; sub?: string; term?: TermKey; children: React.ReactNode; bleed?: boolean }) {
  return (
    <View style={{ marginTop: 34 }}>
      <View style={{ marginHorizontal: PAD, borderTopWidth: 3, borderTopColor: C.ink, paddingTop: 10, marginBottom: 8 }}>
        <Row style={{ justifyContent: "space-between", alignItems: "flex-start" }}>
          <T w="b" size={23} style={{ flexShrink: 1 }} accessibilityRole="header">{title}</T>
          {term && <Term k={term} />}
        </Row>
        {!!sub && <T size={14} c={C.mut} style={{ marginTop: 2 }}>{sub}</T>}
      </View>
      <View style={bleed ? undefined : { paddingHorizontal: PAD }}>{children}</View>
    </View>
  );
}

// ---------- the fine print: tap a number's name, read what it is
const SheetCtx = createContext<(k: TermKey) => void>(() => {});
export const useTerm = () => useContext(SheetCtx);
export function Term({ k, children }: { k: TermKey; children?: string }) {
  const open = useTerm();
  return (
    <Tap onPress={() => open(k)} label={`${children ?? "The fine print"}: what this means`} style={{ minHeight: 32, justifyContent: "center", paddingLeft: 8 }}>
      <T size={13} w="s" c={C.red} style={{ textDecorationLine: "underline" }}>{children ?? "The fine print"}</T>
    </Tap>
  );
}
export function TermSheet({ children }: { children: React.ReactNode }) {
  const [k, setK] = useState<TermKey | null>(null), ins = useSafeAreaInsets(), last = useRef<TermKey>("wp");
  if (k) last.current = k;
  const t = TERMS[k ?? last.current];
  return (
    <SheetCtx.Provider value={setK}>
      {children}
      <Modal visible={!!k} transparent animationType="slide" onRequestClose={() => setK(null)}>
        <Pressable accessibilityLabel="Close" style={{ flex: 1 }} onPress={() => setK(null)} />
        <View accessibilityViewIsModal style={{ backgroundColor: C.ink, paddingHorizontal: PAD + 4, paddingTop: 22, paddingBottom: ins.bottom + 22, maxHeight: "78%", alignSelf: "center", width: "100%", maxWidth: 560 }}>
          <ScrollView>
            <T w="b" size={26} c={C.paper}>{t.title}</T>
            <T size={17} c={C.paper} lh={26} style={{ marginTop: 10 }}>{t.what}</T>
            {!!t.how && <T size={15} c="#DDD3C3" lh={23} style={{ marginTop: 12 }}>{t.how}</T>}
            {!!t.limit && <T size={15} c="#DDD3C3" lh={23} style={{ marginTop: 12 }}><T w="b" size={15} c={C.paper}>Where it falls short. </T>{t.limit}</T>}
          </ScrollView>
          <Btn onPress={() => setK(null)} fill={C.paper} ghost style={{ marginTop: 18 }}>Close</Btn>
        </View>
      </Modal>
    </SheetCtx.Provider>
  );
}

/** Small line of recent values with the last one marked. */
export const Spark = React.memo(function Spark({ vals, w = 74, h = 24, color = C.ink, lo, hi, flip }: { vals: (number | null)[]; w?: number; h?: number; color?: string; lo?: number; hi?: number; flip?: boolean }) {
  const d = useMemo(() => {
    const v = vals.filter((x): x is number => x != null); if (v.length < 2) return null;
    const a = lo ?? Math.min(...v), b = hi ?? Math.max(...v), y = (x: number) => { const f = (x - a) / (b - a || 1); return 3 + (h - 6) * (flip ? f : 1 - f); };
    const pts = v.map((x, i) => [2 + ((w - 8) * i) / (v.length - 1), y(x)]);
    return { p: "M" + pts.map((q) => q.map((n) => n.toFixed(1)).join(",")).join("L"), end: pts[pts.length - 1] };
  }, [vals, w, h, lo, hi, flip]);
  if (!d) return <View style={{ width: w, height: h }} />;
  return <Svg width={w} height={h}><Path d={d.p} stroke={color} strokeWidth={1.8} fill="none" strokeLinejoin="round" /><Path d={`M${d.end[0]},${d.end[1]}h0.01`} stroke={color} strokeWidth={6} strokeLinecap="round" /></Svg>;
});

/** Measures its own width so charts draw at real pixels. */
export function Fit({ children, style }: { children: (w: number) => React.ReactNode; style?: StyleProp<ViewStyle> }) {
  const [w, setW] = useState(0);
  return <View style={style} onLayout={(e) => setW(PixelRatio.roundToNearestPixel(e.nativeEvent.layout.width))}>{w > 0 ? children(w) : null}</View>;
}
export const line = StyleSheet.create({ hair: { borderBottomWidth: 1, borderBottomColor: C.hair }, ink: { borderBottomWidth: 1.5, borderBottomColor: C.ink } });
