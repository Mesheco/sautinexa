import { Plus, X } from "lucide-react";
import { type FormEvent, type ReactNode, useState } from "react";

const MOST = 20;

interface Props {
  title: string;
  hint?: string;
  /** What one line is called, such as "objective". */
  thing: string;
  placeholder: string;
  lines: string[];
  /** Where a line is from, shown below it. */
  source?: (line: string) => ReactNode;
  /** Without it, the lines can only be read. */
  onChange?: (lines: string[]) => void;
}

/** A list of lines that a person writes. A change is saved when they leave the box. */
export function LineList({ title, hint, thing, placeholder, lines, source, onChange }: Props) {
  const [text, setText] = useState("");

  function add(event: FormEvent) {
    event.preventDefault();
    if (text.trim()) onChange?.([...lines, text.trim()]);
    setText("");
  }

  function edit(index: number, changed: string) {
    const line = changed.trim();
    if (line !== lines[index])
      onChange?.(line ? lines.with(index, line) : lines.toSpliced(index, 1));
  }

  if (!onChange && lines.length === 0) return null;
  return (
    <section>
      <h3 className="font-medium">{title}</h3>
      {hint && onChange && <p className="text-muted">{hint}</p>}
      <ul aria-label={title} className="mt-1.5 space-y-2">
        {lines.map((line, index) => (
          <li key={`${index} ${line}`} className="flex items-start gap-2">
            <div className="flex-1">
              {onChange ? (
                <textarea
                  aria-label={`${title}, line ${index + 1}`}
                  className="field field-sizing-content resize-none"
                  maxLength={500}
                  defaultValue={line}
                  onBlur={(event) => edit(index, event.target.value)}
                />
              ) : (
                <p className="wrap-anywhere">{line}</p>
              )}
              {source && <p className="text-xs text-muted">{source(line)}</p>}
            </div>
            {onChange && (
              <button
                aria-label={`Remove ${thing} ${index + 1}`}
                className="rounded p-2 text-muted hover:bg-raised hover:text-alert"
                onClick={() => onChange(lines.toSpliced(index, 1))}
              >
                <X size={15} aria-hidden />
              </button>
            )}
          </li>
        ))}
      </ul>
      {onChange && (
        <form onSubmit={add} className="mt-2 flex gap-2">
          <input
            aria-label={`New ${thing}`}
            className="field py-1.5"
            placeholder={placeholder}
            maxLength={500}
            disabled={lines.length >= MOST}
            value={text}
            onChange={(event) => setText(event.target.value)}
          />
          <button
            className="button-quiet shrink-0"
            aria-label={`Add ${thing}`}
            disabled={lines.length >= MOST}
          >
            <Plus size={15} aria-hidden /> Add
          </button>
        </form>
      )}
    </section>
  );
}
