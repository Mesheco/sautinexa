import { type Session, signIn } from "../api";
import { EntryForm, Field } from "./EntryForm";

interface Props {
  onDone: (session: Session) => void;
  onCancel?: () => void;
}

export function SignInPage({ onDone, onCancel }: Props) {
  return (
    <EntryForm
      title="Sign in to SautiNexa"
      hint="If you forgot your password, ask the person who manages SautiNexa at your church."
      submitLabel="Sign in"
      onSubmit={async (values) =>
        onDone(await signIn(String(values.get("username")), String(values.get("password"))))
      }
      onCancel={onCancel}
    >
      <Field label="User name" name="username" autoComplete="username" autoFocus />
      <Field label="Password" name="password" type="password" autoComplete="current-password" />
    </EntryForm>
  );
}
