import { LogOut, Moon, NotebookPen, Plus, Sun } from "lucide-react";
import { useEffect, useState } from "react";
import {
  type Church,
  listChurches,
  listDesk,
  type SermonLine,
  signOut,
  startSermon,
} from "./api";
import { NotYet } from "./components/Panel";
import { SermonEditor } from "./components/SermonEditor";
import { useTask } from "./components/useTask";
import { useLook } from "./look";
import { useSession } from "./session";

/** "2027-01-03" is a day and not a moment, so it must not move with the time zone. */
const written = (day: string) =>
  new Date(`${day}T12:00:00`).toLocaleDateString(undefined, {
    weekday: "short",
    day: "numeric",
    month: "short",
    year: "numeric",
  });

/** Where a pastor prepares sermons, apart from the operator's screens. */
export function DeskPage() {
  const { may, name, sign_in_on, update } = useSession();
  const { look, change } = useLook();
  const [churches, setChurches] = useState<Church[] | null>(null);
  const [chosen, setChosen] = useState("");
  const { problem, run } = useTask();
  const church = churches?.find((one) => one.id === chosen) ?? churches?.[0];

  useEffect(() => {
    document.title = "Pastor’s Desk, SautiNexa";
    run(async () =>
      setChurches((await listChurches()).filter((one) => sign_in_on && may("pastor", one.id))),
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div className="flex min-h-dvh flex-col lg:h-dvh">
      <header className="on-navy flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-line bg-panel px-4 py-2 text-ink">
        <img
          src="/brand/name-on-dark.webp"
          width={480}
          height={131}
          alt="SautiNexa"
          className="h-11 w-auto"
        />
        <h1 className="flex items-center gap-2 text-base font-semibold">
          <NotebookPen className="text-gold" size={18} aria-hidden /> Pastor’s Desk
        </h1>
        {churches && churches.length > 1 && (
          <select
            aria-label="Church"
            className="field w-auto max-w-64 py-1.5"
            value={church?.id}
            onChange={(event) => setChosen(event.target.value)}
          >
            {churches.map((one) => (
              <option key={one.id} value={one.id}>
                {one.name}
              </option>
            ))}
          </select>
        )}
        <a className="button-quiet ml-auto" href="/">
          Church Operations
        </a>
        <button className="button-quiet" onClick={change}>
          {look === "dark" ? <Sun size={15} aria-hidden /> : <Moon size={15} aria-hidden />}
          <span className="max-sm:sr-only">{look === "dark" ? "Light screen" : "Dark screen"}</span>
        </button>
        {sign_in_on && (
          <button className="button-quiet" onClick={() => run(async () => update(await signOut()))}>
            <LogOut size={15} aria-hidden /> Sign out<span className="sr-only"> {name}</span>
          </button>
        )}
      </header>
      {problem && (
        <p role="alert" className="px-4 py-2 text-alert">
          {problem}
        </p>
      )}
      <main className="flex min-h-0 flex-1">
        {church && <Desk key={church.id} church={church} />}
        {churches?.length === 0 && (
          <div className="m-auto max-w-md p-6">
            <h2 className="text-2xl font-semibold">
              {sign_in_on ? "This desk is for pastors" : "Turn sign-in on first"}
            </h2>
            <p className="mt-2 text-muted">
              {sign_in_on
                ? "Your account is not a pastor’s account. The person who manages SautiNexa can change that under Settings, People."
                : "Without accounts, anybody at this computer could read your sermons. Open the church screens, then Settings, and press Make the owner’s account."}
            </p>
          </div>
        )}
      </main>
    </div>
  );
}

function Desk({ church }: { church: Church }) {
  const [sermons, setSermons] = useState<SermonLine[] | null>(null);
  const [openId, setOpenId] = useState("");
  const { busy, problem, run } = useTask();
  const open = sermons?.find((one) => one.id === openId) ?? sermons?.[0];

  useEffect(() => {
    run(async () => setSermons(await listDesk(church)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [church.id]);

  const add = () =>
    run(async () => {
      const started = await startSermon(church);
      setSermons((earlier) => [started, ...(earlier ?? [])]);
      setOpenId(started.id);
    });

  return (
    <div className="grid w-full grid-cols-[minmax(0,1fr)] lg:grid-cols-[17rem_minmax(0,1fr)]">
      <nav
        aria-label="My sermons"
        className="on-navy flex min-h-0 flex-col border-line bg-booth text-ink max-lg:border-b lg:border-r"
      >
        <div className="flex items-center justify-between px-4 py-3">
          <h2 className="font-semibold">My sermons</h2>
          <button className="button-quiet" disabled={busy || !sermons} onClick={add}>
            <Plus size={15} aria-hidden /> New sermon
          </button>
        </div>
        <ul className="min-h-0 flex-1 space-y-1 overflow-y-auto px-2 pb-3 max-lg:max-h-48">
          {sermons?.map((one) => (
            <li key={one.id}>
              <button
                aria-current={one.id === open?.id}
                className="w-full rounded-md px-3.5 py-2.5 text-left hover:bg-raised aria-current:bg-raised aria-current:shadow-[inset_3px_0_0_var(--color-brass)]"
                onClick={() => setOpenId(one.id)}
              >
                <span className="block font-medium wrap-anywhere">
                  {one.title || "Sermon without a title"}
                </span>
                <span className="text-muted">
                  {one.preach_on ? written(one.preach_on) : "No date yet"}
                </span>
              </button>
            </li>
          ))}
        </ul>
      </nav>
      <div className="flex min-h-0 flex-col p-4 lg:overflow-y-auto">
        {problem && (
          <p role="alert" className="mb-3 text-alert">
            {problem}
          </p>
        )}
        {open && (
          <SermonEditor
            key={open.id}
            church={church}
            id={open.id}
            onSaved={(kept) =>
              setSermons((earlier) => earlier?.map((one) => (one.id === kept.id ? kept : one)) ?? null)
            }
            onDeleted={() =>
              setSermons((earlier) => earlier?.filter((one) => one.id !== open.id) ?? null)
            }
          />
        )}
        {sermons?.length === 0 && (
          <NotYet icon={NotebookPen}>
            Press New sermon to begin. Other accounts cannot open what you write.
          </NotYet>
        )}
      </div>
    </div>
  );
}
