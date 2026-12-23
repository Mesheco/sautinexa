import { BookOpen, FileText, Lightbulb, Plus, X } from "lucide-react";
import { type FormEvent, useState } from "react";
import { recordFileAddress, type Service, suggestForRecord } from "../api";
import { useRecord } from "../useRecord";
import { NotYet, Panel } from "./Panel";

const MOST_ITEMS = 20;

/** A box that adds one thing to a list. */
function AddBox(props: {
  label: string;
  placeholder: string;
  maxLength: number;
  full: boolean;
  onAdd: (text: string) => void;
}) {
  const [text, setText] = useState("");
  function add(event: FormEvent) {
    event.preventDefault();
    if (text.trim()) props.onAdd(text.trim());
    setText("");
  }
  return (
    <form onSubmit={add} className="flex gap-2">
      <input
        aria-label={props.label}
        className="field py-1.5"
        placeholder={props.placeholder}
        maxLength={props.maxLength}
        disabled={props.full}
        value={text}
        onChange={(event) => setText(event.target.value)}
      />
      <button className="button-quiet shrink-0" disabled={props.full} aria-label={props.label}>
        <Plus size={15} aria-hidden /> Add
      </button>
    </form>
  );
}

const count = (number: number, thing: string) => `${number} ${thing}${number === 1 ? "" : "s"}`;

/** What to say after Suggest, so that the button never seems to do nothing. */
function result(
  lines: number,
  newTopics: number,
  newPoints: number,
  ideas: { topics: string[]; key_points: string[] },
): string {
  if (lines === 0)
    return "This service has no transcript yet. Open Live service, press Start listening and speak, then try again.";
  if (newTopics || newPoints)
    return `Added ${count(newTopics, "topic")} and ${count(newPoints, "key point")} below.`;
  if (ideas.topics.length || ideas.key_points.length)
    return "Nothing new. The suggestions are already in the lists below.";
  return `The transcript has only ${count(lines, "line")}, which is too short. Speak a few more full sentences in Live service, then try again.`;
}

/** What the church keeps about one sermon. */
export function RecordPage({ service }: { service: Service }) {
  const { record, draft, problem, saved, change, save } = useRecord(service);
  const [withTranscript, setWithTranscript] = useState(true);
  const [suggesting, setSuggesting] = useState(false);
  const [message, setMessage] = useState("");

  if (!record || !draft)
    return problem ? (
      <p role="alert" className="text-alert">
        {problem}
      </p>
    ) : (
      <p className="text-muted">Loading the record…</p>
    );

  const { topics, key_points: points } = draft;
  const quoted = new Set(record.key_points.filter((p) => p.word_for_word).map((p) => p.text));

  async function suggest() {
    setMessage("");
    setSuggesting(true);
    try {
      const ideas = await suggestForRecord(service);
      const known = new Set(topics.map((topic) => topic.toLowerCase()));
      const newTopics = ideas.topics.filter((topic) => !known.has(topic.toLowerCase()));
      const newPoints = ideas.key_points.filter((point) => !points.includes(point));
      if (newTopics.length || newPoints.length)
        change({
          topics: [...topics, ...newTopics].slice(0, MOST_ITEMS),
          key_points: [...points, ...newPoints].slice(0, MOST_ITEMS),
        });
      setMessage(result(ideas.lines, newTopics.length, newPoints.length, ideas));
    } catch (error) {
      setMessage((error as Error).message);
    }
    setSuggesting(false);
  }

  async function download(kind: "docx" | "pdf") {
    if (!(await save())) return; // the file must have the newest words
    const link = document.createElement("a");
    link.href = recordFileAddress(service, kind, withTranscript);
    link.download = "";
    link.click();
  }

  return (
    <div className="grid min-h-0 flex-1 grid-cols-[minmax(0,1fr)] gap-4 max-xl:auto-rows-max lg:overflow-y-auto xl:grid-cols-[minmax(0,1fr)_minmax(22rem,28rem)]">
      <Panel
        title="Sermon record"
        action={
          <span role="status" className="ml-auto text-xs text-muted">
            {problem ? "" : saved ? "Saved" : "Saving…"}
          </span>
        }
      >
        <div className="min-h-0 flex-1 space-y-5 p-4 xl:overflow-y-auto">
          {problem && (
            <p role="alert" className="flex flex-wrap items-center gap-3 text-alert">
              Your last change is not saved. {problem}
              <button className="button-quiet" onClick={save}>
                Try again
              </button>
            </p>
          )}
          <div className="grid gap-4 sm:grid-cols-2">
            <label>
              <span className="mb-1.5 block font-medium">Sermon title</span>
              <input
                className="field"
                maxLength={160}
                value={draft.title}
                onChange={(event) => change({ title: event.target.value })}
              />
            </label>
            <label>
              <span className="mb-1.5 block font-medium">Preacher</span>
              <input
                className="field"
                maxLength={120}
                value={draft.preacher}
                onChange={(event) => change({ preacher: event.target.value })}
              />
            </label>
          </div>

          <div className="flex flex-wrap items-center gap-3 rounded-md bg-raised px-3 py-2.5">
            <button
              className="button-quiet"
              disabled={suggesting}
              onClick={suggest}
            >
              <Lightbulb size={15} aria-hidden />
              {suggesting ? "Reading the transcript…" : "Suggest topics and key points"}
            </button>
            <p
              role="status"
              className={`min-w-48 flex-1 ${message ? "font-medium text-gold" : "text-muted"}`}
            >
              {message || "Read them before you share them. SautiNexa can choose badly."}
            </p>
          </div>

          <section>
            <h3 className="mb-1.5 font-medium">Topics</h3>
            {topics.length > 0 && (
              <ul aria-label="Topics" className="mb-2 flex flex-wrap gap-2">
                {topics.map((topic) => (
                  <li
                    key={topic}
                    className="flex items-center gap-1 rounded-full border border-line py-1 pr-1.5 pl-3"
                  >
                    <span className="wrap-anywhere">{topic}</span>
                    <button
                      aria-label={`Remove topic: ${topic}`}
                      className="rounded-full p-1 text-muted hover:text-alert"
                      onClick={() => change({ topics: topics.filter((other) => other !== topic) })}
                    >
                      <X size={13} aria-hidden />
                    </button>
                  </li>
                ))}
              </ul>
            )}
            <AddBox
              label="Add a topic"
              placeholder="Such as Grace or Neema"
              maxLength={60}
              full={topics.length >= MOST_ITEMS}
              onAdd={(topic) => topics.includes(topic) || change({ topics: [...topics, topic] })}
            />
          </section>

          <section>
            <h3 className="font-medium">Key points</h3>
            <p className="mb-2 text-muted">
              Suggested points are sentences from the transcript. You can change them or write your
              own.
            </p>
            {points.length > 0 && (
              <ol aria-label="Key points" className="mb-2 space-y-2">
                {points.map((point, index) => (
                  // The place in the list is the key, because the text changes while typing.
                  <li key={index} className="flex items-start gap-2">
                    <div className="flex-1">
                      <textarea
                        aria-label={`Key point ${index + 1}`}
                        className="field field-sizing-content resize-none"
                        maxLength={500}
                        value={point}
                        onChange={(event) =>
                          change({ key_points: points.with(index, event.target.value) })
                        }
                      />
                      <p className="text-xs text-muted">
                        {quoted.has(point.trim())
                          ? "Word for word from the transcript"
                          : "Written by hand"}
                      </p>
                    </div>
                    <button
                      aria-label={`Remove key point ${index + 1}`}
                      className="rounded p-2 text-muted hover:bg-raised hover:text-alert"
                      onClick={() => change({ key_points: points.toSpliced(index, 1) })}
                    >
                      <X size={15} aria-hidden />
                    </button>
                  </li>
                ))}
              </ol>
            )}
            <AddBox
              label="Add a key point"
              placeholder="Write a point"
              maxLength={500}
              full={points.length >= MOST_ITEMS}
              onAdd={(point) => change({ key_points: [...points, point] })}
            />
          </section>

          <label className="block">
            <span className="block font-medium">Summary</span>
            <span className="mb-2 block text-muted">
              In your own words. SautiNexa does not write this for you.
            </span>
            <textarea
              className="field field-sizing-content min-h-32"
              maxLength={20_000}
              value={draft.summary}
              onChange={(event) => change({ summary: event.target.value })}
            />
          </label>
        </div>
      </Panel>

      <div className="flex min-h-0 flex-col gap-4">
        <Panel title="Save as a file" small>
          <div className="space-y-3 p-4">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                className="size-4 accent-gold"
                checked={withTranscript}
                onChange={(event) => setWithTranscript(event.target.checked)}
              />
              Include the transcript
            </label>
            <div className="flex flex-wrap gap-2">
              <button className="button-quiet" onClick={() => download("docx")}>
                <FileText size={15} aria-hidden /> Word file
              </button>
              <button className="button-quiet" onClick={() => download("pdf")}>
                <FileText size={15} aria-hidden /> PDF file
              </button>
            </div>
            <p className="text-muted">The file goes to your Downloads folder.</p>
          </div>
        </Panel>
        <Panel title="Scripture in this sermon">
          {record.passages.length === 0 ? (
            <NotYet icon={BookOpen}>Passages that you approve or project are kept here.</NotYet>
          ) : (
            <ul
              aria-label="Scripture in this sermon"
              className="min-h-0 flex-1 space-y-4 overflow-y-auto p-4 max-xl:max-h-[60dvh]"
            >
              {record.passages.map((passage) => (
                <li key={`${passage.label} ${passage.translation}`}>
                  <h3 className="font-semibold">
                    {passage.label}{" "}
                    <span className="font-normal text-muted">
                      {passage.translation}
                      {passage.projected && ", projected"}
                    </span>
                  </h3>
                  <p lang={passage.language} className="mt-1 leading-relaxed">
                    {passage.verses.map((verse) => (
                      <span key={verse.number}>
                        <sup className="text-muted">{verse.number}</sup> {verse.text}{" "}
                      </span>
                    ))}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </Panel>
      </div>
    </div>
  );
}
