import { ArrowLeft, Search } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { findSermons, type Sermon } from "../api";

const formatDate = new Intl.DateTimeFormat(undefined, {
  weekday: "short",
  day: "numeric",
  month: "long",
  year: "numeric",
});

interface Props {
  churchId: string;
  /** While listening, only this service can be opened. */
  onlyService: string | null;
  onOpen: (serviceId: string) => void;
  onClose: () => void;
}

/** Every sermon of the church, and a search through them. */
export function SermonsPage({ churchId, onlyService, onOpen, onClose }: Props) {
  const [typed, setTyped] = useState("");
  const [words, setWords] = useState("");
  const [sermons, setSermons] = useState<Sermon[] | null>(null);
  const [problem, setProblem] = useState("");

  useEffect(() => {
    let outdated = false;
    findSermons(churchId, words).then(
      (found) => {
        if (outdated) return;
        setSermons(found);
        setProblem("");
      },
      (error: Error) => !outdated && setProblem(error.message),
    );
    return () => {
      outdated = true;
    };
  }, [churchId, words]);

  function search(event: FormEvent) {
    event.preventDefault();
    setWords(typed.trim());
  }

  function showAll() {
    setTyped("");
    setWords("");
  }

  return (
    <div className="mx-auto w-full max-w-3xl p-4">
      <button className="button-quiet mb-4" onClick={onClose}>
        <ArrowLeft size={15} aria-hidden /> Back to the service
      </button>
      <h1 className="text-xl font-semibold">Sermons</h1>
      <form onSubmit={search} role="search" className="mt-3 flex gap-2">
        <input
          aria-label="Words to find"
          className="field"
          placeholder="A word, topic, preacher or passage, such as neema or Romans 8"
          maxLength={80}
          autoFocus
          value={typed}
          onChange={(event) => setTyped(event.target.value)}
        />
        <button className="button-primary inline-flex shrink-0 items-center gap-1.5">
          <Search size={16} aria-hidden /> Find
        </button>
      </form>
      {onlyService && (
        <p className="mt-3 text-gold">
          SautiNexa is listening. Press Stop before you open another service.
        </p>
      )}
      {problem && (
        <p role="alert" className="mt-3 text-alert">
          {problem}
        </p>
      )}
      {words && sermons && !problem && (
        <p role="status" className="mt-3 text-muted">
          {sermons.length === 0
            ? `No sermon has “${words}”.`
            : `${sermons.length === 1 ? "1 sermon has" : `${sermons.length} sermons have`} “${words}”.`}{" "}
          <button className="underline underline-offset-2" onClick={showAll}>
            Show all
          </button>
        </p>
      )}
      <ul aria-label="Sermons" className="mt-4 space-y-2">
        {sermons?.map(({ service, title, preacher, topics, lines, matches, more }) => (
          <li key={service.id}>
            <button
              className="w-full rounded-lg border border-line bg-panel px-4 py-3 text-left enabled:hover:bg-raised disabled:opacity-60"
              disabled={onlyService !== null && onlyService !== service.id}
              onClick={() => onOpen(service.id)}
            >
              <span className="block text-base font-semibold wrap-anywhere">
                {title || service.name}
              </span>
              <span className="block text-muted wrap-anywhere">
                {[
                  formatDate.format(new Date(service.starts_at)),
                  title && service.name,
                  preacher,
                  lines === 0 && "no transcript",
                ]
                  .filter(Boolean)
                  .join(", ")}
              </span>
              {topics.length > 0 && (
                <span className="block text-muted wrap-anywhere">Topics: {topics.join(", ")}</span>
              )}
              {matches.map((match, index) => (
                <span key={index} className="mt-1.5 block wrap-anywhere">
                  <span className="text-gold">{match.where}:</span> {match.text}
                </span>
              ))}
              {more > 0 && (
                <span className="mt-1.5 block text-muted">
                  and {more} more {more === 1 ? "place" : "places"}
                </span>
              )}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
