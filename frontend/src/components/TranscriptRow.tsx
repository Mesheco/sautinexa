import { Pencil, Trash2 } from "lucide-react";
import { type FormEvent, useState } from "react";
import type { TranscriptLine } from "../api";
import { useTask } from "./useTask";

const LANGUAGES = { en: "English", sw: "Kiswahili" };
const UNSURE_BELOW = 0.8;

const formatClock = new Intl.DateTimeFormat(undefined, {
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
});

interface Props {
  line: TranscriptLine;
  onDelete: (line: TranscriptLine) => Promise<void>;
  onCorrect: (line: TranscriptLine, text: string) => Promise<void>;
}

/** One line of the transcript, which a person can correct. Deleting it takes a second click, because it cannot be undone. */
export function TranscriptRow({ line, onDelete, onCorrect }: Props) {
  const [asking, setAsking] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [editing, setEditing] = useState(false);
  const saving = useTask();
  const [problem, setProblem] = useState("");
  const unsure = line.language_confidence !== null && line.language_confidence < UNSURE_BELOW;
  const name = LANGUAGES[line.language];

  async function remove() {
    setDeleting(true);
    try {
      await onDelete(line);
    } catch (error) {
      setProblem((error as Error).message);
      setDeleting(false);
    }
  }

  async function correct(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = String(new FormData(event.currentTarget).get("text")).trim();
    if (text === line.text || (await saving.run(() => onCorrect(line, text)))) setEditing(false);
  }

  return (
    <li className="group">
      <div className="flex gap-3">
        <time dateTime={line.spoken_at} className="shrink-0 pt-1 text-xs text-muted tabular-nums">
          {formatClock.format(new Date(line.spoken_at))}
        </time>
        <abbr
          title={unsure ? `Probably ${name}, but not certain` : name}
          className={`w-7 shrink-0 pt-1 text-xs no-underline ${unsure ? "text-gold" : "text-muted"}`}
        >
          {line.language.toUpperCase()}
          {unsure && "?"}
        </abbr>
        {editing ? (
          <form className="flex-1" onSubmit={correct}>
            <textarea
              className="field text-base leading-relaxed"
              name="text"
              aria-label="The right words"
              lang={line.language}
              defaultValue={line.text}
              rows={Math.min(8, Math.ceil(line.text.length / 50) + 1)}
              maxLength={2000}
              required
              autoFocus
              onKeyDown={(event) => {
                if (event.key === "Escape") setEditing(false);
                if (event.key !== "Enter" || event.shiftKey) return;
                event.preventDefault();
                event.currentTarget.form?.requestSubmit();
              }}
            />
            {saving.problem && (
              <p role="alert" className="mt-1 text-alert">
                {saving.problem}
              </p>
            )}
            <div className="mt-1 flex justify-end gap-2">
              <button
                type="button"
                className="button-quiet py-1"
                disabled={saving.busy}
                onClick={() => setEditing(false)}
              >
                Cancel
              </button>
              <button className="button-primary py-1" disabled={saving.busy}>
                Save
              </button>
            </div>
          </form>
        ) : (
          <div className="flex-1">
            <p lang={line.language} className="text-base leading-relaxed wrap-anywhere">
              {line.text}
            </p>
            {line.sheng.length > 0 && (
              <p className="text-xs text-muted">
                Sheng:{" "}
                {line.sheng.map(({ word, sw, en }) => `${word} = ${sw} (${en})`).join("; ")}
              </p>
            )}
            {line.heard && (
              <span title={`SautiNexa heard: ${line.heard}`} className="text-xs text-muted">
                Corrected
              </span>
            )}
          </div>
        )}
        {!asking && !editing && (
          <button
            aria-label={`Correct line: ${line.text}`}
            title="Correct the words"
            className="self-start rounded p-1.5 text-muted opacity-60 group-hover:opacity-100 hover:bg-raised hover:text-ink focus-visible:opacity-100"
            onClick={() => setEditing(true)}
          >
            <Pencil size={15} aria-hidden />
          </button>
        )}
        {!asking && !editing && (
          <button
            aria-label={`Delete line: ${line.text}`}
            title="Delete this line"
            className="self-start rounded p-1.5 text-muted opacity-60 group-hover:opacity-100 hover:bg-raised hover:text-alert focus-visible:opacity-100"
            onClick={() => setAsking(true)}
          >
            <Trash2 size={15} aria-hidden />
          </button>
        )}
      </div>
      {asking && (
        <div className="mt-1 flex flex-wrap items-center justify-end gap-2">
          <span role="status" className="text-muted">
            {problem || "Delete this line? This cannot be undone."}
          </span>
          <button className="button-quiet py-1" disabled={deleting} onClick={() => setAsking(false)}>
            Keep
          </button>
          <button className="button-stop py-1" disabled={deleting} autoFocus onClick={remove}>
            Delete
          </button>
        </div>
      )}
    </li>
  );
}
