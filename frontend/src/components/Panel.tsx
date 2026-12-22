import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

export function Panel({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section
      aria-label={title}
      className="flex min-h-56 flex-col rounded-lg border border-line bg-panel lg:min-h-0"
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
