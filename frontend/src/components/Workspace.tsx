import { useState } from "react";
import type { Church, Service } from "../api";
import type { Listening } from "../useListening";
import { Panel } from "./Panel";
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
  return (
    <div className="flex min-h-0 flex-col p-4 lg:h-full">
      <h1 className="mb-4 text-xl font-semibold wrap-anywhere">{service.name}</h1>
      <div className="grid min-h-0 flex-1 grid-cols-[minmax(0,1fr)] gap-4 lg:max-xl:grid-rows-[24rem_auto] lg:max-xl:overflow-y-auto xl:grid-cols-[minmax(0,1fr)_minmax(24rem,32rem)] xl:grid-rows-[minmax(0,1fr)]">
        <TranscriptPanel
          key={service.id}
          service={service}
          listening={listening}
          onDeleted={() => setDeletions((count) => count + 1)}
        />
        <div className="flex min-h-0 flex-col gap-4">
          <ScripturePanel
            key={service.id}
            church={church}
            service={service}
            listening={listening}
            reload={deletions}
            onChurchChange={onChurchChange}
          />
          <Panel title="Projector preview" small>
            <p className="px-4 py-3 text-muted">
              Nothing on screen. Projecting approved passages arrives in Phase 5.
            </p>
          </Panel>
        </div>
      </div>
    </div>
  );
}
