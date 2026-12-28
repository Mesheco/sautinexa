import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

interface Props {
  title: string;
  /** As tall as its contents, instead of filling the space. */
  small?: boolean;
  /** Shown beside the title. */
  action?: ReactNode;
  children: ReactNode;
}

export function Panel({ title, small, action, children }: Props) {
  return (
    <section
      aria-label={title}
      className={`flex flex-col rounded-lg border border-line bg-panel shadow-card ${small ? "shrink-0" : "min-h-56 flex-1"}`}
    >
      <div className="flex flex-wrap items-center gap-3 border-b border-line px-4 py-2">
        <h2 className="py-1 font-semibold">{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}

/** What an empty panel says. */
export function NotYet({ icon: Icon, children }: { icon: LucideIcon; children: ReactNode }) {
  return (
    <div className="m-auto min-h-0 max-w-xs overflow-y-auto p-4 text-center text-muted">
      <Icon className="mx-auto mb-3" size={24} strokeWidth={1.5} aria-hidden />
      <p className="text-balance">{children}</p>
    </div>
  );
}
