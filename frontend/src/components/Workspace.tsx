import { BookOpen, type LucideIcon, Mic } from "lucide-react";
import type { ReactNode } from "react";
import type { Service } from "../api";

function Panel({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section aria-label={title} className="flex min-h-56 flex-col rounded-lg border border-line bg-panel">
      <h2 className="border-b border-line px-4 py-3 font-semibold">{title}</h2>
      {children}
    </section>
  );
}

function NotYet({ icon: Icon, children }: { icon: LucideIcon; children: ReactNode }) {
  return (
    <div className="m-auto max-w-xs p-6 text-center text-muted">
      <Icon className="mx-auto mb-3" size={24} strokeWidth={1.5} aria-hidden />
      <p className="text-balance">{children}</p>
    </div>
  );
}

/** Where the operator works during a service. Later phases fill these panels. */
export function Workspace({ service }: { service: Service }) {
  return (
    <div className="flex flex-col p-4 lg:h-full">
      <h1 className="mb-4 text-xl font-semibold wrap-anywhere">{service.name}</h1>
      <div className="grid flex-1 gap-4 xl:grid-cols-[1fr_minmax(20rem,26rem)]">
        <Panel title="Live transcript">
          <NotYet icon={Mic}>
            Listening is not built yet. Spoken words will appear here once audio is added in Phase 2.
          </NotYet>
        </Panel>
        <div className="grid gap-4 xl:grid-rows-[auto_1fr]">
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
