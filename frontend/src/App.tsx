import { AudioLines, Plus, Search, Settings } from "lucide-react";
import { useEffect, useState } from "react";
import {
  type Church,
  createChurch,
  createService,
  listChurches,
  listServices,
  type Service,
} from "./api";
import { EntryForm, Field } from "./components/EntryForm";
import { ServiceList } from "./components/ServiceList";
import { SermonsPage } from "./components/SermonsPage";
import { SettingsPage } from "./components/SettingsPage";
import { StatusBar } from "./components/StatusBar";
import { type Tab, Workspace } from "./components/Workspace";
import { CloudNotice } from "./components/CloudNotice";
import { useHealth } from "./useHealth";
import { useListening } from "./useListening";

const SAVED_CHURCH = "sautinexa.church";

/** The time now, in the format that a date and time box expects. */
function localNow(): string {
  const now = new Date();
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

export default function App() {
  const health = useHealth();
  const ready = health?.status === "ok";
  // Kept here, so listening carries on even if the panels are redrawn.
  const listening = useListening();
  const busy = listening.phase !== "idle";

  const [churches, setChurches] = useState<Church[] | null>(null);
  const [churchId, setChurchId] = useState(() => localStorage.getItem(SAVED_CHURCH));
  const [services, setServices] = useState<Service[] | null>(null);
  const [serviceId, setServiceId] = useState<string | null>(null);
  const [adding, setAdding] = useState<"church" | "service" | null>(null);
  const [tab, setTab] = useState<Tab>("live");
  const [finding, setFinding] = useState(false);
  const [settings, setSettings] = useState(false);
  const [loadError, setLoadError] = useState("");

  const church = churches?.find((c) => c.id === churchId) ?? churches?.[0];
  const service = services?.find((s) => s.id === serviceId) ?? services?.[0];
  const activeChurchId = church?.id;

  // Load again whenever the backend comes back, in case something was missed.
  useEffect(() => {
    if (!ready) return;
    setLoadError("");
    listChurches().then(setChurches, (problem: Error) => setLoadError(problem.message));
  }, [ready]);

  useEffect(() => {
    if (!ready || !activeChurchId) return;
    let outdated = false;
    listServices(activeChurchId).then(
      (found) => !outdated && setServices(found),
      (problem: Error) => !outdated && setLoadError(problem.message),
    );
    return () => {
      outdated = true;
    };
  }, [ready, activeChurchId]);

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

  async function addService(values: FormData) {
    if (!church) return;
    const startsAt = new Date(String(values.get("starts_at")));
    const created = await createService(church.id, String(values.get("name")), startsAt);
    setServices(await listServices(church.id));
    setServiceId(created.id);
    setAdding(null);
  }

  function mainArea() {
    if (health === undefined) return <p className="m-auto text-muted">Starting SautiNexa…</p>;
    if (health === null)
      return (
        <Message title="The backend is not running">
          Close the PowerShell window that started SautiNexa, then run scripts\start.ps1 again. This
          page reconnects by itself.
        </Message>
      );
    if (!ready)
      return (
        <Message title="The database is not ready">
          Close SautiNexa and run scripts\start.ps1 again, which updates the database. If this
          message stays, copy the red text from the PowerShell window so it can be diagnosed.
        </Message>
      );
    if (settings) return (
        <SettingsPage church={church} listening={busy} onClose={() => setSettings(false)} />
      );
    if (loadError) return <Message title="Your records did not load">{loadError}</Message>;
    if (!churches) return <p className="m-auto text-muted">Loading churches…</p>;

    if (adding === "church" || !church)
      return (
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

    if (!services) return <p className="m-auto text-muted">Loading services…</p>;

    if (adding === "service" || !service)
      return (
        <EntryForm
          key="service"
          title={service ? "New service" : "Add your first service"}
          hint={`Transcripts and scripture for ${church.name} will be kept under each service.`}
          submitLabel="Save service"
          onSubmit={addService}
          onCancel={service && (() => setAdding(null))}
        >
          <Field label="Service name" name="name" autoFocus />
          <Field
            label="Date and start time"
            name="starts_at"
            type="datetime-local"
            defaultValue={localNow()}
          />
        </EntryForm>
      );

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
          onChurchChange={(changed) =>
            setChurches(churches.map((c) => (c.id === changed.id ? changed : c)))
          }
        />
      </div>
    );
  }

  return (
    <div className="flex min-h-dvh flex-col lg:h-dvh">
      <header className="flex flex-wrap items-center gap-x-6 gap-y-2 border-b border-line bg-panel px-4 py-2.5">
        <p className="flex items-center gap-2 text-base font-semibold">
          <AudioLines className="text-gold" size={20} aria-hidden /> SautiNexa
        </p>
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
            <button
              className="button-quiet shrink-0"
              disabled={busy || settings}
              onClick={() => setAdding("church")}
            >
              <Plus size={15} aria-hidden /> Add church
            </button>
          </div>
        )}
        {ready && service && !adding && !finding && !settings && (
          <button className="button-quiet" onClick={() => setFinding(true)}>
            <Search size={15} aria-hidden /> Find a sermon
          </button>
        )}
        {ready && !settings && (
          <button className="button-quiet" onClick={() => setSettings(true)}>
            <Settings size={15} aria-hidden /> Settings
          </button>
        )}
      </header>
      {ready && church && !settings && (
        <CloudNotice key={church.id} church={church} onOpen={() => setSettings(true)} />
      )}
      <main className="flex min-h-0 flex-1 lg:overflow-y-auto">{mainArea()}</main>
      <StatusBar health={health} listening={busy} />
    </div>
  );
}
