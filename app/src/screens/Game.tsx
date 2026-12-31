import React, { useCallback, useMemo, useState } from "react";
import { View } from "react-native";
import { C, PAD } from "../theme";
import { Fit, Row, Section, T, Term } from "../ui/base";
import { KV, Page, Versus } from "../ui/page";
import { Dock, useClock, type Moment, type Timeline } from "../ui/dock";
import { WinChart } from "../ui/charts";
import { gameById, gameFile, type Game } from "../lib/data";
import { fmtDay, pair, pc } from "../lib/fmt";
import { nhlTimeline, NhlPanels } from "./game/nhl";
import { nflTimeline, NflPanels } from "./game/nfl";
import { nbaTimeline, NbaPanels } from "./game/nba";
import type { SP } from "../nav";

export type PanelProps = { G: any; g: Game; t: number; m: Moment; tl: Timeline; seek: (t: number) => void; ink: Record<string, string>; name: (t: string) => string };

export function GameScreen({ route }: SP<"Game">) {
  const { sport, id } = route.params, g = gameById(id), G = gameFile(sport, id);
  if (!g || !G) return <Page title="Game"><T style={{ padding: PAD }}>This game's page isn't in the app yet.</T></Page>;
  return <Loaded key={id} g={g} G={G} />;
}

function Loaded({ g, G }: { g: Game; G: any }) {
  const ink: Record<string, string> = G.ink ?? G.colors;
  const name = useCallback((t: string): string => (typeof G.names[t] === "string" ? G.names[t] : G.names[t]?.name ?? t), [G]);
  const tl: Timeline = useMemo(() => (g.s === "nhl" ? nhlTimeline : g.s === "nfl" ? nflTimeline : nbaTimeline)(G, ink, name), [G]);
  const ck = useClock(tl), m = tl.at(ck.t), win = g.hs! > g.as_! ? g.h : g.a, tie = g.hs === g.as_;
  const story = g.s === "nhl" ? G.story : g.s === "nfl" ? { head: G.kicker, body: G.deck } : null;
  const Panels = g.s === "nhl" ? NhlPanels : g.s === "nfl" ? NflPanels : NbaPanels;
  const sub = (x: number, i: 0 | 1) => (m.clock === "Final" ? (tie ? "tied" : x > 0.5 ? "won" : "lost") : `${pair(m.p)[i]} to win`);
  const p: PanelProps = { G, g, t: ck.t, m, tl, seek: ck.seek, ink, name };
  return (
    <Page title={`${fmtDay(g.d, { month: "short", day: "numeric" })} · Final${g.x ? ` (${g.x})` : ""}`} bar={C.paper} foot={<Dock tl={tl} ck={ck} m={m} a={g.a} h={g.h} ca={ink[g.a]} ch={ink[g.h]} />}
      top={<Versus sport={g.s} g={{ ...g, ink }} left={String(m.as)} right={String(m.hs)} leftSub={sub(1 - m.p, 0)} rightSub={sub(m.p, 1)} note={m.say} />}>
      {story?.head && (
        <View style={{ paddingHorizontal: PAD, paddingTop: 20 }}>
          <T w="b" size={29} accessibilityRole="header">{story.head}</T>
          {!!story.body && <T size={17} lh={26} style={{ marginTop: 8 }}>{story.body}</T>}
        </View>
      )}
      <Section title="How it swung" term="wp" sub="Drag across the chart, or press play below.">
        <Fit>{(w) => <WinChart w={w} t={ck.t} p={m.p} onSeek={ck.seek} pts={tl.pts} end={tl.end} breaks={tl.breaks} ch={ink[g.h]} ca={ink[g.a]} marks={tl.marks} />}</Fit>
        <Row style={{ justifyContent: "space-between", marginTop: 6 }}><T size={14} w="s" c={ink[g.h]}>Up: {name(g.h)}</T><T size={14} w="s" c={ink[g.a]}>Down: {name(g.a)}</T></Row>
      </Section>
      <Panels {...p} />
      {g.pre != null && (
        <Section title="What we said before" term="pre">
          <T size={17} lh={25}>The model had the <T w="b" size={17} c={ink[g.pre >= 0.5 ? g.h : g.a]}>{name(g.pre >= 0.5 ? g.h : g.a)}</T> at {pc(Math.max(g.pre, 1 - g.pre))}. {tie ? "Nobody won." : (g.pre >= 0.5) === (win === g.h) ? `The ${name(win)} won.` : `The ${name(win)} won instead. A ${pc(Math.max(g.pre, 1 - g.pre))} pick misses about ${Math.round(100 * Math.min(g.pre, 1 - g.pre))} times in 100.`}</T>
        </Section>
      )}
      <T size={13} c={C.mut} style={{ paddingHorizontal: PAD, paddingTop: 26 }}>{{ nhl: "Data: NHL.", nfl: "Data: nflverse.", nba: "Data: ESPN." }[g.s]} Models by The Fine Print. Not affiliated with the {{ nhl: "NHL", nfl: "NFL", nba: "NBA" }[g.s]} or its teams.</T>
    </Page>
  );
}
