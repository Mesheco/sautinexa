import { CheckCircle2, GraduationCap, Lightbulb, Pencil, Play, Plus, Trash2, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import {
  addQuestion,
  approveLesson,
  changeLesson,
  deleteLesson,
  getLesson,
  type Language,
  type Lesson,
  type LessonDraft,
  makeLesson,
  type Question,
  removeQuestion,
  type Service,
  suggestQuestions,
} from "../api";
import { LearnersPanel } from "./LearnersPanel";
import { LineList } from "./LineList";
import { OwnQuestionForm } from "./OwnQuestionForm";
import { Panel } from "./Panel";
import { QuizDialog } from "./QuizDialog";

const LANGUAGES: Record<Language, string> = { sw: "Kiswahili", en: "English" };

/** One question as the teacher sees it, with its right answer. */
function QuestionCard(props: {
  number: number;
  question: Question;
  language: Language;
  onRemove?: () => void;
}) {
  const { number, question, language, onRemove } = props;
  const shown = question.texts[language] ? language : (Object.keys(question.texts)[0] as Language);
  const text = question.texts[shown]!;
  const own = question.kind === "written";
  return (
    <li className="rounded-md border border-line p-3">
      <div className="flex items-start gap-2">
        <p lang={shown} className="flex-1 font-medium wrap-anywhere">
          {number}. {text.question}
        </p>
        {onRemove && (
          <button
            aria-label={`Remove question ${number}`}
            className="rounded p-1 text-muted hover:bg-raised hover:text-alert"
            onClick={onRemove}
          >
            <X size={15} aria-hidden />
          </button>
        )}
      </div>
      {text.quote && (
        <p lang={shown} className="mt-1 leading-relaxed">
          {text.quote}
        </p>
      )}
      <ul lang={shown} className="mt-2 space-y-1">
        {text.options.map((option, index) => (
          <li
            key={option}
            className={
              index === question.answer
                ? "flex items-center gap-1.5 font-medium text-ok"
                : "ml-5 text-muted"
            }
          >
            {index === question.answer && <CheckCircle2 size={14} aria-label="Right answer:" />}
            {option}
          </li>
        ))}
      </ul>
      <p className="mt-2 text-xs text-muted">
        {own
          ? `Written by the teacher, in ${LANGUAGES[shown]} only`
          : `Suggested. Verse from the stored Bible: ${text.reference}, ${text.bible}`}
      </p>
    </li>
  );
}

/** Makes a lesson from the sermon record, and measures what learners remember. */
export function LessonPage({ service }: { service: Service }) {
  const [lesson, setLesson] = useState<Lesson | null | undefined>(undefined);
  const [language, setLanguage] = useState<Language>("sw");
  const [problem, setProblem] = useState("");
  const [working, setWorking] = useState(0);
  const [writing, setWriting] = useState(false);
  const [quiz, setQuiz] = useState(false);
  const [quizzes, setQuizzes] = useState(0); // counts closed quizzes, to load the results again
  // One after another, so that Approve never overtakes the words that were typed just before it.
  const last = useRef<Promise<unknown>>(Promise.resolve());

  function act(action: () => Promise<Lesson | null>): Promise<boolean> {
    setWorking((count) => count + 1);
    const done = last.current.then(async () => {
      try {
        setLesson(await action());
        setProblem("");
        return true;
      } catch (error) {
        setProblem((error as Error).message);
        return false;
      } finally {
        setWorking((count) => count - 1);
      }
    });
    last.current = done;
    return done;
  }

  const load = () => act(() => getLesson(service));
  useEffect(() => {
    load();
  }, [service]);

  const wrong = problem && (
    <p role="alert" className="font-medium text-alert">
      {problem}
    </p>
  );

  if (!lesson)
    return (
      <div className="m-auto max-w-md p-6 text-center">
        <GraduationCap className="mx-auto mb-3 text-gold" size={32} strokeWidth={1.5} aria-hidden />
        {lesson === undefined ? (
          wrong || <p className="text-muted">Loading the lesson…</p>
        ) : (
          <>
            <h2 className="text-lg font-semibold">Turn this sermon into a lesson</h2>
            <p className="mt-2 mb-4 text-muted">
              SautiNexa copies the title, key points and approved passages from the sermon record.
              You add the rest, and you approve it before learners see it.
            </p>
            <button
              className="button-primary"
              disabled={working > 0}
              onClick={() => act(() => makeLesson(service))}
            >
              Make a lesson
            </button>
            <div className="mt-4">{wrong}</div>
          </>
        )}
      </div>
    );

  const approved = lesson.approved_at !== null;
  const quoted = new Set(lesson.points.filter((p) => p.word_for_word).map((p) => p.text));
  const list = (name: keyof LessonDraft) =>
    approved ? undefined : (lines: string[]) => act(() => changeLesson(service, { [name]: lines }));

  function remove() {
    const results = lesson?.learners ? " and the results of its learners" : "";
    if (window.confirm(`Delete this lesson${results}? The sermon record stays.`))
      act(async () => {
        await deleteLesson(service);
        return null;
      });
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4 lg:overflow-y-auto">
      <div className="flex flex-wrap items-center gap-3 rounded-lg border border-line bg-panel px-4 py-3">
        <p className="min-w-60 flex-1">
          {approved ? (
            <>
              <CheckCircle2 className="mr-1.5 inline text-ok" size={17} aria-hidden />
              <strong>Approved{lesson.approved_by && ` by ${lesson.approved_by}`}.</strong> Learners
              can do the quiz before the lesson, and again after it.
            </>
          ) : (
            <>
              <strong>Draft.</strong> Read everything, change what is wrong, then approve it.
            </>
          )}
        </p>
        {approved ? (
          <>
            <button className="button-quiet" onClick={() => act(() => approveLesson(service, false))}>
              <Pencil size={15} aria-hidden /> Change the lesson
            </button>
            <button
              className="button-primary inline-flex items-center gap-1.5"
              onClick={() => setQuiz(true)}
            >
              <Play size={15} aria-hidden /> Open the quiz
            </button>
          </>
        ) : (
          <>
            <button className="button-quiet" onClick={remove}>
              <Trash2 size={15} aria-hidden /> Delete
            </button>
            <button
              className="button-primary"
              disabled={lesson.questions.length === 0}
              title={lesson.questions.length === 0 ? "Add at least one question first" : undefined}
              onClick={() => act(() => approveLesson(service, true))}
            >
              Approve for learners
            </button>
          </>
        )}
        {wrong && <div className="w-full">{wrong}</div>}
      </div>

      {approved && (
        <LearnersPanel
          key={quizzes}
          service={service}
          questions={lesson.questions}
          language={language}
          onDeleted={load}
        />
      )}

      <div className="grid grid-cols-[minmax(0,1fr)] gap-4 xl:grid-cols-2">
        <Panel
          title="Lesson"
          action={
            <span role="status" className="ml-auto text-xs text-muted">
              {working > 0 ? "Saving…" : problem ? "" : "Saved"}
            </span>
          }
        >
          <div className="space-y-5 p-4">
            {approved ? (
              <h3 className="text-lg font-semibold wrap-anywhere">{lesson.title}</h3>
            ) : (
              <label className="block">
                <span className="mb-1.5 block font-medium">Title</span>
                <input
                  key={lesson.title}
                  className="field"
                  maxLength={160}
                  defaultValue={lesson.title}
                  onBlur={(event) => {
                    const title = event.target.value.trim();
                    if (title !== lesson.title) act(() => changeLesson(service, { title }));
                  }}
                />
              </label>
            )}
            <LineList
              title="Objectives"
              hint="What should learners know or do afterwards? You write these."
              thing="objective"
              placeholder="Such as: Say in your own words what grace is"
              lines={lesson.objectives}
              onChange={list("objectives")}
            />
            <LineList
              title="Teaching points"
              thing="teaching point"
              placeholder="Write a point"
              lines={lesson.points.map((point) => point.text)}
              source={(line) =>
                quoted.has(line) ? "From the sermon, word for word" : "Written by a person"
              }
              onChange={list("points")}
            />
            {lesson.passages.length > 0 && (
              <section>
                <h3 className="font-medium">Scripture</h3>
                <p className="text-xs text-muted">Approved in the service. Text from the stored Bibles.</p>
                <ul aria-label="Scripture in this lesson" className="mt-1.5 space-y-3">
                  {lesson.passages.map((passage) => (
                    <li key={passage.labels[language]} lang={language}>
                      <span className="font-semibold">{passage.labels[language]}</span>
                      <p className="max-h-48 overflow-y-auto leading-relaxed">
                        {passage.texts[language] || "This Bible does not have this passage."}
                      </p>
                    </li>
                  ))}
                </ul>
              </section>
            )}
            <LineList
              title="Activities"
              thing="activity"
              placeholder="Such as: Write a short letter of thanks"
              lines={lesson.activities}
              onChange={list("activities")}
            />
            <LineList
              title="Questions to talk about"
              hint="For talking together. SautiNexa does not mark these."
              thing="question to talk about"
              placeholder="Such as: When was it hard to forgive?"
              lines={lesson.discussion}
              onChange={list("discussion")}
            />
          </div>
        </Panel>

        <Panel
          title="Quiz questions"
          action={
            <div role="group" aria-label="Show in" className="ml-auto flex gap-1">
              {(Object.keys(LANGUAGES) as Language[]).map((code) => (
                <button
                  key={code}
                  aria-pressed={language === code}
                  className="rounded-md px-2.5 py-1 text-muted hover:text-ink aria-pressed:bg-raised aria-pressed:text-ink"
                  onClick={() => setLanguage(code)}
                >
                  {LANGUAGES[code]}
                </button>
              ))}
            </div>
          }
        >
          <div className="space-y-3 p-4">
            {!approved && (
              <>
                <div className="flex flex-wrap gap-2">
                  <button
                    className="button-quiet"
                    disabled={working > 0}
                    onClick={() => act(() => suggestQuestions(service))}
                  >
                    <Lightbulb size={15} aria-hidden />
                    {lesson.questions.some((question) => question.kind !== "written")
                      ? "Suggest other questions"
                      : "Suggest questions"}
                  </button>
                  <button className="button-quiet" onClick={() => setWriting(true)}>
                    <Plus size={15} aria-hidden /> Write a question
                  </button>
                </div>
                <p className="text-muted">
                  Suggested questions use fixed rules and the approved verses. They test what
                  learners remember, so add your own questions about meaning.
                </p>
                {writing && (
                  <OwnQuestionForm
                    language={language}
                    onAdd={(question) => act(() => addQuestion(service, question))}
                    onClose={() => setWriting(false)}
                  />
                )}
              </>
            )}
            <ol aria-label="Quiz questions" className="space-y-3">
              {lesson.questions.map((question, index) => (
                <QuestionCard
                  key={question.id}
                  number={index + 1}
                  question={question}
                  language={language}
                  onRemove={
                    approved ? undefined : () => act(() => removeQuestion(service, question))
                  }
                />
              ))}
            </ol>
          </div>
        </Panel>
      </div>
      {lesson.licences.length > 0 && (
        <p className="text-xs text-muted">
          {lesson.licences.join(" ")} A quiz question can leave out one word of a verse.
        </p>
      )}
      {quiz && (
        <QuizDialog
          service={service}
          onClose={() => {
            setQuiz(false);
            setQuizzes((count) => count + 1);
            load();
          }}
        />
      )}
    </div>
  );
}
