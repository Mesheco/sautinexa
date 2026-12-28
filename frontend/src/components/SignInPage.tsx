import { type Session, signIn } from "../api";
import { EntryForm, Field } from "./EntryForm";

interface Props {
  /** Asks for the pastor, and not for the operator. */
  desk?: boolean;
  onDone: (session: Session) => void;
  onCancel?: () => void;
}

export function SignInPage({ desk, onDone, onCancel }: Props) {
  const form = (
    <EntryForm
      title={desk ? "Sign in to the Pastor’s Desk" : "Sign in to SautiNexa"}
      hint={
        desk
          ? "Prepare your sermons here. Other accounts cannot open what you write."
          : "If you forgot your password, ask the person who manages SautiNexa at your church."
      }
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
  if (onCancel) return form; // on a phone, which was asked for a code first
  // The same accounts open both, but each person begins where their own work is.
  const spaces = [
    { name: "Church Operations", address: "/", here: !desk },
    { name: "Pastor’s Desk", address: "/pastor", here: desk },
  ];
  return (
    <>
      <nav aria-label="Workspace" className="grid grid-cols-2 border-b border-line">
        {spaces.map((space) => (
          <a
            key={space.name}
            href={space.address}
            aria-current={space.here ? "page" : undefined}
            className="border-b-2 border-transparent px-4 py-3 text-center text-muted hover:text-ink aria-[current=page]:border-brass aria-[current=page]:font-semibold aria-[current=page]:text-ink"
          >
            {space.name}
          </a>
        ))}
      </nav>
      {form}
    </>
  );
}
