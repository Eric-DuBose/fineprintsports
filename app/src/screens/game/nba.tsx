import React, { useMemo, useState } from "react";
import { View } from "react-native";
import { C } from "../../theme";
import { Fit, Row, Section, Seg, T, Tap } from "../../ui/base";
import { KV, Table } from "../../ui/page";
import { Court, Lines, type Bucket } from "../../ui/charts";
import type { Timeline } from "../../ui/dock";
import type { PanelProps } from "../Game";
import { clock, ord, pc, plural, sg } from "../../lib/fmt";

export function nbaTimeline(G: any, ink: Record<string, string>, name: (t: string) => string): Timeline {
  const end: number = G.end, h = G.home, won = G.score[h] > G.score[G.away] ? h : G.away;
  const breaks = [12, 24, 36]; for (let b = 48; b < end; b += 5) breaks.push(b);
  return {
    end, secs: 28, breaks, pts: G.wp.map((q: number[]) => [q[0], q[1]]), stops: G.moments.map((m: any) => m.el),
    marks: G.moments.map((m: any) => ({ x: m.el, p: m.after, color: ink[m.team] })),
    at(t) {
      if (t >= end - 1e-6) return { p: won === h ? 1 : 0, hs: G.score[h], as: G.score[G.away], clock: "Final", say: `The ${name(won)} win by ${Math.abs(G.score[h] - G.score[G.away])}` };
      let q = G.wp[0]; for (const x of G.wp) { if (x[0] <= t + 1e-6) q = x; else break; }
      const m = G.moments.filter((x: any) => x.el <= t + 1e-6 && t - x.el < 1).pop(), d = q[2] - q[3];
      return { p: q[1], hs: q[2], as: q[3], clock: clock("nba", t, end), say: m ? m.text : t < 0.05 ? "Tip-off" : d === 0 ? `Tied at ${q[2]}` : `${name(d > 0 ? h : G.away)} by ${Math.abs(d)}` };
    },
  };
}

export function NbaPanels({ G, g, t, tl, seek, ink, name }: PanelProps) {
  const { h, a } = g, all: Bucket[] = useMemo(() => G.shots.map((s: any[]) => ({ team: s[0], t: s[1], pts: s[2], made: s[3], xfg: s[4], x: s[5], y: s[6], dist: s[7], fam: s[8] })), [G]);
  const [tm, setTm] = useState<string>(a), [sel, setSel] = useState<{ k: string | null; s: Bucket[] }>({ k: null, s: [] });
  const n = all.filter((s) => s.t <= t + 1e-6).length, now = useMemo(() => all.slice(0, n).filter((s) => s.team === tm), [all, n, tm]);
  const tot = (s: Bucket[]) => ({ p: s.reduce((q, x) => q + (x.made ? x.pts : 0), 0), x: s.reduce((q, x) => q + x.xfg * x.pts, 0), m: s.filter((x) => x.made).length, n: s.length });
  const S = tot(now), B = tot(sel.s);
  const run = useMemo(() => [a, h].flatMap((k) => { let p = 0, x = 0; const P = [[0, 0]], X = [[0, 0]]; all.filter((s) => s.team === k).forEach((s) => { p += s.made ? s.pts : 0; x += s.xfg * s.pts; P.push([s.t, p]); X.push([s.t, x]); }); P.push([tl.end, p]); X.push([tl.end, x]); return [{ pts: P, color: ink[k] }, { pts: X, color: ink[k], dash: true, w: 1.6 }]; }), [all]);
  const top = Math.max(...run.map((r) => r.pts[r.pts.length - 1][1]));
  const on = (k: string) => G.stints.filter((s: any[]) => s[0] === k && s[2] <= t + 1e-6 && s[3] > Math.min(t, tl.end - 0.02) - 1e-6).slice(0, 5).map((s: any[]) => ({ s, b: G.box.find((b: any) => String(b.id) === String(s[1])) }));
  return (
    <>
      <Section title="The turning points" term="wp" sub="Tap one to go there.">
        {[...G.moments].sort((x: any, y: any) => Math.abs(y.d) - Math.abs(x.d)).slice(0, 5).sort((x: any, y: any) => x.el - y.el).map((m: any, i: number) => (
          <Tap key={i} label={m.text} on={Math.abs(m.el - t) < 0.02} onPress={() => seek(m.el)}><Row style={{ minHeight: 56, borderBottomWidth: 1, borderBottomColor: C.hair, paddingVertical: 7 }} gap={10}><T size={14} style={{ width: 62 }}>{clock("nba", m.el, tl.end + 1)}</T><T size={15} lh={21} style={{ flex: 1 }}>{m.text}</T><T w="b" size={18} c={ink[m.team]}>+{Math.max(1, Math.round(Math.abs(m.d) * 100))}</T></Row></Tap>))}
        <T size={13} c={C.mut} style={{ marginTop: 6 }}>Points of win chance, in the color of the team it helped.</T>
      </Section>
      <Section title="On the court" term="xpts" sub="Bigger means more shots. Team color means they paid off more than usual, gray means less.">
        <Seg opts={[[a, name(a)], [h, name(h)]]} value={tm} onChange={(k) => { setTm(k); setSel({ k: null, s: [] }); }} />
        <Fit style={{ marginTop: 8 }}>{(w) => <Court w={w} shots={now} color={ink[tm]} sel={sel.k} onSel={(k, s) => setSel({ k, s })} />}</Fit>
        <T size={17} lh={25} style={{ marginTop: 8, minHeight: 50 }}>{sel.k && B.n ? `${B.m} of ${B.n} from here, ${Math.round(sel.s.reduce((q, x) => q + x.dist, 0) / B.n)} feet out. ${plural(B.p, "point")}, against ${B.x.toFixed(1)} expected.` : `${S.m} of ${S.n} shooting${t < tl.end ? " so far" : ""}: ${S.p} points on shots usually worth ${S.x.toFixed(0)}.`}</T>
      </Section>
      <Section title="Points against expected" term="xpts" sub="Solid: points from shots. Dashed: what those shots usually return.">
        <Fit>{(w) => <Lines w={w} h={180} series={run} lo={0} hi={top} n={tl.end} at={t} onAt={seek} label="Points from shots against expected" />}</Fit>
        <Row style={{ justifyContent: "space-between" }}>{[a, h].map((k) => { const x = tot(all.slice(0, n).filter((s) => s.team === k)); return <T key={k} w="b" size={17} c={ink[k]}>{name(k)} {sg(x.p - x.x, 0)}</T>; })}</Row>
      </Section>
      <Section title={t >= tl.end ? "Who finished it" : `On the floor, ${clock("nba", t, tl.end)}`} sub="These change as you move the clock.">
        <Row gap={18} style={{ alignItems: "flex-start" }}>{[a, h].map((k) => <View key={k} style={{ flex: 1 }}><T w="b" size={17} c={ink[k]}>{name(k)}</T>{on(k).map(({ s, b }: any) => <T key={s[1]} size={15} style={{ paddingVertical: 5 }} numberOfLines={1}>{b?.name ?? "Unlisted"}</T>)}</View>)}</Row>
      </Section>
      <Section title="Where it was won">
        {([["efg", "Shooting"], ["tovr", "Turnovers"], ["orbr", "Offensive rebounds"], ["ftr", "Free throws"]] as const).map(([k, l]) => { const v = G.ff[a][k], hv = G.ff[h][k]; return <KV key={k} l={l} a={sg(v, 0)} b={sg(hv, 0)} ca={ink[a]} cb={ink[h]} sa={pc(G.team[a][k])} sb={pc(G.team[h][k])} />; })}
        <T size={13} c={C.mut} style={{ marginTop: 6 }}>Points of margin each part was worth. Shooting counts threes as one and a half makes.</T>
      </Section>
      <Section title="Every player" term="wpa">
        <Table<any> rows={G.box.filter((b: any) => Number(b.min) > 0)} id={(r) => String(r.id)} sort="wpa" limit={8} cols={[
          { k: "name", label: "Player", left: true, get: (r) => r.name, show: (r) => <View><T w="b" size={15} c={ink[r.team]} numberOfLines={1}>{r.name}</T><T size={13} c={C.mut}>{r.min} min, {r.fg} shooting</T></View> },
          { k: "pts", label: "Pts", w: 34, get: (r) => r.pts }, { k: "reb", label: "Reb", w: 34, get: (r) => r.reb }, { k: "ast", label: "Ast", w: 34, get: (r) => r.ast },
          { k: "wpa", label: "Win", w: 48, get: (r) => r.wpa, show: (r) => <T right w="b">{sg(r.wpa * 100, 0)}%</T> }]} />
      </Section>
      <Section title="How rare was it">
        <T size={17} lh={26}>The winner's lowest point was {pc(G.rarity.low)}, the {ord(G.rarity.n_low)} lowest of {G.rarity.n} winners this season. The win chance moved {G.rarity.swing.toFixed(1)} full games' worth, more than {pc(G.rarity.p_swing)} of games.</T>
      </Section>
    </>
  );
}
