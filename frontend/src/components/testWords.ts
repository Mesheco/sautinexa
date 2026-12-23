import type { ServiceResults, VoiceTest } from "../api";
import { CHOICES } from "./SoundFields";

const TITLES: Record<string, string> = {
  english: "English",
  kiswahili: "Kiswahili",
  passages: "Bible passages",
};

export const titleOf = (test: VoiceTest) => TITLES[test.reading] ?? test.reading;

export const formatDay = new Intl.DateTimeFormat(undefined, {
  dateStyle: "medium",
  timeStyle: "short",
});

/** Such as "12 of 125 words wrong (10 in every 100)". */
export function score(test: VoiceTest): string {
  if (test.reading === "passages") {
    const found = `${test.total - test.mistakes} of ${test.total} passages found`;
    return test.wrong_passages ? `${found}, and ${test.wrong_passages} wrong` : found;
  }
  const share = Math.round((100 * test.mistakes) / test.total);
  return `${test.mistakes} of ${test.total} words wrong (${share} in every 100)`;
}

export const delay = (test: VoiceTest) =>
  test.typical_delay_ms === null ? "" : `${(test.typical_delay_ms / 1000).toFixed(1)} seconds`;

/** Everything as plain text, to send to somebody who helps. */
export function asText(rows: ServiceResults["rows"], tests: VoiceTest[]): string {
  const service = rows.map((row) => `${row.label}: ${row.value}${row.note && ` (${row.note})`}`);
  const read = tests.map((test) =>
    [
      formatDay.format(new Date(test.made_at)),
      titleOf(test),
      score(test),
      `words after ${delay(test)}`,
      CHOICES[test.language],
      test.microphone || "unknown microphone",
      `version ${test.app_version}`,
    ].join(", "),
  );
  return [
    ...(service.length ? ["SautiNexa in this service", ...service, ""] : []),
    ...(read.length ? ["Reading aloud", ...read] : []),
  ].join("\n");
}
