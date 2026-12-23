import { Mic, Square } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import {
  deleteLine,
  getSpeechStatus,
  getTranscript,
  type Listen,
  type Service,
  type SpeechStatus,
  type TranscriptLine,
} from "../api";
import { listMicrophones } from "../microphone";
import type { Listening } from "../useListening";
import { NotYet, Panel } from "./Panel";
import { TranscriptRow } from "./TranscriptRow";

const SAVED_LANGUAGE = "sautinexa.listen";
const SAVED_MICROPHONE = "sautinexa.microphone";
const BEHIND_WARNING_SECONDS = 20;
const LOOK_AGAIN_MS = 5000;

const CHOICES: Record<Listen, string> = {
  auto: "Automatic",
  en: "English only",
  sw: "Kiswahili only",
};

function savedLanguage(): Listen {
  const saved = localStorage.getItem(SAVED_LANGUAGE);
  return saved === "en" || saved === "sw" ? saved : "auto";
}

function activity(listening: Listening): string {
  if (listening.phase === "starting") return "Getting ready…";
  if (listening.phase === "finishing") return "Writing the last words…";
  if (listening.behindSeconds >= BEHIND_WARNING_SECONDS)
    return `About ${Math.round(listening.behindSeconds)} seconds behind. Nothing is lost.`;
  return listening.speaking ? "Hearing speech…" : "Listening…";
}

interface Props {
  service: Service;
  listening: Listening;
  /** Scripture that was waiting in the deleted line goes with it. */
  onDeleted: () => void;
  /** Opened over the Wi-Fi. The microphone is on the church computer, so this only shows the words. */
  away: boolean;
}

export function TranscriptPanel({ service, listening, onDeleted, away }: Props) {
  const [saved, setSaved] = useState<TranscriptLine[] | null>(null);
  const [speech, setSpeech] = useState<SpeechStatus | null>(null);
  const [loadError, setLoadError] = useState("");
  const [microphones, setMicrophones] = useState<MediaDeviceInfo[]>([]);
  const [deviceId, setDeviceId] = useState(() => localStorage.getItem(SAVED_MICROPHONE) ?? "");
  const [language, setLanguage] = useState<Listen>(savedLanguage);
  const { phase } = listening;
  const active = phase !== "idle";

  useEffect(() => {
    getTranscript(service).then(setSaved, (problem: Error) => setLoadError(problem.message));
    getSpeechStatus().then(setSpeech, (problem: Error) => setLoadError(problem.message));
    if (!away) return;
    const timer = setInterval(
      () => getTranscript(service).then(setSaved, () => undefined),
      LOOK_AGAIN_MS,
    );
    return () => clearInterval(timer);
  }, [service, away]);

  useEffect(() => {
    const refresh = () => listMicrophones().then(setMicrophones);
    refresh();
    navigator.mediaDevices?.addEventListener("devicechange", refresh);
    return () => navigator.mediaDevices?.removeEventListener("devicechange", refresh);
  }, []);

  // The same line can arrive live and in the saved transcript, so keep one of each.
  const live = listening.serviceId === service.id ? listening.lines : [];
  const lines = [...new Map([...(saved ?? []), ...live].map((line) => [line.id, line])).values()];

  // Follow the newest line, unless the operator has scrolled up to read.
  const list = useRef<HTMLOListElement>(null);
  const following = useRef(true);
  useEffect(() => {
    if (following.current && list.current) list.current.scrollTop = list.current.scrollHeight;
  }, [lines.length, active, listening.silent, listening.leftOut]); // messages shrink the list

  async function start() {
    following.current = true;
    const used = await listening.start(service, language, deviceId);
    if (used === null) return;
    localStorage.setItem(SAVED_LANGUAGE, language);
    localStorage.setItem(SAVED_MICROPHONE, used);
    setMicrophones(await listMicrophones());
    setDeviceId(used);
  }

  async function remove(line: TranscriptLine) {
    await deleteLine(service, line);
    setSaved((earlier) => earlier?.filter((other) => other.id !== line.id) ?? null);
    listening.forget(line);
    onDeleted();
  }

  const known = microphones.some((m) => m.deviceId === deviceId);
  const problem =
    loadError || (listening.serviceId === service.id || !listening.serviceId ? listening.problem : "");

  return (
    <Panel title="Live transcript">
      <div hidden={away} className="flex flex-wrap items-end gap-3 border-b border-line px-4 py-3 [&[hidden]]:hidden">
        <label className="min-w-48 flex-1">
          <span className="mb-1 block text-xs text-muted">Microphone</span>
          <select
            className="field py-1.5"
            value={known ? deviceId : ""}
            disabled={active}
            onChange={(event) => setDeviceId(event.target.value)}
          >
            {!known && <option value="">Computer's default microphone</option>}
            {microphones.map((m) => (
              <option key={m.deviceId} value={m.deviceId}>
                {m.label}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span className="mb-1 block text-xs text-muted">Spoken language</span>
          <select
            className="field py-1.5"
            value={language}
            disabled={active}
            onChange={(event) => setLanguage(event.target.value as Listen)}
          >
            {Object.entries(CHOICES).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        {phase === "listening" || phase === "finishing" ? (
          <button
            className="button-stop"
            disabled={phase === "finishing"}
            onClick={listening.stop}
          >
            <Square size={14} fill="currentColor" aria-hidden /> Stop
          </button>
        ) : (
          <button
            className="button-primary inline-flex items-center gap-1.5 py-1.5"
            disabled={active || !speech?.[language]}
            onClick={start}
          >
            <Mic size={16} aria-hidden /> Start listening
          </button>
        )}
      </div>

      {active && (
        <div className="flex items-center gap-3 border-b border-line px-4 py-2">
          <span role="status">{activity(listening)}</span>
          {phase === "listening" && (
            <meter
              aria-label="Microphone level"
              className="level ml-auto"
              max={1}
              // Loudness is heard in proportion to its square root, roughly.
              value={Math.sqrt(listening.level)}
            />
          )}
        </div>
      )}
      {listening.silent && (
        <p role="alert" className="border-b border-line px-4 py-2 text-alert">
          No sound is coming from this microphone. Check that it is switched on, not muted, and the
          right one is chosen.
        </p>
      )}
      {listening.leftOut > 0 && listening.serviceId === service.id && (
        <p role="alert" className="border-b border-line px-4 py-2 text-gold">
          {listening.leftOut === 1 ? "One piece of speech was" : `${listening.leftOut} pieces of speech were`}{" "}
          left out, because{" "}
          {language === "en"
            ? "the words did not sound like English. If the speaker is using Kiswahili, press Stop, choose Automatic and start again."
            : "the words were not clear. Move the microphone closer to the speaker, or connect the church mixer."}
        </p>
      )}
      {!away && speech && !speech[language] && (
        <p role="alert" className="border-b border-line px-4 py-2 text-alert">
          A speech model for this choice is not installed. Press “Settings” at the top of the page, then Download.
        </p>
      )}
      {problem && (
        <p role="alert" className="border-b border-line px-4 py-2 text-alert">
          {problem}
        </p>
      )}

      {lines.length > 0 ? (
        <ol
          ref={list}
          aria-label="Transcript lines"
          onScroll={({ currentTarget: box }) => {
            following.current = box.scrollHeight - box.scrollTop - box.clientHeight < 40;
          }}
          className="min-h-0 flex-1 space-y-3 overflow-y-auto p-4 max-xl:max-h-[60dvh]"
        >
          {lines.map((line) => (
            <TranscriptRow key={line.id} line={line} onDelete={remove} />
          ))}
        </ol>
      ) : (
        <NotYet icon={Mic}>
          {away
            ? "Listening is started on the church computer. The words appear here a few seconds later."
            : active
              ? "Words appear here after each pause in speech."
            : "Press Start listening and speak. The words are saved with this service. The sound is not kept."}
        </NotYet>
      )}
    </Panel>
  );
}
