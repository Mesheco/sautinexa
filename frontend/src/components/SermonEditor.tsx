import { FileText, Lock, Send, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import {
  type Church,
  deleteSermon,
  type Language,
  listServices,
  sendPassages,
  type SermonDraft,
  sermonFileAddress,
  type Service,
} from "../api";
import { useSermon } from "../useSermon";
import { LineList } from "./LineList";
import { Panel } from "./Panel";
import { StudyPanel } from "./StudyPanel";
import { useTask } from "./useTask";

interface Props {
  church: Church;
  id: string;
  onSaved: (sermon: SermonDraft) => void;
  onDeleted: () => void;
}

/** Everything about one sermon, before it is preached. */
export function SermonEditor({ church, id, onSaved, onDeleted }: Props) {
  const { sermon, problem, saved, change, save, forget } = useSermon(church, id, onSaved);
  const [withNotes, setWithNotes] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const { busy, problem: refused, run } = useTask();

  if (!sermon)
    return problem ? (
      <p role="alert" className="text-alert">
        {problem}
      </p>
    ) : (
      <p className="text-muted">Loading the sermon…</p>
    );

  const text = (
    part: "message" | "body" | "application" | "prayer" | "private_notes",
    height: string,
    most: number,
  ) => ({
    className: `field field-sizing-content ${height}`,
    maxLength: most,
    value: sermon[part],
    onChange: (event: { target: { value: string } }) => change({ [part]: event.target.value }),
  });

  async function download() {
    if (!(await save())) return; // the file must have the newest words
    const link = document.createElement("a");
    link.href = sermonFileAddress(church, id, withNotes);
    link.download = "";
    link.click();
  }

  return (
    <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(24rem,30rem)]">
      <div className="space-y-4">
        <Panel
          title="Sermon"
          small
          action={
            <span role="status" className="ml-auto text-xs text-muted">
              {problem ? "" : saved ? "Saved" : "Saving…"}
            </span>
          }
        >
          <div className="space-y-5 p-4">
            {problem && (
              <p role="alert" className="flex flex-wrap items-center gap-3 text-alert">
                Your last change is not saved. {problem}
                <button className="button-quiet" onClick={save}>
                  Try again
                </button>
              </p>
            )}
            <div className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_12rem]">
              <label>
                <span className="mb-1.5 block font-medium">Sermon title</span>
                <input
                  className="field"
                  maxLength={160}
                  value={sermon.title}
                  onChange={(event) => change({ title: event.target.value })}
                />
              </label>
              <label>
                <span className="mb-1.5 block font-medium">Date</span>
                <input
                  type="date"
                  className="field"
                  value={sermon.preach_on ?? ""}
                  onChange={(event) => change({ preach_on: event.target.value || null })}
                />
              </label>
            </div>
            <label className="block">
              <span className="mb-1.5 block font-medium">Main message</span>
              <textarea
                placeholder="The whole sermon in one or two sentences"
                {...text("message", "min-h-16", 1_000)}
              />
            </label>
            <LineList
              title="Main points"
              thing="point"
              placeholder="Write a point"
              lines={sermon.points}
              onChange={(points) => change({ points })}
            />
            <label className="block">
              <span className="mb-1.5 block font-medium">Sermon text and illustrations</span>
              <textarea {...text("body", "min-h-48", 60_000)} />
            </label>
            <label className="block">
              <span className="mb-1.5 block font-medium">Application</span>
              <textarea
                placeholder="What should people do this week?"
                {...text("application", "min-h-20", 20_000)}
              />
            </label>
            <label className="block">
              <span className="mb-1.5 block font-medium">Closing prayer</span>
              <textarea {...text("prayer", "min-h-20", 20_000)} />
            </label>
          </div>
        </Panel>
        <Panel title="Private notes" small action={<Lock size={14} className="text-gold" aria-hidden />}>
          <div className="p-4">
            <label>
              <span className="mb-2 block text-muted">
                These are never sent to a service or shown on a screen.
              </span>
              <textarea
                aria-label="Private notes"
                {...text("private_notes", "min-h-28", 20_000)}
              />
            </label>
          </div>
        </Panel>
      </div>

      <div className="space-y-4">
        <StudyPanel
          church={church}
          passages={sermon.passages}
          onChange={(passages) => change({ passages })}
        />
        <SendPanel church={church} sermon={sermon} save={save} />
        <Panel title="Keep a copy" small>
          <div className="space-y-3 p-4">
            <p className="text-muted">
              Your sermons are only on this computer. They are not in the church’s backups or cloud
              sync, so save a Word file and keep it in your own safe place.
            </p>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                className="size-4 accent-gold"
                checked={withNotes}
                onChange={(event) => setWithNotes(event.target.checked)}
              />
              Include my private notes
            </label>
            <div className="flex flex-wrap gap-2">
              <button className="button-quiet" onClick={download}>
                <FileText size={15} aria-hidden /> Word file
              </button>
              <button className="button-quiet" onClick={() => setDeleting(true)}>
                <Trash2 size={15} aria-hidden /> Delete sermon
              </button>
            </div>
            {deleting && (
              <div className="flex flex-wrap items-center gap-3">
                <span>This cannot be undone.</span>
                <button
                  className="button-stop"
                  disabled={busy}
                  onClick={() =>
                    run(async () => {
                      forget();
                      await deleteSermon(church, id);
                      onDeleted();
                    })
                  }
                >
                  Delete for ever
                </button>
                <button className="button-quiet" onClick={() => setDeleting(false)}>
                  Cancel
                </button>
              </div>
            )}
            {refused && (
              <p role="alert" className="text-alert">
                {refused}
              </p>
            )}
          </div>
        </Panel>
      </div>
    </div>
  );
}

/** The bridge to the live service: only the passages cross it. */
function SendPanel(props: { church: Church; sermon: SermonDraft; save: () => Promise<boolean> }) {
  const { church, sermon, save } = props;
  const [services, setServices] = useState<Service[]>([]);
  const [serviceId, setServiceId] = useState("");
  const [language, setLanguage] = useState<Language>("sw");
  const [message, setMessage] = useState("");
  const { busy, problem, run } = useTask();
  const service = services.find((one) => one.id === serviceId) ?? services[0];

  useEffect(() => {
    run(async () => setServices(await listServices(church.id)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [church.id]);

  const send = () =>
    run(async () => {
      setMessage("");
      if (!service || !(await save())) return;
      const { sent, already_there: there } = await sendPassages(
        church,
        sermon.id,
        service.id,
        language,
      );
      setMessage(
        sent
          ? `${sent} sent to ${service.name}. ${sent === 1 ? "It waits" : "They wait"} there for approval.`
          : `Nothing new. ${there === 1 ? "The passage is" : "The passages are"} already there.`,
      );
    });

  return (
    <Panel title="Ready for the service" small>
      <div className="space-y-3 p-4">
        <p className="text-muted">
          Sends only the passages to the operator. Each one still waits for approval before the
          church can see it.
        </p>
        {services.length === 0 ? (
          <p>There is no service yet. The operator adds one on the church screens.</p>
        ) : (
          <>
            <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_9rem]">
              <label>
                <span className="mb-1.5 block font-medium">Service</span>
                <select
                  className="field"
                  value={service?.id}
                  onChange={(event) => setServiceId(event.target.value)}
                >
                  {services.map((one) => (
                    <option key={one.id} value={one.id}>
                      {one.name}, {new Date(one.starts_at).toLocaleDateString()}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                <span className="mb-1.5 block font-medium">Shown in</span>
                <select
                  className="field"
                  value={language}
                  onChange={(event) => setLanguage(event.target.value as Language)}
                >
                  <option value="sw">Kiswahili</option>
                  <option value="en">English</option>
                </select>
              </label>
            </div>
            <button
              className="button-primary inline-flex items-center gap-1.5"
              disabled={busy || sermon.passages.length === 0}
              onClick={send}
            >
              <Send size={15} aria-hidden /> Send the passages
            </button>
          </>
        )}
        {message && (
          <p role="status" className="font-medium text-ok">
            {message}
          </p>
        )}
        {problem && (
          <p role="alert" className="text-alert">
            {problem}
          </p>
        )}
      </div>
    </Panel>
  );
}
