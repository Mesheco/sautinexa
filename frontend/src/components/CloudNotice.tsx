import { useEffect, useState } from "react";
import { type Church, getCloud } from "../api";

const LOOK_EVERY_MS = 15_000;

/** Says when records arrived from another computer, or when a person must choose. */
export function CloudNotice({
  church,
  mayChoose,
  onOpen,
}: {
  church: Church;
  mayChoose: boolean;
  onOpen: () => void;
}) {
  const [before, setBefore] = useState<number | null>(null);
  const [received, setReceived] = useState(0);
  const [questions, setQuestions] = useState(0);

  useEffect(() => {
    let stopped = false;
    const look = () =>
      getCloud(church).then(
        (cloud) => {
          if (stopped) return;
          setBefore((earlier) => earlier ?? cloud.received);
          setReceived(cloud.received);
          setQuestions(mayChoose ? cloud.questions.length : 0);
        },
        () => undefined, // the status bar already says when the backend is gone
      );
    look();
    const timer = setInterval(look, LOOK_EVERY_MS);
    return () => {
      stopped = true;
      clearInterval(timer);
    };
  }, [church, mayChoose]);

  const news = before !== null && received > before;
  if (!news && !questions) return null;
  return (
    <div role="status" className="flex flex-wrap items-center gap-3 border-b border-line bg-raised px-4 py-2">
      {questions > 0 && (
        <>
          <span className="text-gold">Two computers wrote different words. Please choose.</span>
          <button className="button-quiet" onClick={onOpen}>
            Choose
          </button>
        </>
      )}
      {news && (
        <>
          <span>New records arrived from another computer.</span>
          {/* Not by itself, because somebody may be typing or listening. */}
          <button className="button-quiet" onClick={() => location.reload()}>
            Show them
          </button>
        </>
      )}
    </div>
  );
}
