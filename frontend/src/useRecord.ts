import { useEffect, useRef, useState } from "react";
import {
  getRecord,
  type RecordDraft,
  saveRecord,
  type SermonRecord,
  type Service,
} from "./api";

const SAVE_AFTER_MS = 700;

// Saves happen one after another, and a record is read only after the last save. Otherwise an
// older version could come back and replace newer words.
let lastSave: Promise<void> = Promise.resolve();

const withoutBlanks = (draft: RecordDraft): RecordDraft => ({
  ...draft,
  key_points: draft.key_points.filter((point) => point.trim()),
});

/** A sermon record that saves itself shortly after each change. */
export function useRecord(service: Service) {
  const [record, setRecord] = useState<SermonRecord | null>(null);
  const [draft, setDraft] = useState<RecordDraft | null>(null);
  const [problem, setProblem] = useState("");
  const [saved, setSaved] = useState(true);
  const unsaved = useRef<RecordDraft | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);

  /** Resolves to false when the words could not be saved. */
  async function save(): Promise<boolean> {
    clearTimeout(timer.current);
    lastSave = lastSave.then(async () => {
      const sending = unsaved.current;
      if (!sending) return;
      unsaved.current = null;
      try {
        setRecord(await saveRecord(service, withoutBlanks(sending)));
        setProblem("");
        setSaved(!unsaved.current);
      } catch (error) {
        unsaved.current ??= sending; // something newer may have been typed meanwhile
        setProblem((error as Error).message);
      }
    });
    await lastSave;
    return !unsaved.current;
  }

  useEffect(() => {
    let outdated = false;
    lastSave
      .then(() => getRecord(service))
      .then(
        (found) => {
          if (outdated) return;
          setRecord(found);
          setDraft({ ...found, key_points: found.key_points.map((point) => point.text) });
        },
        (error: Error) => !outdated && setProblem(error.message),
      );
    return () => {
      outdated = true;
      save(); // leaving the page does not lose the last words
    };
  }, [service]);

  function change(part: Partial<RecordDraft>) {
    if (!draft) return;
    const next = { ...draft, ...part };
    setDraft(next);
    unsaved.current = next;
    setSaved(false);
    clearTimeout(timer.current);
    timer.current = setTimeout(save, SAVE_AFTER_MS);
  }

  return { record, draft, problem, saved, change, save };
}
