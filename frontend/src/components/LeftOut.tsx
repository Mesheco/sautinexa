import type { Listen } from "../api";

/** Says that some speech was not written, because its text could not be trusted. */
export function LeftOut({ count, language }: { count: number; language: Listen }) {
  if (count === 0) return null;
  return (
    <p role="alert" className="border-b border-line px-4 py-2 text-gold">
      {count === 1 ? "One piece of speech was" : `${count} pieces of speech were`} left out, because{" "}
      {language === "en"
        ? "the words did not sound like English. If the speaker is using Kiswahili, press Stop, choose Automatic and start again."
        : "the words were not clear. Move the microphone closer to the speaker, or connect the church mixer."}
    </p>
  );
}
