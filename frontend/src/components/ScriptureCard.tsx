import { Check, Pencil, Undo2, X } from "lucide-react";
import { type FormEvent, useState } from "react";
import type { Decision, Detection } from "../api";

const FOUND_BY = { reference: "Heard", quotation: "Quoted", operator: "Typed" };

interface Props {
  detection: Detection;
  onDecide: (status: Decision) => Promise<void>;
  onCorrect: (passage: string) => Promise<void>;
}

/** One passage, with its exact text. A decision can always be undone. */
export function ScriptureCard({ detection, onDecide, onCorrect }: Props) {
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const { label, verses, status, certain } = detection;

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setProblem("");
    try {
      await action();
      setEditing(false);
    } catch (error) {
      setProblem((error as Error).message);
    }
    setBusy(false);
  }

  function correct(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const passage = String(new FormData(event.currentTarget).get("passage"));
    run(() => onCorrect(passage));
  }

  if (status !== "pending")
    return (
      <li className="flex items-start gap-3 rounded-md border border-line px-3 py-2">
        <div className="min-w-0 flex-1">
          <p className="font-medium">
            {label} <span className="font-normal text-muted">{detection.translation}</span>
          </p>
          <p className="truncate text-muted">{verses.map((v) => v.text).join(" ")}</p>
          {problem && <p role="alert" className="text-alert">{problem}</p>}
        </div>
        <button
          className="button-quiet shrink-0 py-1"
          aria-label={`Undo ${label}`}
          disabled={busy}
          onClick={() => run(() => onDecide("pending"))}
        >
          <Undo2 size={14} aria-hidden /> Undo
        </button>
      </li>
    );

  return (
    <li
      className={`rounded-md border bg-raised p-3 ${certain ? "border-line" : "border-gold"}`}
      aria-label={label}
    >
      <div className="flex flex-wrap items-baseline gap-x-2">
        <h3 className="text-lg font-semibold">{label}</h3>
        <span className="text-muted">{detection.translation}</span>
        {!certain && <span className="ml-auto text-xs font-semibold text-gold">Check this one</span>}
      </div>
      <p className="mt-0.5 text-xs text-muted">
        {FOUND_BY[detection.found_by]}: “{detection.heard}”
      </p>
      {detection.note && <p className="mt-1 text-gold">{detection.note}</p>}

      {verses.length > 0 ? (
        <p lang={detection.language} className="mt-2 max-h-48 overflow-y-auto text-base leading-relaxed">
          {verses.map((verse) => (
            <span key={verse.number}>
              {verses.length > 1 && <sup className="mr-0.5 text-muted">{verse.number}</sup>}
              {verse.text}{" "}
            </span>
          ))}
        </p>
      ) : (
        <p className="mt-2 text-alert">
          This Bible does not have that verse. Choose another passage or another Bible.
        </p>
      )}

      {detection.alternatives.length > 0 && (
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <span className="text-muted">Or was it</span>
          {detection.alternatives.map((other) => (
            <button
              key={other}
              className="button-quiet py-1"
              disabled={busy}
              onClick={() => run(() => onCorrect(other))}
            >
              {other}
            </button>
          ))}
        </div>
      )}

      {editing ? (
        <form onSubmit={correct} className="mt-3 flex flex-wrap gap-2">
          <input
            aria-label="Correct passage"
            name="passage"
            className="field min-w-40 flex-1 py-1.5"
            defaultValue={label}
            maxLength={80}
            required
            autoFocus
          />
          <button className="button-primary py-1.5" disabled={busy}>
            Change
          </button>
          <button type="button" className="button-quiet" onClick={() => setEditing(false)}>
            Cancel
          </button>
        </form>
      ) : (
        <div className="mt-3 flex flex-wrap gap-2">
          <button
            className="button-primary inline-flex items-center gap-1.5 py-1.5"
            disabled={busy || verses.length === 0}
            onClick={() => run(() => onDecide("approved"))}
          >
            <Check size={16} aria-hidden /> Approve
          </button>
          <button className="button-quiet" disabled={busy} onClick={() => setEditing(true)}>
            <Pencil size={14} aria-hidden /> Edit
          </button>
          <button
            className="button-quiet"
            disabled={busy}
            onClick={() => run(() => onDecide("rejected"))}
          >
            <X size={15} aria-hidden /> Reject
          </button>
        </div>
      )}
      {problem && (
        <p role="alert" className="mt-2 text-alert">
          {problem}
        </p>
      )}
    </li>
  );
}
