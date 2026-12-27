import React, { useMemo, useState } from "react";
import { TextInput, View } from "react-native";
import { C, F, PAD } from "../theme";
import { Btn, Logo, Row, Section, T, Tap, Term } from "../ui/base";
import { Page } from "../ui/page";
import { playFile, team } from "../lib/data";
import { fmtDay, pc, pc1, plural } from "../lib/fmt";
import { cheer, thud } from "../lib/haptics";
import { bestWeights, calibrate, chance, grade, lean, verdict, type Grade } from "../lib/play";
import { playedToday, setStore, useStore } from "../lib/store";

const M = () => playFile().model;
let practice: number[][] | null = null, season: number[][] | null = null;
const book = () => (practice ??= M().practice.flatMap((s) => M().seasons[s]));
const now = () => (season ??= M().now.map((r) => [r[4] > r[3] ? 1 : 0, r[5], ...r.slice(6)]));
const vec = (w: Record<string, number>) => M().stats.map((s) => w[s.k] ?? 0);
const span = (s: string) => `${s.slice(0, 4)}-${s.slice(6)}`;

/** The last night on file: how many winners each model had. */
export function morning(w: Record<string, number>) {
  const R = M().now; if (!R.length) return null;
  const v = vec(w), f = calibrate(book(), v), d = R[R.length - 1][0], X = R.filter((r) => r[0] === d), p = (r: any[]) => chance(f.a + f.b * lean(r.slice(6), v));
  return { d, n: X.length, me: X.filter((r) => p(r) >= 0.5 === r[4] > r[3]).length, us: X.filter((r) => r[5] >= 500 === r[4] > r[3]).length };
}

/** Games ahead, first day only, where the reader's model and ours pick different winners. */
export function splits(w: Record<string, number>) {
  const R = M().next, v = vec(w), f = calibrate(book(), v), d = R[0]?.[0] as string | undefined;
  return { d, x: R.filter((r) => r[0] === d && chance(f.a + f.b * lean(r.slice(4), v)) >= 0.5 !== r[3] >= 500) };
}

export function Builder() {
  const st = useStore(), m = M(), [w, setW] = useState<Record<string, number>>(st.model?.w ?? {}), [name, setName] = useState(st.model?.name ?? "");
  const v = useMemo(() => vec(w), [w]), any = v.some((x) => x > 0), key = v.join();
  const fit = useMemo(() => (m.stats.length ? calibrate(book(), v) : { a: 0, b: 0 }), [key]), pr = useMemo(() => (m.stats.length ? grade(book(), v, fit) : null), [key]);
  const saved = st.model && vec(st.model.w).join() === key && st.model.name === (name.trim() || "My model"), sat = st.model?.sat === key;
  const set = (k: string, x: number) => { thud(); setW({ ...w, [k]: x }); };
  if (!pr) return <Page title="Build Your Own Model"><T style={{ padding: PAD }}>No seasons on file yet.</T></Page>;
  const save = (more = {}) => { setStore({ model: { exams: 0, sat: undefined, ...st.model, name: name.trim() || "My model", w, ...more } }); playedToday(); };
  return (
    <Page title="Build Your Own Model" right={<Term k="builder">Notes</Term>}>
      <View style={{ paddingHorizontal: PAD }}>
        <T size={17} lh={25}>What wins hockey games? Give each stat a number from 0 to 5. Your phone replays three seasons with your answer.</T>
        <TextInput value={name} onChangeText={setName} maxLength={24} placeholder="Name your model" placeholderTextColor={C.mut} accessibilityLabel="Model name" style={{ marginTop: 12, minHeight: 48, borderBottomWidth: 2, borderBottomColor: C.ink, fontFamily: F.b, fontSize: 22, color: C.ink, paddingVertical: 6 }} />
      </View>
      <View style={{ backgroundColor: C.navy, padding: PAD, marginTop: 16 }} accessibilityLiveRegion="polite">
        <T size={15} c={C.paper}>Practice, {span(m.practice[0])} to {span(m.practice[m.practice.length - 1])}</T>
        <Row gap={30} style={{ marginTop: 4, alignItems: "flex-start" }}><View><T size={15} c={C.paper}>Yours</T><T w="b" size={42} lh={50} c={C.paper}>{pc1(pr.right)}</T></View><View><T size={15} c={C.paper}>Ours</T><T w="b" size={42} lh={50} c={C.paper}>{pc1(pr.houseRight)}</T></View></Row>
        <T size={15} lh={22} c={C.paper}>{any ? `Winners picked in ${plural(pr.n, "game")}. Practice is open book, so the exam is what counts.` : "With every stat at 0, you're picking the home team each time."}</T>
      </View>
      <View style={{ paddingHorizontal: PAD }}>
        {m.stats.map((s) => { const x = w[s.k] ?? 0; return (
          <View key={s.k} style={{ borderBottomWidth: 1, borderBottomColor: C.hair, paddingVertical: 12 }}>
            <Row style={{ justifyContent: "space-between" }}><T w="b" size={18}>{s.n}</T>{x % 1 !== 0 && <T w="b" size={15} c={C.red}>{x.toFixed(1)}</T>}</Row><T size={14} lh={20} c={C.mut}>{s.w}</T>
            <Row gap={4} style={{ marginTop: 6 }}>{[0, 1, 2, 3, 4, 5].map((k) => { const on = Math.round(x) === k; return <Tap key={k} on={on} label={`${s.n}: ${k}`} onPress={() => set(s.k, k)} style={{ flex: 1, minHeight: 44, alignItems: "center", justifyContent: "center", backgroundColor: on ? C.ink : C.panel }}><T w="b" size={17} c={on ? C.paper : C.ink}>{k}</T></Tap>; })}</Row>
          </View>); })}
        <Row style={{ marginTop: 14 }}><Btn ghost style={{ flex: 1 }} onPress={() => { const b = bestWeights(book(), v.map((x) => (any ? x > 0 : true))); cheer(); setW(Object.fromEntries(m.stats.map((s, i) => [s.k, b[i]]))); }}>{any ? "Tune my stats" : "Let the data choose"}</Btn>{any && <Btn ghost style={{ flex: 1 }} onPress={() => setW({})}>Start over</Btn>}</Row>
        <T size={14} lh={20} c={C.mut} style={{ marginTop: 8 }}>{any ? "Tuning keeps the stats you picked and finds the numbers that fit the practice games best." : "This tries all ten stats and drops the ones that don't help."}</T>
        <Btn style={{ marginTop: 14 }} disabled={!any || !!saved} onPress={() => { save(); cheer(); }}>{saved ? "Saved" : st.model ? "Save changes" : "Save my model"}</Btn>
      </View>
      {any && <Section title="The exam" sub={`${span(m.exam)}, a season your model has never seen.`}>
        {sat ? <Exam g={grade(m.seasons[m.exam], v, fit)} tries={st.model!.exams} /> : <><T size={16} lh={24}>Set your numbers first. Each retake makes a pass easier to get by luck, so we keep count.</T><Btn style={{ marginTop: 12 }} fill={C.red} onPress={() => { const g = grade(m.seasons[m.exam], v, fit); save({ exams: (st.model?.exams ?? 0) + 1, sat: key }); g.gap > 0 ? cheer() : thud(); }}>{st.model?.exams ? `Take it again (${st.model.exams} so far)` : "Take the exam"}</Btn></>}
      </Section>}
      {any && <Season v={v} fit={fit} />}
    </Page>
  );
}

function Pairs({ g }: { g: Grade }) {
  const r = (l: string, a: string, b: string, good: boolean) => <Row key={l} style={{ minHeight: 52, borderBottomWidth: 1, borderBottomColor: C.hair }}><T size={15} style={{ flex: 1.3 }}>{l}</T><T w="b" size={20} c={good ? C.up : C.ink} style={{ flex: 1 }} right>{a}</T><T w="b" size={20} style={{ flex: 1 }} right>{b}</T></Row>;
  return <View><Row><View style={{ flex: 1.3 }} /><T size={14} c={C.mut} style={{ flex: 1 }} right>Yours</T><T size={14} c={C.mut} style={{ flex: 1 }} right>Ours</T></Row>{r("Winners picked", pc1(g.right), pc1(g.houseRight), g.right > g.houseRight)}{r("Average miss, lower is better", g.miss.toFixed(4), g.houseMiss.toFixed(4), g.gap > 0)}</View>;
}
const say = (g: Grade) => ({ ahead: "You beat our model.", behind: "Our model was better.", close: g.gap > 0 ? "You're ahead, by too little to call." : "You're behind, by too little to call." })[verdict(g)];
function Exam({ g, tries }: { g: Grade; tries: number }) {
  return <View accessibilityLiveRegion="polite"><T w="b" size={24} c={verdict(g) === "ahead" ? C.up : verdict(g) === "behind" ? C.down : C.ink} style={{ marginBottom: 8 }}>{say(g)}</T><Pairs g={g} /><T size={14} lh={20} c={C.mut} style={{ marginTop: 8 }}>{plural(g.n, "game")}. Exam taken {tries === 1 ? "once" : `${tries} times`}.</T></View>;
}

function Season({ v, fit }: { v: number[]; fit: { a: number; b: number } }) {
  const m = M(), key = v.join(), g = useMemo(() => grade(now(), v, fit), [key]), p = (z: number[]) => chance(fit.a + fit.b * lean(z, v));
  const days = [...new Set(m.now.map((r) => r[0] as string))].slice(-7).reverse(), nd = [...new Set(m.next.map((r) => r[0] as string))], [d, setD] = useState(nd[0]);
  return (
    <>
      <Section title="This season" sub={`${plural(g.n, "game")} through ${fmtDay(m.now[m.now.length - 1][0], { month: "long", day: "numeric" })}.`}>
        <T w="b" size={20} style={{ marginBottom: 6 }}>{say(g)}</T><Pairs g={g} />
        {days.map((x) => { const R = m.now.filter((r) => r[0] === x), me = R.filter((r) => p(r.slice(6)) >= 0.5 === r[4] > r[3]).length, us = R.filter((r) => r[5] >= 500 === r[4] > r[3]).length; return <Row key={x} style={{ minHeight: 44, borderBottomWidth: 1, borderBottomColor: C.hair }}><T size={15} style={{ flex: 1.3 }}>{fmtDay(x)}</T><T w="b" size={16} c={me > us ? C.up : C.ink} right style={{ flex: 1 }}>{me} of {R.length}</T><T w="b" size={16} right style={{ flex: 1 }}>{us} of {R.length}</T></Row>; })}
      </Section>
      {!!nd.length && <Section title="What your model likes next">
        <Row gap={6} style={{ marginBottom: 6 }}>{nd.map((x) => <Tap key={x} on={x === d} label={fmtDay(x)} onPress={() => setD(x)} style={{ flex: 1, minHeight: 44, alignItems: "center", justifyContent: "center", backgroundColor: x === d ? C.ink : C.panel }}><T w="b" size={15} c={x === d ? C.paper : C.ink}>{fmtDay(x)}</T></Tap>)}</Row>
        {m.next.filter((r) => r[0] === d).map((r) => { const q = p(r.slice(4)), h = r[3] / 1000, t = q >= 0.5 ? r[2] : r[1], split = q >= 0.5 !== h >= 0.5; return (
          <Row key={r[1] + r[2]} style={{ minHeight: 62, borderBottomWidth: 1, borderBottomColor: C.hair }}><Logo sport="nhl" team={t} size={32} /><View style={{ flex: 1 }}><T w="b" size={17} c={team("nhl", t).ink}>{team("nhl", t).n} {pc(Math.max(q, 1 - q))}</T><T size={13} c={C.mut}>{team("nhl", r[1]).n} at {team("nhl", r[2]).n}</T></View><T size={14} right c={split ? C.red : C.mut} w={split ? "b" : "r"} style={{ maxWidth: 130 }}>{split ? `We like the ${team("nhl", h >= 0.5 ? r[2] : r[1]).n}` : `Ours: ${pc(q >= 0.5 ? h : 1 - h)}`}</T></Row>); })}
        <T size={13} lh={19} c={C.mut} style={{ marginTop: 8 }}>Goalies and lineups for these games are projected.</T>
      </Section>}
    </>
  );
}
