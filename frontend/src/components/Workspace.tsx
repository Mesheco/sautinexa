import { useState } from "react";
import type { Church, Service } from "../api";
import type { Listening } from "../useListening";
import { useScreen } from "../useScreen";
import { ScreenPanel } from "./ScreenPanel";
import { ScripturePanel } from "./ScripturePanel";
import { TranscriptPanel } from "./TranscriptPanel";

interface Props {
  church: Church;
  service: Service;
  listening: Listening;
  onChurchChange: (church: Church) => void;
}

/** Where the operator works during a service. */
export function Workspace({ church, service, listening, onChurchChange }: Props) {
  const [deletions, setDeletions] = useState(0);
  const { state, connected } = useScreen(church.id, "operator");
  return (
    <div className="flex min-h-0 flex-col p-4 lg:h-full">
      <h1 className="mb-4 text-xl font-semibold wrap-anywhere">{service.name}</h1>
      <div className="grid min-h-0 flex-1 grid-cols-[minmax(0,1fr)] gap-4 lg:max-xl:auto-rows-max lg:max-xl:overflow-y-auto xl:grid-cols-[minmax(0,1fr)_minmax(24rem,32rem)] xl:grid-rows-[minmax(0,1fr)]">
        <div className="flex min-h-0 flex-col gap-4 xl:overflow-y-auto">
          <TranscriptPanel
            key={service.id}
            service={service}
            listening={listening}
            onDeleted={() => setDeletions((count) => count + 1)}
          />
          <ScreenPanel key={church.id} church={church} state={state} connected={connected} />
        </div>
        <ScripturePanel
          key={service.id}
          church={church}
          service={service}
          listening={listening}
          reload={deletions}
          screen={state}
          onChurchChange={onChurchChange}
        />
      </div>
    </div>
  );
}
