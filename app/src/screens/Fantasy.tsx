import React, { useMemo, useState } from "react";
import { ScrollView, View } from "react-native";
import { C, PAD } from "../theme";
import { Btn, Logo, Row, Section, Seg, T, Tap, Term } from "../ui/base";
import { Page } from "../ui/page";
import { playFile, team } from "../lib/data";
import { fmtDay, plural } from "../lib/fmt";
import { cheer, thud } from "../lib/haptics";
import { SIZE, SLOTS, full, houseLineups, matchup, members, points, spent, weekOf, type Night, type P } from "../lib/play";
import { getStore, playedToday, setStore, useStore } from "../lib/store";

const ink = (t: string) => team("nhl", t).ink;
const f1 = (v: number) => v.toFixed(1);
let house: Record<string, number[]> | null = null;
const ours = () => (house ??= houseLineups(playFile().fantasy.nights));

export function Fantasy() {
  const N = playFile().fantasy.nights, st = useStore(), first = N.find((n) => !st.played.includes(n.d)) ?? N[N.length - 1];
  const [d, setD] = useState(first?.d), n = N.find((x) => x.d === d);
  if (!n) return <Page title="Fine Print Fantasy"><T style={{ padding: PAD }}>No nights on file yet.</T></Page>;
  const done = st.played.includes(n.d), after = N.find((x) => x.d > n.d && !st.played.includes(x.d));
  return (
    <Page key={n.d + done} title="Fine Print Fantasy" right={<Term k="fantasy">Scoring</Term>}>
      {done ? <Result n={n} next={after ? () => setD(after.d) : undefined} /> : <Draft n={n} />}
      <Season N={N} d={n.d} onPick={setD} open={first.d} />
      <T size={13} lh={19} c={C.mut} style={{ padding: PAD }}>This practice season uses real NHL nights from {fmtDay(N[0].d, { month: "long", day: "numeric" })} on. Projections use only games played before each night.</T>
    </Page>
  );
}

function Draft({ n }: { n: Night }) {
  const st = useStore(), ids = st.lineups[n.d] ?? [], mine = members(n, ids), gone = useMemo(() => spent(st.lineups, n.d), [n.d]);
  const need = { F: SLOTS.F - mine.filter((p) => p[5] === "F").length, D: SLOTS.D - mine.filter((p) => p[5] === "D").length };
  const [pos, setPos] = useState<"F" | "D">("F"), [tm, setTm] = useState<string | null>(null), [more, setMore] = useState(20);
  const list = useMemo(() => n.p.filter((p) => p[5] === pos && (!tm || p[2] === tm)), [n, pos, tm]);
  const save = (x: number[]) => setStore({ lineups: { ...getStore().lineups, [n.d]: x } });
  const flip = (p: P) => { thud(); if (ids.includes(p[0])) return save(ids.filter((i) => i !== p[0])); if (!need[p[5]]) return; save([...ids, p[0]]); if (p[5] === "F" && need.F === 1 && need.D) { setPos("D"); setMore(20); } };
  const slot = (p: P | undefined, i: number, l: string) => (
    <Tap key={i} disabled={!p} label={p ? `Remove ${p[1]}` : `Empty ${l} spot`} onPress={() => p && flip(p)} style={{ flexGrow: 1, flexBasis: "30%", minHeight: 74, padding: 8, backgroundColor: p ? ink(p[2]) : C.panel, justifyContent: "space-between" }}>
      <T size={13} c={p ? C.paper : C.mut}>{p ? team("nhl", p[2]).n : l}</T><T w="b" size={15} c={p ? C.paper : C.mut} numberOfLines={2}>{p ? p[1] : "Open"}</T>
    </Tap>);
  const F = mine.filter((p) => p[5] === "F"), D = mine.filter((p) => p[5] === "D");
  return (
    <View>
      <View style={{ paddingHorizontal: PAD }}>
        <T w="b" size={26}>{fmtDay(n.d, { weekday: "long", month: "long", day: "numeric" })}</T>
        <T size={16} lh={23} style={{ marginTop: 4, marginBottom: 12 }}>Four forwards, two defensemen. Use a player and he's gone until Monday. Our picker takes the best projections and ignores who they're playing, so check the matchup.</T>
        <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>{[0, 1, 2, 3].map((i) => slot(F[i], i, "Forward"))}{[0, 1].map((i) => slot(D[i], 4 + i, "Defense"))}</View>
        <Btn style={{ marginTop: 12 }} disabled={!full(n, ids)} onPress={() => { setStore({ played: [...getStore().played, n.d] }); playedToday(); points(n, ids) > points(n, ours()[n.d]) ? cheer() : thud(); }}>{full(n, ids) ? "Play the night" : `Pick ${SIZE - mine.length} more`}</Btn>
      </View>
      <View style={{ paddingHorizontal: PAD, marginTop: 12 }}>
        <Seg opts={[["F", need.F ? `Forwards, ${need.F} open` : "Forwards, full"], ["D", need.D ? `Defense, ${need.D} open` : "Defense, full"]]} value={pos} onChange={(v) => { setPos(v); setMore(20); }} />
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8, paddingVertical: 8 }}>
          {n.g.map(([a, h]) => <Row key={a + h} gap={0} style={{ backgroundColor: C.panel }}>{[a, h].map((t) => { const on = tm === t; return <Tap key={t} on={on} label={`Only ${team("nhl", t).n}`} onPress={() => { setTm(on ? null : t); setMore(20); }} style={{ minHeight: 44, paddingHorizontal: 9, flexDirection: "row", alignItems: "center", gap: 5, backgroundColor: on ? ink(t) : undefined }}><Logo sport="nhl" team={t} size={24} on={on ? C.paper : undefined} /><T size={14} w="b" c={on ? C.paper : ink(t)}>{t}</T></Tap>; })}</Row>)}
        </ScrollView>
        <Row style={{ borderBottomWidth: 1.5, borderBottomColor: C.ink, paddingVertical: 6 }}><T size={13} style={{ flex: 1 }} c={C.mut}>{tm ? team("nhl", tm).n : "Everyone playing tonight"}</T><T size={13} c={C.mut}>Projected</T></Row>
        {list.slice(0, more).map((p) => { const on = ids.includes(p[0]), used = gone.get(p[0]), shut = !!used || (!on && !need[pos]); return (
          <Tap key={p[0]} on={on} disabled={shut} label={`${on ? "Remove" : "Add"} ${p[1]}, projected ${f1(p[6])}`} onPress={() => flip(p)} style={{ opacity: used ? 0.5 : 1, backgroundColor: on ? C.panel : undefined }}>
            <Row style={{ minHeight: 54, borderBottomWidth: 1, borderBottomColor: C.hair }}><Logo sport="nhl" team={p[2]} size={28} /><View style={{ flex: 1 }}><T w="b" size={17} c={ink(p[2])}>{p[1]}</T><T size={13} c={C.mut}>{used ? `Used ${fmtDay(used, { weekday: "long" })}` : `${p[4] ? "Home to" : "At"} the ${team("nhl", p[3]).n}${matchup(n, p[3]) && `, ${matchup(n, p[3])}`}`}</T></View><T w="b" size={19}>{f1(p[6])}</T><T w="b" size={20} c={on ? C.red : C.ink} style={{ width: 26 }} center>{used ? "" : on ? "\u2212" : need[pos] ? "+" : ""}</T></Row>
          </Tap>); })}
        {list.length > more && <Btn ghost style={{ marginTop: 14 }} onPress={() => setMore(more + 30)}>More players</Btn>}
      </View>
    </View>
  );
}

function Result({ n, next }: { n: Night; next?: () => void }) {
  const st = useStore(), ids = st.lineups[n.d] ?? [], hs = ours()[n.d], me = points(n, ids), us = points(n, hs), won = me > us;
  const best = [...members(n, ids)].sort((a, b) => b[7] - a[7]), robbed = best.find((p) => !p[8] && p[7] >= 4), lucky = best.find((p) => p[8] > 0 && p[7] < 2);
  const col = (title: string, v: number, bg: string) => <View style={{ flex: 1, backgroundColor: bg, padding: PAD }}><T size={16} c={C.paper}>{title}</T><T w="b" size={52} lh={62} c={C.paper}>{f1(v)}</T></View>;
  const row = (p: P) => <Row key={p[0]} style={{ minHeight: 50, borderBottomWidth: 1, borderBottomColor: C.hair }}><Logo sport="nhl" team={p[2]} size={28} /><View style={{ flex: 1 }}><T w="b" size={17} c={ink(p[2])}>{p[1]}</T><T size={13} c={C.mut}>{p[8] ? `Scored ${p[8]}. ` : "No goals. "}Projected {f1(p[6])}</T></View><T w="b" size={21}>{f1(p[7])}</T></Row>;
  return (
    <View accessibilityLiveRegion="polite">
      <View style={{ paddingHorizontal: PAD, paddingBottom: 12 }}><T size={16}>{fmtDay(n.d, { weekday: "long", month: "long", day: "numeric" })}</T><T w="b" size={28}>{won ? `You beat our picker by ${f1(me - us)}` : me === us ? "You matched our picker" : `Our picker wins by ${f1(us - me)}`}</T></View>
      <View style={{ flexDirection: "row" }}>{col("You", me, C.red)}{col("Our picker", us, C.ink)}</View>
      {(robbed || lucky) && <View style={{ backgroundColor: C.panel, padding: PAD }}>
        {robbed && <T size={17} lh={25}><T w="b" size={17} c={ink(robbed[2])}>{robbed[1]}</T> never scored, but his chances were worth {(robbed[7] / 10).toFixed(2)} goals. You still get {f1(robbed[7])}.</T>}
        {lucky && <T size={17} lh={25} style={{ marginTop: robbed ? 8 : 0 }}><T w="b" size={17} c={ink(lucky[2])}>{lucky[1]}</T> scored on chances worth {(lucky[7] / 10).toFixed(2)} goals. That pays {f1(lucky[7])}.</T>}
      </View>}
      {next && <View style={{ padding: PAD, paddingBottom: 0 }}><Btn onPress={next}>Next night</Btn></View>}
      <Section title="Your six">{best.map(row)}</Section>
      <Section title="Our picker's six" sub="The best projections it hadn't used this week. It never looks at the opponent.">{[...members(n, hs)].sort((a, b) => b[7] - a[7]).map(row)}</Section>
      <Section title="Best of the night" sub="Who you could have had.">{[...n.p].sort((a, b) => b[7] - a[7]).slice(0, 5).map(row)}</Section>
    </View>
  );
}

function Season({ N, d, onPick, open }: { N: Night[]; d: string; onPick: (d: string) => void; open: string }) {
  const st = useStore(), weeks = [...new Set(N.map((n) => weekOf(n.d)))], sc = (n: Night) => [points(n, st.lineups[n.d] ?? []), points(n, ours()[n.d])] as const;
  const all = N.filter((n) => st.played.includes(n.d)), w = all.filter((n) => sc(n)[0] > sc(n)[1]).length, tie = all.filter((n) => sc(n)[0] === sc(n)[1]).length;
  const mark = (s: readonly [number, number]) => (s[0] > s[1] ? ["W", C.up, ", won"] : s[0] < s[1] ? ["L", C.down, ", lost"] : ["T", C.ink, ", tied"]);
  return (
    <Section title="Your season" sub={all.length ? `You've won ${w} of ${plural(all.length, "night")}${tie ? ` and tied ${tie}` : ""}.` : "Win the week by outscoring our picker from Monday to Sunday."}>
      {weeks.map((k) => { const x = N.filter((n) => weekOf(n.d) === k), p = x.filter((n) => st.played.includes(n.d)), t = p.reduce((s, n) => [s[0] + sc(n)[0], s[1] + sc(n)[1]], [0, 0]); return (
        <View key={k} style={{ borderBottomWidth: 1, borderBottomColor: C.hair, paddingVertical: 10 }}>
          <Row style={{ justifyContent: "space-between" }}><T w="b" size={16}>Week of {fmtDay(k, { month: "short", day: "numeric" })}</T>{!!p.length && <T size={15}>You {f1(t[0])}, picker {f1(t[1])}</T>}</Row>
          <Row gap={6} style={{ marginTop: 6, flexWrap: "wrap" }}>{x.map((n) => { const did = st.played.includes(n.d), can = did || n.d === open, s = did ? sc(n) : null, on = n.d === d; return <Tap key={n.d} on={on} disabled={!can} label={`${fmtDay(n.d)}${s ? mark(s)[2] : ""}`} onPress={() => onPick(n.d)} style={{ width: 44, minHeight: 48, alignItems: "center", justifyContent: "center", borderWidth: on ? 2 : 1, borderColor: on ? C.ink : C.hair, opacity: can ? 1 : 0.5 }}><T size={13} c={C.mut}>{fmtDay(n.d, { weekday: "short" })}</T><T w="b" size={15} c={s ? mark(s)[1] : C.ink}>{s ? mark(s)[0] : fmtDay(n.d, { day: "numeric" })}</T></Tap>; })}</Row>
        </View>); })}
    </Section>
  );
}
