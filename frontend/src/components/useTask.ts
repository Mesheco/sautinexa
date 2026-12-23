import { useState } from "react";

/** Runs one action at a time, and keeps what to tell the person about it. */
export function useTask() {
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");

  /** Resolves to false when it did not work. */
  async function run(action: () => Promise<unknown>): Promise<boolean> {
    setBusy(true);
    setProblem("");
    try {
      await action();
      return true;
    } catch (error) {
      setProblem((error as Error).message);
      return false;
    } finally {
      setBusy(false);
    }
  }

  return { busy, problem, run };
}
