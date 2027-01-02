import { Lora_400Regular, Lora_500Medium, Lora_600SemiBold, Lora_700Bold, Lora_700Bold_Italic, useFonts } from "@expo-google-fonts/lora";
import { Inter_500Medium, Inter_600SemiBold, Inter_700Bold, Inter_800ExtraBold } from "@expo-google-fonts/inter";
import { createBottomTabNavigator } from "@react-navigation/bottom-tabs";
import { DefaultTheme, NavigationContainer } from "@react-navigation/native";
import { createNativeStackNavigator } from "@react-navigation/native-stack";
import * as SplashScreen from "expo-splash-screen";
import { StatusBar } from "expo-status-bar";
import React, { useEffect, useState } from "react";
import { GestureHandlerRootView } from "react-native-gesture-handler";
import { SafeAreaProvider, useSafeAreaInsets } from "react-native-safe-area-context";
import Svg, { Path } from "react-native-svg";
import { loadStore } from "./src/lib/store";
import { tick } from "./src/lib/haptics";
import { GameScreen } from "./src/screens/Game";
import { Duel, Lab, Leaders, Machine } from "./src/screens/Lab";
import { Blind, Picks } from "./src/screens/Picks";
import { CardScreen, Cards } from "./src/screens/Cards";
import { Builder } from "./src/screens/Builder";
import { Fantasy } from "./src/screens/Fantasy";
import { Play } from "./src/screens/Play";
import { PlayerScreen } from "./src/screens/Player";
import { PreviewScreen } from "./src/screens/Preview";
import { Standings } from "./src/screens/Standings";
import { Follow, Teams, TeamScreen } from "./src/screens/Team";
import { Today } from "./src/screens/Today";
import { C, F } from "./src/theme";
import { TermSheet } from "./src/ui/base";
import type { Stack } from "./src/nav";

SplashScreen.preventAutoHideAsync().catch(() => {});
const S = createNativeStackNavigator<Stack>(), Tab = createBottomTabNavigator();
const ICON: Record<string, string> = {
  Today: "M3 5h18v15H3zM3 10h18M8 2v5M16 2v5", Standings: "M4 6h2M10 6h10M4 12h2M10 12h7M4 18h2M10 18h4", Lab: "M9 3h6M10 3v6L4.5 19a1.5 1.5 0 0 0 1.4 2h12.2a1.5 1.5 0 0 0 1.4-2L14 9V3M7.5 15h9",
  Play: "M7 4.5v15l12-7.5z", Teams: "M12 3l8 3v6c0 5-3.5 8-8 9.5C7.5 20 4 17 4 12V6z",
};
const tabs = { Today, Standings, Lab, Play, Teams };
function Home() {
  const { bottom } = useSafeAreaInsets();
  return (
    <Tab.Navigator screenListeners={{ tabPress: tick }} screenOptions={({ route }) => ({
      headerShown: false, tabBarActiveTintColor: C.paper, tabBarInactiveTintColor: "#B9AD9B", tabBarStyle: { backgroundColor: C.ink, borderTopWidth: 0, height: 64 + bottom, paddingTop: 5, paddingBottom: bottom + 5 }, tabBarLabelStyle: { fontFamily: F.s, fontSize: 13, lineHeight: 18 }, tabBarLabelPosition: "below-icon",
      tabBarIcon: ({ color }) => <Svg width={24} height={24} viewBox="0 0 24 24"><Path d={ICON[route.name]} stroke={color} strokeWidth={2} fill="none" strokeLinecap="round" strokeLinejoin="round" /></Svg> })}>
      {Object.entries(tabs).map(([n, c]) => <Tab.Screen key={n} name={n} component={c} />)}
    </Tab.Navigator>
  );
}
const theme = { ...DefaultTheme, colors: { ...DefaultTheme.colors, background: C.paper, card: C.paper, text: C.ink, primary: C.red, border: C.hair } };

export default function App() {
  const [fonts, fontError] = useFonts({ Lora_400Regular, Lora_500Medium, Lora_600SemiBold, Lora_700Bold, Lora_700Bold_Italic, Inter_500Medium, Inter_600SemiBold, Inter_700Bold, Inter_800ExtraBold }), [ready, setReady] = useState(false), ok = (fonts || !!fontError) && ready;
  useEffect(() => { loadStore().finally(() => setReady(true)); }, []);
  useEffect(() => { if (ok) SplashScreen.hideAsync().catch(() => {}); }, [ok]);
  if (!ok) return null;
  return (
    <GestureHandlerRootView style={{ flex: 1 }}><SafeAreaProvider><StatusBar style="auto" /><TermSheet>
      <NavigationContainer theme={theme} documentTitle={{ formatter: () => "The Fine Print" }}>
        <S.Navigator screenOptions={{ headerShown: false }}>
          <S.Screen name="Home" component={Home} /><S.Screen name="Game" component={GameScreen} /><S.Screen name="Preview" component={PreviewScreen} />
          <S.Screen name="Team" component={TeamScreen} /><S.Screen name="Player" component={PlayerScreen} /><S.Screen name="Cards" component={Cards} /><S.Screen name="Card" component={CardScreen} /><S.Screen name="Machine" component={Machine} />
          <S.Screen name="Duel" component={Duel} /><S.Screen name="Leaders" component={Leaders} /><S.Screen name="Blind" component={Blind} /><S.Screen name="Follow" component={Follow} />
          <S.Screen name="Fantasy" component={Fantasy} /><S.Screen name="Builder" component={Builder} /><S.Screen name="Picks" component={Picks} />
        </S.Navigator>
      </NavigationContainer>
    </TermSheet></SafeAreaProvider></GestureHandlerRootView>
  );
}
