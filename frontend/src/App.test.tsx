import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import App from "./App";
import type { Church, Service } from "./api";

// A small stand-in for the backend, so these tests need no server.
let backendRunning: boolean;
let databaseReady: boolean;
let churches: Church[];
let services: Service[];

const reply = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });

async function fakeFetch(url: string, options?: RequestInit): Promise<Response> {
  if (!backendRunning) throw new TypeError("Failed to fetch");
  const data = options?.body ? JSON.parse(String(options.body)) : null;

  if (url === "/api/health")
    return reply(
      {
        status: databaseReady ? "ok" : "error",
        version: "0.1.0",
        database: { connected: true, up_to_date: databaseReady, revision: null },
      },
      databaseReady ? 200 : 503,
    );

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

beforeEach(() => {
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
