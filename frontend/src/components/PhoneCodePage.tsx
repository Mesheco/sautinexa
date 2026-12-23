import { useEffect, useRef, useState } from "react";
import { connectPhone, type Session } from "../api";
import { EntryForm, Field } from "./EntryForm";
import { SignInPage } from "./SignInPage";

/** Connects a phone, with the code from the square that it scanned or with a typed one. */
export function PhoneCodePage({ onDone }: { onDone: (session: Session) => void }) {
  const [scanned, setScanned] = useState(() => location.hash.slice(1));
  const [problem, setProblem] = useState("");
  const [password, setPassword] = useState(false);
  const used = useRef(false);

  useEffect(() => {
    if (!scanned || used.current) return;
    used.current = true; // a code works only once
    history.replaceState(null, "", location.pathname);
    connectPhone(scanned).then(onDone, (error: Error) => {
      setProblem(error.message);
      setScanned("");
    });
  }, [scanned, onDone]);

  if (scanned) return <p className="m-auto p-6 text-center text-muted">Connecting this phone…</p>;
  if (password) return <SignInPage onDone={onDone} onCancel={() => setPassword(false)} />;
  return (
    <div className="pt-8">
      {problem && (
        <p role="alert" className="mx-auto max-w-md px-6 text-alert">
          {problem}
        </p>
      )}
      <EntryForm
        title="Connect this phone"
        hint="On the church computer, open Settings, press Connect a phone, and scan the square. Or type the code from under it."
        submitLabel="Connect"
        onSubmit={async (values) => onDone(await connectPhone(String(values.get("code"))))}
      >
        <Field label="Code" name="code" autoComplete="off" />
      </EntryForm>
      <p className="text-center">
        <button
          className="text-muted underline underline-offset-2"
          onClick={() => setPassword(true)}
        >
          Sign in with a password instead
        </button>
      </p>
    </div>
  );
}
