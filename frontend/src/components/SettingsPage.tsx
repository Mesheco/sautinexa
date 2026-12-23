import { ArrowLeft } from "lucide-react";
import { useState } from "react";
import { BackupPanel } from "./BackupPanel";
import { ModelsPanel } from "./ModelsPanel";

interface Props {
  listening: boolean;
  onClose: () => void;
}

/** What belongs to this computer, and not to one church. */
export function SettingsPage({ listening, onClose }: Props) {
  const [restored, setRestored] = useState(false);
  return (
    <div className="mx-auto w-full max-w-3xl p-4">
      <button
        className="button-quiet mb-4"
        // After a restore, load the page again, so that nothing from before is left on it.
        onClick={() => (restored ? location.reload() : onClose())}
      >
        <ArrowLeft size={15} aria-hidden /> Back
      </button>
      <div className="space-y-4">
        <BackupPanel listening={listening} onRestored={() => setRestored(true)} />
        <ModelsPanel listening={listening} />
      </div>
    </div>
  );
}
