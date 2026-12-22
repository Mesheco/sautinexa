import { Trash2 } from "lucide-react";
import { useState } from "react";
import type { TranscriptLine } from "../api";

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
}

/** One line of the transcript. Deleting it takes a second click, because it cannot be undone. */
export function TranscriptRow({ line, onDelete }: Props) {
  const [asking, setAsking] = useState(false);
  const [deleting, setDeleting] = useState(false);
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
        <p lang={line.language} className="flex-1 text-base leading-relaxed wrap-anywhere">
          {line.text}
        </p>
        {!asking && (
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
