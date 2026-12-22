import { Mic, Square } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import {
  getSpeechStatus,
  getTranscript,
  type Language,
  type Service,
  type SpeechStatus,
  type TranscriptLine,
} from "../api";
import { listMicrophones } from "../microphone";
import type { Listening } from "../useListening";
import { NotYet, Panel } from "./Panel";

const SAVED_LANGUAGE = "sautinexa.language";
const SAVED_MICROPHONE = "sautinexa.microphone";
const BEHIND_WARNING_SECONDS = 20;

const formatClock = new Intl.DateTimeFormat(undefined, {
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
});

function activity(listening: Listening): string {
  if (listening.phase === "starting") return "Getting ready…";
  if (listening.phase === "finishing") return "Writing the last words…";
  if (listening.behindSeconds >= BEHIND_WARNING_SECONDS)
    return `About ${Math.round(listening.behindSeconds)} seconds behind. Nothing is lost.`;
  return listening.speaking ? "Hearing speech…" : "Listening…";
}

export function TranscriptPanel({ service, listening }: { service: Service; listening: Listening }) {
  const [saved, setSaved] = useState<TranscriptLine[] | null>(null);
  const [speech, setSpeech] = useState<SpeechStatus | null>(null);
  const [loadError, setLoadError] = useState("");
  const [microphones, setMicrophones] = useState<MediaDeviceInfo[]>([]);
  const [deviceId, setDeviceId] = useState(() => localStorage.getItem(SAVED_MICROPHONE) ?? "");
  const [language, setLanguage] = useState<Language>(() =>
    localStorage.getItem(SAVED_LANGUAGE) === "sw" ? "sw" : "en",
  );
  const { phase } = listening;
  const active = phase !== "idle";

  useEffect(() => {
    getTranscript(service).then(setSaved, (problem: Error) => setLoadError(problem.message));
    getSpeechStatus().then(setSpeech, (problem: Error) => setLoadError(problem.message));
  }, [service]);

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
  }, [lines.length]);

  async function start() {
    following.current = true;
    const used = await listening.start(service, language, deviceId);
    if (used === null) return;
    localStorage.setItem(SAVED_LANGUAGE, language);
    localStorage.setItem(SAVED_MICROPHONE, used);
    setMicrophones(await listMicrophones());
    setDeviceId(used);
  }

  const known = microphones.some((m) => m.deviceId === deviceId);
  const problem =
    loadError || (listening.serviceId === service.id || !listening.serviceId ? listening.problem : "");

  return (
    <Panel title="Live transcript">
      <div className="flex flex-wrap items-end gap-3 border-b border-line px-4 py-3">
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
            onChange={(event) => setLanguage(event.target.value as Language)}
          >
            <option value="en">English</option>
            <option value="sw">Kiswahili</option>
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
          left out, because the words did not sound like English. If the speaker is using Kiswahili,
          press Stop, choose Kiswahili and start again.
        </p>
      )}
      {speech && !speech[language] && (
        <p role="alert" className="border-b border-line px-4 py-2 text-alert">
          The speech models are not installed yet. Close SautiNexa and run scripts\setup.ps1, which
          downloads them.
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
          className="min-h-0 flex-1 space-y-3 overflow-y-auto p-4 max-lg:max-h-[60dvh]"
        >
          {lines.map((line) => (
            <li key={line.id} className="flex gap-3">
              <time dateTime={line.spoken_at} className="shrink-0 pt-1 text-xs text-muted tabular-nums">
                {formatClock.format(new Date(line.spoken_at))}
              </time>
              <p lang={line.language} className="text-base leading-relaxed wrap-anywhere">
                {line.text}
              </p>
            </li>
          ))}
        </ol>
      ) : (
        <NotYet icon={Mic}>
          {active
            ? "Words appear here after each pause in speech."
            : "Press Start listening and speak. The words are saved with this service. The sound is not kept."}
        </NotYet>
      )}
    </Panel>
  );
}
