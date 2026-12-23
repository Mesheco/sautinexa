import { Pencil, Plus, Trash2 } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import {
  type Campus,
  changeChurch,
  type Church,
  deleteCampus,
  listCampuses,
  saveCampus,
} from "../api";
import { Field } from "./EntryForm";
import { Panel } from "./Panel";
import { useTask } from "./useTask";

interface Props {
  church: Church;
  onChange: (church: Church) => void;
}

/** The church's own details, and the places where it meets. */
export function ChurchPanel({ church, onChange }: Props) {
  const [campuses, setCampuses] = useState<Campus[]>([]);
  /** What is being typed: the church, a campus, or a new one. */
  const [editing, setEditing] = useState<"church" | "new" | Campus | null>(null);
  const [removing, setRemoving] = useState<string | null>(null);
  const { busy, problem, run } = useTask();

  const load = () => listCampuses(church.id).then(setCampuses);
  useEffect(() => {
    run(load);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [church.id]);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    const [name, location] = [String(values.get("name")), String(values.get("location"))];
    const done = await run(async () => {
      if (editing === "church") {
        onChange(await changeChurch(church, name, location));
      } else {
        await saveCampus(
          church.id,
          name,
          location,
          editing && editing !== "new" ? editing.id : undefined,
        );
        await load();
      }
    });
    if (done) setEditing(null);
  }

  const now = editing === "church" ? church : editing === "new" ? null : editing;
  return (
    <Panel title="Church and campuses" small>
      <div className="flex flex-wrap items-center gap-3 px-4 py-3">
        <p className="min-w-0 flex-1 wrap-anywhere">
          <strong className="font-semibold">{church.name}</strong>
          {church.location && <span className="text-muted">, {church.location}</span>}
        </p>
        <button
          className="button-quiet"
          aria-label="Change the church"
          onClick={() => setEditing("church")}
        >
          <Pencil size={14} aria-hidden /> Change
        </button>
      </div>
      <ul aria-label="Campuses">
        {campuses.map((campus) => (
          <li
            key={campus.id}
            className="flex flex-wrap items-center gap-2 border-t border-line px-4 py-2"
          >
            <span className="min-w-0 flex-1 wrap-anywhere">
              {campus.name}
              {campus.location && <span className="text-muted">, {campus.location}</span>}
            </span>
            {removing === campus.id ? (
              <>
                <span className="text-muted">Its services stay.</span>
                <button
                  className="button-stop"
                  disabled={busy}
                  onClick={() =>
                    run(async () => {
                      await deleteCampus(church.id, campus);
                      setRemoving(null);
                      await load();
                    })
                  }
                >
                  Delete
                </button>
                <button className="button-quiet" onClick={() => setRemoving(null)}>
                  Cancel
                </button>
              </>
            ) : (
              <>
                <button
                  className="button-quiet px-2"
                  aria-label={`Change ${campus.name}`}
                  onClick={() => setEditing(campus)}
                >
                  <Pencil size={14} aria-hidden />
                </button>
                <button
                  className="button-quiet px-2"
                  aria-label={`Delete ${campus.name}`}
                  onClick={() => setRemoving(campus.id)}
                >
                  <Trash2 size={14} aria-hidden />
                </button>
              </>
            )}
          </li>
        ))}
      </ul>
      {editing ? (
        <form
          key={now?.id ?? "new"}
          onSubmit={save}
          className="space-y-3 border-t border-line px-4 py-3"
        >
          <Field
            label={editing === "church" ? "Church name" : "Campus name"}
            name="name"
            defaultValue={now?.name}
            autoFocus
          />
          <Field
            label="Town or area"
            name="location"
            required={false}
            defaultValue={now?.location ?? ""}
          />
          <div className="flex gap-3">
            <button className="button-primary" disabled={busy}>
              Save
            </button>
            <button type="button" className="button-quiet" onClick={() => setEditing(null)}>
              Cancel
            </button>
          </div>
        </form>
      ) : (
        <div className="space-y-2 border-t border-line px-4 py-3">
          {campuses.length === 0 && (
            <p className="text-muted">
              If the church meets in more than one place, add each place. You can then choose one
              for each service.
            </p>
          )}
          <button className="button-quiet" onClick={() => setEditing("new")}>
            <Plus size={15} aria-hidden /> Add campus
          </button>
        </div>
      )}
      {problem && (
        <p role="alert" className="border-t border-line px-4 py-2 text-alert">
          {problem}
        </p>
      )}
    </Panel>
  );
}
