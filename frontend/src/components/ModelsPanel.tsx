import { CircleCheck, Download, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import {
  changeModel,
  listModels,
  removeModel,
  removeOldModels,
  type SpeechModel,
  type SpeechModels,
} from "../api";
import { megabytes } from "../megabytes";
import { Panel } from "./Panel";

const REFRESH_MS = 1000;

function state(model: SpeechModel): string {
  if (model.task === "waiting") return "Waiting for the other work to end…";
  if (model.task === "checking") return "Checking every file…";
  if (model.task === "downloading")
    return (model.percent ?? 0) < 100
      ? `Downloading, ${model.percent ?? 0}%`
      : "Unpacking. If SautiNexa is listening, this ends after you press Stop.";
  return model.message || (model.installed ? "Installed" : "Not installed");
}

export function ModelsPanel({ listening }: { listening: boolean }) {
  const [found, setFound] = useState<SpeechModels | null>(null);
  const [asking, setAsking] = useState<string | null>(null);
  const [problem, setProblem] = useState("");
  const working = found?.models.some((model) => model.task) ?? false;

  const run = (action: () => Promise<SpeechModels>) => {
    setProblem("");
    setAsking(null);
    return action().then(setFound, (error: Error) => setProblem(error.message));
  };

  useEffect(() => {
    run(listModels);
  }, []);

  useEffect(() => {
    if (!working) return;
    const timer = setInterval(() => run(listModels), REFRESH_MS);
    return () => clearInterval(timer);
  }, [working]);

  return (
    <Panel title="Speech models" small>
      <div className="space-y-2 px-4 py-3">
        <p>
          These files turn speech into text on this computer. They need internet only to download.
          If the internet drops, press Download again and it continues.
        </p>
        {found && <p className="text-muted">Free space on this disk: {megabytes(found.free_space)}</p>}
        {problem && (
          <p role="alert" className="text-alert">
            {problem}
          </p>
        )}
      </div>
      <ul aria-label="Speech models">
        {found?.models.map((model) => (
          <li
            key={model.name}
            className="flex flex-wrap items-center gap-x-4 gap-y-2 border-t border-line px-4 py-3"
          >
            <div className="min-w-56 flex-1">
              <p className="font-medium">{model.description}</p>
              <p className="text-muted">
                Download of {megabytes(model.download_size)}. Licence: {model.licence}
              </p>
              <p
                role="status"
                className={
                  model.good === false || (!model.installed && !model.task) ? "text-alert" : "text-ok"
                }
              >
                {state(model)}
              </p>
              {model.percent !== null && (
                <progress
                  className="mt-1 w-full accent-gold"
                  aria-label={`Download of ${model.description}`}
                  max={100}
                  value={model.percent}
                />
              )}
            </div>
            {model.installed && (
              <button
                className="button-quiet"
                disabled={model.task !== null}
                onClick={() => run(() => changeModel(model, "check"))}
              >
                <CircleCheck size={15} aria-hidden /> Check
              </button>
            )}
            {(!model.installed || model.good === false) && (
              <button
                className="button-quiet"
                disabled={model.task !== null}
                onClick={() => run(() => changeModel(model, "download"))}
              >
                <Download size={15} aria-hidden /> Download
              </button>
            )}
            {model.removable && model.installed && (
              <button
                className="button-quiet"
                disabled={model.task !== null || listening}
                onClick={() => setAsking(model.name)}
              >
                <Trash2 size={15} aria-hidden /> Remove
              </button>
            )}
            {asking === model.name && (
              <div className="w-full rounded-md bg-raised p-3">
                <p>
                  Without this model, only “Kiswahili only” can listen. You need internet to download
                  it again.
                </p>
                <div className="mt-3 flex gap-3">
                  <button className="button-stop" onClick={() => run(() => removeModel(model))}>
                    Remove this model
                  </button>
                  <button className="button-quiet" onClick={() => setAsking(null)}>
                    Cancel
                  </button>
                </div>
              </div>
            )}
          </li>
        ))}
      </ul>
      {found && found.old_files > 0 && (
        <div className="flex flex-wrap items-center gap-3 border-t border-line px-4 py-3">
          <p className="min-w-56 flex-1">
            An old speech model from an earlier version uses {megabytes(found.old_files)}. Nothing
            needs it now.
          </p>
          <button className="button-quiet" disabled={listening} onClick={() => run(removeOldModels)}>
            <Trash2 size={15} aria-hidden /> Clear old model
          </button>
        </div>
      )}
    </Panel>
  );
}
