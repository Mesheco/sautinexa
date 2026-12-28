import { LogOut, Moon, NotebookPen, Plus, Search, Settings, Sun } from "lucide-react";
import { useEffect, useState } from "react";
import {
  type Campus,
  changeService,
  type Church,
  createChurch,
  createService,
  type Health,
  listCampuses,
  listChurches,
  listServices,
  type Service,
  type ServiceDraft,
  signOut,
} from "./api";
import { EntryForm, Field } from "./components/EntryForm";
import { ServiceList } from "./components/ServiceList";
import { SermonsPage } from "./components/SermonsPage";
import { SettingsPage } from "./components/SettingsPage";
import { StatusBar } from "./components/StatusBar";
import { type Tab, Workspace } from "./components/Workspace";
import { CloudNotice } from "./components/CloudNotice";
import { Welcome, WelcomeCard } from "./components/Welcome";
import { useLook } from "./look";
import { SessionGate, useSession } from "./session";
import { useHealth } from "./useHealth";
import { useListening } from "./useListening";

const SAVED_CHURCH = "sautinexa.church";

/** A time in the format that a date and time box expects. */
function forBox(now: Date): string {
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
}

function Message({ title, children }: { title: string; children: string }) {
  return (
    <div role="alert" className="m-auto max-w-md p-6">
      <h2 className="text-2xl font-semibold">{title}</h2>
      <p className="mt-2 text-muted">{children}</p>
    </div>
  );
}

/** What to say while there is nothing to work with, or null when all is well. */
function trouble(health: Health | null | undefined) {
  if (health === undefined) return (
      <Welcome>
        <p className="w-full text-center text-muted">Starting SautiNexa…</p>
      </Welcome>
    );
  if (health === null)
    return (
      <Message title="The backend is not running">
        Close the black SautiNexa window if it is open, then start SautiNexa again. This page
        reconnects by itself.
      </Message>
    );
  if (health.status !== "ok")
    return (
      <Message title="The database is not ready">
        Close SautiNexa and start it again, which updates the database. If this message stays, copy
        the text from the black SautiNexa window so it can be diagnosed.
      </Message>
    );
  return null;
}

export default function App() {
  const health = useHealth();
  const waiting = (
    <div className="flex min-h-dvh flex-col">
      <main className="flex flex-1">{trouble(health) ?? trouble(undefined)}</main>
      <StatusBar health={health} listening={false} />
    </div>
  );
  return (
    <SessionGate waiting={waiting}>
      <Dashboard health={health} />
    </SessionGate>
  );
}

function Dashboard({ health }: { health: Health | null | undefined }) {
  const ready = health?.status === "ok";
  const session = useSession();
  const { look, change } = useLook();
  // Kept here, so listening carries on even if the panels are redrawn.
  const listening = useListening();
  const busy = listening.phase !== "idle";

  const [churches, setChurches] = useState<Church[] | null>(null);
  const [churchId, setChurchId] = useState(() => localStorage.getItem(SAVED_CHURCH));
  const [services, setServices] = useState<Service[] | null>(null);
  const [serviceId, setServiceId] = useState<string | null>(null);
  const [adding, setAdding] = useState<"church" | "service" | "change-service" | null>(null);
  const [campuses, setCampuses] = useState<Campus[]>([]);
  const [tab, setTab] = useState<Tab>("live");
  const [finding, setFinding] = useState(false);
  const [settings, setSettings] = useState(false);
  const [loadError, setLoadError] = useState("");

  const church = churches?.find((c) => c.id === churchId) ?? churches?.[0];
  const service = services?.find((s) => s.id === serviceId) ?? services?.[0];
  const activeChurchId = church?.id;
  const mayWork = session.may("operator", activeChurchId);
  const mayAdd = session.owner;

  // Load again whenever the backend comes back, in case something was missed.
  useEffect(() => {
    if (!ready) return;
    setLoadError("");
    listChurches().then(setChurches, (problem: Error) => setLoadError(problem.message));
  }, [ready]);

  const loadCampuses = (id: string) => listCampuses(id).then(setCampuses, () => setCampuses([]));

  useEffect(() => {
    if (!ready || !activeChurchId || !mayWork) return;
    let outdated = false;
    loadCampuses(activeChurchId);
    listServices(activeChurchId).then(
      (found) => !outdated && setServices(found),
      (problem: Error) => !outdated && setLoadError(problem.message),
    );
    return () => {
      outdated = true;
    };
  }, [ready, activeChurchId, mayWork]);

  function selectChurch(id: string) {
    localStorage.setItem(SAVED_CHURCH, id);
    setChurchId(id);
    setServices(null);
    setServiceId(null);
    setAdding(null);
    setFinding(false);
  }

  async function addChurch(values: FormData) {
    const created = await createChurch(String(values.get("name")), String(values.get("location")));
    setChurches(await listChurches());
    selectChurch(created.id);
  }

  const replaceChurch = (changed: Church) =>
    setChurches((earlier) => earlier?.map((c) => (c.id === changed.id ? changed : c)) ?? null);

  async function saveService(values: FormData) {
    if (!church) return;
    const draft: ServiceDraft = {
      name: String(values.get("name")),
      starts_at: new Date(String(values.get("starts_at"))).toISOString(),
      campus_id: String(values.get("campus_id") ?? "") || null,
    };
    const saved =
      adding === "change-service" && service
        ? await changeService(service, draft)
        : await createService(church.id, draft);
    setServices(await listServices(church.id));
    setServiceId(saved.id);
    setAdding(null);
  }

  function mainArea() {
    const wrong = trouble(health);
    if (wrong) return wrong;
    if (!session.may("operator"))
      return (
        <div className="m-auto max-w-md p-6">
          <h2 className="text-2xl font-semibold">Nothing to manage here</h2>
          <p className="mt-2 text-muted">
            Your account has no church yet, or this phone is only a remote control. Ask the person
            who manages SautiNexa.
          </p>
          <a className="mt-4 inline-block text-gold underline underline-offset-2" href="/remote">
            Open the remote control
          </a>
        </div>
      );
    if (settings)
      return (
        <SettingsPage
          church={church}
          listening={busy}
          onChurchChange={replaceChurch}
          onClose={() => {
            setSettings(false);
            if (church) loadCampuses(church.id);
          }}
        />
      );
    if (loadError) return <Message title="Your records did not load">{loadError}</Message>;
    if (!churches) return <p className="m-auto text-muted">Loading churches…</p>;

    if (adding === "church" || !church) {
      const form = (
        <EntryForm
          key="church"
          title={church ? "Add a church" : "Set up your church"}
          hint="This is saved on this computer only."
          submitLabel="Save church"
          onSubmit={addChurch}
          onCancel={church && (() => setAdding(null))}
        >
          <Field label="Church name" name="name" autoFocus />
          <Field label="Town or city" name="location" required={false} />
        </EntryForm>
      );
      if (church) return form;
      return (
        <Welcome>
          <WelcomeCard>{form}</WelcomeCard>
        </Welcome>
      );
    }

    if (!services) return <p className="m-auto text-muted">Loading services…</p>;

    if (adding === "service" || adding === "change-service" || !service) {
      const old = adding === "change-service" ? service : undefined;
      return (
        <EntryForm
          key={old?.id ?? "service"}
          title={old ? "Change this service" : service ? "New service" : "Add your first service"}
          hint={`Transcripts and scripture for ${church.name} will be kept under each service.`}
          submitLabel="Save service"
          onSubmit={saveService}
          onCancel={service && (() => setAdding(null))}
        >
          <Field label="Service name" name="name" defaultValue={old?.name} autoFocus />
          <Field
            label="Date and start time"
            name="starts_at"
            type="datetime-local"
            defaultValue={forBox(old ? new Date(old.starts_at) : new Date())}
          />
          {campuses.length > 0 && (
            <label className="block">
              <span className="mb-1.5 block font-medium">Campus</span>
              <select name="campus_id" className="field" defaultValue={old?.campus_id ?? ""}>
                <option value="">Not chosen</option>
                {campuses.map((campus) => (
                  <option key={campus.id} value={campus.id}>
                    {campus.name}
                  </option>
                ))}
              </select>
            </label>
          )}
        </EntryForm>
      );
    }

    if (finding)
      return (
        <SermonsPage
          key={church.id}
          churchId={church.id}
          onlyService={busy ? service.id : null}
          onOpen={(id) => {
            setServiceId(id);
            setTab("record");
            setFinding(false);
          }}
          onClose={() => setFinding(false)}
        />
      );

    return (
      <div className="grid w-full grid-cols-[minmax(0,1fr)] lg:grid-cols-[17rem_minmax(0,1fr)]">
        <ServiceList
          services={services}
          campuses={campuses}
          selectedId={service.id}
          locked={busy}
          onSelect={setServiceId}
          onAdd={() => setAdding("service")}
        />
        <Workspace
          church={church}
          service={service}
          listening={listening}
          tab={tab}
          onTab={setTab}
          onChurchChange={replaceChurch}
          onEdit={() => setAdding("change-service")}
        />
      </div>
    );
  }

  return (
    <div className="flex min-h-dvh flex-col lg:h-dvh">
      <header className="flex flex-wrap items-center gap-x-6 gap-y-2 on-navy border-b border-line bg-panel px-4 py-2 text-ink">
        <img
          src="/brand/name-on-dark.webp"
          width={480}
          height={131}
          alt="SautiNexa"
          className="h-11 w-auto"
        />
        {ready && churches && church && (
          <div className="flex min-w-0 items-center gap-2">
            <select
              aria-label="Church"
              className="field max-w-64 py-1.5"
              value={church.id}
              disabled={busy || settings}
              onChange={(event) => selectChurch(event.target.value)}
            >
              {churches.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.location ? `${c.name}, ${c.location}` : c.name}
                </option>
              ))}
            </select>
            {mayAdd && (
              <button
                className="button-quiet shrink-0"
                disabled={busy || settings}
                onClick={() => setAdding("church")}
              >
                <Plus size={15} aria-hidden /> Add church
              </button>
            )}
          </div>
        )}
        {ready && service && !adding && !finding && !settings && (
          <button className="button-quiet" onClick={() => setFinding(true)}>
            <Search size={15} aria-hidden /> Find a sermon
          </button>
        )}
        {ready && church && session.sign_in_on && session.may("pastor", church.id) && !busy && (
          <a className="button-quiet" href="/pastor">
            <NotebookPen size={15} aria-hidden /> Pastor’s Desk
          </a>
        )}
        {ready && !settings && mayWork && (
          <button className="button-quiet" onClick={() => setSettings(true)}>
            <Settings size={15} aria-hidden /> Settings
          </button>
        )}
        <button className="button-quiet ml-auto" onClick={change}>
          {look === "dark" ? <Sun size={15} aria-hidden /> : <Moon size={15} aria-hidden />}
          <span className="max-sm:sr-only">{look === "dark" ? "Light screen" : "Dark screen"}</span>
        </button>
        {ready && session.sign_in_on && (
          <button
            className="button-quiet"
            disabled={busy}
            onClick={() =>
              signOut().then(session.update, (problem: Error) => setLoadError(problem.message))
            }
          >
            <LogOut size={15} aria-hidden /> Sign out<span className="sr-only"> {session.name}</span>
          </button>
        )}
      </header>
      {ready && church && !settings && mayWork && (
        <CloudNotice
          key={church.id}
          church={church}
          mayChoose={session.may("admin", church.id)}
          onOpen={() => setSettings(true)}
        />
      )}
      <main className="flex min-h-0 flex-1 lg:overflow-y-auto">{mainArea()}</main>
      <StatusBar health={health} listening={busy} />
    </div>
  );
}
