import { projectorAddress } from "./api";

interface Place {
  availLeft: number;
  availTop: number;
  availWidth: number;
  availHeight: number;
}

// Chrome and Edge can say where the other screens are. TypeScript does not know this yet.
type WithScreens = Window & {
  getScreenDetails?: () => Promise<{ screens: Place[]; currentScreen: Place }>;
};

/** False when the browser says that there is only one screen. */
export const hasSecondScreen = () =>
  (window.screen as Screen & { isExtended?: boolean }).isExtended !== false;

/** Opens the projector window, on the other screen if there is one. */
export async function openProjector(churchId: string): Promise<void> {
  const opened = window.open(
    projectorAddress(churchId, "projector"),
    "sautinexa-projector",
    "popup,width=960,height=540",
  );
  if (!opened)
    throw new Error(
      "The browser blocked the projector window. Allow pop-ups for this page, in the address bar, and try again.",
    );
  opened.focus();
  const { getScreenDetails } = window as WithScreens;
  if (!getScreenDetails || !hasSecondScreen()) return;
  try {
    const { screens, currentScreen } = await getScreenDetails.call(window);
    const other = screens.find((place) => place !== currentScreen);
    if (!other) return;
    opened.moveTo(other.availLeft, other.availTop);
    opened.resizeTo(other.availWidth, other.availHeight);
  } catch {
    // Permission was refused, so the operator drags the window there. The window says how.
  }
}
