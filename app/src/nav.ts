import type { NativeStackScreenProps } from "@react-navigation/native-stack";
import type { Sport } from "./theme";
export type Stack = {
  Home: { screen: "Play" } | undefined; Game: { sport: Sport; id: string }; Preview: { sport: "nhl" | "nfl"; id: string };
  Team: { sport: Sport; team: string }; Player: { id: string }; Cards: undefined; Card: { id: string; vs?: string }; Machine: { team?: string } | undefined; Duel: { sport?: Sport; a?: string; b?: string } | undefined; Leaders: { sport?: Sport } | undefined; Blind: undefined; Follow: undefined;
  Fantasy: undefined; Builder: undefined; Picks: undefined;
};
export type SP<K extends keyof Stack> = NativeStackScreenProps<Stack, K>;
declare global { namespace ReactNavigation { interface RootParamList extends Stack {} } }
