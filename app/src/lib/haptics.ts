import * as H from "expo-haptics";
import { Platform } from "react-native";
const on = Platform.OS !== "web";
export const tick = () => { if (on) H.selectionAsync().catch(() => {}); };
export const thud = () => { if (on) H.impactAsync(H.ImpactFeedbackStyle.Medium).catch(() => {}); };
export const cheer = () => { if (on) H.notificationAsync(H.NotificationFeedbackType.Success).catch(() => {}); };
