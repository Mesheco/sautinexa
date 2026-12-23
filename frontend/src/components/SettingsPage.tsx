import { ArrowLeft } from "lucide-react";
import type { Church } from "../api";
import { useState } from "react";
import { BackupPanel } from "./BackupPanel";
import { CloudPanel } from "./CloudPanel";
import { ModelsPanel } from "./ModelsPanel";

interface Props {
  /** Empty on a new computer, before the first church. */
  church: Church | undefined;
  listening: boolean;
  onClose: () => void;
}

/** Cloud sync for the church, and what belongs to this computer. */
export function SettingsPage({ church, listening, onClose }: Props) {
  const [replaced, setReplaced] = useState(false);
  return (
    <div className="mx-auto w-full max-w-3xl p-4">
      <button
        className="button-quiet mb-4"
        // After a restore, or when records arrived, load the page again, so that nothing from before is left on it.
        onClick={() => (replaced ? location.reload() : onClose())}
      >
        <ArrowLeft size={15} aria-hidden /> Back
      </button>
      <div className="space-y-4">
        <CloudPanel
          key={church?.id}
          church={church}
          listening={listening}
          onReceived={() => setReplaced(true)}
        />
        <BackupPanel listening={listening} onRestored={() => setReplaced(true)} />
        <ModelsPanel listening={listening} />
      </div>
    </div>
  );
}
