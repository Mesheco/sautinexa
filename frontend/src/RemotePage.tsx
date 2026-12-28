import { ChevronLeft, ChevronRight, Eye, EyeOff, Plus, Smartphone, X } from "lucide-react";
import { type FormEvent, useCallback, useEffect, useState } from "react";
import {
  addPassage,
  changeScreen,
  type Church,
  correctPassage,
  type Decision,
  decide,
  type Detection,
  getDetections,
  listChurches,
  listServices,
  project,
  type ScreenAction,
  type Service,
  signOut,
} from "./api";
import { NotYet } from "./components/Panel";
import { ScriptureCard } from "./components/ScriptureCard";
import { Slide } from "./components/Slide";
import { useSession } from "./session";
import { useScreen } from "./useScreen";

const LOOK_EVERY_MS = 3000;
const formatDay = new Intl.DateTimeFormat(undefined, { day: "numeric", month: "short" });

/** The remote control for a phone: what is on the screen, and the buttons that change it. */
export function RemotePage() {
  const [churches, setChurches] = useState<Church[] | null>(null);
  const [chosen, setChosen] = useState("");
  const [problem, setProblem] = useState("");
  const { update, name, username } = useSession();
  const church = churches?.find((one) => one.id === chosen) ?? churches?.[0];

  useEffect(() => {
    document.title = "SautiNexa remote";
    listChurches().then(setChurches, (error: Error) => setProblem(error.message));
  }, []);

  // Keeps the phone awake during the sermon, where the browser allows it.
  useEffect(() => {
    let lock: WakeLockSentinel | undefined;
    const stayAwake = async () => {
      if (document.visibilityState === "visible")
        lock = await navigator.wakeLock?.request("screen").catch(() => undefined);
    };
    stayAwake();
    document.addEventListener("visibilitychange", stayAwake);
    return () => {
      document.removeEventListener("visibilitychange", stayAwake);
      lock?.release();
    };
  }, []);

  function leave() {
    if (!username && !window.confirm("Disconnect this phone? You need a new code to connect again."))
      return;
    signOut().then(update, (error: Error) => setProblem(error.message));
  }

  return (
    <div className="mx-auto flex h-dvh max-w-xl flex-col text-base">
      <header className="flex items-center gap-3 on-navy border-b border-line bg-panel px-4 py-2 text-ink">
        <Smartphone className="shrink-0 text-gold" size={18} aria-hidden />
        {churches && churches.length > 1 ? (
          <select
            aria-label="Church"
            className="field min-w-0 flex-1 py-1.5"
            value={church?.id}
            onChange={(event) => setChosen(event.target.value)}
          >
            {churches.map((one) => (
              <option key={one.id} value={one.id}>
                {one.name}
              </option>
            ))}
          </select>
        ) : (
          <h1 className="min-w-0 flex-1 truncate font-semibold">{church?.name ?? "SautiNexa"}</h1>
        )}
        <button className="shrink-0 py-2 text-sm text-muted underline underline-offset-2" onClick={leave}>
          {username ? "Sign out" : "Disconnect"}
          <span className="sr-only"> {name}</span>
        </button>
      </header>
      {problem && (
        <p role="alert" className="px-4 py-2 text-alert">
          {problem}
        </p>
      )}
      {church && <Controls key={church.id} church={church} />}
      {churches?.length === 0 && (
        <NotYet icon={Smartphone}>There is no church here that you may control.</NotYet>
      )}
    </div>
  );
}

function Controls({ church }: { church: Church }) {
  const { may } = useSession();
  const mayApprove = may("approver", church.id);
  const { state, connected } = useScreen(church.id, "operator");
  const [services, setServices] = useState<Service[] | null>(null);
  const [serviceId, setServiceId] = useState("");
  const [detections, setDetections] = useState<Detection[]>([]);
  const [typed, setTyped] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");

  const slide = state?.slide;
  // Follow the service that is on the screen, until somebody chooses another one.
  const service =
    services?.find((one) => one.id === (serviceId || slide?.service_id)) ?? services?.[0];

  useEffect(() => {
    const look = () => listServices(church.id).then(setServices, () => undefined);
    look();
    const timer = setInterval(look, LOOK_EVERY_MS * 10);
    return () => clearInterval(timer);
  }, [church.id]);

  const load = useCallback(async () => {
    if (service) setDetections(await getDetections(service));
    // The list of services is loaded again often, and only another service matters here.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [service?.id]);

  useEffect(() => {
    setDetections([]);
    const look = () => load().catch(() => undefined);
    look();
    const timer = setInterval(look, LOOK_EVERY_MS);
    return () => clearInterval(timer);
  }, [load]);

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setProblem("");
    try {
      await action();
    } catch (error) {
      setProblem((error as Error).message);
    }
    setBusy(false);
  }

  const press = (action: ScreenAction) =>
    run(() => changeScreen(church.id, action, state!.version));

  async function change(detection: Detection, status: Decision) {
    try {
      await decide(service!, detection, status);
    } finally {
      await load();
    }
  }

  function add(event: FormEvent) {
    event.preventDefault();
    run(async () => {
      await addPassage(service!, typed);
      setTyped("");
      await load();
    });
  }

  const newest = [...detections].reverse();
  const card = (detection: Detection) => (
    <ScriptureCard
      key={detection.id}
      detection={detection}
      onScreen={
        slide?.detection_id !== detection.id ? null : state?.hidden ? "Hidden" : "On screen"
      }
      onDecide={mayApprove ? (status) => change(detection, status) : undefined}
      onProject={async () => {
        if (detection.status === "pending") await change(detection, "approved");
        await project(service!, detection);
      }}
      onCorrect={async (passage) => {
        await correctPassage(service!, detection, passage);
        await load();
      }}
    />
  );
  const waiting = newest.filter((d) => d.status === "pending");
  const approved = newest.filter((d) => d.status === "approved");
  const off = busy || !connected || !slide;
  const big = "button-quiet min-h-14 justify-center bg-raised text-lg";

  return (
    <>
      <div className="min-h-0 flex-1 space-y-4 overflow-y-auto p-4">
        {services && services.length > 0 && (
          <select
            aria-label="Service"
            className="field"
            value={service?.id}
            onChange={(event) => setServiceId(event.target.value)}
          >
            {services.map((one) => (
              <option key={one.id} value={one.id}>
                {one.name}, {formatDay.format(new Date(one.starts_at))}
              </option>
            ))}
          </select>
        )}
        {mayApprove && service && (
          <form onSubmit={add} className="flex gap-2">
            <input
              aria-label="Add a passage"
              className="field"
              placeholder="Such as Yohana 3:16"
              maxLength={80}
              required
              value={typed}
              onChange={(event) => setTyped(event.target.value)}
            />
            <button className="button-quiet shrink-0" disabled={busy}>
              <Plus size={16} aria-hidden /> Add
            </button>
          </form>
        )}
        {waiting.length > 0 && (
          <section>
            <h2 className="mb-2 text-sm font-semibold text-muted">Waiting for approval</h2>
            <ol className="space-y-3">{waiting.map(card)}</ol>
          </section>
        )}
        {approved.length > 0 ? (
          <section>
            <h2 className="mb-2 text-sm font-semibold text-muted">Ready to project</h2>
            <ol className="space-y-2">{approved.map(card)}</ol>
          </section>
        ) : (
          <p className="py-6 text-center text-muted">
            Passages appear here when they are approved.
          </p>
        )}
      </div>

      <footer className="space-y-3 border-t border-line bg-panel p-4 pb-[max(1rem,env(safe-area-inset-bottom))]">
        {!connected && state && (
          <p role="alert" className="text-alert">
            The church computer does not answer. Check that this phone is on the church Wi-Fi.
          </p>
        )}
        {problem && (
          <p role="alert" className="text-alert">
            {problem}
          </p>
        )}
        <div className="flex items-center gap-3">
          <div className="aspect-video w-32 shrink-0 overflow-hidden rounded border border-line bg-black">
            {state && <Slide churchId={church.id} state={state} />}
          </div>
          <p role="status" className="min-w-0">
            {!state ? (
              "Connecting…"
            ) : !slide ? (
              <span className="text-muted">Nothing on screen</span>
            ) : (
              <>
                <strong className="block font-semibold">{slide.label}</strong>
                <span className={state.hidden ? "text-gold" : "text-ok"}>
                  {state.hidden ? "Hidden" : "On screen"}
                </span>
                {slide.pages > 1 && (
                  <span className="text-muted">
                    , {slide.page} of {slide.pages}
                  </span>
                )}
              </>
            )}
          </p>
        </div>
        <div className="grid grid-cols-2 gap-3">
          <button
            className={big}
            aria-label="Previous slide"
            disabled={off || !slide?.previous}
            onClick={() => press("previous")}
          >
            <ChevronLeft size={22} aria-hidden /> Back
          </button>
          <button
            className={`${big} border-gold`}
            aria-label="Next slide"
            disabled={off || !slide?.next}
            onClick={() => press("next")}
          >
            Next <ChevronRight size={22} aria-hidden />
          </button>
          <button
            className="button-quiet min-h-11 justify-center"
            disabled={off}
            onClick={() => press(state?.hidden ? "show" : "hide")}
          >
            {state?.hidden ? <Eye size={16} aria-hidden /> : <EyeOff size={16} aria-hidden />}
            {state?.hidden ? "Show text" : "Hide text"}
          </button>
          <button
            className="button-quiet min-h-11 justify-center"
            disabled={off}
            onClick={() => press("clear")}
          >
            <X size={16} aria-hidden /> Clear
          </button>
        </div>
      </footer>
    </>
  );
}
