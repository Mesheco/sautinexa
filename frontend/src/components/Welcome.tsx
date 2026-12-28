import type { ReactNode } from "react";

/** Half-heights of a quiet sound wave, mirrored around the middle. */
const WAVE = [2, 3, 5, 4, 7, 10, 7, 13, 9, 17, 12, 22, 15, 28];

function SoundWave() {
  const bars = [...WAVE, 34, ...WAVE.toReversed()];
  return (
    <svg
      viewBox={`0 0 ${bars.length * 12} 70`}
      className="mx-auto h-12 text-brass"
      stroke="currentColor"
      strokeWidth="3"
      strokeLinecap="round"
      aria-hidden
    >
      {bars.map((half, place) => (
        <path key={place} d={`M${place * 12 + 6} ${35 - half}v${half * 2}`} opacity={0.2 + half / 60} />
      ))}
    </svg>
  );
}

/** The first thing people see: while SautiNexa starts, when they sign in, and on first use. */
export function Welcome({ children }: { children: ReactNode }) {
  return (
    <div className="on-paper dawn flex w-full flex-1 flex-col overflow-y-auto text-ink">
      <div className="mx-auto flex w-full max-w-6xl flex-1 flex-wrap content-center items-center justify-center gap-x-14 gap-y-6 px-4 py-6">
        <div className="w-full max-w-lg">
          <img
            src="/brand/logo.webp"
            width={1080}
            height={296}
            alt="SautiNexa. Where the Word Meets Intelligence."
            className="h-auto w-full"
          />
          <p className="mt-4 text-center text-base text-balance text-muted">
            The Intelligent Church Communication, Sermon Research and Learning Platform.
          </p>
        </div>
        {children}
      </div>
      <footer className="px-4 pb-5 text-center text-ink">
        <SoundWave />
        {/* Copied from the King James Version in backend/app/scripture/bibles. */}
        <p className="mt-3 font-display text-base italic">
          Thy word is a lamp unto my feet, and a light unto my path.
        </p>
        <p className="mt-0.5 text-xs">Psalm 119:105, King James Version</p>
      </footer>
    </div>
  );
}

/** White, so that a form stands out on the welcome screen. */
export function WelcomeCard({ children }: { children: ReactNode }) {
  return (
    <div className="w-full max-w-md rounded-lg border border-line bg-panel shadow-card">
      {children}
    </div>
  );
}
