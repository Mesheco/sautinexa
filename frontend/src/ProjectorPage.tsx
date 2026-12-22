import { useEffect, useState } from "react";
import { Slide } from "./components/Slide";
import { useScreen } from "./useScreen";

/** Fills the window for the congregation, or lies over the video in OBS. It has no controls. */
export function ProjectorPage({ churchId, obs }: { churchId: string; obs: boolean }) {
  const { state, connected } = useScreen(churchId, obs ? "obs" : "projector");
  const [full, setFull] = useState(false);

  useEffect(() => {
    document.title = "SautiNexa projector";
    if (!obs) return;
    document.documentElement.style.colorScheme = "normal";
    document.body.style.background = "transparent";
  }, [obs]);

  // Covers both the button and F11.
  useEffect(() => {
    const query = window.matchMedia("(display-mode: fullscreen)");
    const update = () => setFull(query.matches || document.fullscreenElement !== null);
    update();
    query.addEventListener("change", update);
    document.addEventListener("fullscreenchange", update);
    return () => {
      query.removeEventListener("change", update);
      document.removeEventListener("fullscreenchange", update);
    };
  }, []);

  // Keeps the projector from going to sleep during a long prayer.
  useEffect(() => {
    if (obs) return;
    let lock: WakeLockSentinel | undefined;
    const stayAwake = async () => {
      if (document.visibilityState !== "visible") return;
      lock = await navigator.wakeLock?.request("screen").catch(() => undefined);
    };
    stayAwake();
    document.addEventListener("visibilitychange", stayAwake);
    return () => {
      document.removeEventListener("visibilitychange", stayAwake);
      lock?.release();
    };
  }, [obs]);

  const slide = state && <Slide churchId={churchId} state={state} overVideo={obs} />;
  if (obs) return <div className="h-dvh w-full">{slide}</div>;

  return (
    <div className={`relative h-dvh w-full bg-black ${full ? "cursor-none" : ""}`}>
      {slide}
      {!full && (
        <button
          className="absolute inset-0 flex items-start justify-center p-4"
          onClick={() => document.documentElement.requestFullscreen().catch(() => undefined)}
        >
          <span className="rounded-md bg-gold px-4 py-2 text-base font-semibold text-booth shadow-lg">
            {connected
              ? "Move this window to the projector screen, then click here to fill it"
              : "Waiting for SautiNexa…"}
          </span>
        </button>
      )}
    </div>
  );
}
