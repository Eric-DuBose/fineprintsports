import { useNavigation } from "@react-navigation/native";
import React, { useMemo } from "react";
import { View } from "react-native";
import { C, PAD } from "../theme";
import { Row, T, Tap } from "../ui/base";
import { Page } from "../ui/page";
import { startOf, isFinal } from "../ui/bits";
import { core, playFile } from "../lib/data";
import { fmtDay, plural } from "../lib/fmt";
import { streak, todayDone, useStore } from "../lib/store";
import { morning, splits } from "./Builder";

/** The daily page: what there is to play, and what happened since you last looked. */
export function Play() {
  const nav = useNavigation(), st = useStore(), N = playFile().fantasy.nights, run = streak(st.days);
  const night = N.find((n) => !st.played.includes(n.d)), rep = useMemo(() => (st.model ? morning(st.model.w) : null), [st.model]), split = useMemo(() => (st.model ? splits(st.model.w) : null), [st.model]);
  const open = useMemo(() => core.games.filter((g) => g.pre != null && !g.far && !isFinal(g) && startOf(g) > Date.now()), []), left = open.filter((g) => !st.picks[g.id]).length;
  const door = (title: string, body: string, act: string, bg: string, go: () => void) => (
    <Tap label={`${title}. ${act}`} onPress={go} style={{ backgroundColor: bg, padding: PAD, paddingVertical: 22 }}>
      <T w="b" size={27} c={C.paper}>{title}</T><T size={17} lh={25} c={C.paper} style={{ marginTop: 6 }}>{body}</T>
      <T w="b" size={16} c={C.paper} style={{ marginTop: 10, textDecorationLine: "underline" }}>{act}</T>
    </Tap>);
  return (
    <Page title="Play">
      <Row gap={14} style={{ paddingHorizontal: PAD, paddingVertical: 14 }}>
        <T w="b" size={52} lh={60}>{run}</T>
        <View style={{ flex: 1 }}><T w="b" size={19}>{run === 1 ? "day in a row" : "days in a row"}</T><T size={15} lh={21} c={C.mut}>{todayDone(st.days) ? "Today counts. Come back tomorrow to add another." : run ? "Play any game on this page today to keep it going." : "Play any game on this page to start a streak."}</T></View>
      </Row>
      {door("Fine Print Fantasy", night ? "Pick six NHL skaters. They score on the chances they got, so a robbed player still pays." : "You've played every night on file.", night ? `Pick for ${fmtDay(night.d)}` : "Look back at your nights", C.red, () => nav.navigate("Fantasy"))}
      {door(st.model ? st.model.name : "Build Your Own Model", rep ? `${fmtDay(rep.d)}: yours called ${rep.me} of ${rep.n}, ours called ${rep.us}.${split?.d ? ` It splits with ours on ${plural(split.x.length, "game")} for ${fmtDay(split.d, { weekday: "long" })}.` : ""}` : "Choose the stats you trust, test them on past seasons, then run them against ours every night.", st.model ? "See its next picks" : "Start building", C.navy, () => nav.navigate("Builder"))}
      {door("You against the model", left ? `${plural(left, "game")} still open. Slide to how sure you are.` : "Set your own win chances, game by game.", "Make picks", C.ink, () => nav.navigate("Picks"))}
      {door("Blind calls", "Old games with the score hidden. Beat the model to it.", "Call one", "#3E5B41", () => nav.navigate("Blind"))}
      <T size={13} lh={19} c={C.mut} style={{ padding: PAD }}>Everything you do here stays on this phone.</T>
    </Page>
  );
}
