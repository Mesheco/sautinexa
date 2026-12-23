import { Cloud, Copy, RefreshCw } from "lucide-react";
import { type FormEvent, type ReactNode, useEffect, useState } from "react";
import {
  answerCloud,
  type Church,
  type CloudQuestion,
  type CloudState,
  disconnectCloud,
  getCloud,
  getCloudCode,
  joinCloud,
  Refusal,
  setUpCloud,
  syncCloud,
} from "../api";
import { Panel } from "./Panel";

const LOOK_EVERY_MS = 5000;
const formatTime = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

const FIELDS: Record<CloudQuestion["field"], string> = {
  name: "Church name",
  location: "Town or city",
  title: "Sermon title",
  preacher: "Preacher",
  summary: "Summary",
  topics: "Topics",
  key_points: "Key points",
};

const words = (value: CloudQuestion["mine"]) =>
  (Array.isArray(value) ? value.join("\n") : value) || "(empty)";

function Question(props: {
  question: CloudQuestion;
  busy: boolean;
  onKeep: (keep: "mine" | "theirs") => void;
}) {
  const { question, busy, onKeep } = props;
  const versions = [
    { keep: "mine", from: "This computer", value: question.mine },
    { keep: "theirs", from: question.device, value: question.theirs },
  ] as const;
  return (
    <li className="border-t border-line px-4 py-3">
      <p className="font-medium">
        {FIELDS[question.field]}
        {question.service && <span className="text-muted">, {question.service}</span>}
      </p>
      <div className="mt-2 grid gap-3 sm:grid-cols-2">
        {versions.map(({ keep, from, value }) => (
          <div key={keep} className="flex flex-col rounded-md bg-raised p-3">
            <p className="text-muted wrap-anywhere">{from}</p>
            <p className="mt-1 mb-3 max-h-40 flex-1 overflow-y-auto whitespace-pre-wrap wrap-anywhere">
              {words(value)}
            </p>
            <button
              className="button-quiet self-start"
              disabled={busy}
              aria-label={`Keep the version from ${from}`}
              onClick={() => onKeep(keep)}
            >
              Keep this
            </button>
          </div>
        ))}
      </div>
    </li>
  );
}

interface Props {
  church: Church | undefined;
  listening: boolean;
  /** Records on this computer changed, so the other pages are out of date. */
  onReceived: () => void;
  /** Only the owner, at this computer, connects and disconnects. */
  owner: boolean;
}

export function CloudPanel({ church, listening, onReceived, owner }: Props) {
  const [cloud, setCloud] = useState<CloudState | null>(null);
  const [form, setForm] = useState<"set-up" | "join" | "disconnect" | null>(null);
  const [offerNewCode, setOfferNewCode] = useState(false);
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState("");
  const [message, setMessage] = useState("");
  const [problem, setProblem] = useState("");

  function show(next: CloudState) {
    if (cloud && next.received > cloud.received) onReceived();
    setCloud(next);
  }

  useEffect(() => {
    if (!church) return;
    let stopped = false;
    const look = () =>
      getCloud(church).then(
        (found) => !stopped && setCloud(found),
        (error: Error) => !stopped && setProblem(error.message),
      );
    look();
    const timer = setInterval(look, LOOK_EVERY_MS);
    return () => {
      stopped = true;
      clearInterval(timer);
    };
  }, [church]);

  async function run(doing: string, action: () => Promise<void>) {
    setBusy(doing);
    setMessage("");
    setProblem("");
    try {
      await action();
    } catch (error) {
      setProblem((error as Error).message);
      setOfferNewCode(error instanceof Refusal && error.status === 412);
    }
    setBusy("");
  }

  function setUp(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!church) return;
    const values = new FormData(event.currentTarget);
    run("Preparing the online database. The first time can take a few minutes…", async () => {
      show(await setUpCloud(church, String(values.get("address")), offerNewCode));
      setForm(null);
      setCode("");
      setOfferNewCode(false);
    });
  }

  function join(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    run("Bringing the records. This can take a few minutes…", async () => {
      const joined = await joinCloud(String(values.get("code")));
      onReceived();
      setForm(null);
      setMessage(`${joined.name} is now on this computer. Press Back to see it.`);
    });
  }

  const sync = (which: Church) =>
    run("Comparing the records…", async () => show(await syncCloud(which)));

  const showCode = (which: Church) =>
    run("", async () => setCode((await getCloudCode(which)).code));

  async function copyCode() {
    await navigator.clipboard.writeText(code);
    setMessage("Copied. Paste it on the other computer, then delete it from any message.");
  }

  const disconnect = (which: Church, deleteCopy: boolean) =>
    run("Disconnecting…", async () => {
      show(await disconnectCloud(which, deleteCopy));
      setForm(null);
      setCode("");
      setMessage(
        deleteCopy
          ? "The online copy was deleted. Everything is still on this computer."
          : "This computer is disconnected. The online copy is still there.",
      );
    });

  const working = Boolean(busy) || Boolean(cloud?.running);
  const state = cloud?.state ?? "off";
  const formBox = (children: ReactNode) => (
    <div className="border-t border-line px-4 py-3">{children}</div>
  );
  const close = (
    <button type="button" className="button-quiet" disabled={working} onClick={() => setForm(null)}>
      Cancel
    </button>
  );

  return (
    <Panel title={church ? `Cloud sync for ${church.name}` : "Cloud sync"} small>
      <div className="space-y-2 px-4 py-3">
        <p>
          Keeps this church the same on several computers, through a private online database. Without
          internet everything still works, and changes are sent later. Sound is never sent.
        </p>
        {state === "on" && (
          <p className="text-muted">
            {cloud?.last_synced_at
              ? `Last synced: ${formatTime.format(new Date(cloud.last_synced_at))}.`
              : "Not synced yet."}{" "}
            SautiNexa syncs by itself after you work, and every half hour.
          </p>
        )}
        {state === "paused" && (
          <p className="text-gold">
            Sync is paused, because a backup was restored. Press Connect again. SautiNexa will compare
            the restored records with the online copy, and ask you where the words are different.
          </p>
        )}
        {listening && <p className="text-muted">Sync waits until you press Stop.</p>}
        {(busy || message) && <p role="status">{busy || message}</p>}
        {!busy && !message && cloud?.message && (
          <p role="status" className={cloud.good ? "text-ok" : "text-gold"}>
            {cloud.message}
          </p>
        )}
        {problem && (
          <p role="alert" className="text-alert">
            {problem}
          </p>
        )}
        <div className="flex flex-wrap gap-2 pt-1">
          {church && state !== "off" && (
            <button
              className="button-quiet"
              disabled={working || listening}
              onClick={() => sync(church)}
            >
              <RefreshCw size={15} aria-hidden /> {state === "on" ? "Sync now" : "Connect again"}
            </button>
          )}
          {owner && church && state === "on" && (
            <button className="button-quiet" disabled={working} onClick={() => showCode(church)}>
              Connect another computer
            </button>
          )}
          {owner && church && state === "off" && (
            <button
              className="button-quiet"
              disabled={working || listening}
              onClick={() => setForm("set-up")}
            >
              <Cloud size={15} aria-hidden /> Put this church online
            </button>
          )}
          {owner && (
            <button
              className="button-quiet"
              disabled={working || listening}
              onClick={() => setForm("join")}
            >
              I have a connection code
            </button>
          )}
          {owner && church && state !== "off" && (
            <button
              className="button-quiet"
              disabled={working}
              onClick={() => setForm("disconnect")}
            >
              Disconnect
            </button>
          )}
        </div>
      </div>

      {code &&
        state === "on" &&
        formBox(
          <>
            <p>
              On the other computer, open Settings, press “I have a connection code”, and paste this.
            </p>
            <textarea
              readOnly
              aria-label="Connection code"
              className="field mt-2 h-24 font-mono text-xs"
              value={code}
            />
            <p className="mt-2 text-gold">
              This is a password. Anyone who has it can read and change this church’s records.
            </p>
            <div className="mt-3 flex gap-3">
              <button className="button-quiet" onClick={copyCode}>
                <Copy size={15} aria-hidden /> Copy
              </button>
              <button className="button-quiet" onClick={() => setCode("")}>
                Hide
              </button>
            </div>
          </>,
        )}

      {form === "set-up" &&
        formBox(
          <form onSubmit={setUp} className="space-y-3">
            <label className="block">
              <span className="mb-1.5 block font-medium">Connection string from Neon</span>
              <input
                className="field"
                name="address"
                type="password"
                autoComplete="off"
                required
                placeholder="postgresql://…"
              />
            </label>
            <p className="text-muted">
              SautiNexa uses it once and does not save it. The README explains where to find it.
            </p>
            <label className="flex gap-2">
              <input type="checkbox" required className="mt-1 shrink-0 accent-gold" />
              <span>
                The church agrees that its transcripts and records are kept online, on a server
                outside Kenya.
              </span>
            </label>
            {offerNewCode && (
              <p className="text-gold">
                Press the button again only if you want a new code. Every other computer of this
                church then needs the new one.
              </p>
            )}
            <div className="flex gap-3">
              <button className="button-primary" disabled={working}>
                {offerNewCode ? "Make a new code" : "Put online"}
              </button>
              {close}
            </div>
          </form>,
        )}

      {form === "join" &&
        formBox(
          <form onSubmit={join} className="space-y-3">
            <label className="block">
              <span className="mb-1.5 block font-medium">Connection code</span>
              <textarea
                className="field h-24 font-mono text-xs"
                name="code"
                required
                placeholder="SAUTINEXA1-…"
              />
            </label>
            <p className="text-muted">
              On the first computer, open Settings and press “Connect another computer” to see it.
            </p>
            <div className="flex gap-3">
              <button className="button-primary" disabled={working}>
                Connect
              </button>
              {close}
            </div>
          </form>,
        )}

      {form === "disconnect" &&
        church &&
        formBox(
          <>
            <p>
              The records stay on this computer. You can also delete the online copy, and then the
              other computers stop syncing too.
            </p>
            <div className="mt-3 flex flex-wrap gap-3">
              <button
                className="button-quiet"
                disabled={working}
                onClick={() => disconnect(church, false)}
              >
                Disconnect this computer
              </button>
              <button
                className="button-stop"
                disabled={working}
                onClick={() => disconnect(church, true)}
              >
                Also delete the online copy
              </button>
              {close}
            </div>
          </>,
        )}

      {cloud && cloud.questions.length > 0 && (
        <>
          <p className="border-t border-line px-4 pt-3 font-semibold text-gold">
            Two computers wrote different words. Which should stay?
          </p>
          <ul aria-label="Questions" className="[&>li:first-child]:border-t-0">
            {cloud.questions.map((question) => (
              <Question
                key={question.id}
                question={question}
                busy={working}
                onKeep={(keep) =>
                  run("", async () => {
                    show(await answerCloud(church!, question, keep));
                    onReceived();
                    setMessage("Saved. Every computer gets it at its next sync.");
                  })
                }
              />
            ))}
          </ul>
        </>
      )}
    </Panel>
  );
}
