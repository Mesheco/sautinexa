import { useEffect, useRef, useState } from "react";
import { changeSermon, type Church, readSermon, type SermonChange, type SermonDraft } from "./api";

const SAVE_AFTER_MS = 700;

// Saves happen one after another, and a sermon is read only after the last save, so that an older
// version never comes back over newer words.
let lastSave: Promise<void> = Promise.resolve();

/** One sermon on the Pastor's Desk. It saves itself shortly after each change. */
export function useSermon(church: Church, id: string, onSaved: (sermon: SermonDraft) => void) {
  const [sermon, setSermon] = useState<SermonDraft | null>(null);
  const [problem, setProblem] = useState("");
  const [saved, setSaved] = useState(true);
  const unsaved = useRef<SermonChange | null>(null);
  const saves = useRef(0);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);

  /** Resolves to false when the words could not be saved. */
  async function save(): Promise<boolean> {
    clearTimeout(timer.current);
    lastSave = lastSave.then(async () => {
      const sending = unsaved.current;
      if (!sending) return;
      unsaved.current = null;
      try {
        const kept = await changeSermon(church, id, saves.current, sending);
        saves.current = kept.saves;
        // The backend writes passages in its own way. Everything else stays as it was typed.
        setSermon((shown) => shown && { ...shown, passages: kept.passages });
        onSaved(kept);
        setProblem("");
        setSaved(!unsaved.current);
      } catch (error) {
        unsaved.current = { ...sending, ...(unsaved.current ?? {}) }; // what is newer wins
        setProblem((error as Error).message);
      }
    });
    await lastSave;
    return !unsaved.current;
  }

  useEffect(() => {
    let outdated = false;
    lastSave
      .then(() => readSermon(church, id))
      .then(
        (found) => {
          if (outdated) return;
          saves.current = found.saves;
          setSermon(found);
        },
        (error: Error) => !outdated && setProblem(error.message),
      );
    // Closing the window too early would lose the last words, so the browser asks first.
    const warn = (event: BeforeUnloadEvent) => {
      if (unsaved.current) event.preventDefault();
    };
    window.addEventListener("beforeunload", warn);
    return () => {
      outdated = true;
      window.removeEventListener("beforeunload", warn);
      save();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [church.id, id]);

  function change(part: SermonChange) {
    setSermon((shown) => shown && { ...shown, ...part });
    unsaved.current = { ...unsaved.current, ...part };
    setSaved(false);
    clearTimeout(timer.current);
    timer.current = setTimeout(save, SAVE_AFTER_MS);
  }

  /** Before a sermon is deleted, so that nothing is saved into it again. */
  function forget() {
    clearTimeout(timer.current);
    unsaved.current = null;
  }

  return { sermon, problem, saved, change, save, forget };
}
