import { BookOpen, Plus } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import {
  addPassage,
  type Bible,
  type Church,
  chooseBible,
  correctPassage,
  type Decision,
  decide,
  type Detection,
  getDetections,
  type Language,
  listBibles,
  project,
  type ScreenState,
  searchBibles,
  type SearchResult,
  type Service,
} from "../api";
import type { Listening } from "../useListening";
import { NotYet, Panel } from "./Panel";
import { ScriptureCard } from "./ScriptureCard";

const LOOK_AGAIN_MS = 4000;
const LANGUAGES: Record<Language, string> = { en: "English Bible", sw: "Kiswahili Bible" };

interface Props {
  church: Church;
  service: Service;
  listening: Listening;
  /** What is on the projector now. */
  screen: ScreenState | null;
  /** Changes when a transcript line was deleted, because its scripture may be gone too. */
  reload: number;
  onChurchChange: (church: Church) => void;
  /** Opened over the Wi-Fi, where new passages must be asked for. */
  away: boolean;
}

export function ScripturePanel({
  church,
  service,
  listening,
  screen,
  reload,
  onChurchChange,
  away,
}: Props) {
  const [detections, setDetections] = useState<Detection[] | null>(null);
  const [bibles, setBibles] = useState<Bible[] | null>(null);
  const [typed, setTyped] = useState("");
  const [problem, setProblem] = useState("");
  const [results, setResults] = useState<SearchResult[]>([]);
  const [showRejected, setShowRejected] = useState(false);

  // The backend has the full list. Load it again whenever something new was heard or deleted.
  const heard = listening.serviceId === service.id ? listening.detections.length : 0;
  useEffect(() => {
    let outdated = false;
    getDetections(service).then(
      (found) => !outdated && setDetections(found),
      (error: Error) => !outdated && setProblem(error.message),
    );
    return () => {
      outdated = true;
    };
  }, [service, heard, reload]);

  useEffect(() => {
    if (!away) return;
    const timer = setInterval(
      () => getDetections(service).then(setDetections, () => undefined),
      LOOK_AGAIN_MS,
    );
    return () => clearInterval(timer);
  }, [service, away]);

  useEffect(() => {
    listBibles().then(setBibles, (error: Error) => setProblem(error.message));
  }, []);

  const replace = (changed: Detection) =>
    setDetections((earlier) => earlier?.map((d) => (d.id === changed.id ? changed : d)) ?? null);

  async function add(event: FormEvent) {
    event.preventDefault();
    setProblem("");
    setResults([]);
    try {
      await addToList(typed);
    } catch (error) {
      // It was not a passage, so look for these words in the Bibles.
      const found = await searchBibles(church.id, typed).catch(() => []);
      setResults(found);
      if (!found.length) setProblem((error as Error).message);
    }
  }

  async function addToList(passage: string, language?: Language) {
    const added = await addPassage(service, passage, language);
    setDetections((earlier) => [...(earlier ?? []), added]);
    setTyped("");
    setResults([]);
  }

  async function show(detection: Detection) {
    setProblem("");
    try {
      if (detection.status === "pending") await change(detection, "approved");
      await project(service, detection);
    } catch (error) {
      setProblem((error as Error).message);
    }
  }

  async function choose(language: Language, code: string) {
    setProblem("");
    try {
      onChurchChange(await chooseBible(church.id, language, code));
      setDetections(await getDetections(service));
    } catch (error) {
      setProblem((error as Error).message);
    }
  }

  async function change(detection: Detection, status: Decision) {
    try {
      replace(await decide(service, detection, status));
    } catch (error) {
      // It may have grown while the operator was reading, so show how it looks now.
      setDetections(await getDetections(service));
      throw error;
    }
  }

  // The newest is at the top, where the operator looks first.
  const newest = [...(detections ?? [])].reverse();
  const waiting = newest.filter((d) => d.status === "pending");
  const approved = newest.filter((d) => d.status === "approved");
  const rejected = newest.filter((d) => d.status === "rejected");

  const card = (detection: Detection) => (
    <ScriptureCard
      key={detection.id}
      detection={detection}
      onScreen={
        screen?.slide?.detection_id !== detection.id ? null : screen.hidden ? "Hidden" : "On screen"
      }
      onDecide={(status) => change(detection, status)}
      onProject={() => show(detection)}
      onCorrect={async (passage) => replace(await correctPassage(service, detection, passage))}
    />
  );

  return (
    <Panel title="Detected scripture">
      <div className="space-y-3 border-b border-line px-4 py-3">
        <form onSubmit={add} className="flex gap-2">
          <input
            aria-label="Add a passage"
            className="field py-1.5"
            placeholder="Passage or words, such as Yohana 3:16"
            maxLength={80}
            required
            value={typed}
            onChange={(event) => setTyped(event.target.value)}
          />
          <button className="button-quiet shrink-0">
            <Plus size={15} aria-hidden /> Add
          </button>
        </form>
        {results.length > 0 && (
          <div>
            <div className="mb-1 flex items-center justify-between">
              <h3 className="text-xs text-muted">Verses with these words</h3>
              <button
                className="text-xs text-muted underline underline-offset-2"
                onClick={() => setResults([])}
              >
                Close
              </button>
            </div>
            <ul aria-label="Search results" className="max-h-56 space-y-1 overflow-y-auto">
              {results.map((result) => (
                <li key={`${result.translation} ${result.label}`}>
                  <button
                    className="w-full rounded-md px-2 py-1.5 text-left hover:bg-raised"
                    onClick={() =>
                      addToList(result.label, result.language).catch((error: Error) =>
                        setProblem(error.message),
                      )
                    }
                  >
                    <strong className="font-semibold">{result.label}</strong>{" "}
                    <span className="text-muted">{result.translation}</span>
                    <span lang={result.language} className="line-clamp-2 text-muted">
                      {result.text}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}
        {bibles && bibles.length > 0 && (
          <div className="flex flex-wrap gap-3">
            {(["en", "sw"] as const).map((language) => {
              const choices = bibles.filter((bible) => bible.language === language);
              const chosen = language === "en" ? church.english_bible : church.kiswahili_bible;
              if (!choices.length) return null;
              return (
                <label key={language} className="min-w-36 flex-1">
                  <span className="mb-1 block text-xs text-muted">{LANGUAGES[language]}</span>
                  <select
                    className="field py-1.5"
                    value={chosen ?? choices[0].code}
                    onChange={(event) => choose(language, event.target.value)}
                  >
                    {choices.map((bible) => (
                      <option key={bible.code} value={bible.code}>
                        {bible.name}
                      </option>
                    ))}
                  </select>
                </label>
              );
            })}
          </div>
        )}
        {bibles?.length === 0 && (
          <p role="alert" className="text-alert">
            No Bible is installed, so scripture cannot be found. Close SautiNexa and start it again.
            If this stays, copy the text from the black SautiNexa window.
          </p>
        )}
        {problem && (
          <p role="alert" className="text-alert">
            {problem}
          </p>
        )}
      </div>

      {newest.length === 0 ? (
        <NotYet icon={BookOpen}>
          Bible passages that the speaker names or quotes wait here for your approval.
        </NotYet>
      ) : (
        <div className="min-h-0 flex-1 space-y-4 overflow-y-auto p-4 max-xl:max-h-[70dvh]">
          <ol aria-label="Waiting for approval" className="space-y-3">
            {waiting.map(card)}
          </ol>
          {waiting.length === 0 && <p className="text-muted">Nothing is waiting for approval.</p>}
          {approved.length > 0 && (
            <section>
              <h3 className="mb-2 text-xs font-semibold text-muted">Approved</h3>
              <ol aria-label="Approved" className="space-y-2">
                {approved.map(card)}
              </ol>
            </section>
          )}
          {rejected.length > 0 && (
            <section>
              <button
                className="text-xs font-semibold text-muted underline underline-offset-2"
                aria-expanded={showRejected}
                onClick={() => setShowRejected(!showRejected)}
              >
                {showRejected ? "Hide rejected" : `Show rejected (${rejected.length})`}
              </button>
              {showRejected && (
                <ol aria-label="Rejected" className="mt-2 space-y-2">
                  {rejected.map(card)}
                </ol>
              )}
            </section>
          )}
        </div>
      )}
      {bibles && bibles.length > 0 && (
        <details className="border-t border-line px-4 py-2 text-xs text-muted">
          <summary className="cursor-pointer">About these Bibles</summary>
          <ul className="mt-2 max-h-40 space-y-2 overflow-y-auto">
            {bibles.map((bible) => (
              <li key={bible.code}>
                <strong className="text-ink">{bible.name}.</strong> {bible.licence} Source:{" "}
                {bible.source}
              </li>
            ))}
          </ul>
        </details>
      )}
    </Panel>
  );
}
