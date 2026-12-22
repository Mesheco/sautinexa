// Every call to the backend goes through this file.

export interface Church {
  id: string;
  name: string;
  location: string | null;
  /** Codes of the Bibles to show. Null means the first one installed. */
  english_bible: string | null;
  kiswahili_bible: string | null;
}

export interface Service {
  id: string;
  church_id: string;
  name: string;
  starts_at: string;
}

export interface Health {
  status: "ok" | "error";
  version: string;
  database: { connected: boolean; up_to_date: boolean; revision: string | null };
}

export type Language = "en" | "sw";

/** What the operator can choose. "auto" finds the language of each line. */
export type Listen = "auto" | Language;

/** Which choices have their speech models installed. */
export type SpeechStatus = Record<Listen, boolean>;

export interface TranscriptLine {
  id: string;
  spoken_at: string;
  language: Language;
  /** From 0.5, a guess, to 1. Null when the operator chose the language. */
  language_confidence: number | null;
  text: string;
}

export interface Bible {
  code: string;
  name: string;
  language: Language;
  licence: string;
  source: string;
}

export type Decision = "pending" | "approved" | "rejected";

/** A Bible passage that was heard or typed. */
export interface Detection {
  id: string;
  spoken_at: string;
  found_by: "reference" | "quotation" | "operator";
  heard: string;
  language: Language;
  /** Such as "Warumi 8:28". */
  label: string;
  certain: boolean;
  /** Why it needs checking. */
  note: string;
  alternatives: string[];
  /** The code of the Bible that the text comes from. */
  translation: string;
  verses: { number: number; text: string }[];
  status: Decision;
}

async function request<T>(
  path: string,
  body?: unknown,
  method = body ? "POST" : "GET",
): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  }).catch(() => null);

  if (response?.status === 204) return undefined as T; // done, with nothing to send back
  if (response?.ok) return response.json();

  const problem = await response?.json().catch(() => null);
  if (typeof problem?.detail === "string") throw new Error(problem.detail);
  throw new Error(
    problem ? "SautiNexa could not accept those details." : "The SautiNexa backend did not answer.",
  );
}

/** Returns null when the backend cannot be reached. */
export async function getHealth(): Promise<Health | null> {
  try {
    const response = await fetch("/api/health");
    // The backend sends 503 with the same details when its database has a problem.
    return response.ok || response.status === 503 ? await response.json() : null;
  } catch {
    return null;
  }
}

export const listChurches = () => request<Church[]>("/churches");

export const createChurch = (name: string, location: string) =>
  request<Church>("/churches", { name, location: location.trim() || null });

export const listServices = (churchId: string) =>
  request<Service[]>(`/churches/${churchId}/services`);

export const createService = (churchId: string, name: string, startsAt: Date) =>
  request<Service>(`/churches/${churchId}/services`, { name, starts_at: startsAt.toISOString() });

const servicePath = (service: Service) =>
  `/churches/${service.church_id}/services/${service.id}`;

export const getSpeechStatus = () => request<SpeechStatus>("/speech");

export const getTranscript = (service: Service) =>
  request<TranscriptLine[]>(`${servicePath(service)}/transcript`);

export const deleteLine = (service: Service, line: TranscriptLine) =>
  request<void>(`${servicePath(service)}/transcript/${line.id}`, undefined, "DELETE");

export const listBibles = () => request<Bible[]>("/bibles");

export const chooseBible = (churchId: string, language: Language, code: string) =>
  request<Church>(
    `/churches/${churchId}/bibles`,
    { [language === "en" ? "english_bible" : "kiswahili_bible"]: code },
    "PATCH",
  );

export const getDetections = (service: Service) =>
  request<Detection[]>(`${servicePath(service)}/scripture`);

export const addPassage = (service: Service, passage: string) =>
  request<Detection>(`${servicePath(service)}/scripture`, { passage });

export const correctPassage = (service: Service, detection: Detection, passage: string) =>
  request<Detection>(`${servicePath(service)}/scripture/${detection.id}`, { passage }, "PATCH");

/** Sends what is on screen too, so that a passage nobody has read cannot be approved. */
export const decide = (service: Service, detection: Detection, status: Decision) =>
  request<Detection>(
    `${servicePath(service)}/scripture/${detection.id}`,
    { status, seen: `${detection.label} ${detection.translation}` },
    "PATCH",
  );

/** Where live audio is sent. */
export const listenAddress = (service: Service, language: Listen) =>
  `ws://${location.host}/api${servicePath(service)}/listen?language=${language}`;
