import { Plus, Search, X } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import {
  type Bible,
  type Church,
  listBibles,
  searchBibles,
  type SearchResult,
  studyPassage,
  type StudyPassage,
} from "../api";
import { Panel } from "./Panel";
import { useTask } from "./useTask";

const MOST = 20;

interface Props {
  church: Church;
  passages: string[];
  onChange: (passages: string[]) => void;
}

/** Finds passages by reference or by words, and shows them in several Bibles. */
export function StudyPanel({ church, passages, onChange }: Props) {
  const [bibles, setBibles] = useState<Bible[]>([]);
  const [compare, setCompare] = useState("");
  const [found, setFound] = useState<SearchResult[] | null>(null);
  const { busy, problem, run } = useTask();

  useEffect(() => {
    listBibles().then(setBibles, () => setBibles([]));
  }, []);

  const add = (typed: string) =>
    run(async () => {
      const { passage } = await studyPassage(church, typed, "");
      if (!passages.includes(passage)) onChange([...passages, passage]);
      setFound(null);
    });

  async function look(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const typed = String(new FormData(form).get("passage")).trim();
    if (!typed) return;
    // A number means a reference. Words alone are searched for in the church's Bibles.
    const done = /\d/.test(typed)
      ? await add(typed)
      : await run(async () => setFound(await searchBibles(church.id, typed)));
    if (done && /\d/.test(typed)) form.reset();
  }

  return (
    <Panel title="Scripture" small>
      <div className="space-y-3 p-4">
        <form onSubmit={look} className="flex gap-2">
          <input
            name="passage"
            aria-label="Passage or words"
            className="field py-1.5"
            placeholder="Yohana 3:16, or words such as good shepherd"
            maxLength={80}
          />
          <button className="button-quiet shrink-0" disabled={busy || passages.length >= MOST}>
            <Search size={15} aria-hidden /> Find
          </button>
        </form>
        {problem && (
          <p role="alert" className="text-alert">
            {problem}
          </p>
        )}
        {found && (
          <div className="rounded-md bg-raised p-3">
            <div className="flex items-center justify-between">
              <h3 className="font-medium">
                {found.length ? "Verses with these words" : "No verse has all of these words"}
              </h3>
              <button className="button-quiet py-1" onClick={() => setFound(null)}>
                Close
              </button>
            </div>
            <ul aria-label="Found verses" className="mt-2 max-h-72 space-y-3 overflow-y-auto">
              {found.map((one) => (
                <li key={`${one.label} ${one.translation}`} className="flex items-start gap-2">
                  <p lang={one.language} className="flex-1">
                    <span className="font-semibold">{one.label}</span>{" "}
                    <span className="text-muted">{one.translation}</span>
                    <br />
                    {one.text}
                  </p>
                  <button
                    className="button-quiet shrink-0 py-1"
                    aria-label={`Add ${one.label}`}
                    disabled={busy || passages.length >= MOST}
                    onClick={() => add(one.label)}
                  >
                    <Plus size={14} aria-hidden /> Add
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}
        {passages.length > 0 && (
          <label className="flex items-center gap-2">
            <span className="shrink-0 text-muted">Compare with</span>
            <select
              className="field py-1.5"
              value={compare}
              onChange={(event) => setCompare(event.target.value)}
            >
              <option value="">No other Bible</option>
              {bibles.map((bible) => (
                <option key={bible.code} value={bible.code}>
                  {bible.name}
                </option>
              ))}
            </select>
          </label>
        )}
        <ul aria-label="Passages" className="space-y-3">
          {passages.map((passage) => (
            <PassageCard
              key={passage}
              church={church}
              passage={passage}
              compare={compare}
              onRemove={() => onChange(passages.filter((other) => other !== passage))}
            />
          ))}
        </ul>
      </div>
    </Panel>
  );
}

function PassageCard(props: {
  church: Church;
  passage: string;
  compare: string;
  onRemove: () => void;
}) {
  const { church, passage, compare, onRemove } = props;
  const [study, setStudy] = useState<StudyPassage | null>(null);
  const [problem, setProblem] = useState("");

  useEffect(() => {
    let outdated = false;
    studyPassage(church, passage, compare).then(
      (found) => {
        if (outdated) return;
        setStudy(found);
        setProblem("");
      },
      (error: Error) => !outdated && setProblem(error.message),
    );
    return () => {
      outdated = true;
    };
  }, [church, passage, compare]);

  return (
    <li className="rounded-md border border-line p-3">
      <div className="flex items-start justify-between gap-2">
        <h3 className="font-semibold">{passage}</h3>
        <button
          aria-label={`Remove ${passage}`}
          className="rounded p-1 text-muted hover:bg-raised hover:text-alert"
          onClick={onRemove}
        >
          <X size={15} aria-hidden />
        </button>
      </div>
      {problem && <p className="text-alert">{problem}</p>}
      <div className="mt-1 max-h-80 space-y-3 overflow-y-auto">
        {study?.texts.map((text) => (
          <div key={text.translation}>
            <p className="text-xs text-muted">
              {text.label}, {text.name}
            </p>
            <p lang={text.language} className="leading-relaxed">
              {text.verses.map((verse) => (
                <span key={verse.number}>
                  {text.verses.length > 1 && (
                    <sup className="mr-0.5 text-muted">{verse.number}</sup>
                  )}
                  {verse.text}{" "}
                </span>
              ))}
              {text.verses.length === 0 && (
                <span className="text-muted">This Bible does not have that verse.</span>
              )}
            </p>
          </div>
        ))}
      </div>
    </li>
  );
}
