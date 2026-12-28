import { CheckCircle2, X, XCircle } from "lucide-react";
import { type FormEvent, useEffect, useRef, useState } from "react";
import {
  finishQuiz,
  getLearners,
  getQuiz,
  type Language,
  type Learners,
  type Quiz,
  type QuizResult,
  type Service,
  type Stage,
} from "../api";
import { useTask } from "./useTask";

const WORDS = {
  sw: {
    before: "Kabla ya somo",
    after: "Baada ya somo",
    nickname: "Jina la utani",
    hint: "Usiandike jina lako kamili.",
    choose: "Chagua jina lako",
    start: "Anza",
    taken: "Jina hili limetumika. Chagua jingine.",
    nobody: "Hakuna anayesubiri jaribio la pili.",
    progress: (now: number, all: number) => `Swali ${now} kati ya ${all}`,
    next: "Endelea",
    finish: "Maliza",
    thanks: "Asante!",
    saved: "Majibu yako yamehifadhiwa. Utaona majibu sahihi baada ya jaribio la pili.",
    score: (right: number, all: number) => `Umepata ${right} kati ya ${all}`,
    yours: "Jibu lako",
    right: "Jibu sahihi",
    another: "Mwanafunzi mwingine",
    close: "Funga",
  },
  en: {
    before: "Before the lesson",
    after: "After the lesson",
    nickname: "Nickname",
    hint: "Do not write your full name.",
    choose: "Choose your nickname",
    start: "Start",
    taken: "This nickname is taken. Choose another one.",
    nobody: "Nobody is waiting for the second quiz.",
    progress: (now: number, all: number) => `Question ${now} of ${all}`,
    next: "Next",
    finish: "Finish",
    thanks: "Thank you!",
    saved: "Your answers are saved. You will see the right answers after the second quiz.",
    score: (right: number, all: number) => `You got ${right} of ${all}`,
    yours: "Your answer",
    right: "Right answer",
    another: "Another learner",
    close: "Close",
  },
};

const inLanguage = <T,>(texts: Partial<Record<Language, T>>, language: Language): [Language, T] => {
  const shown = texts[language] ? language : (Object.keys(texts)[0] as Language);
  return [shown, texts[shown]!];
};

const BIG_BUTTON =
  "rounded-lg bg-deep px-6 py-3 text-lg font-semibold text-white hover:brightness-110 disabled:opacity-50";

/** The quiz, for a learner at this computer. It covers the dashboard, light and in large letters. */
export function QuizDialog({ service, onClose }: { service: Service; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [language, setLanguage] = useState<Language>("sw");
  const [quiz, setQuiz] = useState<Quiz | null>(null);
  const [learners, setLearners] = useState<Learners["learners"]>([]);
  const [stage, setStage] = useState<Stage>("before");
  const [nickname, setNickname] = useState("");
  const [warning, setWarning] = useState(false);
  const [place, setPlace] = useState(-1); // the question on the screen, or -1 before the start
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [result, setResult] = useState<QuizResult | null>(null);
  const { busy, problem, run } = useTask();
  const say = WORDS[language];

  const waiting = learners.filter((learner) => learner.after === null);

  function prepare() {
    setPlace(-1);
    setAnswers({});
    setResult(null);
    setNickname("");
    setWarning(false);
    run(async () => {
      const [questions, known] = await Promise.all([getQuiz(service), getLearners(service)]);
      setQuiz(questions);
      setLearners(known.learners);
    });
  }

  useEffect(() => {
    dialog.current?.showModal();
    prepare();
  }, []);

  function start(event: FormEvent) {
    event.preventDefault();
    const name = nickname.trim().toLowerCase();
    if (!name) return;
    if (stage === "before" && learners.some((one) => one.nickname.toLowerCase() === name))
      return setWarning(true);
    setPlace(0);
  }

  function next(event: FormEvent) {
    event.preventDefault();
    if (!quiz) return;
    if (place < quiz.questions.length - 1) return setPlace(place + 1);
    run(async () => setResult(await finishQuiz(service, stage, nickname.trim(), language, answers)));
  }

  const question = quiz?.questions[place];

  function body() {
    if (!quiz) return null;
    if (result)
      return (
        <div className="space-y-6">
          <h2 role="status" className="text-3xl font-semibold">
            {result.right === null ? say.thanks : say.score(result.right, result.total)}
          </h2>
          {result.right === null && <p className="text-lg">{say.saved}</p>}
          <ol className="space-y-4">
            {result.questions.map((one, index) => {
              const [shown, text] = inLanguage(one.texts, language);
              const right = answers[one.id] === one.answer;
              const Icon = right ? CheckCircle2 : XCircle;
              return (
                <li key={one.id} className="rounded-lg border border-slate/30 bg-panel p-4">
                  <p lang={shown} className="font-semibold">
                    {index + 1}. {text.question}
                  </p>
                  <p
                    lang={shown}
                    className={`mt-1 flex items-center gap-2 ${right ? "text-ok" : "text-alert"}`}
                  >
                    <Icon size={18} className="shrink-0" aria-hidden />
                    {say.yours}: {text.options[answers[one.id]]}
                  </p>
                  {!right && (
                    <p lang={shown} className="mt-1 font-medium text-ok">
                      {say.right}: {text.options[one.answer]}
                    </p>
                  )}
                  {text.explanation && (
                    <p lang={shown} className="mt-2 leading-relaxed text-muted">
                      {text.explanation}
                      {text.reference && ` (${text.reference}, ${text.bible})`}
                    </p>
                  )}
                </li>
              );
            })}
          </ol>
          <div className="flex flex-wrap gap-3">
            <button className={BIG_BUTTON} onClick={prepare}>
              {say.another}
            </button>
            <button
              className="rounded-lg border border-slate/50 px-6 py-3 text-lg"
              onClick={onClose}
            >
              {say.close}
            </button>
          </div>
        </div>
      );

    if (question) {
      const [shown, text] = inLanguage(question.texts, language);
      const lastOne = place === quiz.questions.length - 1;
      return (
        <form key={question.id} onSubmit={next} className="space-y-6">
          <div>
            <p className="text-muted">{say.progress(place + 1, quiz.questions.length)}</p>
            <progress
              className="mt-2 h-2 w-full appearance-none overflow-hidden rounded-full bg-slate/20 [&::-webkit-progress-bar]:bg-slate/20 [&::-webkit-progress-value]:bg-deep"
              aria-label={say.progress(place + 1, quiz.questions.length)}
              max={quiz.questions.length}
              value={place + 1}
            />
          </div>
          <fieldset lang={shown} className="space-y-3">
            <legend className="mb-4 w-full">
              <span className="block text-2xl font-semibold">{text.question}</span>
              {text.quote && (
                <span className="mt-3 block border-l-4 border-deep pl-4 text-xl leading-relaxed">
                  {text.quote}
                </span>
              )}
            </legend>
            {text.options.map((option, index) => (
              <label
                key={index}
                className="flex cursor-pointer items-center gap-3 rounded-lg border-2 border-slate/30 bg-panel px-4 py-3 text-lg has-checked:border-deep has-checked:bg-deep/10 has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-deep"
              >
                <input
                  type="radio"
                  name="answer"
                  className="size-5 accent-deep"
                  checked={answers[question.id] === index}
                  onChange={() => setAnswers({ ...answers, [question.id]: index })}
                />
                {option}
              </label>
            ))}
          </fieldset>
          <button className={BIG_BUTTON} disabled={busy || answers[question.id] === undefined}>
            {lastOne ? say.finish : say.next}
          </button>
        </form>
      );
    }

    return (
      <form onSubmit={start} className="space-y-6">
        <h2 className="text-3xl font-semibold wrap-anywhere">{quiz.title}</h2>
        <div role="group" className="grid gap-3 sm:grid-cols-2">
          {(["before", "after"] as const).map((one) => (
            <button
              key={one}
              type="button"
              aria-pressed={stage === one}
              className="rounded-lg border-2 border-slate/30 bg-panel px-4 py-4 text-lg font-medium aria-pressed:border-deep aria-pressed:bg-deep/10"
              onClick={() => {
                setStage(one);
                setNickname("");
                setWarning(false);
              }}
            >
              {say[one]}
            </button>
          ))}
        </div>
        {stage === "after" && waiting.length === 0 ? (
          <p className="text-lg">{say.nobody}</p>
        ) : (
          <>
            <label className="block">
              <span className="mb-1 block text-lg font-medium">
                {stage === "before" ? say.nickname : say.choose}
              </span>
              {stage === "before" ? (
                <input
                  className="w-full rounded-lg border-2 border-slate/40 bg-panel px-4 py-3 text-lg"
                  maxLength={30}
                  autoComplete="off"
                  required
                  value={nickname}
                  onChange={(event) => {
                    setNickname(event.target.value);
                    setWarning(false);
                  }}
                />
              ) : (
                <select
                  className="w-full rounded-lg border-2 border-slate/40 bg-panel px-4 py-3 text-lg"
                  required
                  value={nickname}
                  onChange={(event) => setNickname(event.target.value)}
                >
                  <option value="" />
                  {waiting.map((learner) => (
                    <option key={learner.id}>{learner.nickname}</option>
                  ))}
                </select>
              )}
              {stage === "before" && <span className="mt-1 block text-muted">{say.hint}</span>}
            </label>
            {warning && (
              <p role="alert" className="font-medium text-alert">
                {say.taken}
              </p>
            )}
            <button className={BIG_BUTTON}>{say.start}</button>
          </>
        )}
      </form>
    );
  }

  return (
    <dialog
      ref={dialog}
      aria-label="Quiz"
      className="m-0 h-dvh max-h-none w-dvw max-w-none overflow-y-auto on-paper bg-booth text-ink"
      // Escape would lose a learner's answers.
      onCancel={(event) => event.preventDefault()}
    >
      <div className="mx-auto flex min-h-full max-w-2xl flex-col p-6 text-base">
        <div className="mb-8 flex items-center gap-2">
          <div role="group" aria-label="Lugha / Language" className="flex gap-1">
            {(["sw", "en"] as const).map((code) => (
              <button
                key={code}
                type="button"
                lang={code}
                aria-pressed={language === code}
                className="rounded-md px-3 py-1.5 text-muted aria-pressed:bg-deep/15 aria-pressed:font-semibold aria-pressed:text-deep"
                onClick={() => setLanguage(code)}
              >
                {code === "sw" ? "Kiswahili" : "English"}
              </button>
            ))}
          </div>
          <button
            className="ml-auto inline-flex items-center gap-1 rounded-md px-3 py-1.5 text-muted hover:text-ink"
            onClick={() => {
              const lost = place >= 0 && !result;
              if (!lost || window.confirm("Close the quiz? These answers will be lost.")) onClose();
            }}
          >
            <X size={16} aria-hidden /> {say.close}
          </button>
        </div>
        {problem && (
          <p role="alert" className="mb-4 font-medium text-alert">
            {problem}
          </p>
        )}
        {body()}
      </div>
    </dialog>
  );
}
