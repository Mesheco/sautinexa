import { Mic, Square, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import {
  deleteVoiceTest,
  getVoiceTests,
  type Reading,
  testAddress,
  type TestResult,
  type VoiceTest,
} from "../api";
import { listMicrophones } from "../microphone";
import { type Listening, TESTING } from "../useListening";
import { LeftOut } from "./LeftOut";
import { Panel } from "./Panel";
import { CHOICES, SoundFields, useSoundChoice } from "./SoundFields";
import { delay, formatDay, score, titleOf } from "./testWords";
import { activity } from "./TranscriptPanel";
import { useTask } from "./useTask";

interface Props {
  churchId: string;
  listening: Listening;
  away: boolean;
  onResults: (results: VoiceTest[]) => void;
}

/** Somebody reads a known text, so SautiNexa can count its own mistakes. */
export function ReadAloudPanel({ churchId, listening, away, onResults }: Props) {
  const [readings, setReadings] = useState<Reading[]>([]);
  const [results, setResults] = useState<VoiceTest[]>([]);
  const [chosen, setChosen] = useState("english");
  const [used, setUsed] = useState("english");
  const [closed, setClosed] = useState(false); // the last result, to read a text again
  const choice = useSoundChoice();
  const { problem, run } = useTask();
  const { phase, result } = listening;
  const idle = phase === "idle";
  const mine = listening.serviceId === TESTING;
  const reading = readings.find((one) => one.code === chosen);
  const outcome = mine && idle && !closed ? result : null;
  const otherLanguage =
    idle && !outcome && choice.language !== "auto" && reading && reading.language !== choice.language;

  const load = async () => {
    const found = await getVoiceTests(churchId);
    setReadings(found.readings);
    setResults(found.results);
    onResults(found.results);
  };
  useEffect(() => {
    run(load);
  }, [churchId, result]);

  async function start() {
    setUsed(chosen);
    setClosed(false);
    const opened = await listening.startTest(choice.deviceId, async (deviceId) => {
      const name = (await listMicrophones()).find((one) => one.deviceId === deviceId)?.label;
      return testAddress(churchId, chosen, choice.language, name ?? "");
    });
    if (opened !== null) await choice.remember(opened);
  }

  return (
    <Panel title="Read aloud" small>
      {!away && (
        <>
          <p className="px-4 pt-3 text-muted">
            Read a text at the place where the preacher stands, with the microphone you use on
            Sunday. SautiNexa then counts its own mistakes. Neither the sound nor your words are saved.
          </p>
          <div className="flex flex-wrap gap-1 px-4 pt-3">
            {readings.map((one) => (
              <button
                key={one.code}
                aria-pressed={one.code === chosen}
                disabled={!idle}
                className="rounded-md px-3 py-1.5 text-muted hover:text-ink aria-pressed:bg-raised aria-pressed:font-medium aria-pressed:text-ink"
                onClick={() => {
                  setChosen(one.code);
                  setClosed(true);
                }}
              >
                {one.title}
              </button>
            ))}
          </div>
          <div className="flex flex-wrap items-end gap-3 px-4 py-3">
            <SoundFields choice={choice} disabled={!idle} />
            {mine && (phase === "listening" || phase === "finishing") ? (
              <button
                className="button-stop"
                disabled={phase === "finishing"}
                onClick={listening.stop}
              >
                <Square size={14} fill="currentColor" aria-hidden /> I have finished
              </button>
            ) : (
              <button
                className="button-primary inline-flex items-center gap-1.5 py-1.5"
                disabled={!idle || !reading}
                onClick={start}
              >
                <Mic size={16} aria-hidden /> Start reading
              </button>
            )}
          </div>
          {mine && !idle && (
            <div className="flex items-center gap-3 border-t border-line px-4 py-2">
              <span role="status">{activity(listening)}</span>
              {phase === "listening" && (
                <meter
                  aria-label="Microphone level"
                  className="level ml-auto"
                  max={1}
                  value={Math.sqrt(listening.level)}
                />
              )}
            </div>
          )}
          {otherLanguage && (
            <p role="alert" className="border-t border-line px-4 py-2 text-gold">
              This text is {reading.language ? `in ${reading.title}` : "in English and Kiswahili"}, but
              Spoken language says {CHOICES[choice.language]}. Choose Automatic, or the result will not
              mean anything.
            </p>
          )}
          {mine && !closed && <LeftOut count={listening.leftOut} language={choice.language} />}
          {outcome && <Outcome result={outcome} passages={used === "passages"} />}
          {reading && !outcome && (
            <p className="border-t border-line p-4 text-lg leading-loose whitespace-pre-line">
              {reading.text}
            </p>
          )}
        </>
      )}
      {(problem || (mine && listening.problem)) && (
        <p role="alert" className="border-t border-line px-4 py-2 text-alert">
          {problem || listening.problem}
        </p>
      )}
      {results.length > 0 && (
        <ul aria-label="Earlier results" className="divide-y divide-line border-t border-line px-4">
          {results.map((test) => (
            <li key={test.id} className="flex items-center gap-3 py-2">
              <div className="flex-1">
                <span className="font-medium">{titleOf(test)}:</span> {score(test)}
                <p className="text-xs text-muted">
                  {formatDay.format(new Date(test.made_at))}, words after {delay(test)}
                  {test.microphone && `, ${test.microphone}`}
                </p>
              </div>
              <button
                aria-label={`Delete the result ${titleOf(test)}, ${score(test)}`}
                title="Delete this result"
                className="rounded p-1.5 text-muted hover:bg-raised hover:text-alert"
                onClick={() =>
                  run(async () => {
                    await deleteVoiceTest(churchId, test);
                    await load();
                  })
                }
              >
                <Trash2 size={15} aria-hidden />
              </button>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

function Outcome({ result, passages }: { result: TestResult; passages: boolean }) {
  if (!result.test)
    return (
      <p role="status" className="border-t border-line p-4 text-gold">
        Too little of the text was heard to count anything. Move the microphone closer, press Start
        reading, and read the whole text before you press I have finished.
      </p>
    );
  return (
    <div className="border-t border-line p-4">
      <p role="status" className="text-xl font-semibold">
        {score(result.test)}
      </p>
      {passages ? (
        <div className="mt-2 space-y-1">
          {result.missed.length > 0 && <p>Missed: {result.missed.join(", ")}</p>}
          {result.wrong.length > 0 && <p>Nobody said: {result.wrong.join(", ")}</p>}
        </div>
      ) : (
        <>
          <p className="mt-1 text-muted">
            <del className="text-alert">Red</del> words were not heard.{" "}
            <ins className="text-gold no-underline">Gold</ins> is what SautiNexa wrote. Capitals and
            punctuation are not counted, so they are left out here.
          </p>
          <p className="mt-3 text-base leading-loose">
            {result.steps.map((step, index) => (
              <span key={index}>
                {step.kind === "same" ? (
                  step.said
                ) : (
                  <>
                    {step.said && <del className="text-alert">{step.said}</del>}
                    {step.said && step.heard && " "}
                    {step.heard && <ins className="text-gold no-underline">{step.heard}</ins>}
                  </>
                )}{" "}
              </span>
            ))}
          </p>
          <h4 className="mt-4 font-medium">As it is written in a service</h4>
          <p className="mt-1 text-base leading-loose">{result.written}</p>
        </>
      )}
    </div>
  );
}
