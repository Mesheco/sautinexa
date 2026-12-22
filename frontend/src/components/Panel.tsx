import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

interface Props {
  title: string;
  /** As tall as its contents, instead of filling the space. */
  small?: boolean;
  children: ReactNode;
}

export function Panel({ title, small, children }: Props) {
  return (
    <section
      aria-label={title}
      className={`flex flex-col rounded-lg border border-line bg-panel ${small ? "shrink-0" : "min-h-56 flex-1"}`}
    >
      <h2 className="border-b border-line px-4 py-3 font-semibold">{title}</h2>
      {children}
    </section>
  );
}

/** What an empty panel says. */
export function NotYet({ icon: Icon, children }: { icon: LucideIcon; children: ReactNode }) {
  return (
    <div className="m-auto max-w-xs p-6 text-center text-muted">
      <Icon className="mx-auto mb-3" size={24} strokeWidth={1.5} aria-hidden />
      <p className="text-balance">{children}</p>
    </div>
  );
}
