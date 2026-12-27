import { useCallback, useEffect, useRef, useState } from "react";
import {
  type Detection,
  type Listen,
  listenAddress,
  type Service,
  type TestResult,
  type TranscriptLine,
} from "./api";
import { explainMicrophoneProblem, type Microphone, openMicrophone } from "./microphone";

export type Phase = "idle" | "starting" | "listening" | "finishing";

type TestAddress = (openedDeviceId: string) => Promise<string>;

export interface Listening {
  phase: Phase;
  /** The service that is being transcribed, or was last. */
  serviceId: string | null;
  /** Lines heard since the last press of Start. */
  lines: TranscriptLine[];
  /** Scripture found since the last press of Start. The same one comes again if it grows. */
  detections: Detection[];
  speaking: boolean;
  behindSeconds: number;
  level: number;
  /** True when the microphone has sent almost nothing for a while. */
  silent: boolean;
  /** How many pieces of speech were not written, because their text could not be trusted. */
  leftOut: number;
  problem: string;
  start: (service: Service, language: Listen, deviceId: string) => Promise<string | null>;
  /** Listens to somebody who reads a known text aloud. The address can name the microphone that was opened. */
  startTest: (deviceId: string, address: TestAddress) => Promise<string | null>;
  /** How the last test went. */
  result: TestResult | null;
  stop: () => void;
  /** Stops showing a line that was deleted. */
  forget: (line: TranscriptLine) => void;
  /** Shows the right words of a line that was corrected. */
  replace: (line: TranscriptLine) => void;
}

/** Takes the place of a service while somebody reads aloud. */
export const TESTING = "voice-test";

const SILENT_LEVEL = 0.002;
const SILENT_AFTER_MS = 5000;

/** Connects the microphone to the backend, and collects the words that come back. */
export function useListening(): Listening {
  const [phase, setPhase] = useState<Phase>("idle");
  const [serviceId, setServiceId] = useState<string | null>(null);
  const [lines, setLines] = useState<TranscriptLine[]>([]);
  const [detections, setDetections] = useState<Detection[]>([]);
  const [status, setStatus] = useState({ speaking: false, behindSeconds: 0 });
  const [level, setLevel] = useState(0);
  const [silent, setSilent] = useState(false);
  const [leftOut, setLeftOut] = useState(0);
  const [problem, setProblem] = useState("");
  const [result, setResult] = useState<TestResult | null>(null);
  const microphone = useRef<Microphone | null>(null);
  const socket = useRef<WebSocket | null>(null);

  const closeMicrophone = useCallback(() => {
    microphone.current?.close();
    microphone.current = null;
    setLevel(0);
    setSilent(false);
  }, []);

  /** Ends the recording. Words that are still waiting keep arriving until "done". */
  const stop = useCallback(() => {
    closeMicrophone();
    if (socket.current?.readyState !== WebSocket.OPEN) return;
    socket.current.send("stop");
    setPhase("finishing");
  }, [closeMicrophone]);

  /** Resolves to the device in use, or null if listening did not start. */
  async function open(target: string, deviceId: string, address: TestAddress) {
    setPhase("starting");
    setServiceId(target);
    setResult(null);
    setLines([]);
    setDetections([]);
    setLeftOut(0);
    setProblem("");
    setStatus({ speaking: false, behindSeconds: 0 });

    let ready = false;
    let lastSound = Date.now();
    // Opening the speech models takes seconds. What is said meanwhile waits here.
    const waiting: ArrayBuffer[] = [];
    const connection = { current: null as WebSocket | null };
    let where: string;
    try {
      microphone.current = await openMicrophone(deviceId, {
        onAudio: (audio, loudness) => {
          if (!ready) {
            waiting.push(audio);
            return;
          }
          connection.current?.send(audio);
          if (loudness > SILENT_LEVEL) lastSound = Date.now();
          setLevel(loudness);
          setSilent(Date.now() - lastSound > SILENT_AFTER_MS);
        },
        onLost: () => {
          setProblem("The microphone was disconnected. Plug it in and start again.");
          stop();
        },
      });
      where = await address(microphone.current.deviceId);
    } catch (error) {
      setProblem(explainMicrophoneProblem(error));
      setPhase("idle");
      return null;
    }

    const opened = new WebSocket(where);
    connection.current = opened;
    socket.current = opened;
    let ended = false;
    opened.onmessage = ({ data }) => {
      const message = JSON.parse(data);
      if (message.type === "ready") {
        for (const audio of waiting.splice(0)) opened.send(audio);
        ready = true;
        lastSound = Date.now();
        setPhase("listening");
      } else if (message.type === "status") {
        setStatus({ speaking: message.speaking, behindSeconds: message.behind_seconds });
      } else if (message.type === "line") {
        setLines((earlier) => [...earlier, message.line]);
      } else if (message.type === "line_changed") {
        const changed = message.line;
        setLines((earlier) => earlier.map((line) => (line.id === changed.id ? changed : line)));
      } else if (message.type === "scripture") {
        setDetections((earlier) => [...earlier, message.detection]);
      } else if (message.type === "result") {
        setResult(message);
      } else if (message.type === "left_out") {
        setLeftOut((count) => count + 1);
      } else {
        ended = true;
        if (message.type === "error") setProblem(message.message);
      }
    };
    opened.onclose = () => {
      ready = false;
      closeMicrophone();
      setPhase("idle");
      if (!ended)
        setProblem("Listening stopped because the backend closed. Earlier lines are saved.");
    };
    return microphone.current.deviceId;
  }

  const start = (service: Service, language: Listen, deviceId: string) =>
    open(service.id, deviceId, async () => listenAddress(service, language));

  const startTest = (deviceId: string, address: TestAddress) => open(TESTING, deviceId, address);

  const replace = (changed: TranscriptLine) =>
    setLines((earlier) => earlier.map((line) => (line.id === changed.id ? changed : line)));

  const forget = (gone: TranscriptLine) =>
    setLines((earlier) => earlier.filter((line) => line.id !== gone.id));

  // Ask before the page is closed by accident during a sermon.
  useEffect(() => {
    if (phase === "idle") return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [phase]);

  useEffect(
    () => () => {
      microphone.current?.close();
      socket.current?.close();
    },
    [],
  );

  return {
    phase,
    serviceId,
    lines,
    detections,
    ...status,
    level,
    silent,
    leftOut,
    problem,
    start,
    startTest,
    result,
    stop,
    forget,
    replace,
  };
}
