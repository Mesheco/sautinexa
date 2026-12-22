import type { Health } from "../api";

function Status({ label, value, good }: { label: string; value: string; good: boolean | null }) {
  const colour = good === null ? "bg-muted" : good ? "bg-ok" : "bg-alert";
  return (
    <div className="flex items-center gap-2">
      <span className={`size-2 rounded-full ${colour}`} aria-hidden />
      <dt className="text-muted">{label}</dt>
      <dd>{value}</dd>
    </div>
  );
}

interface Props {
  health: Health | null | undefined;
  listening: boolean;
}

export function StatusBar({ health, listening }: Props) {
  const checking = health === undefined;
  const database = health?.database;
  return (
    <footer className="flex flex-wrap items-center justify-between gap-x-6 gap-y-1 border-t border-line bg-panel px-4 py-2 text-xs">
      <dl className="flex flex-wrap gap-x-6 gap-y-1">
        <Status
          label="Backend"
          value={checking ? "Checking" : health ? "Connected" : "Not reachable"}
          good={checking ? null : health !== null}
        />
        <Status
          label="Database"
          value={
            !database
              ? "Unknown"
              : !database.connected
                ? "Cannot be opened"
                : database.up_to_date
                  ? "Ready"
                  : "Needs updating"
          }
          good={database ? database.connected && database.up_to_date : null}
        />
        <Status label="Audio" value={listening ? "Listening" : "Off"} good={listening || null} />
      </dl>
      {health && <span className="text-muted">Version {health.version}</span>}
    </footer>
  );
}
