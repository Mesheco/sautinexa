import { Download, RotateCcw, Save, Upload } from "lucide-react";
import { type ChangeEvent, useEffect, useState } from "react";
import {
  addBackup,
  type Backup,
  backupFileAddress,
  listBackups,
  makeBackup,
  restoreBackup,
} from "../api";
import { megabytes } from "../megabytes";
import { Panel } from "./Panel";

const formatTime = new Intl.DateTimeFormat(undefined, {
  weekday: "short",
  day: "numeric",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
});

const KINDS: Record<Backup["kind"], string> = {
  manual: "Made by you",
  auto: "Automatic",
  "before-restore": "What a restore replaced",
  "before-sync": "Before connecting to the cloud",
  added: "Added from a file",
};

const counted = (number: number, one: string, many: string) =>
  `${number.toLocaleString()} ${number === 1 ? one : many}`;

const contents = ({ churches, services, lines }: Backup) =>
  [
    counted(churches, "church", "churches"),
    counted(services, "service", "services"),
    counted(lines, "transcript line", "transcript lines"),
  ].join(", ");

interface Props {
  listening: boolean;
  onRestored: () => void;
}

export function BackupPanel({ listening, onRestored }: Props) {
  const [folder, setFolder] = useState("");
  const [backups, setBackups] = useState<Backup[] | null>(null);
  const [asking, setAsking] = useState<string | null>(null);
  const [busy, setBusy] = useState("");
  const [message, setMessage] = useState("");
  const [problem, setProblem] = useState("");

  async function load() {
    const found = await listBackups();
    setFolder(found.folder);
    setBackups(found.backups);
  }

  useEffect(() => {
    load().catch((error: Error) => setProblem(error.message));
  }, []);

  async function run(doing: string, action: () => Promise<string>) {
    setBusy(doing);
    setMessage("");
    setProblem("");
    try {
      const done = await action();
      await load();
      setMessage(done);
    } catch (error) {
      setProblem((error as Error).message);
    }
    setBusy("");
  }

  const make = () =>
    run("Making a backup…", async () => {
      const made = await makeBackup();
      return `Backup made: ${contents(made)}.`;
    });

  function add(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = ""; // so that the same file can be chosen again
    if (!file) return;
    run("Checking the file…", async () => {
      const added = await addBackup(file);
      return `Added the backup from ${formatTime.format(new Date(added.made_at))}. Nothing has changed yet. Press Restore beside it to use it.`;
    });
  }

  async function restore(backup: Backup) {
    setAsking(null);
    await run("Restoring. Keep this page open…", async () => {
      await restoreBackup(backup);
      onRestored();
      return "The backup was restored. What was here before is in the list, as “What a restore replaced”.";
    });
  }

  return (
    <Panel
      title="Backups"
      small
      action={
        <div className="ml-auto flex flex-wrap gap-2">
          <label className="button-quiet cursor-pointer focus-within:outline-2 focus-within:outline-gold has-disabled:opacity-60">
            <Upload size={15} aria-hidden /> Add a backup file
            <input
              type="file"
              accept=".zip"
              className="sr-only"
              disabled={Boolean(busy)}
              onChange={add}
            />
          </label>
          <button className="button-quiet" disabled={Boolean(busy)} onClick={make}>
            <Save size={15} aria-hidden /> Back up now
          </button>
        </div>
      }
    >
      <div className="space-y-2 px-4 py-3">
        <p>
          A backup holds every church, service, transcript, sermon record and picture. SautiNexa makes
          one on each day that you start it.
        </p>
        <p className="text-gold">
          If this computer is lost or breaks, these backups go with it. Press Save a copy and put
          the file on a USB drive. Anyone who has the file can read it.
        </p>
        {folder && <p className="text-muted wrap-anywhere">Folder: {folder}</p>}
        {listening && <p className="text-muted">Press Stop before you restore a backup.</p>}
        {(busy || message) && <p role="status">{busy || message}</p>}
        {problem && (
          <p role="alert" className="text-alert">
            {problem}
          </p>
        )}
      </div>
      {backups?.length === 0 && (
        <p className="border-t border-line px-4 py-3 text-muted">There are no backups yet.</p>
      )}
      <ul aria-label="Backups" className="max-h-96 overflow-y-auto">
        {backups?.map((backup) => (
          <li key={backup.name} className="border-t border-line px-4 py-3">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
              <div className="min-w-56 flex-1">
                <p className="font-medium">{formatTime.format(new Date(backup.made_at))}</p>
                <p className="text-muted">
                  {KINDS[backup.kind]}, {megabytes(backup.size)}
                </p>
                <p className="text-muted">{contents(backup)}</p>
              </div>
              <a className="button-quiet" href={backupFileAddress(backup)} download={backup.name}>
                <Download size={15} aria-hidden /> Save a copy
              </a>
              <button
                className="button-quiet"
                disabled={Boolean(busy) || listening}
                onClick={() => setAsking(backup.name)}
              >
                <RotateCcw size={15} aria-hidden /> Restore
              </button>
            </div>
            {asking === backup.name && (
              <div role="alertdialog" aria-label="Restore this backup?" className="mt-3 rounded-md bg-raised p-3">
                <p>
                  This replaces everything in SautiNexa, for all churches, with this backup. What is
                  here now is backed up first, so you can go back.
                </p>
                <div className="mt-3 flex gap-3">
                  <button className="button-stop" autoFocus onClick={() => restore(backup)}>
                    Replace everything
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
    </Panel>
  );
}
