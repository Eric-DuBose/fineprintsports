import { useNavigation } from "@react-navigation/native";
import React, { useEffect, useMemo, useState } from "react";
import { View } from "react-native";
import { C, PAD, SPORTS, SPORT_NAME, type Sport } from "../theme";
import { Btn, Fit, Logo, Row, Seg, T, Tap, Term } from "../ui/base";
import { Page } from "../ui/page";
import { Scrub } from "../ui/charts";
import { RankRow } from "../ui/bits";
import { core, team } from "../lib/data";
import { fmtDay, pc, sg } from "../lib/fmt";
import { useStore } from "../lib/store";

const H = 50;
type Line = { t: string; sort: number[]; big: string; small: string };
const MODES: Record<Sport, [string, string][]> = { nhl: [["pts", "Points"], ["321", "3-2-1"]], nfl: [["rating", "Power rating"], ["odds", "Playoff odds"]], nba: [["w", "Record"], ["rating", "Power rating"]] };

export function Standings() {
  const st = useStore(), nav = useNavigation(), [sp, setSp] = useState<Sport>("nhl"), [mode, setMode] = useState("pts"), [grp, setGrp] = useState("all"), [play, setPlay] = useState(false);
  const src: Record<string, any[]> = sp === "nhl" ? core.race.nhl : sp === "nfl" ? core.race.nfl : mode === "w" ? core.race.nba : core.nba_rating;
  const teams = Object.keys(core.teams[sp]), odds = sp === "nfl" && mode === "odds", n = odds ? core.nfl_odds.length : src[teams[0]].length, [at, setAt] = useState(n - 1), i = Math.min(n - 1, at);
  useEffect(() => { if (!play) return; const k = setInterval(() => setAt((x) => { if (x >= n - 1) { setPlay(false); return n - 1; } return x + 1; }), Math.max(110, 6000 / n)); return () => clearInterval(k); }, [play, n]);
  const groups = useMemo(() => [...new Set(teams.map((t) => (sp === "nba" ? team(sp, t).c : team(sp, t).g)))].sort(), [sp]);
  const row = (t: string): Line => {
    if (odds) { const o = core.nfl_odds[i].t[t]; return { t, sort: [o.odds.playoffs, o.odds.proj_mean], big: pc(o.odds.playoffs), small: `${o.w}-${o.l}${o.t ? "-" + o.t : ""}, about ${Math.round(o.odds.proj_mean)} wins` }; }
    const r = src[t][i];
    if (sp === "nhl") return mode === "321" ? { t, sort: [r[3], r[2], -r[1]], big: String(r[3]), small: `${r[2]} real points` } : { t, sort: [r[2], -r[1], r[3]], big: String(r[2]), small: `${r[1]} games` };
    if (sp === "nba" && mode === "w") return { t, sort: [r[1] / (r[1] + r[2] || 1), r[1]], big: `${r[1]}-${r[2]}`, small: "" };
    return { t, sort: [r[1]], big: sg(r[1]), small: "" };
  };
  const all = teams.filter((t) => grp === "all" || (sp === "nba" ? team(sp, t).c : team(sp, t).g) === grp).map(row).sort((a, b) => { for (let k = 0; k < a.sort.length; k++) if (a.sort[k] !== b.sort[k]) return b.sort[k] - a.sort[k]; return a.t < b.t ? -1 : 1; });
  const place = Object.fromEntries(all.map((r, k) => [r.t, k])), key = odds ? core.nfl_odds[i].wk : src[teams[0]][i][0], when = sp === "nfl" ? `Week ${key}` : fmtDay(String(key), { month: "short", day: "numeric" });
  const pick = (s: Sport, m = MODES[s][0][0]) => { setSp(s); setMode(m); setGrp("all"); setAt(999); setPlay(false); };
  return (
    <Page title="Standings" right={<Term k={sp === "nhl" ? "p321" : odds ? "odds" : "rank"} />}>
      <View style={{ paddingHorizontal: PAD }}>
        <Seg opts={SPORTS.map((s) => [s, SPORT_NAME[s]])} value={sp} onChange={(s) => pick(s)} />
        <Seg opts={MODES[sp]} value={mode} onChange={(m) => { setMode(m); setAt(999); setPlay(false); }} />
        <Row style={{ marginTop: 14, justifyContent: "space-between" }}><T w="b" size={30}>{when}</T><Btn ghost onPress={() => { if (!play && i >= n - 1) setAt(0); setPlay(!play); }}>{play ? "Pause" : "Play the season"}</Btn></Row>
        <Fit>{(w) => { const f = n > 1 ? i / (n - 1) : 1; return <Scrub w={w} h={48} at={f} step={1 / Math.max(1, n - 1)} label="Day of the season" value={when} onAt={(x) => { setPlay(false); setAt(Math.round(x * (n - 1))); }}><View style={{ flex: 1, justifyContent: "center" }}><View style={{ height: 3, backgroundColor: C.hair }} /><View style={{ position: "absolute", height: 3, width: f * w, backgroundColor: C.ink }} /><View style={{ position: "absolute", left: Math.max(0, Math.min(w - 30, f * w - 15)), width: 30, height: 30, borderRadius: 15, backgroundColor: C.red, borderWidth: 3, borderColor: C.paper }} /></View></Scrub>; }}</Fit>
        <Seg opts={[["all", "League"], ...groups.map((g) => [g, g] as [string, string])]} value={grp} onChange={setGrp} />
        {mode === "rating" && <T size={14} c={C.mut} style={{ paddingVertical: 8 }}>Points better or worse than an average team.</T>}
        <View style={{ height: all.length * H, borderTopWidth: 1.5, borderTopColor: C.ink, overflow: "hidden" }}>
          {/* a fixed order keeps each row's view alive, so only its place moves */}
          {[...all].sort((a, b) => (a.t < b.t ? -1 : 1)).map((r) => <RankRow key={sp + r.t} i={place[r.t]} h={H}><Tap label={`${place[r.t] + 1}, ${team(sp, r.t).n}, ${r.big}`} onPress={() => nav.navigate("Team", { sport: sp, team: r.t })}><Row style={{ height: H, borderBottomWidth: 1, borderBottomColor: C.hair, backgroundColor: st.teams[sp] === r.t ? C.panel : C.paper }}><T size={15} right style={{ width: 24 }}>{place[r.t] + 1}</T><Logo sport={sp} team={r.t} size={30} /><T w="b" size={17} c={team(sp, r.t).ink} style={{ flex: 1 }} numberOfLines={1}>{team(sp, r.t).n}</T>{!!r.small && <T size={13} c={C.mut}>{r.small}</T>}<T w="b" size={20} right style={{ minWidth: 48 }}>{r.big}</T></Row></Tap></RankRow>)}
        </View>
      </View>
    </Page>
  );
}
