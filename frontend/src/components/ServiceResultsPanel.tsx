import type { FormEvent } from "react";
import { saveCounts, type Service, type ServiceResults } from "../api";
import { Panel } from "./Panel";
import { useTask } from "./useTask";

interface Props {
  service: Service;
  results: ServiceResults | null;
  onChange: (results: ServiceResults) => void;
}

const count = (form: FormData, name: string) => {
  const typed = String(form.get(name)).trim();
  return typed === "" ? null : Number(typed);
};

/** The numbers of one service, and the two that only a person can count. */
export function ServiceResultsPanel({ service, results, onChange }: Props) {
  const { busy, problem, run } = useTask();

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    run(async () =>
      onChange(
        await saveCounts(service, {
          missed: count(form, "missed"),
          wrong_on_screen: count(form, "wrong_on_screen"),
        }),
      ),
    );
  }

  return (
    <Panel title="This service" small>
      {!results ? (
        <p className="p-4 text-muted">Loading…</p>
      ) : !results.rows.length ? (
        <p className="p-4 text-muted">
          The results appear here after you listen to a service and press Stop.
        </p>
      ) : (
        <>
          <dl className="divide-y divide-line px-4">
            {results.rows.map((row) => (
              <div key={row.label} className="grid gap-x-4 py-3 sm:grid-cols-[1fr_1.4fr]">
                <dt className="text-muted">{row.label}</dt>
                <dd>
                  <span className="text-base font-medium">{row.value}</span>
                  {row.note && <p className="mt-0.5 text-xs text-muted">{row.note}</p>}
                </dd>
              </div>
            ))}
          </dl>
          <form
            // A new form when the saved numbers change, so that it shows them.
            key={`${results.missed} ${results.wrong_on_screen}`}
            onSubmit={save}
            className="flex flex-wrap items-end gap-4 border-t border-line p-4"
          >
            <label className="min-w-56 flex-1">
              <span className="mb-1.5 block">Passages the preacher used that SautiNexa missed</span>
              <input
                className="field"
                type="number"
                name="missed"
                min={0}
                max={999}
                defaultValue={results.missed ?? ""}
              />
            </label>
            <label className="min-w-56 flex-1">
              <span className="mb-1.5 block">Wrong passages that people saw on the projector</span>
              <input
                className="field"
                type="number"
                name="wrong_on_screen"
                min={0}
                max={999}
                defaultValue={results.wrong_on_screen ?? ""}
              />
            </label>
            <button className="button-quiet py-2" disabled={busy}>
              Save counts
            </button>
            {problem && (
              <p role="alert" className="w-full text-alert">
                {problem}
              </p>
            )}
          </form>
        </>
      )}
    </Panel>
  );
}
