import { type FormEvent, type ReactNode, useState } from "react";

interface Props {
  title: string;
  hint: string;
  submitLabel: string;
  children: ReactNode;
  onSubmit: (values: FormData) => Promise<void>;
  onCancel?: () => void;
}

/** A form that shows its own errors and cannot be sent twice by accident. */
export function EntryForm({ title, hint, submitLabel, children, onSubmit, onCancel }: Props) {
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    setSaving(true);
    setError("");
    try {
      await onSubmit(values);
    } catch (problem) {
      setError((problem as Error).message);
      setSaving(false);
    }
  }

  return (
    <form onSubmit={submit} className="m-auto w-full max-w-md p-6">
      <h2 className="text-2xl font-semibold text-balance">{title}</h2>
      <p className="mt-2 text-muted">{hint}</p>
      <div className="mt-6 space-y-4">{children}</div>
      {error && (
        <p role="alert" className="mt-4 text-alert">
          {error}
        </p>
      )}
      <div className="mt-6 flex gap-3">
        <button className="button-primary" disabled={saving}>
          {submitLabel}
        </button>
        {onCancel && (
          <button type="button" className="button-quiet" onClick={onCancel}>
            Cancel
          </button>
        )}
      </div>
    </form>
  );
}

interface FieldProps {
  label: string;
  name: string;
  type?: string;
  required?: boolean;
  defaultValue?: string;
  autoFocus?: boolean;
  autoComplete?: string;
  minLength?: number;
  hint?: string;
}

export function Field({ label, required = true, type = "text", hint, ...input }: FieldProps) {
  return (
    <label className="block">
      <span className="mb-1.5 block font-medium">
        {label}
        {!required && <span className="font-normal text-muted"> (optional)</span>}
      </span>
      <input className="field" type={type} required={required} maxLength={120} {...input} />
      {hint && <span className="mt-1 block text-muted">{hint}</span>}
    </label>
  );
}
