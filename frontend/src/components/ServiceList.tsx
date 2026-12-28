import { Plus } from "lucide-react";
import type { Campus, Service } from "../api";

const formatTime = new Intl.DateTimeFormat(undefined, {
  weekday: "short",
  day: "numeric",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
});

interface Props {
  services: Service[];
  campuses: Campus[];
  selectedId: string | null;
  /** While listening, so that the transcript cannot end up under another service. */
  locked: boolean;
  onSelect: (id: string) => void;
  onAdd: () => void;
}

export function ServiceList({ services, campuses, selectedId, locked, onSelect, onAdd }: Props) {
  return (
    <nav aria-label="Services" className="flex flex-col on-navy border-line bg-booth text-ink max-lg:border-b lg:border-r">
      <div className="flex items-center justify-between px-4 py-3">
        <h2 className="font-semibold">Services</h2>
        <button className="button-quiet" disabled={locked} onClick={onAdd}>
          <Plus size={15} aria-hidden /> New service
        </button>
      </div>
      <ul className="min-h-0 flex-1 space-y-1 overflow-y-auto px-2 pb-3 max-lg:max-h-48">
        {services.map((service) => (
          <li key={service.id}>
            <button
              onClick={() => onSelect(service.id)}
              disabled={locked}
              aria-current={service.id === selectedId}
              className="w-full rounded-md px-3.5 py-2.5 text-left enabled:hover:bg-raised disabled:not-aria-current:opacity-60 aria-current:bg-raised aria-current:shadow-[inset_3px_0_0_var(--color-brass)]"
            >
              <span className="block font-medium wrap-anywhere">{service.name}</span>
              <time dateTime={service.starts_at} className="text-muted tabular-nums">
                {formatTime.format(new Date(service.starts_at))}
              </time>
              {service.campus_id && (
                <span className="block text-muted wrap-anywhere">
                  {campuses.find((campus) => campus.id === service.campus_id)?.name}
                </span>
              )}
            </button>
          </li>
        ))}
      </ul>
    </nav>
  );
}
