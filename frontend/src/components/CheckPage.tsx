import { Check, Copy } from "lucide-react";
import { useEffect, useState } from "react";
import { getResults, type Service, type ServiceResults, type VoiceTest } from "../api";
import type { Listening } from "../useListening";
import { ReadAloudPanel } from "./ReadAloudPanel";
import { ServiceResultsPanel } from "./ServiceResultsPanel";
import { asText } from "./testWords";

interface Props {
  service: Service;
  listening: Listening;
  away: boolean;
}

/** How well SautiNexa hears, before a service and after it. */
export function CheckPage({ service, listening, away }: Props) {
  const [tests, setTests] = useState<VoiceTest[]>([]);
  const [results, setResults] = useState<ServiceResults | null>(null);
  const [problem, setProblem] = useState("");
  const [copied, setCopied] = useState(false);
  const idle = listening.phase === "idle";

  // Look again when listening ends, because that is when its numbers are saved.
  useEffect(() => {
    if (idle) getResults(service).then(setResults, (error: Error) => setProblem(error.message));
  }, [service, idle]);

  async function copy() {
    try {
      await navigator.clipboard.writeText(asText(results?.rows ?? [], tests));
      setCopied(true);
    } catch {
      setProblem("The browser did not allow copying. Take a screenshot instead.");
    }
  }

  return (
    <div className="min-h-0 overflow-y-auto">
      <div className="mx-auto max-w-3xl space-y-4">
        <ReadAloudPanel
          churchId={service.church_id}
          listening={listening}
          away={away}
          onResults={setTests}
        />
        <ServiceResultsPanel service={service} results={results} onChange={setResults} />
        {problem && (
          <p role="alert" className="text-alert">
            {problem}
          </p>
        )}
        <div className="flex flex-wrap items-center gap-3 pb-4">
          <button
            className="button-quiet"
            disabled={!tests.length && !results?.rows.length}
            onClick={copy}
          >
            {copied ? <Check size={15} aria-hidden /> : <Copy size={15} aria-hidden />}
            {copied ? "Copied" : "Copy all results"}
          </button>
          <span className="text-muted">Only numbers are copied, no words from the sermon.</span>
        </div>
      </div>
    </div>
  );
}
