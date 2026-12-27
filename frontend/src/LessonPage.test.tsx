import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { Learners, Lesson, Question, Service } from "./api";
import { LessonPage } from "./components/LessonPage";

const service: Service = {
  id: "s1",
  church_id: "c1",
  campus_id: null,
  name: "Ibada",
  starts_at: "2026-12-27T06:00:00Z",
} as Service;

const verse = (question: string, quote: string, options: string[], reference: string) => ({
  question,
  quote,
  options,
  explanation: quote.replace("_____", options[1]),
  reference,
  bible: "KJV",
});

const gap: Question = {
  id: "q1",
  kind: "gap",
  answer: 1,
  texts: {
    en: verse("Which word is missing?", "The LORD is my _____", ["river", "shepherd"], "Psalm 23:1"),
    sw: verse("Neno gani linakosekana?", "Bwana ndiye _____ wangu", ["mlima", "mchungaji"], "Zaburi 23:1"),
  },
};

// A small stand-in for the backend.
let lesson: Lesson | null;
let learners: Learners["learners"];
let calls: { method: string; path: string; data: unknown }[];
let refuse: string;

const reply = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });

async function fakeFetch(url: string, options?: RequestInit): Promise<Response> {
  const method = options?.method ?? "GET";
  const path = url.split("/lesson")[1];
  const data = typeof options?.body === "string" ? JSON.parse(options.body) : null;
  if (method !== "GET") calls.push({ method, path, data });
  if (method !== "GET" && refuse) return reply({ detail: refuse }, 409);

  if (path === "/quiz") return reply({ title: "Grace", questions: [gap] });
  if (path.startsWith("/quiz/")) {
    const right = data.answers.q1 === gap.answer ? 1 : 0;
    if (path.endsWith("before")) {
      learners = [...learners, { id: "l1", nickname: data.nickname, before: right, after: null }];
      return reply({ right: null, total: 1, questions: [] });
    }
    learners = learners.map((one) => ({ ...one, after: right }));
    return reply({ right, total: 1, questions: [gap] });
  }
  if (path.startsWith("/learners")) {
    if (method === "DELETE") {
      learners = [];
      return new Response(null, { status: 204 });
    }
    const both = learners.filter((one) => one.after !== null);
    const count = (stage: "before" | "after") => both.filter((one) => one[stage]).length;
    const questions = [{ id: "q1", before: count("before"), after: count("after") }];
    return reply({ total: 1, learners, both: both.length, questions });
  }
  if (method === "POST" && !path) lesson = draft();
  if (method === "PATCH")
    lesson = {
      ...lesson!,
      ...data,
      ...(data.points && {
        points: data.points.map((text: string) => ({ text, word_for_word: false })),
      }),
    };
  if (path === "/questions" && method === "PUT") lesson = { ...lesson!, questions: [gap] };
  if (path === "/approval")
    lesson = {
      ...lesson!,
      approved_at: method === "PUT" ? "2026-12-27T07:00:00Z" : null,
      approved_by: "Lyn",
    };
  return reply(lesson, 200);
}

const draft = (): Lesson => ({
  title: "Grace",
  objectives: [],
  points: [{ text: "Grace is not a reward.", word_for_word: true }],
  activities: [],
  discussion: [],
  passages: [
    {
      labels: { en: "Psalm 23:1", sw: "Zaburi 23:1" },
      texts: { en: "The LORD is my shepherd", sw: "Bwana ndiye mchungaji wangu" },
    },
  ],
  questions: [],
  approved_at: null,
  approved_by: "",
  learners: 0,
  licences: ["King James Version: Public domain."],
});

const button = (name: string | RegExp) => screen.getByRole<HTMLButtonElement>("button", { name });

beforeEach(() => {
  lesson = null;
  learners = [];
  calls = [];
  refuse = "";
  vi.stubGlobal("fetch", fakeFetch);
  vi.stubGlobal("confirm", () => true);
  // jsdom does not open dialogs.
  HTMLDialogElement.prototype.showModal = function () {
    this.open = true;
  };
});
afterEach(cleanup);

async function openApproved() {
  lesson = { ...draft(), questions: [gap], approved_at: "2026-12-27T07:00:00Z", approved_by: "Lyn" };
  const user = userEvent.setup();
  render(<LessonPage service={service} />);
  await user.click(await screen.findByRole("button", { name: "Open the quiz" }));
  const quiz = within(await screen.findByRole("dialog"));
  await quiz.findByLabelText(/Jina la utani/);
  await user.click(quiz.getByRole("button", { name: "English" }));
  return { user, quiz };
}

test("a teacher makes a lesson, adds an objective and a quiz, and approves it", async () => {
  const user = userEvent.setup();
  render(<LessonPage service={service} />);
  await user.click(await screen.findByRole("button", { name: "Make a lesson" }));
  expect(await screen.findByText("From the sermon, word for word")).toBeTruthy();
  expect(button("Approve for learners").disabled).toBe(true);

  await user.type(screen.getByLabelText("New objective"), "Know what grace is{Enter}");
  await vi.waitFor(() => expect(lesson?.objectives).toEqual(["Know what grace is"]));
  await user.click(button("Suggest questions"));
  expect(await screen.findByText(/Verse from the stored Bible: Zaburi 23:1/)).toBeTruthy();

  await user.click(button("Approve for learners"));
  expect(await screen.findByText(/Approved by Lyn/)).toBeTruthy();
  expect(screen.queryByLabelText("New objective")).toBeNull(); // now it can only be read
});

test("words typed just before Approve are saved first", async () => {
  lesson = { ...draft(), questions: [gap] };
  const user = userEvent.setup();
  render(<LessonPage service={service} />);
  const title = await screen.findByLabelText("Title");
  await user.clear(title);
  await user.type(title, "Neema");
  await user.click(button("Approve for learners"));
  await screen.findByText(/Approved by Lyn/);
  expect(calls.map((call) => `${call.method} ${call.path}`)).toEqual(["PATCH ", "PUT /approval"]);
  expect(screen.getByRole("heading", { name: "Neema" })).toBeTruthy();
});

test("a teacher's own question needs its right answer", async () => {
  lesson = draft();
  const user = userEvent.setup();
  render(<LessonPage service={service} />);
  await user.click(await screen.findByRole("button", { name: "Write a question" }));
  await user.type(screen.getByLabelText("Question"), "Neema ni nini?");
  await user.type(screen.getByLabelText("Answer A"), "Mshahara");
  await user.type(screen.getByLabelText("Answer C"), "Zawadi");
  await user.click(screen.getByLabelText("Answer B is right"));
  await user.click(button("Add question"));
  expect(screen.getByRole("alert").textContent).toContain("marked as right");
  expect(calls).toEqual([]);

  await user.click(screen.getByLabelText("Answer C is right"));
  await user.click(button("Add question"));
  await vi.waitFor(() => expect(calls).toHaveLength(1));
  expect(calls[0].data).toEqual({
    language: "sw",
    question: "Neema ni nini?",
    options: ["Mshahara", "Zawadi"],
    answer: 1,
    explanation: "",
  });
});

test("a learner does both quizzes, and sees the answers only after the second", async () => {
  const { user, quiz } = await openApproved();
  await user.type(quiz.getByLabelText(/Nickname/), "Asha");
  await user.click(quiz.getByRole("button", { name: "Start" }));
  const finish = () => quiz.getByRole<HTMLButtonElement>("button", { name: "Finish" });
  expect(finish().disabled).toBe(true);
  await user.click(quiz.getByLabelText("river"));
  await user.click(finish());
  expect(await quiz.findByText("Thank you!")).toBeTruthy();
  expect(quiz.queryByText(/shepherd/)).toBeNull();

  await user.click(quiz.getByRole("button", { name: "Another learner" }));
  await user.type(await quiz.findByLabelText(/Nickname/), "asha");
  await user.click(quiz.getByRole("button", { name: "Start" }));
  expect(quiz.getByRole("alert").textContent).toContain("taken");

  await user.click(quiz.getByRole("button", { name: "After the lesson" }));
  await user.selectOptions(quiz.getByLabelText("Choose your nickname"), "Asha");
  await user.click(quiz.getByRole("button", { name: "Start" }));
  await user.click(quiz.getByRole("button", { name: "Kiswahili" })); // in the middle of the quiz
  await user.click(quiz.getByLabelText("mchungaji"));
  await user.click(quiz.getByRole("button", { name: "Maliza" }));
  expect(await quiz.findByText("Umepata 1 kati ya 1")).toBeTruthy();
  expect(quiz.getByText(/Zaburi 23:1/)).toBeTruthy();

  await user.click(quiz.getAllByRole("button", { name: "Funga" })[0]);
  expect(
    await screen.findByText("Right answers: 0 of 1 before the lesson, 1 of 1 after it"),
  ).toBeTruthy();
  await user.click(button("Delete all results"));
  expect(await screen.findByText(/Nobody has done the quiz yet/)).toBeTruthy();
});

test("answers that could not be saved stay on the screen", async () => {
  const { user, quiz } = await openApproved();
  await user.type(quiz.getByLabelText(/Nickname/), "Asha");
  await user.click(quiz.getByRole("button", { name: "Start" }));
  await user.click(quiz.getByLabelText("shepherd"));
  refuse = "The disk is full.";
  await user.click(quiz.getByRole("button", { name: "Finish" }));
  expect((await quiz.findByRole("alert")).textContent).toContain("The disk is full.");
  refuse = "";
  await user.click(quiz.getByRole("button", { name: "Finish" }));
  expect(await quiz.findByText("Thank you!")).toBeTruthy();
});
