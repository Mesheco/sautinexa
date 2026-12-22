import { act, cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import App from "./App";
import type { Church, Service, TranscriptLine } from "./api";
import { openMicrophone } from "./microphone";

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
let modelsInstalled: boolean;
let deleteWorks: boolean;

const reply = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });

async function fakeFetch(url: string, options?: RequestInit): Promise<Response> {
  if (!backendRunning) throw new TypeError("Failed to fetch");
  const data = options?.body ? JSON.parse(String(options.body)) : null;

  if (url === "/api/health")
    return reply(
      {
        status: databaseReady ? "ok" : "error",
        version: "0.3.0",
        database: { connected: true, up_to_date: databaseReady, revision: null },
      },
      databaseReady ? 200 : 503,
    );

  if (url === "/api/speech") return reply({ auto: modelsInstalled, en: modelsInstalled, sw: modelsInstalled });
  if (options?.method === "DELETE") {
    if (!deleteWorks) return reply({ detail: "This line was already deleted" }, 404);
    savedLines = savedLines.filter((l) => !url.endsWith(`/transcript/${l.id}`));
    return new Response(null, { status: 204 });
  }
  if (url.endsWith("/transcript")) return reply(savedLines);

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

/** Stands in for the live connection. Tests decide what the backend says. */
class FakeSocket {
  static readonly OPEN = 1;
  static latest: FakeSocket;
  readyState = 1;
  sent: unknown[] = [];
  onmessage?: (event: { data: string }) => void;
  onclose?: () => void;
  constructor(readonly url: string) {
    FakeSocket.latest = this;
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
});

const closeMicrophone = vi.fn();
let microphone: Parameters<typeof openMicrophone>[1];

beforeEach(() => {
  savedLines = [];
  modelsInstalled = true;
  deleteWorks = true;
  closeMicrophone.mockClear();
  vi.mocked(openMicrophone).mockImplementation(async (_deviceId, events) => {
    microphone = events;
    return { deviceId: "mixer", close: closeMicrophone };
  });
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

const sunday = (id: string, churchId: string, name: string): Service => ({
  id,
  church_id: churchId,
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
  expect(screen.getByText("Nothing on screen")).toBeTruthy();
  expect(churches[0].location).toBeNull();
});

test("a refused church name shows the reason and allows another try", async () => {
  const user = userEvent.setup();
  churches = [{ id: "c1", name: "Neema Chapel", location: null }];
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
    { id: "c1", name: "First", location: null },
    { id: "c2", name: "Second", location: null },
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

async function openService() {
  const user = userEvent.setup();
  churches = [{ id: "c1", name: "Neema Chapel", location: null }];
  services = [sunday("s1", "c1", "Morning"), sunday("s2", "c1", "Evening")];
  render(<App />);
  await screen.findByRole("heading", { name: "Morning" });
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
  act(() => microphone.onAudio(early, 0.5)); // the backend is not ready yet
  socket.says({ type: "ready" });
  act(() => microphone.onAudio(audio, 0.5));
  expect(socket.sent).toEqual([audio]);

  socket.says({ type: "status", speaking: true, behind_seconds: 0 });
  expect(screen.getByText("Hearing speech…")).toBeTruthy();
  socket.says({ type: "line", line: line("l2", "Karibuni.") });
  expect(shownLines()).toEqual(["Welcome.", "Karibuni."]);

  await user.click(button("Stop"));
  expect(closeMicrophone).toHaveBeenCalled();
  expect(socket.sent.at(-1)).toBe("stop");
  socket.says({ type: "line", line: line("l3", "Amina.") });
  socket.says({ type: "done" });
  socket.closes();
  expect(shownLines()).toEqual(["Welcome.", "Karibuni.", "Amina."]);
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
  expect((await screen.findByRole("alert")).textContent).toContain("setup.ps1");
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
