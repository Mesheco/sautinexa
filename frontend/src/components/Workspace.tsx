import { BookOpen } from "lucide-react";
import type { Service } from "../api";
import type { Listening } from "../useListening";
import { NotYet, Panel } from "./Panel";
import { TranscriptPanel } from "./TranscriptPanel";

/** Where the operator works during a service. Later phases fill the other panels. */
export function Workspace({ service, listening }: { service: Service; listening: Listening }) {
  return (
    <div className="flex min-h-0 flex-col p-4 lg:h-full">
      <h1 className="mb-4 text-xl font-semibold wrap-anywhere">{service.name}</h1>
      <div className="grid min-h-0 flex-1 gap-4 lg:max-xl:grid-rows-[24rem_auto] lg:max-xl:overflow-y-auto xl:grid-cols-[1fr_minmax(20rem,26rem)] xl:grid-rows-[minmax(0,1fr)]">
        <TranscriptPanel key={service.id} service={service} listening={listening} />
        <div className="flex flex-col gap-4 *:shrink-0 *:last:grow xl:min-h-0 xl:overflow-y-auto">
          <Panel title="Projector preview">
            <div className="m-4 grid aspect-video place-items-center rounded bg-black text-muted">
              Nothing on screen
            </div>
          </Panel>
          <Panel title="Detected scripture">
            <NotYet icon={BookOpen}>
              Bible references will wait here for your approval. This arrives in Phase 4.
            </NotYet>
          </Panel>
        </div>
      </div>
    </div>
  );
}
