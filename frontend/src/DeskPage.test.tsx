import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { SermonDraft, Session } from "./api";
import { DeskPage } from "./DeskPage";
import { SessionGate } from "./session";

const pastor: Session = {
  sign_in_on: true,
  away: false,
  signed_in: true,
  name: "Grace",
  username: "grace",
  owner: false,
  churches: { c1: "pastor" },
};
const empty: SermonDraft = {
  id: "d1",
  title: "",
  preach_on: null,
  updated_at: "2026-12-28T13:00:00Z",
  saves: 0,
  message: "",
  passages: [],
  points: [],
  body: "",
  application: "",
  prayer: "",
  private_notes: "",
};

let session: Session;
let kept: SermonDraft | null;
let sent: unknown[];
let refuse: string;

const reply = (data: unknown, status = 200) => new Response(JSON.stringify(data), { status });

beforeEach(() => {
  session = pastor;
  kept = null;
  sent = [];
  refuse = "";
  localStorage.clear();
  vi.stubGlobal("fetch", async (url: string, options: RequestInit = {}) => {
    const method = options.method ?? "GET";
    const data = options.body ? JSON.parse(String(options.body)) : undefined;
    if (url === "/api/session") return reply(session);
    if (url === "/api/churches") return reply([{ id: "c1", name: "Neema Chapel" }]);
    if (url === "/api/bibles") return reply([]);
    if (url === "/api/churches/c1/services")
      return reply([{ id: "s1", name: "Ibada", starts_at: "2027-01-03T06:00:00Z" }]);
    if (url.startsWith("/api/churches/c1/study"))
      return reply({
        passage: "John 3:16",
        texts: [
          {
            label: "Yohana 3:16",
            translation: "NENO",
            name: "Neno",
            language: "sw",
            verses: [{ number: 16, text: "Maandishi ya mfano" }],
          },
        ],
      });
    if (url === "/api/churches/c1/desk" && method === "POST") {
      kept = empty;
      return reply(kept, 201);
    }
    if (url === "/api/churches/c1/desk") return reply(kept ? [kept] : []);
    if (url === "/api/churches/c1/desk/d1/sent") {
      sent.push(data);
      return reply({ sent: 1, already_there: 0 });
    }
    if (method === "PATCH") {
      if (refuse) return reply({ detail: refuse }, 412);
      const { saves, ...change } = data;
      expect(saves).toBe(kept!.saves);
      kept = { ...kept!, ...change, saves: saves + 1 };
      return reply(kept);
    }
    if (method === "DELETE") {
      kept = null;
      return new Response(null, { status: 204 });
    }
    return reply(kept);
  });
});

afterEach(cleanup);

const open = () => {
  render(
    <SessionGate desk>
      <DeskPage />
    </SessionGate>,
  );
  return userEvent.setup();
};

test("the desk has its own sign-in, beside the church's", async () => {
  session = { ...pastor, signed_in: false, churches: {} };
  open();
  expect(await screen.findByRole("heading", { name: "Sign in to the Pastor’s Desk" })).toBeTruthy();
  const other = screen.getByRole("link", { name: "Church Operations" });
  expect(other.getAttribute("href")).toBe("/");
});

test("an operator, and a computer without accounts, get no desk", async () => {
  session = { ...pastor, churches: { c1: "operator" } };
  open();
  expect(await screen.findByText("This desk is for pastors")).toBeTruthy();
  cleanup();
  session = { ...pastor, sign_in_on: false, owner: true, churches: {} };
  open();
  expect(await screen.findByText("Turn sign-in on first")).toBeTruthy();
});

test("a sermon saves itself, and sends only its passages", async () => {
  const user = open();
  await user.click(await screen.findByRole("button", { name: "New sermon" }));
  await user.type(await screen.findByLabelText("Sermon title"), "Upendo");
  await user.type(screen.getByRole("textbox", { name: "Private notes" }), "Slowly");
  await user.type(screen.getByLabelText("Passage or words"), "Yohana 3:16{Enter}");
  expect(await screen.findByText(/Maandishi ya mfano/)).toBeTruthy();
  await user.click(screen.getByRole("button", { name: "Send the passages" }));
  expect(await screen.findByText("1 sent to Ibada. It waits there for approval.")).toBeTruthy();
  expect(sent).toEqual([{ service_id: "s1", language: "sw" }]);
  expect(kept).toMatchObject({
    title: "Upendo",
    private_notes: "Slowly",
    passages: ["John 3:16"],
  });
});

test("words that could not be saved stay on the page, and the pastor is told", async () => {
  const user = open();
  await user.click(await screen.findByRole("button", { name: "New sermon" }));
  refuse = "This sermon was changed in another window.";
  await user.type(await screen.findByLabelText("Sermon title"), "Tumaini");
  expect(await screen.findByText(/changed in another window/, {}, { timeout: 3000 })).toBeTruthy();
  expect(screen.getByLabelText<HTMLInputElement>("Sermon title").value).toBe("Tumaini");
});

test("deleting asks first", async () => {
  const user = open();
  await user.click(await screen.findByRole("button", { name: "New sermon" }));
  await user.click(await screen.findByRole("button", { name: "Delete sermon" }));
  expect(kept).not.toBeNull();
  await user.click(screen.getByRole("button", { name: "Delete for ever" }));
  await waitFor(() => expect(kept).toBeNull());
  expect(await screen.findByText(/Press New sermon to begin/)).toBeTruthy();
});
