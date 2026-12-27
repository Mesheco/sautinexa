import { Trash2, X } from "lucide-react";
import { useEffect, useState } from "react";
import {
  deleteLearners,
  getLearners,
  type Language,
  type Learners,
  type Question,
  type Service,
} from "../api";
import { Panel } from "./Panel";
import { useTask } from "./useTask";

interface Props {
  service: Service;
  questions: Question[];
  language: Language;
  onDeleted: () => void;
}

const sum = (numbers: number[]) => numbers.reduce((total, number) => total + number, 0);

/** What the learners answered before and after the lesson. */
export function LearnersPanel({ service, questions, language, onDeleted }: Props) {
  const [found, setFound] = useState<Learners | null>(null);
  const { busy, problem, run } = useTask();

  const load = async () => setFound(await getLearners(service));
  useEffect(() => {
    run(load);
  }, [service]);

  function remove(what: string, id?: string) {
    if (window.confirm(`Delete ${what}? This cannot be undone.`))
      run(async () => {
        await deleteLearners(service, id);
        await load();
        onDeleted();
      });
  }

  const wrong = problem && (
    <p role="alert" className="px-4 pt-3 text-alert">
      {problem}
    </p>
  );
  if (!found?.learners.length)
    return (
      <Panel title="Learning results" small>
        {wrong || (
          <p className="p-4 text-muted">
            Nobody has done the quiz yet. Let learners do it before you teach, then again afterwards.
          </p>
        )}
      </Panel>
    );

  const answers = found.both * found.total;
  const before = sum(found.questions.map((one) => one.before));
  const after = sum(found.questions.map((one) => one.after));
  const label = (question: Question) => {
    const text = question.texts[language] ?? Object.values(question.texts)[0]!;
    return text.reference ? `${text.question} (${text.reference})` : text.question;
  };
  const outOf = (right: number | null) => (right === null ? "Not yet" : `${right} of ${found.total}`);

  return (
    <Panel
      title="Learning results"
      small
      action={
        <button
          className="button-quiet ml-auto py-1"
          disabled={busy}
          onClick={() => remove("the results of every learner")}
        >
          <Trash2 size={14} aria-hidden /> Delete all results
        </button>
      }
    >
      {wrong}
      <div className="space-y-4 p-4">
        {found.both > 0 ? (
          <div>
            <p className="text-lg font-semibold">
              Right answers: {before} of {answers} before the lesson, {after} of {answers} after it
            </p>
            <p className="text-muted">
              From {found.both === 1 ? "1 learner" : `${found.both} learners`} who did both quizzes.
              It shows what they remember from the same questions. It does not prove deep
              understanding.
            </p>
          </div>
        ) : (
          <p className="text-muted">
            The change is shown here when a learner has done both quizzes.
          </p>
        )}
        <div className="grid grid-cols-[minmax(0,1fr)] gap-6 xl:grid-cols-2">
          <table className="w-full self-start text-left">
            <caption className="sr-only">Results of each learner</caption>
            <thead className="text-muted">
              <tr>
                <th className="py-1.5 font-normal">Learner</th>
                <th className="pr-3 font-normal">Before</th>
                <th className="pr-3 font-normal">After</th>
                <th className="sr-only">Delete</th>
              </tr>
            </thead>
            <tbody>
              {found.learners.map((learner) => (
                <tr key={learner.id} className="border-t border-line">
                  <td className="py-1.5 wrap-anywhere">{learner.nickname}</td>
                  <td>{outOf(learner.before)}</td>
                  <td>{outOf(learner.after)}</td>
                  <td className="text-right">
                    <button
                      aria-label={`Delete results of ${learner.nickname}`}
                      className="rounded p-1.5 text-muted hover:bg-raised hover:text-alert"
                      disabled={busy}
                      onClick={() => remove(`the results of ${learner.nickname}`, learner.id)}
                    >
                      <X size={14} aria-hidden />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {found.both > 0 && (
            <table className="w-full self-start text-left">
              <caption className="sr-only">Right answers to each question</caption>
              <thead className="text-muted">
                <tr>
                  <th className="py-1.5 pr-3 font-normal">Question</th>
                  <th className="pr-3 font-normal">Before</th>
                  <th className="pr-3 font-normal">After</th>
                </tr>
              </thead>
              <tbody>
                {found.questions.map((one, index) => (
                  <tr key={one.id} className="border-t border-line align-top">
                    <td className="py-1.5 pr-3 wrap-anywhere">
                      {index + 1}. {questions[index] && label(questions[index])}
                    </td>
                    <td className="py-1.5 pr-3 whitespace-nowrap">
                      {one.before} of {found.both}
                    </td>
                    <td className="py-1.5 pr-3 whitespace-nowrap">
                      {one.after} of {found.both}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </Panel>
  );
}
