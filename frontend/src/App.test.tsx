import { act, cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import App from "./App";
import type {
  Backup,
  Bible,
  Church,
  Campus,
  CloudState,
  Detection,
  Person,
  Phone,
  RecordDraft,
  ScreenState,
  SearchResult,
  Sermon,
  Service,
  Session,
  ServiceResults,
  SpeechModel,
  TranscriptLine,
  VoiceTest,
} from "./api";
import { openMicrophone } from "./microphone";
import { ProjectorPage } from "./ProjectorPage";
import { RemotePage } from "./RemotePage";
import { SessionGate } from "./session";

vi.mock("./microphone", async (original) => ({
  ...(await original<typeof import("./microphone")>()),
  listMicrophones: async () => [{ deviceId: "mixer", label: "Church mixer" }],
  openMicrophone: vi.fn(),
}));

// A small stand-in for the backend, so these tests need no server.
let backendRunning: boolean;
let databaseReady: boolean;
let churches: Church[];
let services: Service[];
let savedLines: TranscriptLine[];
let bibles: Bible[];
let detections: Detection[];
let modelsInstalled: boolean;
let deleteWorks: boolean;
let searchResults: SearchResult[];
let savedRecord: RecordDraft;
let recordSaves: number;
let recordWorks: boolean;
let suggested: { lines: number; topics: string[]; key_points: string[] };
let sermons: Sermon[];
let cloud: CloudState;
let cloudCalls: { url: string; data: unknown }[];
let alreadyOnline: boolean;
let backups: Backup[];
let backupCalls: string[];
let restoreProblem: string;
let speechModels: SpeechModel[];
let session: Session;
let people: Person[];
let phones: Phone[];
let campuses: Campus[];
let wifi: boolean;
let accessCalls: { url: string; method: string; data: unknown }[];
let screenCalls: { url: string; method?: string; data: unknown }[];

let voiceTests: VoiceTest[];
let results: ServiceResults;
const reading = { code: "english", title: "English", language: "en", text: "The rain has come." };
const swahili = { code: "kiswahili", title: "Kiswahili", language: "sw", text: "Mvua imenyesha." };

const reply = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });

async function fakeFetch(url: string, options?: RequestInit): Promise<Response> {
  if (!backendRunning) throw new TypeError("Failed to fetch");
  const data = typeof options?.body === "string" ? JSON.parse(options.body) : null;

  if (url === "/api/health")
    return reply(
      {
        status: databaseReady ? "ok" : "error",
        version: "0.11.0",
        database: { connected: true, up_to_date: databaseReady, revision: null },
      },
      databaseReady ? 200 : 503,
    );

  if (url.startsWith("/api/session") || /\/(people|phones|network|access-events|campuses)/.test(url))
    return access(url, options?.method ?? "GET", data);
  if (url === "/api/speech") return reply({ auto: modelsInstalled, en: modelsInstalled, sw: modelsInstalled, sheng: modelsInstalled });
  if (url.includes("/cloud")) {
    if (options?.method && options.method !== "GET") cloudCalls.push({ url, data });
    if (url.endsWith("/set-up")) {
      if (alreadyOnline && !data.replace)
        return reply({ detail: "This church is already online." }, 412);
      cloud = { ...cloud, state: "on", good: true, message: "Sent 12 records." };
    }
    if (url.endsWith("/code")) return reply({ code: "SAUTINEXA1-secret" });
    if (url.includes("/questions/")) cloud = { ...cloud, questions: [] };
    if (url.endsWith("/join")) return reply(churches[0]);
    return reply(cloud);
  }
  if (url.startsWith("/api/backups")) {
    if (!options?.method || options.method === "GET")
      return reply({ folder: "C:\\Users\\lyn\\SautiNexa Backups", backups });
    backupCalls.push(url);
    if (url.endsWith("/restore"))
      return restoreProblem ? reply({ detail: restoreProblem }, 409) : reply(null);
    const made = backupOf(url.endsWith("/file") ? "added" : "manual");
    backups = [made, ...backups];
    return reply(made, 201);
  }
  if (url.startsWith("/api/models")) {
    if (url.endsWith("/download"))
      speechModels = speechModels.map((m) => ({ ...m, task: "downloading", percent: 40 }));
    return reply({ models: speechModels, free_space: 5e10, old_files: 0 });
  }
  if (url === "/api/bibles") return reply(bibles);
  if (url.endsWith("/bibles")) {
    churches = churches.map((c) => ({ ...c, ...data }));
    detections = detections.map((d) => ({ ...d, translation: data.english_bible }));
    return reply(churches[0]);
  }
  if (url.includes("/record")) return record(url, data);
  if (url.includes("/sermons")) {
    const words = decodeURIComponent(url.split("words=")[1]);
    return reply(words ? sermons.filter((s) => s.matches.length) : sermons);
  }
  if (url.includes("/search")) return reply(searchResults);
  if (url.includes("/screen") || url.endsWith("/projection")) {
    screenCalls.push({ url, method: options?.method, data });
    return new Response(null, { status: 204 });
  }
  if (url.includes("/scripture")) return scripture(url, options?.method, data);
  if (options?.method === "DELETE") {
    if (!deleteWorks) return reply({ detail: "This line was already deleted" }, 404);
    savedLines = savedLines.filter((l) => !url.endsWith(`/transcript/${l.id}`));
    return new Response(null, { status: 204 });
  }
  if (url.endsWith("/transcript")) return reply(savedLines);
  if (url.includes("/transcript/")) {
    if (!data.text) return reply({ detail: "Type the right words" }, 422);
    const old = savedLines.find((l) => url.endsWith(l.id))!;
    const changed = { ...old, text: data.text, heard: old.text };
    savedLines = savedLines.map((l) => (l === old ? changed : l));
    return reply(changed);
  }
  if (url.endsWith("/voice-tests")) return reply({ readings: [reading, swahili], results: voiceTests });
  if (url.endsWith("/results")) {
    if (data) results = { ...results, ...data };
    return reply(results);
  }

  if (url === "/api/churches") {
    if (!data) return reply(churches);
    if (churches.some((c) => c.name === data.name))
      return reply({ detail: "A church with this name already exists" }, 409);
    const church = { id: `church-${churches.length + 1}`, ...data };
    churches = [...churches, church];
    return reply(church, 201);
  }

  const churchId = url.split("/")[3];
  if (!data) return reply(services.filter((s) => s.church_id === churchId));
  const service = { id: `service-${services.length + 1}`, church_id: churchId, ...data };
  services = [service, ...services];
  return reply(service, 201);
}

const everything: Session = {
  sign_in_on: false,
  away: false,
  signed_in: true,
  name: "",
  username: null,
  owner: true,
  churches: {},
};

const nobody: Session = { ...everything, sign_in_on: true, signed_in: false, owner: false };

/** Signing in, people, phones and campuses. */
function access(url: string, method: string, data: Record<string, string>) {
  if (method !== "GET") accessCalls.push({ url, method, data });
  if (url === "/api/session/phone") {
    if (data.code !== "GOODCODE") return reply({ detail: "This code was used already." }, 409);
    session = { ...nobody, away: true, signed_in: true, name: "Amani", churches: { c1: "remote" } };
  } else if (url === "/api/session/owner") {
    session = { ...everything, sign_in_on: true, name: data.name, username: data.username };
  } else if (url === "/api/session" && method === "DELETE") {
    session = nobody;
  } else if (url === "/api/session" && method === "PUT") {
    if (data.password !== "right") return reply({ detail: "The password is not right." }, 401);
    session = { ...nobody, signed_in: true, name: "Grace", username: "grace", churches: { c1: "operator" } };
  }
  if (url.startsWith("/api/session")) return reply(session);
  if (url === "/api/network") {
    if (data) wifi = Boolean(data.on);
    return reply({ on: wifi, problem: "", addresses: ["https://192.168.1.5:8443"] });
  }
  if (url.endsWith("/phones")) {
    if (method === "GET") return reply(phones);
    return reply({
      code: "GOOD-CODE",
      expires_at: "2026-12-27T06:05:00Z",
      links: [{ address: "https://192.168.1.5:8443/remote", square: "data:image/svg+xml,x" }],
    });
  }
  if (url.endsWith("/people")) {
    if (method === "PUT")
      people = [
        ...people,
        { ...data, id: "p2", you: false, can_set_password: true } as unknown as Person,
      ];
    return reply(method === "PUT" ? people.at(-1) : people);
  }
  if (url.endsWith("/campuses")) {
    if (method === "POST") campuses = [...campuses, { id: "k1", ...data } as unknown as Campus];
    return reply(method === "POST" ? campuses.at(-1) : campuses);
  }
  return new Response(null, { status: 204 });
}

const backupOf = (kind: Backup["kind"]): Backup => ({
  name: `sautinexa-${kind}-20261223-090000.zip`,
  kind,
  made_at: "2026-12-23T06:00:00Z",
  size: 250_000,
  app_version: "0.8.0",
  churches: 1,
  services: 4,
  lines: 1200,
});

const spoken = "Grace is not a reward for hard work.";

function record(url: string, data: Partial<RecordDraft> | null) {
  if (url.endsWith("/suggestions")) return reply(suggested);
  if (data) {
    if (!recordWorks) return reply({ detail: "The disk is full." }, 500);
    recordSaves += 1;
    savedRecord = { ...savedRecord, ...data };
  }
  return reply({
    ...savedRecord,
    key_points: savedRecord.key_points.map((text) => ({ text, word_for_word: text === spoken })),
    passages: [{ ...romans, projected: true }],
    lines: 12,
  });
}

function scripture(url: string, method = "GET", data: Record<string, string>) {
  if (method === "GET") return reply(detections);
  if (method === "POST") {
    if (!data.passage.includes(":")) return reply({ detail: "That passage was not found." }, 422);
    detections = [...detections, { ...romans, id: "typed", found_by: "operator", label: data.passage }];
    return reply(detections.at(-1), 201);
  }
  const old = detections.find((d) => url.endsWith(d.id))!;
  if (data.status === "approved" && data.seen !== `${old.label} ${old.translation}`)
    return reply({ detail: "This passage has just changed." }, 409);
  const changed = {
    ...old,
    ...(data.passage && { label: data.passage, certain: true, note: "", alternatives: [] }),
    ...(data.status && { status: data.status as Detection["status"] }),
  };
  detections = detections.map((d) => (d.id === old.id ? changed : d));
  return reply(changed);
}

const romans: Detection = {
  id: "d1",
  spoken_at: "2026-12-27T06:01:00Z",
  found_by: "reference",
  heard: "Romans 828",
  language: "en",
  label: "Romans 8:28",
  certain: false,
  note: "",
  alternatives: [],
  translation: "KJV",
  verses: [{ number: 28, text: "And we know that all things work together for good" }],
  status: "pending",
};

const bible = (code: string, name: string): Bible => ({
  code,
  name,
  language: "en",
  licence: "Public domain.",
  source: "eBible.org",
});

/** Stands in for the live connection. Tests decide what the backend says. */
class FakeSocket {
  static readonly CONNECTING = 0;
  static readonly OPEN = 1;
  /** The newest connection for live audio. */
  static latest: FakeSocket;
  /** The newest connection that follows the projector. */
  static screen: FakeSocket | undefined;
  readyState = 1;
  sent: unknown[] = [];
  onmessage?: (event: { data: string }) => void;
  onclose?: () => void;
  constructor(readonly url: string) {
    if (url.includes("/screen/live")) FakeSocket.screen = this;
    else FakeSocket.latest = this;
  }
  send(data: unknown) {
    this.sent.push(data);
  }
  close() {}
  says(message: object) {
    act(() => this.onmessage?.({ data: JSON.stringify(message) }));
  }
  closes() {
    act(() => this.onclose?.());
  }
}

const line = (id: string, text: string): TranscriptLine => ({
  id,
  spoken_at: "2026-12-27T06:01:00Z",
  language: "en",
  language_confidence: null,
  text,
  heard: null,
  sheng: [],
});

const closeMicrophone = vi.fn();
let microphone: Parameters<typeof openMicrophone>[1];

beforeEach(() => {
  session = everything;
  people = [];
  phones = [];
  campuses = [];
  wifi = true;
  accessCalls = [];
  savedLines = [];
  voiceTests = [];
  results = { rows: [], missed: null, wrong_on_screen: null };
  bibles = [bible("KJV", "King James Version"), bible("WEB", "World English Bible")];
  detections = [];
  modelsInstalled = true;
  deleteWorks = true;
  searchResults = [];
  screenCalls = [];
  cloud = {
    state: "off",
    running: false,
    message: "",
    good: null,
    received: 0,
    last_synced_at: null,
    questions: [],
  };
  cloudCalls = [];
  alreadyOnline = false;
  backups = [];
  backupCalls = [];
  restoreProblem = "";
  speechModels = [];
  savedRecord = { title: "", preacher: "", summary: "", topics: [], key_points: [] };
  recordSaves = 0;
  recordWorks = true;
  suggested = { lines: 12, topics: ["Grace"], key_points: [spoken] };
  sermons = [];
  closeMicrophone.mockClear();
  vi.mocked(openMicrophone).mockImplementation(async (_deviceId, events) => {
    microphone = events;
    return { deviceId: "mixer", close: closeMicrophone };
  });
  FakeSocket.screen = undefined;
  vi.stubGlobal("WebSocket", FakeSocket);
  backendRunning = true;
  databaseReady = true;
  churches = [];
  services = [];
  localStorage.clear();
  vi.stubGlobal("fetch", vi.fn(fakeFetch));
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const noChoice = { english_bible: null, kiswahili_bible: null };

const sunday = (id: string, churchId: string, name: string): Service => ({
  id,
  church_id: churchId,
  campus_id: null,
  name,
  starts_at: "2026-12-27T06:00:00Z",
});

test("a new user can set up a church and a service", async () => {
  const user = userEvent.setup();
  render(<App />);

  await user.type(await screen.findByLabelText("Church name"), "Neema Chapel");
  await user.click(screen.getByRole("button", { name: "Save church" }));
  await user.type(await screen.findByLabelText("Service name"), "Ibada ya kwanza");
  await user.click(screen.getByRole("button", { name: "Save service" }));

  expect(await screen.findByRole("heading", { name: "Ibada ya kwanza" })).toBeTruthy();
  expect(screen.getByText(/Connecting to the projector/)).toBeTruthy();
  expect(churches[0].location).toBeNull();
});

test("a refused church name shows the reason and allows another try", async () => {
  const user = userEvent.setup();
  churches = [{ id: "c1", name: "Neema Chapel", location: null, ...noChoice }];
  services = [sunday("s1", "c1", "Ibada")];
  render(<App />);

  await user.click(await screen.findByRole("button", { name: "Add church" }));
  await user.type(screen.getByLabelText("Church name"), "Neema Chapel");
  await user.click(screen.getByRole("button", { name: "Save church" }));

  expect((await screen.findByRole("alert")).textContent).toContain("already exists");
  expect(screen.getByRole<HTMLButtonElement>("button", { name: "Save church" }).disabled).toBe(
    false,
  );
});

test("switching church shows only that church's services", async () => {
  const user = userEvent.setup();
  churches = [
    { id: "c1", name: "First", location: null, ...noChoice },
    { id: "c2", name: "Second", location: null, ...noChoice },
  ];
  services = [sunday("s1", "c1", "Morning"), sunday("s2", "c2", "Evening")];
  render(<App />);

  expect(await screen.findByRole("heading", { name: "Morning" })).toBeTruthy();
  await user.selectOptions(screen.getByLabelText("Church"), "c2");

  expect(await screen.findByRole("heading", { name: "Evening" })).toBeTruthy();
  const list = screen.getByRole("navigation", { name: "Services" });
  expect(within(list).queryByText("Morning")).toBeNull();
});

test("the dashboard reconnects after the backend comes back", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  backendRunning = false;
  render(<App />);
  expect(await screen.findByText("The backend is not running")).toBeTruthy();

  backendRunning = true;
  await vi.advanceTimersByTimeAsync(5000);

  expect(await screen.findByText("Set up your church")).toBeTruthy();
});

test("a database problem is explained", async () => {
  databaseReady = false;
  render(<App />);

  expect(await screen.findByText("The database is not ready")).toBeTruthy();
  expect(screen.getByText("Needs updating")).toBeTruthy();
});

/** The connection that follows the projector, once the page has opened it. */
const projector = () =>
  vi.waitFor(() => {
    if (!FakeSocket.screen?.onmessage) throw new Error("Not connected yet");
    return FakeSocket.screen;
  });

async function openService() {
  const user = userEvent.setup();
  churches = [{ id: "c1", name: "Neema Chapel", location: null, ...noChoice }];
  services = [sunday("s1", "c1", "Morning"), sunday("s2", "c1", "Evening")];
  render(<App />);
  await screen.findByRole("heading", { name: "Morning" });
  await projector();
  return user;
}

const button = (name: string) => screen.getByRole<HTMLButtonElement>("button", { name });

async function startListening(user: ReturnType<typeof userEvent.setup>) {
  await vi.waitFor(() => expect(button("Start listening").disabled).toBe(false));
  await user.click(button("Start listening"));
  await vi.waitFor(() => expect(FakeSocket.latest?.onclose).toBeTruthy());
}

const shownLines = () =>
  within(screen.getByRole("list", { name: "Transcript lines" }))
    .getAllByRole("listitem")
    .map((item) => item.querySelector("p")?.textContent);

test("speech is sent to the backend and its words are shown", async () => {
  savedLines = [line("l1", "Welcome.")];
  const user = await openService();
  await user.selectOptions(screen.getByLabelText("Spoken language"), "sw");
  await startListening(user);
  const socket = FakeSocket.latest;
  expect(socket.url).toContain("/api/churches/c1/services/s1/listen?language=sw");

  const early = new ArrayBuffer(2);
  const audio = new ArrayBuffer(4);
  act(() => microphone.onAudio(early, 0.5)); // the speech models are still opening
  expect(socket.sent).toEqual([]);
  socket.says({ type: "ready" });
  act(() => microphone.onAudio(audio, 0.5));
  expect(socket.sent).toEqual([early, audio]);

  socket.says({ type: "status", speaking: true, behind_seconds: 0 });
  expect(screen.getByText("Hearing speech…")).toBeTruthy();
  socket.says({ type: "line", line: line("l2", "Karibuni.") });
  expect(shownLines()).toEqual(["Welcome.", "Karibuni."]);
  socket.says({ type: "line_changed", line: line("l2", "Karibuni,") });
  expect(shownLines()).toEqual(["Welcome.", "Karibuni,"]);

  await user.click(button("Stop"));
  expect(closeMicrophone).toHaveBeenCalled();
  expect(socket.sent.at(-1)).toBe("stop");
  socket.says({ type: "line", line: line("l3", "Amina.") });
  socket.says({ type: "done" });
  socket.closes();
  expect(shownLines()).toEqual(["Welcome.", "Karibuni,", "Amina."]);
  expect(button("Start listening")).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
});

test("the service cannot be changed while listening", async () => {
  const user = await openService();
  await startListening(user);
  FakeSocket.latest.says({ type: "ready" });

  expect(button("New service").disabled).toBe(true);
  expect(screen.getByRole<HTMLSelectElement>("combobox", { name: "Church" }).disabled).toBe(true);
  expect(screen.getByRole<HTMLButtonElement>("button", { name: /Evening/ }).disabled).toBe(true);
});

test("a blocked microphone is explained", async () => {
  vi.mocked(openMicrophone).mockRejectedValue(new DOMException("", "NotAllowedError"));
  const user = await openService();
  await vi.waitFor(() => expect(button("Start listening").disabled).toBe(false));
  await user.click(button("Start listening"));

  expect((await screen.findByRole("alert")).textContent).toContain("microphone is blocked");
  expect(button("Start listening").disabled).toBe(false);
});

test("a silent microphone and a slow computer are pointed out", async () => {
  const user = await openService();
  await startListening(user);
  FakeSocket.latest.says({ type: "ready" });
  const now = Date.now();
  vi.spyOn(Date, "now").mockReturnValue(now + 6000);
  act(() => microphone.onAudio(new ArrayBuffer(2), 0));
  expect(screen.getByRole("alert").textContent).toContain("No sound is coming");
  act(() => microphone.onAudio(new ArrayBuffer(2), 0.3));
  expect(screen.queryByRole("alert")).toBeNull();
  vi.mocked(Date.now).mockRestore();

  FakeSocket.latest.says({ type: "status", speaking: false, behind_seconds: 31.2 });
  expect(screen.getByText(/31 seconds behind/)).toBeTruthy();
});

test("unplugging the microphone or losing the backend is explained", async () => {
  const user = await openService();
  await startListening(user);
  FakeSocket.latest.says({ type: "ready" });
  act(() => microphone.onLost());
  expect(screen.getByRole("alert").textContent).toContain("microphone was disconnected");
  expect(FakeSocket.latest.sent).toEqual(["stop"]);
  FakeSocket.latest.says({ type: "done" });
  FakeSocket.latest.closes();

  const first = FakeSocket.latest;
  await user.click(button("Start listening"));
  await vi.waitFor(() => expect(FakeSocket.latest).not.toBe(first));
  FakeSocket.latest.says({ type: "ready" });
  FakeSocket.latest.closes();
  expect(screen.getByRole("alert").textContent).toContain("Earlier lines are saved");
});

test("missing speech models are explained", async () => {
  modelsInstalled = false;
  await openService();
  expect((await screen.findByRole("alert")).textContent).toContain("Settings");
  expect(button("Start listening").disabled).toBe(true);
});

test("speech that was left out is pointed out, and forgotten on the next start", async () => {
  const user = await openService();
  await startListening(user);
  const first = FakeSocket.latest;
  first.says({ type: "ready" });
  first.says({ type: "left_out" });
  expect(screen.getByRole("alert").textContent).toContain("One piece of speech was left out");
  first.says({ type: "left_out" });
  expect(screen.getByRole("alert").textContent).toContain("2 pieces of speech were left out");
  expect(screen.queryByRole("list", { name: "Transcript lines" })).toBeNull();
  first.says({ type: "done" });
  first.closes();

  await user.click(button("Start listening"));
  await vi.waitFor(() => expect(FakeSocket.latest).not.toBe(first));
  expect(screen.queryByRole("alert")).toBeNull();
});

test("the language is found automatically unless the operator chooses one", async () => {
  const user = await openService();
  await startListening(user);
  const socket = FakeSocket.latest;
  expect(socket.url).toContain("listen?language=auto");
  socket.says({ type: "ready" });
  const heard = { ...line("l1", "karibuni"), language: "sw", language_confidence: 0.99 };
  socket.says({ type: "line", line: heard });
  socket.says({ type: "line", line: { ...line("l2", "Hallelujah."), language_confidence: 0.6 } });

  expect(screen.getByTitle("Kiswahili").textContent).toBe("SW");
  expect(screen.getByTitle("Probably English, but not certain").textContent).toBe("EN?");
});

test("Sheng words are shown with their meaning when the operator expects Sheng", async () => {
  const user = await openService();
  await user.selectOptions(screen.getByLabelText("Spoken language"), "sheng");
  await startListening(user);
  const socket = FakeSocket.latest;
  expect(socket.url).toContain("listen?language=sheng");
  socket.says({ type: "ready" });
  const sheng = [{ word: "wasee", sw: "watu", en: "people, guys" }];
  socket.says({ type: "line", line: { ...line("l1", "Karibuni wasee."), language: "sw", sheng } });
  expect(screen.getByText("Sheng: wasee = watu (people, guys)")).toBeTruthy();
});

test("a saved line and a live line can be deleted, after a second click", async () => {
  savedLines = [line("l1", "Wrong."), line("l2", "Welcome.")];
  const user = await openService();
  await startListening(user);
  FakeSocket.latest.says({ type: "ready" });
  FakeSocket.latest.says({ type: "line", line: line("l3", "Also wrong.") });

  await user.click(button("Delete line: Wrong."));
  await user.click(button("Keep"));
  expect(shownLines()).toEqual(["Wrong.", "Welcome.", "Also wrong."]);

  for (const text of ["Wrong.", "Also wrong."]) {
    await user.click(button(`Delete line: ${text}`));
    await user.click(button("Delete"));
  }
  await vi.waitFor(() => expect(shownLines()).toEqual(["Welcome."]));
  expect(savedLines.map((l) => l.id)).toEqual(["l2"]);
});

test("a line that could not be deleted stays, with the reason", async () => {
  savedLines = [line("l1", "Welcome.")];
  deleteWorks = false;
  const user = await openService();
  await user.click(await screen.findByRole("button", { name: "Delete line: Welcome." }));
  await user.click(button("Delete"));

  expect(await screen.findByText("This line was already deleted")).toBeTruthy();
  expect(shownLines()).toEqual(["Welcome."]);
});

test("a line can be corrected, and says so", async () => {
  savedLines = [line("l1", "Turn to Romance."), line("l2", "Welcome.")];
  const user = await openService();
  await user.click(await screen.findByRole("button", { name: "Correct line: Turn to Romance." }));
  const box = screen.getByLabelText<HTMLTextAreaElement>("The right words");
  expect(box.value).toBe("Turn to Romance.");
  await user.clear(box);
  await user.type(box, "Turn to Romans.{Enter}");

  await vi.waitFor(() => expect(shownLines()).toEqual(["Turn to Romans.", "Welcome."]));
  expect(screen.getByTitle("SautiNexa heard: Turn to Romance.").textContent).toBe("Corrected");

  await user.click(button("Correct line: Welcome."));
  await user.type(screen.getByLabelText("The right words"), " Everyone{Escape}");
  expect(shownLines()).toEqual(["Turn to Romans.", "Welcome."]);
});

test("reading aloud shows which words were wrong", async () => {
  const user = await openService();
  await user.click(button("Check accuracy"));
  expect(await screen.findByText(reading.text)).toBeTruthy();
  await user.click(button("Start reading"));
  await vi.waitFor(() => expect(FakeSocket.latest?.onclose).toBeTruthy());
  const { searchParams } = new URL(FakeSocket.latest.url);
  expect(searchParams.get("reading")).toBe("english");
  expect(searchParams.get("microphone")).toBe("Church mixer");
  FakeSocket.latest.says({ type: "ready" });
  FakeSocket.latest.says({ type: "left_out" });
  expect(screen.getByText(/One piece of speech was left out/)).toBeTruthy();
  expect(button("Check accuracy")).toBeTruthy();
  await user.click(button("I have finished"));
  expect(FakeSocket.latest.sent).toContain("stop");

  const outcome: VoiceTest = {
    id: "t1",
    made_at: "2026-12-23T08:00:00Z",
    app_version: "0.11.0",
    reading: "english",
    language: "auto",
    microphone: "Church mixer",
    total: 4,
    mistakes: 1,
    wrong_passages: 0,
    typical_delay_ms: 1500,
  };
  voiceTests = [outcome];
  FakeSocket.latest.says({
    type: "result",
    test: outcome,
    steps: [
      { kind: "same", said: "the", heard: "the" },
      { kind: "changed", said: "rain", heard: "train" },
    ],
    written: "The train.",
    missed: [],
    wrong: [],
  });
  FakeSocket.latest.says({ type: "done" });
  FakeSocket.latest.closes();

  expect(await screen.findByText("The train.")).toBeTruthy();
  expect((await screen.findByRole("status")).textContent).toBe(
    "1 of 4 words wrong (25 in every 100)",
  );
  expect(screen.getByText("rain").tagName).toBe("DEL");
  expect(screen.getByText("train").tagName).toBe("INS");
  const earlier = await screen.findByRole("list", { name: "Earlier results" });
  expect(earlier.textContent).toContain("words after 1.5 seconds, Church mixer");
  // Choosing another text puts it in place of the result.
  await user.click(button("Kiswahili"));
  expect(screen.getByText(swahili.text)).toBeTruthy();
  expect(screen.queryByText("train")).toBeNull();
  await user.selectOptions(screen.getByLabelText("Spoken language"), "en");
  expect(screen.getByRole("alert").textContent).toContain("Spoken language says English only");
  await user.selectOptions(screen.getByLabelText("Spoken language"), "auto");
  expect(screen.queryByRole("alert")).toBeNull();
  // Nothing of the test reaches the transcript.
  await user.click(button("Live service"));
  expect(screen.queryByRole("list", { name: "Transcript lines" })).toBeNull();
});

test("the results of a service can be completed and copied", async () => {
  results.rows = [{ label: "Listened for", value: "62 minutes", note: "" }];
  const user = await openService();
  await user.click(button("Check accuracy"));
  await user.type(
    await screen.findByLabelText("Passages the preacher used that SautiNexa missed"),
    "2",
  );
  await user.click(button("Save counts"));
  await vi.waitFor(() => expect(results.missed).toBe(2));
  expect(results.wrong_on_screen).toBeNull();

  await user.click(button("Copy all results"));
  expect(await navigator.clipboard.readText()).toContain("Listened for: 62 minutes");
});

const waiting = () =>
  within(screen.getByRole("list", { name: "Waiting for approval" }))
    .queryAllByRole("heading")
    .map((heading) => heading.textContent);

test("detected scripture arrives live, and is approved only by a click", async () => {
  const user = await openService();
  await startListening(user);
  FakeSocket.latest.says({ type: "ready" });
  detections = [romans];
  FakeSocket.latest.says({ type: "scripture", detection: romans });

  const card = await screen.findByRole("listitem", { name: "Romans 8:28" });
  expect(card.textContent).toContain("Check this one");
  expect(card.textContent).toContain("Romans 828");
  expect(card.textContent).toContain("all things work together for good");
  expect(screen.queryByRole("list", { name: "Approved" })).toBeNull();

  await user.click(button("Approve"));
  const approved = await screen.findByRole("list", { name: "Approved" });
  expect(approved.textContent).toContain("Romans 8:28");
  expect(waiting()).toEqual([]);

  await user.click(button("Undo Romans 8:28"));
  await vi.waitFor(() => expect(waiting()).toEqual(["Romans 8:28"]));
});

test("a passage that changed after it was read is shown again instead of approved", async () => {
  detections = [romans];
  const user = await openService();
  await screen.findByRole("heading", { name: "Romans 8:28" });
  detections = [{ ...romans, label: "Romans 8:28-29" }];
  await user.click(button("Approve"));

  expect(await screen.findByText("This passage has just changed.")).toBeTruthy();
  expect(waiting()).toEqual(["Romans 8:28-29"]);
});

test("another possibility or a typed correction replaces the passage", async () => {
  detections = [{ ...romans, label: "Genesis 1:12", alternatives: ["Genesis 11:2"] }];
  const user = await openService();
  await user.click(await screen.findByRole("button", { name: "Genesis 11:2" }));
  await vi.waitFor(() => expect(waiting()).toEqual(["Genesis 11:2"]));

  await user.click(button("Edit"));
  await user.clear(screen.getByLabelText("Correct passage"));
  await user.type(screen.getByLabelText("Correct passage"), "Genesis 1:1");
  await user.click(button("Change"));
  await vi.waitFor(() => expect(waiting()).toEqual(["Genesis 1:1"]));
});

test("a rejected passage is put away, but can be seen again", async () => {
  detections = [romans];
  const user = await openService();
  await user.click(await screen.findByRole("button", { name: "Reject" }));
  await user.click(await screen.findByRole("button", { name: "Show rejected (1)" }));
  expect(screen.getByRole("list", { name: "Rejected" }).textContent).toContain("Romans 8:28");
});

test("a passage can be typed, and a wrong one is explained", async () => {
  const user = await openService();
  const box = screen.getByLabelText("Add a passage");
  await user.type(box, "Hello");
  await user.click(button("Add"));
  expect(await screen.findByText("That passage was not found.")).toBeTruthy();

  await user.clear(box);
  await user.type(box, "John 3:16");
  await user.click(button("Add"));
  await vi.waitFor(() => expect(waiting()).toEqual(["John 3:16"]));
  expect(screen.queryByRole("alert")).toBeNull();
});

test("choosing another Bible changes the waiting passages", async () => {
  detections = [romans];
  const user = await openService();
  await user.selectOptions(await screen.findByLabelText("English Bible"), "WEB");
  await vi.waitFor(() =>
    expect(screen.getByRole("listitem", { name: "Romans 8:28" }).textContent).toContain("WEB"),
  );
  expect(churches[0].english_bible).toBe("WEB");
});

test("a verse that the Bible does not have cannot be approved", async () => {
  detections = [{ ...romans, verses: [] }];
  await openService();
  expect(await screen.findByText(/does not have that verse/)).toBeTruthy();
  expect(button("Approve").disabled).toBe(true);
});

test("a missing Bible is explained", async () => {
  bibles = [];
  await openService();
  expect((await screen.findByRole("alert")).textContent).toContain("No Bible is installed");
});

const emptyScreen: ScreenState = {
  version: 1,
  slide: null,
  hidden: false,
  style: {
    theme: "night",
    font: "clean",
    text_size: "large",
    both_languages: false,
    logo: null,
    background: null,
  },
  projectors: 0,
  obs: 0,
};

const romansOnScreen: ScreenState = {
  ...emptyScreen,
  version: 7,
  slide: {
    service_id: "s1",
    detection_id: "d1",
    label: "Romans 8:28",
    language: "en",
    translation: "KJV",
    translation_name: "King James Version",
    pieces: [{ verse: 28, text: "And we know that all things work together for good" }],
    second: null,
    page: 1,
    pages: 2,
    previous: "Romans 8:27",
    next: "Romans 8:28",
  },
};

test("an approved passage is projected, and is marked while it is on screen", async () => {
  detections = [{ ...romans, status: "approved" }];
  const user = await openService();
  (await projector()).says(emptyScreen);
  expect(screen.getByText(/Nothing on screen/)).toBeTruthy();
  await user.click(await screen.findByRole("button", { name: "Project Romans 8:28" }));
  expect(screenCalls).toEqual([
    { url: "/api/churches/c1/services/s1/scripture/d1/projection", method: "PUT", data: null },
  ]);

  (await projector()).says(romansOnScreen);
  expect(screen.getByRole("list", { name: "Approved" }).textContent).toContain("On screen");
  expect(screen.queryByRole("button", { name: "Undo Romans 8:28" })).toBeNull();
});

test("a guessed passage must be approved before it can be projected", async () => {
  detections = [romans];
  const user = await openService();
  await screen.findByRole("button", { name: "Approve" });
  expect(screen.queryByRole("button", { name: /project$/i })).toBeNull();
  await user.click(button("Approve"));
  expect(await screen.findByRole("button", { name: "Project Romans 8:28" })).toBeTruthy();
  expect(screenCalls).toEqual([]);
});

test("a certain passage can be approved and projected with one press", async () => {
  detections = [{ ...romans, certain: true }];
  const user = await openService();
  await user.click(await screen.findByRole("button", { name: "Approve and project" }));
  await vi.waitFor(() => expect(screenCalls).toHaveLength(1));
  expect(detections[0].status).toBe("approved");
});

test("a passage that changed is not projected with one press", async () => {
  detections = [{ ...romans, certain: true }];
  const user = await openService();
  await screen.findByRole("heading", { name: "Romans 8:28" });
  detections = [{ ...romans, certain: true, label: "Romans 8:28-29" }];
  await user.click(button("Approve and project"));
  expect(await screen.findByText("This passage has just changed.")).toBeTruthy();
  expect(screenCalls).toEqual([]);
});

test("the slide buttons say what they do to the slide that the operator sees", async () => {
  const user = await openService();
  (await projector()).says(romansOnScreen);
  for (const name of ["Next slide", "Previous slide", "Hide text", "Clear"])
    await user.click(button(name));
  expect(screenCalls.map((call) => call.data)).toEqual([
    { action: "next", version: 7 },
    { action: "previous", version: 7 },
    { action: "hide", version: 7 },
    { action: "clear", version: 7 },
  ]);
  (await projector()).says({ ...romansOnScreen, hidden: true });
  expect(button("Show text")).toBeTruthy();
  (await projector()).closes();
  expect(screen.getByRole("alert").textContent).toContain("connection to the projector was lost");
  expect(button("Next slide").disabled).toBe(true);
});

test("the look of the slides can be changed", async () => {
  const user = await openService();
  (await projector()).says(emptyScreen);
  await user.selectOptions(screen.getByLabelText("Theme"), "blue");
  await user.selectOptions(screen.getByLabelText("Text size"), "extra");
  expect(screenCalls.map((call) => call.data)).toEqual([{ theme: "blue" }, { text_size: "extra" }]);
  const picture = screen.getByRole<HTMLOptionElement>("option", { name: "My picture" });
  expect(picture.disabled).toBe(true); // there is no picture yet
});

test("Kiswahili and English can be shown together", async () => {
  const user = await openService();
  (await projector()).says(emptyScreen);
  await user.click(screen.getByLabelText("Show Kiswahili and English together"));
  expect(screenCalls.map((call) => call.data)).toEqual([{ both_languages: true }]);
  (await projector()).says({
    ...romansOnScreen,
    slide: {
      ...romansOnScreen.slide!,
      second: {
        label: "Warumi 8:28",
        language: "sw",
        translation: "NENO",
        translation_name: "Biblica Neno",
        pieces: [{ verse: 28, text: "Nasi twajua" }],
      },
    },
    style: { ...emptyScreen.style, both_languages: true },
  });
  const preview = screen.getByRole("img", { name: "On screen: Romans 8:28" });
  // Kiswahili stays on the left, whichever language the preacher used.
  expect(preview.textContent).toMatch(/Nasi twajua.*And we know.*Warumi 8:28.*Romans 8:28/);
});

test("a blocked projector window is explained", async () => {
  const user = await openService();
  (await projector()).says(emptyScreen);
  vi.stubGlobal("open", () => null);
  await user.click(button("Open projector window"));
  expect(screen.getByRole("alert").textContent).toContain("Allow pop-ups");
});

test("words that are not a passage are looked up in the Bibles", async () => {
  searchResults = [
    { label: "John 3:16", language: "en", translation: "KJV", text: "For God so loved the world" },
  ];
  const user = await openService();
  await user.type(screen.getByLabelText("Add a passage"), "so loved");
  await user.click(button("Add"));
  await user.click(await screen.findByRole("button", { name: /For God so loved/ }));
  await vi.waitFor(() => expect(waiting()).toEqual(["John 3:16"]));
  expect(screen.queryByRole("list", { name: "Search results" })).toBeNull();
});

test("the projector keeps the last slide when the connection drops", async () => {
  vi.stubGlobal("matchMedia", () => ({
    matches: true,
    addEventListener: () => {},
    removeEventListener: () => {},
  }));
  const { container } = render(<ProjectorPage churchId="c1" obs={false} />);
  expect((await projector()).url).toContain("/api/churches/c1/screen/live?view=projector");
  (await projector()).says(romansOnScreen);
  (await projector()).closes();
  expect(container.textContent).toContain("all things work together for good");
  expect(container.textContent).toContain("King James Version");
  expect(screen.queryByRole("button")).toBeNull(); // nothing for the congregation to see

  FakeSocket.screen = undefined;
  await vi.waitFor(() => expect(FakeSocket.screen).toBeTruthy(), 2000);
  (await projector()).says({ ...romansOnScreen, hidden: true });
  expect(container.textContent).not.toContain("all things");
});

// Sermon records

async function openRecord() {
  const user = await openService();
  await user.click(button("Sermon record"));
  await screen.findByLabelText("Sermon title");
  return user;
}

test("a record saves itself, and leaving the page keeps the last words", async () => {
  const user = await openRecord();
  expect(screen.getByText(/KJV, projected/)).toBeTruthy();

  await user.type(screen.getByLabelText("Sermon title"), "Living by grace");
  await vi.waitFor(() => expect(savedRecord.title).toBe("Living by grace"), 2000);
  expect(recordSaves).toBeLessThan(4); // not once for each letter
  expect(await screen.findByText("Saved")).toBeTruthy();

  await user.type(screen.getByLabelText("Preacher"), "Ngũgĩ");
  await user.click(button("Live service"));
  await user.click(button("Sermon record"));
  expect((await screen.findByLabelText<HTMLInputElement>("Preacher")).value).toBe("Ngũgĩ");
});

test("suggestions can be changed, and then they are no longer called word for word", async () => {
  const user = await openRecord();
  await user.click(button("Suggest topics and key points"));

  const point = await screen.findByLabelText<HTMLTextAreaElement>("Key point 1");
  expect(point.value).toBe(spoken);
  expect(await screen.findByText("Word for word from the transcript", {}, { timeout: 2000 })).toBeTruthy();
  expect(savedRecord.topics).toEqual(["Grace"]);

  await user.type(point, " Ever.");
  expect(screen.getByText("Written by hand")).toBeTruthy();
  await user.click(button("Suggest topics and key points"));
  await user.click(button("Remove key point 1"));
  await user.click(button("Remove topic: Grace"));
  await vi.waitFor(() => expect(savedRecord).toMatchObject({ topics: [], key_points: [spoken] }), 2000);
});

test("a record that cannot be saved says so, and no file is made from old words", async () => {
  const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
  const user = await openRecord();
  recordWorks = false;
  await user.type(screen.getByLabelText("Preacher"), "Grace");
  await user.click(button("Word file"));
  expect((await screen.findByRole("alert")).textContent).toContain("The disk is full.");
  expect(click).not.toHaveBeenCalled();

  recordWorks = true;
  await user.click(button("Try again"));
  await vi.waitFor(() => expect(screen.queryByRole("alert")).toBeNull());
  expect(savedRecord.preacher).toBe("Grace");

  await user.click(screen.getByLabelText("Include the transcript"));
  await user.click(button("PDF file"));
  await vi.waitFor(() => expect(click).toHaveBeenCalled());
  const link = click.mock.contexts[0] as HTMLAnchorElement;
  expect(link.href).toContain("/services/s1/record/file.pdf?transcript=false");
  click.mockRestore();
});

const sermon = (service: Service, title: string, text?: string): Sermon => ({
  service,
  title,
  preacher: "",
  topics: [],
  lines: 3,
  matches: text ? [{ where: "Transcript", text, spoken_at: null }] : [],
  more: 0,
});

test("a sermon is found by its words and opens on its record", async () => {
  sermons = [
    sermon(sunday("s1", "c1", "Morning"), ""),
    sermon(sunday("s2", "c1", "Evening"), "Living by grace", spoken),
  ];
  const user = await openService();
  await user.click(button("Find a sermon"));
  const list = await screen.findByRole("list", { name: "Sermons" });
  expect(await within(list).findAllByRole("listitem")).toHaveLength(2);

  await user.type(screen.getByLabelText("Words to find"), "grace{Enter}");
  expect(await screen.findByText(/1 sermon has “grace”/)).toBeTruthy();
  await user.click(within(list).getByRole("button", { name: /Living by grace/ }));

  expect(await screen.findByRole("heading", { name: "Evening" })).toBeTruthy();
  expect(await screen.findByLabelText("Sermon title")).toBeTruthy();
});

test("while listening, another sermon cannot be opened", async () => {
  sermons = [sermon(sunday("s1", "c1", "Morning"), ""), sermon(sunday("s2", "c1", "Evening"), "")];
  const user = await openService();
  await startListening(user);
  FakeSocket.latest.says({ type: "ready" });
  await user.click(button("Find a sermon"));

  await screen.findByRole("button", { name: /Evening/ });
  expect(screen.getByRole<HTMLButtonElement>("button", { name: /Evening/ }).disabled).toBe(true);
  await user.click(screen.getByRole("button", { name: /Morning/ }));
  // The words that arrived meanwhile are still there.
  FakeSocket.latest.says({ type: "line", line: line("l9", "Karibuni.") });
  await user.click(button("Live service"));
  expect(shownLines()).toEqual(["Karibuni."]);
});

test("the suggest button always answers", async () => {
  const user = await openRecord();
  const press = () => user.click(button("Suggest topics and key points"));
  suggested = { lines: 0, topics: [], key_points: [] };
  await press();
  expect(await screen.findByText(/no transcript yet/)).toBeTruthy();
  suggested = { lines: 1, topics: [], key_points: [] };
  await press();
  expect(await screen.findByText(/has only 1 line,/)).toBeTruthy();
  suggested = { lines: 12, topics: ["Grace"], key_points: [spoken] };
  await press();
  expect(await screen.findByText("Added 1 topic and 1 key point below.")).toBeTruthy();
  await press();
  expect(await screen.findByText(/Nothing new/)).toBeTruthy();
});

async function openSettings() {
  const user = await openService();
  await user.click(button("Settings"));
  await screen.findByText(/SautiNexa Backups/);
  return user;
}

test("a backup is made, and can be saved somewhere else", async () => {
  const user = await openSettings();
  expect(screen.getByText("There are no backups yet.")).toBeTruthy();
  await user.click(button("Back up now"));

  expect(await screen.findByText(/^Backup made: 1 church, 4 services, 1,200/)).toBeTruthy();
  const copy = screen.getByRole<HTMLAnchorElement>("link", { name: "Save a copy" });
  expect(copy.getAttribute("href")).toBe(
    "/api/backups/sautinexa-manual-20261223-090000.zip/file",
  );
});

test("a restore asks first, and explains a problem", async () => {
  backups = [backupOf("auto")];
  const user = await openSettings();
  await user.click(await screen.findByRole("button", { name: "Restore" }));
  const question = screen.getByRole("alertdialog");
  await user.click(within(question).getByRole("button", { name: "Cancel" }));
  expect(backupCalls).toEqual([]);

  restoreProblem = "This backup is damaged. Use another one.";
  await user.click(button("Restore"));
  await user.click(button("Replace everything"));
  expect((await screen.findByRole("alert")).textContent).toBe(restoreProblem);

  restoreProblem = "";
  await user.click(button("Restore"));
  await user.click(button("Replace everything"));
  expect(await screen.findByText(/^The backup was restored/)).toBeTruthy();
});

test("a backup file is added, but not restored by itself", async () => {
  const user = await openSettings();
  await user.upload(
    screen.getByLabelText("Add a backup file"),
    new File(["zip"], "backup.zip", { type: "application/zip" }),
  );
  expect(await screen.findByText(/Nothing has changed yet/)).toBeTruthy();
  expect(backupCalls).toEqual(["/api/backups/file"]);
});

test("while listening, nothing can be restored", async () => {
  backups = [backupOf("auto")];
  const user = await openService();
  await startListening(user);
  FakeSocket.latest.says({ type: "ready" });
  await user.click(button("Settings"));
  expect((await screen.findByRole<HTMLButtonElement>("button", { name: "Restore" })).disabled).toBe(
    true,
  );
  expect(button("Back up now").disabled).toBe(false);
});

test("a missing speech model can be downloaded", async () => {
  speechModels = [
    {
      name: "omnilingual-300m",
      description: "Kiswahili speech",
      licence: "Apache 2.0",
      download_size: 3e8,
      installed: false,
      removable: false,
      task: null,
      percent: null,
      message: "",
      good: null,
    },
  ];
  const user = await openSettings();
  expect(await screen.findByText("Not installed")).toBeTruthy();
  await user.click(button("Download"));
  expect(await screen.findByText("Downloading, 40%")).toBeTruthy();
  expect(button("Download").disabled).toBe(true);
});

test("a church is put online only after somebody agrees", async () => {
  const user = await openSettings();
  await user.click(button("Put this church online"));
  await user.type(screen.getByLabelText("Connection string from Neon"), "postgresql://a:b@c/d");
  await user.click(button("Put online"));
  expect(cloudCalls).toEqual([]); // the box is not ticked

  await user.click(screen.getByRole("checkbox"));
  await user.click(button("Put online"));
  expect(await screen.findByText("Sent 12 records.")).toBeTruthy();
  expect(cloudCalls[0].data).toMatchObject({ agreed: true, replace: false });

  await user.click(button("Connect another computer"));
  expect((await screen.findByLabelText<HTMLTextAreaElement>("Connection code")).value).toBe(
    "SAUTINEXA1-secret",
  );
});

test("a new code is made only when it is asked for", async () => {
  alreadyOnline = true;
  const user = await openSettings();
  await user.click(button("Put this church online"));
  await user.type(screen.getByLabelText("Connection string from Neon"), "postgresql://a:b@c/d");
  await user.click(screen.getByRole("checkbox"));
  await user.click(button("Put online"));
  expect((await screen.findByRole("alert")).textContent).toContain("already online");
  await user.click(button("Make a new code"));
  expect(await screen.findByText("Sent 12 records.")).toBeTruthy();
  expect(cloudCalls[1].data).toMatchObject({ replace: true });
});

test("the operator chooses between two titles", async () => {
  cloud = {
    ...cloud,
    state: "on",
    questions: [
      {
        id: "q1",
        field: "title",
        service: "Morning",
        mine: "Grace",
        theirs: "Neema",
        device: "OFFICE-PC",
      },
    ],
  };
  const user = await openService();
  await user.click(await screen.findByRole("button", { name: "Choose" }));
  const list = await screen.findByRole("list", { name: "Questions" });
  expect(within(list).getByText("Grace")).toBeTruthy();
  await user.click(button("Keep the version from OFFICE-PC"));
  expect(await screen.findByText(/^Saved\./)).toBeTruthy();
  expect(cloudCalls).toEqual([
    { url: "/api/churches/c1/cloud/questions/q1", data: { keep: "theirs" } },
  ]);
});

test("only the changed part of a record is sent", async () => {
  const user = await openRecord();
  // Meanwhile, sync brings a preacher from another computer.
  savedRecord = { ...savedRecord, preacher: "Pastor Amani" };
  await user.type(await screen.findByLabelText("Sermon title"), "Neema");
  await user.click(button("Live service"));
  await vi.waitFor(() => expect(savedRecord.title).toBe("Neema"));
  expect(savedRecord.preacher).toBe("Pastor Amani");
});

const neema: Church = { id: "c1", name: "Neema Chapel", location: null, ...noChoice };

test("somebody who is not signed in sees only the sign-in page", async () => {
  const user = userEvent.setup();
  session = nobody;
  churches = [neema];
  services = [sunday("s1", "c1", "Morning")];
  render(<App />);

  await user.type(await screen.findByLabelText("User name"), "grace");
  await user.type(screen.getByLabelText("Password"), "wrong");
  await user.click(button("Sign in"));
  expect((await screen.findByRole("alert")).textContent).toContain("not right");
  expect(screen.queryByText("Neema Chapel")).toBeNull();

  await user.clear(screen.getByLabelText("Password"));
  await user.type(screen.getByLabelText("Password"), "right");
  await user.click(button("Sign in"));
  expect(await screen.findByRole("heading", { name: "Morning" })).toBeTruthy();
});

test("an operator does not see what only others may do", async () => {
  session = { ...nobody, signed_in: true, name: "Grace", churches: { c1: "operator" } };
  const user = await openService();
  expect(screen.queryByRole("button", { name: "Add church" })).toBeNull();
  await user.click(button("Settings"));
  expect(await screen.findByRole("region", { name: "Phones and other computers" })).toBeTruthy();
  for (const name of ["People", "Church and campuses", "Backups", "Speech models"])
    expect(screen.queryByRole("region", { name })).toBeNull();
});

test("when the backend forgets this browser, it asks to sign in again", async () => {
  session = { ...nobody, signed_in: true, name: "Grace", churches: { c1: "operator" } };
  await openService();
  session = nobody;
  act(() => void window.dispatchEvent(new Event("sautinexa.signed-out")));
  expect(await screen.findByLabelText("User name")).toBeTruthy();
});

test("the first account turns sign-in on, and then people can be added", async () => {
  const user = await openService();
  await user.click(button("Settings"));
  await user.click(await screen.findByRole("button", { name: /Make the owner/ }));
  await user.type(screen.getByLabelText("Your name"), "Lyn");
  await user.type(screen.getByLabelText(/^User name/), "lyn");
  await user.type(screen.getByLabelText(/^Password/), "mlima-kenya-5199");
  await user.type(screen.getByLabelText("The same password again"), "mlima-kenya-5198");
  await user.click(button("Turn sign-in on"));
  expect((await screen.findByRole("alert")).textContent).toContain("different");
  expect(accessCalls).toEqual([]);
  await user.type(screen.getByLabelText("The same password again"), "{Backspace}9");
  await user.click(button("Turn sign-in on"));

  await user.click(await screen.findByRole("button", { name: "Add a person" }));
  await user.type(screen.getByLabelText("Name"), "Grace");
  await user.type(screen.getByLabelText(/^User name/), "grace");
  await user.type(screen.getByLabelText(/^First password/), "ziwa-victoria-1");
  await user.click(button("Add person"));
  const list = await screen.findByRole("list", { name: "People" });
  expect(await within(list).findByText("Grace")).toBeTruthy();
  expect(accessCalls.at(-1)?.data).toMatchObject({ username: "grace", role: "operator" });
});

test("a phone is connected with a square to scan", async () => {
  session = { ...everything, sign_in_on: true, name: "Lyn", username: "lyn" };
  const user = await openService();
  await user.click(button("Settings"));
  await user.click(await screen.findByRole("button", { name: "Connect a phone" }));
  await user.type(screen.getByLabelText("Whose phone is it?"), "Amani");
  await user.click(button("Show the code"));
  expect(await screen.findByRole("img", { name: "Square code to scan" })).toBeTruthy();
  expect(screen.getByText("GOOD-CODE")).toBeTruthy();

  phones = [{ id: "f1", name: "Amani", role: "remote", created_at: "2026-12-27T06:00:00Z" }];
  expect(
    await screen.findByText("The phone of Amani is connected.", {}, { timeout: 5000 }),
  ).toBeTruthy();
}, 10_000);

test("a campus can be added and chosen for a service", async () => {
  const user = await openService();
  await user.click(button("Settings"));
  await user.click(await screen.findByRole("button", { name: "Add campus" }));
  await user.type(screen.getByLabelText("Campus name"), "Westlands");
  await user.click(button("Save"));
  expect(await screen.findByText("Westlands")).toBeTruthy();
  await user.click(button("Back"));
  await user.click(await screen.findByRole("button", { name: "New service" }));
  await user.type(screen.getByLabelText("Service name"), "Third");
  await user.selectOptions(await screen.findByLabelText("Campus"), "k1");
  await user.click(button("Save service"));
  await screen.findByRole("heading", { name: "Third" });
  expect(services[0].campus_id).toBe("k1");
});

test("over the Wi-Fi the dashboard cannot listen or reach what belongs to the computer", async () => {
  session = { ...everything, sign_in_on: true, away: true, name: "Lyn", username: "lyn" };
  savedLines = [line("l1", "Welcome.")];
  const user = await openService();
  expect(await screen.findByText("Welcome.")).toBeTruthy();
  expect(screen.queryByRole("button", { name: "Start listening" })).toBeNull();
  expect(screen.queryByRole("button", { name: "Open projector window" })).toBeNull();
  await user.click(button("Settings"));
  expect(await screen.findByRole("region", { name: "People" })).toBeTruthy();
  expect(screen.queryByRole("region", { name: "Backups" })).toBeNull();
});

const onScreen: ScreenState = {
  version: 7,
  slide: {
    service_id: "s1",
    detection_id: "d1",
    label: "Romans 8:28",
    language: "en",
    translation: "KJV",
    translation_name: "King James Version",
    pieces: [{ verse: 28, text: "And we know" }],
    second: null,
    page: 1,
    pages: 1,
    previous: "Romans 8:27",
    next: "Romans 8:29",
  },
  hidden: false,
  style: {
    theme: "night",
    font: "clean",
    text_size: "large",
    both_languages: false,
    logo: null,
    background: null,
  },
  projectors: 1,
  obs: 0,
};

async function openRemote(hash = "") {
  churches = [neema];
  services = [sunday("s1", "c1", "Morning")];
  history.replaceState(null, "", `/remote${hash}`);
  render(
    <SessionGate phone>
      <RemotePage />
    </SessionGate>,
  );
  return userEvent.setup();
}

test("a scanned code connects the phone, and its buttons change the slide", async () => {
  session = nobody;
  detections = [
    { ...romans, status: "approved" },
    { ...romans, id: "d2", label: "John 3:16", status: "approved" },
  ];
  const user = await openRemote("#GOODCODE");
  (await projector()).says(onScreen);
  expect(location.hash).toBe("");
  expect(accessCalls.filter((call) => call.url === "/api/session/phone")).toHaveLength(1);

  await user.click(button("Next slide"));
  expect(screenCalls.at(-1)?.data).toEqual({ action: "next", version: 7 });
  await user.click(await screen.findByRole("button", { name: "Project John 3:16" }));
  expect(screenCalls.at(-1)?.url).toBe("/api/churches/c1/services/s1/scripture/d2/projection");
  expect(screen.queryByRole("button", { name: /Undo/ })).toBeNull();
  expect(screen.queryByLabelText("Add a passage")).toBeNull();
});

test("an old code is explained, and another can be typed", async () => {
  session = nobody;
  const user = await openRemote("#OLDCODE");
  expect((await screen.findByRole("alert")).textContent).toContain("used already");
  await user.type(screen.getByLabelText("Code"), "GOODCODE");
  await user.click(button("Connect"));
  expect(await screen.findByRole("heading", { name: "Neema Chapel" })).toBeTruthy();
});

test("a phone that may approve can approve and project in one press", async () => {
  session = { ...nobody, away: true, signed_in: true, name: "Amani", churches: { c1: "approver" } };
  detections = [{ ...romans, certain: true }];
  const user = await openRemote();
  (await projector()).says({ ...onScreen, slide: null });
  await user.click(await screen.findByRole("button", { name: "Approve and project" }));
  await vi.waitFor(() => expect(screenCalls.at(-1)?.url).toContain("/d1/projection"));
  expect(detections[0].status).toBe("approved");
});
