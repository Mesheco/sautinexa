import { useEffect, useState } from "react";
import { getScreen, screenAddress, type ScreenState } from "./api";

const TRY_AGAIN_MS = 1000;

/**
 * Follows what is on a church's screen. If the connection drops, the last slide stays, so that the
 * congregation does not see an error, and it connects again by itself. Some phones refuse a live
 * connection to a computer that no company vouches for, so over the Wi-Fi it also simply asks.
 */
export function useScreen(churchId: string, view: "operator" | "projector" | "obs") {
  const [state, setState] = useState<ScreenState | null>(null);
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    let stopped = false;
    let socket: WebSocket;
    let timer: ReturnType<typeof setTimeout>;

    function connect() {
      socket = new WebSocket(screenAddress(churchId, view));
      socket.onmessage = ({ data }) => {
        if (stopped) return;
        setState(JSON.parse(data));
        setConnected(true);
      };
      socket.onclose = () => {
        if (stopped) return;
        const again = () => {
          if (!stopped) timer = setTimeout(connect, TRY_AGAIN_MS);
        };
        if (location.protocol !== "https:") {
          setConnected(false);
          again();
          return;
        }
        getScreen(churchId)
          .then(
            (found) => {
              if (stopped) return;
              setState(found);
              setConnected(true);
            },
            () => !stopped && setConnected(false),
          )
          .then(again);
      };
    }

    setState(null);
    setConnected(false);
    connect();
    return () => {
      stopped = true;
      clearTimeout(timer);
      // Closing during the first moment makes the browser report an error, so wait for it.
      if (socket.readyState === WebSocket.CONNECTING) socket.onopen = () => socket.close();
      else socket.close();
    };
  }, [churchId, view]);

  return { state, connected };
}
