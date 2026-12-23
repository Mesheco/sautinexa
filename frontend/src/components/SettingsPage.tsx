import { ArrowLeft } from "lucide-react";
import { useState } from "react";
import type { Church } from "../api";
import { useSession } from "../session";
import { BackupPanel } from "./BackupPanel";
import { ChurchPanel } from "./ChurchPanel";
import { CloudPanel } from "./CloudPanel";
import { ModelsPanel } from "./ModelsPanel";
import { MyPasswordPanel, PeoplePanel, StartSignInPanel } from "./PeoplePanel";
import { PhonesPanel } from "./PhonesPanel";

interface Props {
  /** Empty on a new computer, before the first church. */
  church: Church | undefined;
  listening: boolean;
  onChurchChange: (church: Church) => void;
  onClose: () => void;
}

/** What belongs to the church, and what belongs to this computer. Each person sees their part. */
export function SettingsPage({ church, listening, onChurchChange, onClose }: Props) {
  const { sign_in_on, owner, away, may } = useSession();
  const [replaced, setReplaced] = useState(false);
  const admin = may("admin", church?.id);
  // Backups, speech models and secret codes stay at the church computer.
  const keeper = owner && !away;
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
        {church && admin && (
          <ChurchPanel key={church.id} church={church} onChange={onChurchChange} />
        )}
        {!sign_in_on && <StartSignInPanel />}
        {church && sign_in_on && <PhonesPanel key={`phones ${church.id}`} church={church} />}
        {church && sign_in_on && admin && (
          <PeoplePanel key={`people ${church.id}`} church={church} />
        )}
        {sign_in_on && <MyPasswordPanel />}
        {(keeper || (church && admin)) && (
          <CloudPanel
            key={`cloud ${church?.id}`}
            church={church}
            listening={listening}
            owner={keeper}
            onReceived={() => setReplaced(true)}
          />
        )}
        {keeper && <BackupPanel listening={listening} onRestored={() => setReplaced(true)} />}
        {keeper && <ModelsPanel listening={listening} />}
      </div>
    </div>
  );
}
