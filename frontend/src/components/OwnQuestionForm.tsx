import { type FormEvent, useState } from "react";
import type { Language, OwnQuestion } from "../api";

const LETTERS = ["A", "B", "C", "D"];

interface Props {
  language: Language;
  /** Resolves to false when it was not saved, so that the words stay. */
  onAdd: (question: OwnQuestion) => Promise<boolean>;
  onClose: () => void;
}

/** A question in the teacher's own words. */
export function OwnQuestionForm({ language, onAdd, onClose }: Props) {
  const [answer, setAnswer] = useState(0);
  const [problem, setProblem] = useState("");

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    const typed = LETTERS.map((letter) => String(values.get(letter)).trim());
    if (!typed[answer]) return setProblem("Write the answer that you marked as right.");
    const options = typed.filter(Boolean);
    if (options.length < 2) return setProblem("Write at least two answers.");
    setProblem("");
    const question: OwnQuestion = {
      language: values.get("language") as Language,
      question: String(values.get("question")),
      options,
      answer: options.indexOf(typed[answer]),
      explanation: String(values.get("explanation")),
    };
    if (await onAdd(question)) onClose();
  }

  return (
    <form onSubmit={save} className="space-y-3 rounded-md border border-line p-3">
      <h3 className="font-medium">Your own question</h3>
      <label className="block">
        <span className="mb-1 block">Language</span>
        <select name="language" className="field" defaultValue={language}>
          <option value="sw">Kiswahili</option>
          <option value="en">English</option>
        </select>
      </label>
      <label className="block">
        <span className="mb-1 block">Question</span>
        <input name="question" className="field" maxLength={300} required autoFocus />
      </label>
      <fieldset>
        <legend className="mb-1">Answers. Mark the right one.</legend>
        {LETTERS.map((letter, index) => (
          <div key={letter} className="mb-2 flex items-center gap-2">
            <input
              type="radio"
              name="answer"
              className="size-4 accent-gold"
              aria-label={`Answer ${letter} is right`}
              checked={answer === index}
              onChange={() => setAnswer(index)}
            />
            <input
              name={letter}
              className="field py-1.5"
              aria-label={`Answer ${letter}`}
              placeholder={index < 2 ? `Answer ${letter}` : `Answer ${letter}, if you need it`}
              maxLength={120}
            />
          </div>
        ))}
      </fieldset>
      <label className="block">
        <span className="mb-1 block">Why it is right, shown after the second quiz (optional)</span>
        <input name="explanation" className="field" maxLength={500} />
      </label>
      {problem && (
        <p role="alert" className="text-alert">
          {problem}
        </p>
      )}
      <div className="flex gap-2">
        <button className="button-primary">Add question</button>
        <button type="button" className="button-quiet" onClick={onClose}>
          Cancel
        </button>
      </div>
    </form>
  );
}
