import { useNavigation } from "@react-navigation/native";
import React, { useMemo, useRef, useState } from "react";
import { FlatList, View } from "react-native";
import { C, PAD, SPORTS, SPORT_NAME, type Sport } from "../theme";
import { Btn, Logo, Row, Seg, T, Tap } from "../ui/base";
import { Lens, Page } from "../ui/page";
import { GameRow, isFinal, startOf } from "../ui/bits";
import { core, record, team, type Game } from "../lib/data";
import { fmtDay, plural } from "../lib/fmt";
import { streak, todayDone, useStore } from "../lib/store";

export function Today() {
  const [sp, setSp] = useState<"all" | Sport>("all"), st = useStore(), nav = useNavigation(), run = streak(st.days);
  const days = useMemo(() => [...new Set(core.games.filter((g) => (sp === "all" || g.s === sp) && !g.far).map((g) => g.d))].sort(), [sp]);
  const first = days.includes(core.today) ? core.today : days.filter((d) => d <= core.today).pop() ?? days[0];
  const [pick, setPick] = useState<string | null>(null), d = pick && days.includes(pick) ? pick : first;
  const games = useMemo(() => core.games.filter((g) => g.d === d && (sp === "all" || g.s === sp)), [d, sp]), strip = useRef<FlatList<string>>(null);
  const mine = SPORTS.filter((s) => st.teams[s]).map((s) => [s, st.teams[s]!] as const);
  return (
    <Page title="The Fine Print" right={<View style={{ paddingRight: 6 }}><Lens size={30} /></View>}>
      <View style={{ paddingHorizontal: PAD }}><Seg opts={[["all", "All"], ...SPORTS.map((s) => [s, SPORT_NAME[s]] as [Sport, string])]} value={sp} onChange={(v) => { setSp(v); }} /></View>
      <FlatList ref={strip} horizontal data={days} keyExtractor={(x) => x} key={sp} showsHorizontalScrollIndicator={false} getItemLayout={(_, i) => ({ length: 62, offset: 62 * i, index: i })}
        initialScrollIndex={Math.max(0, days.indexOf(d) - 2)} extraData={d} style={{ borderBottomWidth: 1.5, borderBottomColor: C.ink, flexGrow: 0 }}
        renderItem={({ item }) => <Tap on={item === d} label={fmtDay(item)} onPress={() => setPick(item)} style={{ width: 62, height: 62, alignItems: "center", justifyContent: "center", backgroundColor: item === d ? C.ink : undefined }}><T size={13} c={item === d ? C.paper : C.mut}>{fmtDay(item, { weekday: "short" })}</T><T size={16} w="b" c={item === d ? C.paper : C.ink}>{fmtDay(item, { month: "numeric", day: "numeric" })}</T></Tap>} />
      {mine.length ? mine.filter(([s]) => sp === "all" || s === sp).map(([s, t]) => <Mine key={s} s={s} t={t} />) : (
        <View style={{ backgroundColor: C.ink, padding: PAD }}><T w="b" size={22} c={C.paper}>Whose games do you care about?</T><T c={C.paper} size={16} lh={23} style={{ marginVertical: 8 }}>Pick your teams and they lead this page.</T><Btn fill={C.paper} ghost onPress={() => nav.navigate("Follow")}>Pick my teams</Btn></View>)}
      <Tap label="Open Play" onPress={() => nav.navigate("Home", { screen: "Play" })} style={{ backgroundColor: C.red, paddingHorizontal: PAD, paddingVertical: 12 }}>
        <Row><View style={{ flex: 1 }}><T w="b" size={19} c={C.paper}>{todayDone(st.days) ? "You've played today" : "Today's plays are open"}</T><T size={15} lh={21} c={C.paper}>{run ? `${plural(run, "day")} in a row.` : "Draft six skaters or run your own model."}</T></View><T w="b" size={16} c={C.paper} style={{ textDecorationLine: "underline" }}>Play</T></Row>
      </Tap>
      {(sp === "all" ? SPORTS : [sp]).map((s) => { const g = games.filter((x) => x.s === s).sort((a, b) => Number(isFinal(b)) - Number(isFinal(a)) || startOf(a) - startOf(b)); return !g.length ? null : (
        <View key={s} style={{ paddingHorizontal: PAD, marginTop: 24 }}>
          <T w="b" size={22} style={{ borderTopWidth: 3, borderTopColor: C.ink, paddingTop: 9 }} accessibilityRole="header">{SPORT_NAME[s]}</T>
          {g.map((x) => <GameRow key={x.id} g={x} />)}
        </View>); })}
      <T size={13} c={C.mut} style={{ padding: PAD }}>Results in this version run through {SPORTS.map((s) => `${fmtDay(core.through[s], { month: "short", day: "numeric" })} (${SPORT_NAME[s]})`).join(", ")}.</T>
    </Page>
  );
}

function Mine({ s, t }: { s: Sport; t: string }) {
  const nav = useNavigation(), gs = core.games.filter((g) => g.s === s && (g.h === t || g.a === t)).sort((a, b) => startOf(a) - startOf(b));
  const last = gs.filter(isFinal).pop(), next = gs.find((g) => !isFinal(g) && startOf(g) > Date.now()), T0 = team(s, t);
  const say = (g: Game) => { const h = g.h === t, me = h ? g.hs! : g.as_!, op = h ? g.as_! : g.hs!; return `${me > op ? "Beat" : me === op ? "Tied" : "Lost to"} the ${team(s, h ? g.a : g.h).n}, ${Math.max(me, op)}-${Math.min(me, op)}`; };
  return (
    <Tap label={`${T0.n} team page`} onPress={() => nav.navigate("Team", { sport: s, team: t })} style={{ backgroundColor: T0.ink, paddingHorizontal: PAD, paddingVertical: 14 }}>
      <Row gap={14}><View style={{ backgroundColor: C.paper, borderRadius: 32, width: 58, height: 58, alignItems: "center", justifyContent: "center" }}><Logo sport={s} team={t} size={46} /></View>
        <View style={{ flex: 1 }}><T w="b" size={22} c={C.paper}>{T0.n} {record(s, t)}</T>{last && <T c={C.paper} size={15}>{say(last)}</T>}{next && <T c={C.paper} size={15}>Next: {next.h === t ? "home to" : "at"} the {team(s, next.h === t ? next.a : next.h).n}, {fmtDay(next.d)}</T>}</View></Row>
    </Tap>
  );
}
