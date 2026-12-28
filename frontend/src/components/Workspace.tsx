import { Pencil } from "lucide-react";
import { useState } from "react";
import type { Church, Service } from "../api";
import { useSession } from "../session";
import type { Listening } from "../useListening";
import { useScreen } from "../useScreen";
import { CheckPage } from "./CheckPage";
import { LessonPage } from "./LessonPage";
import { RecordPage } from "./RecordPage";
import { ScreenPanel } from "./ScreenPanel";
import { ScripturePanel } from "./ScripturePanel";
import { TranscriptPanel } from "./TranscriptPanel";

export type Tab = "live" | "record" | "lesson" | "check";
const TABS: Record<Tab, string> = {
  live: "Live service",
  record: "Sermon record",
  lesson: "Lesson and quiz",
  check: "Check accuracy",
};

interface Props {
  church: Church;
  service: Service;
  listening: Listening;
  tab: Tab;
  onTab: (tab: Tab) => void;
  onChurchChange: (church: Church) => void;
  onEdit: () => void;
}

/** Where the operator works: during the service, and on its record afterwards. */
export function Workspace({
  church,
  service,
  listening,
  tab,
  onTab,
  onChurchChange,
  onEdit,
}: Props) {
  const { away } = useSession();
  const [deletions, setDeletions] = useState(0);
  const { state, connected } = useScreen(church.id, "operator");
  return (
    <div className="flex min-h-0 flex-col p-4 lg:h-full">
      <div className="mb-4 flex flex-wrap items-center gap-x-6 gap-y-2">
        <h1 className="text-xl font-semibold wrap-anywhere">
          {service.name}
        </h1>
        <button
          className="button-quiet -ml-4 px-2"
          aria-label="Change this service"
          title="Change this service"
          disabled={listening.phase !== "idle"}
          onClick={onEdit}
        >
          <Pencil size={14} aria-hidden />
        </button>
        <div className="flex gap-1">
          {(Object.keys(TABS) as Tab[]).map((name) => (
            <button
              key={name}
              aria-pressed={tab === name}
              className="border-b-2 border-transparent px-3 py-1.5 text-muted hover:text-ink aria-pressed:border-brass aria-pressed:font-medium aria-pressed:text-ink"
              onClick={() => onTab(name)}
            >
              {TABS[name]}
            </button>
          ))}
        </div>
      </div>
      {tab === "check" ? (
        <CheckPage key={service.id} service={service} listening={listening} away={away} />
      ) : tab === "lesson" ? (
        <LessonPage key={service.id} service={service} />
      ) : tab === "record" ? (
        <RecordPage key={service.id} service={service} />
      ) : (
        <div className="grid min-h-0 flex-1 grid-cols-[minmax(0,1fr)] gap-4 lg:max-xl:auto-rows-max lg:max-xl:overflow-y-auto xl:grid-cols-[minmax(0,1fr)_minmax(24rem,32rem)] xl:grid-rows-[minmax(0,1fr)]">
          <div className="flex min-h-0 flex-col gap-4 xl:overflow-y-auto">
            <TranscriptPanel
              key={service.id}
              service={service}
              listening={listening}
              away={away}
              onDeleted={() => setDeletions((count) => count + 1)}
            />
            <ScreenPanel
              key={church.id}
              church={church}
              state={state}
              connected={connected}
              away={away}
            />
          </div>
          <ScripturePanel
            key={service.id}
            church={church}
            service={service}
            listening={listening}
            reload={deletions}
            screen={state}
            away={away}
            onChurchChange={onChurchChange}
          />
        </div>
      )}
    </div>
  );
}
