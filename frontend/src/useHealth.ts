import { useEffect, useState } from "react";
import { getHealth, type Health } from "./api";

const CHECK_EVERY_MS = 5000;

/** undefined while first checking, null when the backend cannot be reached. */
export function useHealth(): Health | null | undefined {
  const [health, setHealth] = useState<Health | null>();

  useEffect(() => {
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;

    async function check() {
      const result = await getHealth();
      if (stopped) return;
      setHealth(result);
      timer = setTimeout(check, CHECK_EVERY_MS);
    }

    check();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, []);

  return health;
}
