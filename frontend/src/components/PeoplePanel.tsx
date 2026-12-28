import { KeyRound, UserPlus } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import {
  type AccessEvent,
  addPerson,
  changePassword,
  changePerson,
  type Church,
  listAccessEvents,
  listPeople,
  makeOwner,
  type Person,
  removePerson,
  type Role,
} from "../api";
import { useSession } from "../session";
import { Field } from "./EntryForm";
import { Panel } from "./Panel";
import { useTask } from "./useTask";

const ROLES: Record<Role, string> = {
  operator: "Operator",
  pastor: "Pastor",
  admin: "Administrator",
};
const PASSWORD_HINT = "At least 10 letters or numbers. Three or four words together are good.";
const formatTime = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

function NewPassword({ label = "Password", required = true }) {
  return (
    <Field
      label={label}
      name="password"
      type="password"
      autoComplete="new-password"
      minLength={10}
      required={required}
      hint={PASSWORD_HINT}
    />
  );
}

/** Before the first account, everybody at this computer can do everything. */
export function StartSignInPanel() {
  const { update } = useSession();
  const [open, setOpen] = useState(false);
  const { busy, problem, run } = useTask();

  function start(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    run(async () => {
      if (values.get("password") !== values.get("again"))
        throw new Error("The two passwords are different. Type them again.");
      update(
        await makeOwner(
          String(values.get("name")),
          String(values.get("username")),
          String(values.get("password")),
        ),
      );
    });
  }

  return (
    <Panel title="People and phones" small>
      <div className="space-y-3 px-4 py-3">
        <p>
          Now, anybody at this computer can open every record. Make an account for yourself to turn
          sign-in on. Then you can add other people, and use a phone as the remote control.
        </p>
        {open ? (
          <form onSubmit={start} className="space-y-3">
            <Field label="Your name" name="name" autoComplete="name" autoFocus />
            <Field
              label="User name"
              name="username"
              autoComplete="username"
              minLength={3}
              hint="Letters, numbers, dots and dashes, without spaces. Such as grace.w"
            />
            <NewPassword />
            <Field
              label="The same password again"
              name="again"
              type="password"
              autoComplete="new-password"
            />
            <p className="text-gold">
              Write the password down and keep it safe. From now on this page asks for it.
            </p>
            <div className="flex gap-3">
              <button className="button-primary" disabled={busy}>
                Turn sign-in on
              </button>
              <button type="button" className="button-quiet" onClick={() => setOpen(false)}>
                Cancel
              </button>
            </div>
          </form>
        ) : (
          <button className="button-quiet" onClick={() => setOpen(true)}>
            <KeyRound size={15} aria-hidden /> Make the owner’s account
          </button>
        )}
        {problem && (
          <p role="alert" className="text-alert">
            {problem}
          </p>
        )}
      </div>
    </Panel>
  );
}

/** Everybody who may sign in for this church. */
export function PeoplePanel({ church }: { church: Church }) {
  const { owner } = useSession();
  const [people, setPeople] = useState<Person[]>([]);
  const [form, setForm] = useState<"add" | { person: Person; what: "password" | "remove" } | null>(
    null,
  );
  const [events, setEvents] = useState<AccessEvent[] | null>(null);
  const { busy, problem, run } = useTask();

  const load = () => listPeople(church).then(setPeople);
  useEffect(() => {
    run(load);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [church.id]);

  /** Saves, shows the new list, and closes the form if it worked. */
  const save = async (action: () => Promise<unknown>) => {
    if (await run(async () => (await action(), await load()))) setForm(null);
  };

  function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    save(() =>
      addPerson(church, {
        name: String(values.get("name")),
        username: String(values.get("username")),
        password: String(values.get("password")) || null,
        role: values.get("role") as Role,
      }),
    );
  }

  function setPassword(event: FormEvent<HTMLFormElement>, person: Person) {
    event.preventDefault();
    const password = String(new FormData(event.currentTarget).get("password"));
    save(() => changePerson(church, person, { password }));
  }

  const cancel = (
    <button type="button" className="button-quiet" onClick={() => setForm(null)}>
      Cancel
    </button>
  );

  return (
    <Panel title="People" small>
      <ul aria-label="People">
        {people.map((person) => (
          <li key={person.id} className="border-b border-line px-4 py-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="min-w-32 flex-1 wrap-anywhere">
                {person.name}
                {person.you && " (you)"}{" "}
                <span className="text-muted">{person.username}</span>
              </span>
              {person.role === "owner" ? (
                <span className="py-1.5 text-muted">Owner</span>
              ) : (
                <>
                  <select
                    aria-label={`Role of ${person.name}`}
                    className="field w-auto py-1.5"
                    value={person.role}
                    disabled={busy || person.you}
                    onChange={(event) =>
                      save(() => changePerson(church, person, { role: event.target.value as Role }))
                    }
                  >
                    {Object.entries(ROLES).map(([role, name]) => (
                      <option key={role} value={role}>
                        {name}
                      </option>
                    ))}
                  </select>
                  {person.can_set_password && !person.you && (
                    <button
                      className="button-quiet"
                      aria-label={`New password for ${person.name}`}
                      onClick={() => setForm({ person, what: "password" })}
                    >
                      New password
                    </button>
                  )}
                  {!person.you && (
                    <button
                      className="button-quiet"
                      aria-label={`Remove ${person.name}`}
                      onClick={() => setForm({ person, what: "remove" })}
                    >
                      Remove
                    </button>
                  )}
                </>
              )}
            </div>
            {form && form !== "add" && form.person.id === person.id && (
              <div className="py-3">
                {form.what === "password" ? (
                  <form onSubmit={(event) => setPassword(event, person)} className="space-y-3">
                    <NewPassword label={`New password for ${person.name}`} />
                    <div className="flex gap-3">
                      <button className="button-primary" disabled={busy}>
                        Save
                      </button>
                      {cancel}
                    </div>
                  </form>
                ) : (
                  <div className="flex flex-wrap items-center gap-3">
                    <span>
                      They are signed out at once. What they wrote about services stays.{" "}
                      {person.role !== "operator" &&
                        "Sermons on their Pastor’s Desk are deleted if this is their only church, so ask them to save Word files first."}
                    </span>
                    <button
                      className="button-stop"
                      disabled={busy}
                      onClick={() => save(() => removePerson(church, person))}
                    >
                      Remove {person.name}
                    </button>
                    {cancel}
                  </div>
                )}
              </div>
            )}
          </li>
        ))}
      </ul>
      {form === "add" ? (
        <form onSubmit={add} className="space-y-3 px-4 py-3">
          <Field label="Name" name="name" autoComplete="off" autoFocus />
          <Field
            label="User name"
            name="username"
            autoComplete="off"
            minLength={3}
            hint="Letters, numbers, dots and dashes, without spaces."
          />
          <NewPassword label="First password" required={!owner} />
          {owner && (
            <p className="text-muted">
              For somebody who already signs in for another church here, leave the password empty.
            </p>
          )}
          <label className="block">
            <span className="mb-1.5 block font-medium">Role</span>
            <select name="role" className="field" defaultValue="operator">
              <option value="operator">Operator: runs services and writes sermon records</option>
              <option value="pastor">
                Pastor: also prepares sermons in private, on the Pastor’s Desk
              </option>
              <option value="admin">
                Administrator: also changes the church, campuses and people
              </option>
            </select>
          </label>
          <div className="flex gap-3">
            <button className="button-primary" disabled={busy}>
              Add person
            </button>
            {cancel}
          </div>
        </form>
      ) : (
        <div className="px-4 py-3">
          <button className="button-quiet" onClick={() => setForm("add")}>
            <UserPlus size={15} aria-hidden /> Add a person
          </button>
        </div>
      )}
      {problem && (
        <p role="alert" className="border-t border-line px-4 py-2 text-alert">
          {problem}
        </p>
      )}
      {owner && (
        <details
          className="border-t border-line px-4 py-2"
          onToggle={(event) =>
            event.currentTarget.open && run(async () => setEvents(await listAccessEvents()))
          }
        >
          <summary className="cursor-pointer text-muted">Who signed in, and what changed</summary>
          <ul aria-label="Recent events" className="mt-2 max-h-60 space-y-1 overflow-y-auto pb-2">
            {events?.map((event) => (
              <li key={event.at + event.what} className="wrap-anywhere">
                <time className="text-muted" dateTime={event.at}>
                  {formatTime.format(new Date(event.at))}
                </time>{" "}
                {event.who}: {event.what}
              </li>
            ))}
          </ul>
        </details>
      )}
    </Panel>
  );
}

export function MyPasswordPanel() {
  const [saved, setSaved] = useState(false);
  const [open, setOpen] = useState(false);
  const { name } = useSession();
  const { busy, problem, run } = useTask();

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    const done = await run(() =>
      changePassword(String(values.get("current")), String(values.get("password"))),
    );
    setSaved(done);
    if (done) setOpen(false);
  }

  return (
    <Panel title="Your account" small>
      <div className="space-y-3 px-4 py-3">
        <p>You are signed in as {name}.</p>
        {saved && (
          <p role="status" className="text-ok">
            The password was changed. Your other browsers were signed out.
          </p>
        )}
        {open ? (
          <form onSubmit={save} className="space-y-3">
            <Field
              label="Present password"
              name="current"
              type="password"
              autoComplete="current-password"
              autoFocus
            />
            <NewPassword label="New password" />
            <div className="flex gap-3">
              <button className="button-primary" disabled={busy}>
                Save
              </button>
              <button type="button" className="button-quiet" onClick={() => setOpen(false)}>
                Cancel
              </button>
            </div>
          </form>
        ) : (
          <button className="button-quiet" onClick={() => setOpen(true)}>
            <KeyRound size={15} aria-hidden /> Change password
          </button>
        )}
        {problem && (
          <p role="alert" className="text-alert">
            {problem}
          </p>
        )}
      </div>
    </Panel>
  );
}
