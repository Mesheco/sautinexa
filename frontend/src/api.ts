// Every call to the backend goes through this file.

export interface Church {
  id: string;
  name: string;
  location: string | null;
  /** Codes of the Bibles to show. Null means the first one installed. */
  english_bible: string | null;
  kiswahili_bible: string | null;
}

/** One of the places where a church meets. */
export interface Campus {
  id: string;
  name: string;
  location: string | null;
}

export interface Service {
  id: string;
  church_id: string;
  campus_id: string | null;
  name: string;
  starts_at: string;
}

/** Each may do everything that the ones before it may do. */
export const LEVELS = ["remote", "approver", "operator", "pastor", "admin", "owner"] as const;
export type Level = (typeof LEVELS)[number];
export type Role = "admin" | "pastor" | "operator";
export type PhoneRole = "remote" | "approver";

/** Who uses this browser. */
export interface Session {
  /** False until the owner makes the first account. Then everybody at this computer may do all. */
  sign_in_on: boolean;
  /** The page came over the Wi-Fi, and not from the church computer itself. */
  away: boolean;
  signed_in: boolean;
  name: string;
  /** Null for a phone that was connected with a code. */
  username: string | null;
  owner: boolean;
  churches: Record<string, Level>;
}

export interface Person {
  id: string;
  name: string;
  username: string;
  role: Role | "owner";
  you: boolean;
  can_set_password: boolean;
}

export interface Phone {
  id: string;
  name: string;
  role: PhoneRole;
  created_at: string;
}

export interface PhoneCode {
  code: string;
  expires_at: string;
  /** The picture to scan, for each network of this computer. The likeliest is first. */
  links: { address: string; square: string }[];
}

export interface Network {
  on: boolean;
  problem: string;
  addresses: string[];
}

export interface AccessEvent {
  at: string;
  who: string;
  what: string;
}

export interface Health {
  status: "ok" | "error";
  version: string;
  database: { connected: boolean; up_to_date: boolean; revision: string | null };
}

export type Language = "en" | "sw";

/** What the operator can choose. "auto" finds the language of each line, and "sheng" also expects Sheng. */
export type Listen = "auto" | Language | "sheng";

/** Which choices have their speech models installed. */
export type SpeechStatus = Record<Listen, boolean>;

export interface TranscriptLine {
  id: string;
  spoken_at: string;
  language: Language;
  /** From 0.5, a guess, to 1. Null when the operator chose the language. */
  language_confidence: number | null;
  text: string;
  /** What SautiNexa first wrote, when a person corrected the line. */
  heard: string | null;
  /** Meanings of the Sheng words, when the operator chose to listen for Sheng. */
  sheng: { word: string; sw: string; en: string }[];
}

/** A text to read aloud. */
export interface Reading {
  code: string;
  title: string;
  /** Empty when the text uses both. */
  language: Language | null;
  text: string;
}

export interface VoiceTest {
  id: string;
  made_at: string;
  app_version: string;
  reading: string;
  language: Listen;
  microphone: string;
  /** Words, or Bible passages, in the text. */
  total: number;
  /** Wrong, missing and extra words, or passages that were missed. */
  mistakes: number;
  /** Passages that nobody said. */
  wrong_passages: number;
  typical_delay_ms: number | null;
}

/** What came out of reading aloud. */
export interface TestResult {
  /** Null when too little of the text was heard to count anything. */
  test: VoiceTest | null;
  steps: { kind: "same" | "changed" | "missed" | "added"; said: string; heard: string }[];
  /** The same words with their capitals and punctuation. */
  written: string;
  missed: string[];
  wrong: string[];
}

export interface ServiceResults {
  rows: { label: string; value: string; note: string }[];
  /** What a person counted, or null. */
  missed: number | null;
  wrong_on_screen: number | null;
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

/** How a church's slides look. */
export interface Style {
  theme: Theme;
  font: Font;
  text_size: TextSize;
  /** Shows each verse in Kiswahili and English together. */
  both_languages: boolean;
  /** These change with the picture. Null means that there is none. */
  logo: string | null;
  background: string | null;
}

export type Theme = "night" | "blue" | "green" | "wine" | "paper" | "picture";
export type Font = "clean" | "classic" | "round";
export type TextSize = "medium" | "large" | "extra";
export type ImageKind = "logo" | "background";

/** Verses from one Bible, as they stand on a slide. */
export interface Passage {
  label: string;
  language: Language;
  translation: string;
  translation_name: string;
  pieces: { verse: number; text: string }[];
}

/** What the projector shows. The backend sends it to every open page after each change. */
export interface ScreenState {
  version: number;
  slide: {
    service_id: string;
    /** Null after moving on to a verse beside the approved passage. */
    detection_id: string | null;
    label: string;
    language: Language;
    translation: string;
    translation_name: string;
    pieces: { verse: number; text: string }[];
    /** The same verses in the other language. Null when only one language is shown. */
    second: Passage | null;
    page: number;
    pages: number;
    /** What the Previous and Next buttons would bring. */
    previous: string | null;
    next: string | null;
  } | null;
  hidden: boolean;
  style: Style;
  /** How many projector windows and OBS sources are open. */
  projectors: number;
  obs: number;
}

export type ScreenAction = "next" | "previous" | "hide" | "show" | "clear";

export interface SearchResult {
  label: string;
  language: Language;
  translation: string;
  text: string;
}

/** What a person writes about a sermon. */
export interface RecordDraft {
  title: string;
  preacher: string;
  summary: string;
  topics: string[];
  key_points: string[];
}

export interface SermonRecord extends Omit<RecordDraft, "key_points"> {
  /** word_for_word is true when the transcript has exactly these words. */
  key_points: { text: string; word_for_word: boolean }[];
  passages: {
    label: string;
    language: Language;
    translation: string;
    verses: { number: number; text: string }[];
    projected: boolean;
  }[];
  /** How many lines the transcript has. */
  lines: number;
}

/** A sermon in the list, with the places where the words were found. */
export interface Sermon {
  service: Service;
  title: string;
  preacher: string;
  topics: string[];
  lines: number;
  matches: { where: string; text: string; spoken_at: string | null }[];
  /** Matches that are not listed. */
  more: number;
}

/** What a question says in one language. */
export interface QuestionText {
  question: string;
  /** A Bible verse, or empty in a teacher's own question. */
  quote: string;
  options: string[];
}

export interface Question {
  id: string;
  kind: "gap" | "reference" | "true_false" | "written";
  /** The place of the right option in the list. */
  answer: number;
  texts: Partial<
    Record<Language, QuestionText & { explanation: string; reference: string; bible: string }>
  >;
}

export interface LessonDraft {
  title: string;
  objectives: string[];
  points: string[];
  activities: string[];
  discussion: string[];
}

export interface Lesson extends Omit<LessonDraft, "points"> {
  points: { text: string; word_for_word: boolean }[];
  passages: {
    labels: Partial<Record<Language, string>>;
    texts: Partial<Record<Language, string>>;
  }[];
  questions: Question[];
  /** Null until a teacher approves. Learners see nothing before that. */
  approved_at: string | null;
  approved_by: string;
  learners: number;
  licences: string[];
}

export interface OwnQuestion {
  language: Language;
  question: string;
  options: string[];
  answer: number;
  explanation: string;
}

export type Stage = "before" | "after";

export interface Quiz {
  title: string;
  questions: { id: string; texts: Partial<Record<Language, QuestionText>> }[];
}

export interface QuizResult {
  /** Null before the lesson, because the answers would spoil the second quiz. */
  right: number | null;
  total: number;
  questions: Question[];
}

export interface Learners {
  total: number;
  learners: { id: string; nickname: string; before: number | null; after: number | null }[];
  /** How many learners did both quizzes. Only they are counted in `questions`. */
  both: number;
  questions: { id: string; before: number; after: number }[];
}

/** A copy of all records, in one file. */
export interface Backup {
  name: string;
  /** "before-restore" is the copy of what a restore replaced. "added" came from another place. */
  kind: "manual" | "auto" | "before-restore" | "before-sync" | "added";
  made_at: string;
  size: number;
  app_version: string;
  churches: number;
  services: number;
  lines: number;
}

export interface SpeechModel {
  name: string;
  description: string;
  licence: string;
  download_size: number;
  installed: boolean;
  removable: boolean;
  /** What is happening to it now. */
  task: "waiting" | "downloading" | "checking" | null;
  percent: number | null;
  /** How the last task ended. */
  message: string;
  good: boolean | null;
}

export interface SpeechModels {
  models: SpeechModel[];
  free_space: number;
  /** Bytes used by models that nothing needs now. */
  old_files: number;
}

/** Words that two computers wrote differently. A list for topics and key points. */
export interface CloudQuestion {
  id: string;
  field: "name" | "location" | "title" | "preacher" | "summary" | "topics" | "key_points";
  /** Empty for the church itself. */
  service: string;
  mine: string | string[] | null;
  theirs: string | string[] | null;
  /** The name of the other computer. */
  device: string;
}

export interface CloudState {
  /** "paused" after a restore, until somebody connects again. */
  state: "off" | "paused" | "on";
  running: boolean;
  message: string;
  good: boolean | null;
  /** Records that arrived since SautiNexa started. */
  received: number;
  last_synced_at: string | null;
  questions: CloudQuestion[];
}

/** A refusal from the backend, in words for the operator. */
export class Refusal extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

/** Sent to the window when the backend no longer knows this browser. */
export const SIGNED_OUT = "sautinexa.signed-out";

async function request<T>(
  path: string,
  body?: unknown,
  method = body ? "POST" : "GET",
): Promise<T> {
  const file = body instanceof Blob;
  const response = await fetch(`/api${path}`, {
    method,
    headers: body && !file ? { "Content-Type": "application/json" } : undefined,
    body: file ? body : body ? JSON.stringify(body) : undefined,
  }).catch(() => null);

  if (response?.status === 204) return undefined as T; // done, with nothing to send back
  if (response?.ok) return response.json();

  const problem = await response?.json().catch(() => null);
  if (response?.status === 401 && !path.startsWith("/session"))
    window.dispatchEvent(new Event(SIGNED_OUT));
  if (response && typeof problem?.detail === "string")
    throw new Refusal(problem.detail, response.status);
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

export interface ServiceDraft {
  name: string;
  starts_at: string;
  campus_id: string | null;
}

export const createService = (churchId: string, draft: ServiceDraft) =>
  request<Service>(`/churches/${churchId}/services`, draft);

const servicePath = (service: Service) =>
  `/churches/${service.church_id}/services/${service.id}`;

export const changeService = (service: Service, draft: ServiceDraft) =>
  request<Service>(servicePath(service), draft, "PATCH");

export const changeChurch = (church: Church, name: string, location: string) =>
  request<Church>(`/churches/${church.id}`, { name, location: location.trim() || null }, "PATCH");

const campusPath = (churchId: string) => `/churches/${churchId}/campuses`;

export const listCampuses = (churchId: string) => request<Campus[]>(campusPath(churchId));

/** Adds a campus, or changes the one with this identity. */
export const saveCampus = (churchId: string, name: string, location: string, id?: string) =>
  request<Campus>(
    campusPath(churchId) + (id ? `/${id}` : ""),
    { name, location: location.trim() || null },
    id ? "PATCH" : "POST",
  );

export const deleteCampus = (churchId: string, campus: Campus) =>
  request<void>(`${campusPath(churchId)}/${campus.id}`, undefined, "DELETE");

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

export const addPassage = (service: Service, passage: string, language?: Language) =>
  request<Detection>(`${servicePath(service)}/scripture`, { passage, language });

export const searchBibles = (churchId: string, words: string) =>
  request<SearchResult[]>(`/churches/${churchId}/search?words=${encodeURIComponent(words)}`);

export const correctPassage = (service: Service, detection: Detection, passage: string) =>
  request<Detection>(`${servicePath(service)}/scripture/${detection.id}`, { passage }, "PATCH");

/** Sends what is on screen too, so that a passage nobody has read cannot be approved. */
export const decide = (service: Service, detection: Detection, status: Decision) =>
  request<Detection>(
    `${servicePath(service)}/scripture/${detection.id}`,
    { status, seen: `${detection.label} ${detection.translation}` },
    "PATCH",
  );

const socketOrigin = () =>
  `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}`;

/** Where live audio is sent. */
/** Saves the right words of a line. SautiNexa keeps the first ones too. */
export const correctLine = (service: Service, line: TranscriptLine, text: string) =>
  request<TranscriptLine>(`${servicePath(service)}/transcript/${line.id}`, { text }, "PATCH");

const testsPath = (churchId: string) => `/churches/${churchId}/voice-tests`;

export const getVoiceTests = (churchId: string) =>
  request<{ readings: Reading[]; results: VoiceTest[] }>(testsPath(churchId));

export const deleteVoiceTest = (churchId: string, test: VoiceTest) =>
  request<void>(`${testsPath(churchId)}/${test.id}`, undefined, "DELETE");

export const testAddress = (
  churchId: string,
  reading: string,
  language: Listen,
  microphone: string,
) =>
  `${socketOrigin()}/api${testsPath(churchId)}/listen?${new URLSearchParams({ reading, language, microphone: microphone.slice(0, 200) })}`;

export const getResults = (service: Service) =>
  request<ServiceResults>(`${servicePath(service)}/results`);

export const saveCounts = (
  service: Service,
  counts: Pick<ServiceResults, "missed" | "wrong_on_screen">,
) => request<ServiceResults>(`${servicePath(service)}/results`, counts, "PUT");

export const listenAddress = (service: Service, language: Listen) =>
  `${socketOrigin()}/api${servicePath(service)}/listen?language=${language}`;

const screenPath = (churchId: string) => `/churches/${churchId}/screen`;

export const getScreen = (churchId: string) => request<ScreenState>(screenPath(churchId));

/** Puts an approved passage on the projector. */
export const project = (service: Service, detection: Detection) =>
  request<void>(
    `${servicePath(service)}/scripture/${detection.id}/projection`,
    undefined,
    "PUT",
  );

/** The version says which slide the operator was looking at when they pressed the button. */
export const changeScreen = (churchId: string, action: ScreenAction, version: number) =>
  request<void>(screenPath(churchId), { action, version }, "PATCH");

export const changeStyle = (
  churchId: string,
  style: Partial<Pick<Style, "theme" | "font" | "text_size" | "both_languages">>,
) => request<void>(`${screenPath(churchId)}/style`, style, "PATCH");

export const saveImage = (churchId: string, kind: ImageKind, file: File) =>
  request<void>(`${screenPath(churchId)}/images/${kind}`, file, "PUT");

export const deleteImage = (churchId: string, kind: ImageKind) =>
  request<void>(`${screenPath(churchId)}/images/${kind}`, undefined, "DELETE");

export const imageAddress = (churchId: string, kind: ImageKind, version: string) =>
  `/api${screenPath(churchId)}/images/${kind}?v=${version}`;

/** Where a page follows the screen. */
export const screenAddress = (churchId: string, view: "operator" | "projector" | "obs") =>
  `${socketOrigin()}/api${screenPath(churchId)}/live?view=${view}`;

/** The page for the projector window, or for OBS. */
export const projectorAddress = (churchId: string, view: "projector" | "obs") =>
  `${location.origin}/projector?church=${churchId}${view === "obs" ? "&view=obs" : ""}`;

export const getRecord = (service: Service) =>
  request<SermonRecord>(`${servicePath(service)}/record`);

export const saveRecord = (service: Service, draft: Partial<RecordDraft>) =>
  request<SermonRecord>(`${servicePath(service)}/record`, draft, "PUT");

export const suggestForRecord = (service: Service) =>
  request<{ lines: number; topics: string[]; key_points: string[] }>(
    `${servicePath(service)}/record/suggestions`,
  );

/** The sermon as a Word or PDF file. */
export const recordFileAddress = (service: Service, kind: "docx" | "pdf", transcript: boolean) =>
  `/api${servicePath(service)}/record/file.${kind}?transcript=${transcript}`;

/** Every sermon of the church, or only those with these words. */
const lessonPath = (service: Service) => `${servicePath(service)}/lesson`;

export const getLesson = (service: Service) => request<Lesson | null>(lessonPath(service));

export const makeLesson = (service: Service) =>
  request<Lesson>(lessonPath(service), undefined, "POST");

export const deleteLesson = (service: Service) =>
  request<void>(lessonPath(service), undefined, "DELETE");

export const changeLesson = (service: Service, part: Partial<LessonDraft>) =>
  request<Lesson>(lessonPath(service), part, "PATCH");

/** Replaces the questions that SautiNexa made. The teacher's own stay. */
export const suggestQuestions = (service: Service) =>
  request<Lesson>(`${lessonPath(service)}/questions`, undefined, "PUT");

export const addQuestion = (service: Service, question: OwnQuestion) =>
  request<Lesson>(`${lessonPath(service)}/questions`, question);

export const removeQuestion = (service: Service, question: Question) =>
  request<Lesson>(`${lessonPath(service)}/questions/${question.id}`, undefined, "DELETE");

export const approveLesson = (service: Service, approved: boolean) =>
  request<Lesson>(`${lessonPath(service)}/approval`, undefined, approved ? "PUT" : "DELETE");

export const getQuiz = (service: Service) => request<Quiz>(`${lessonPath(service)}/quiz`);

export const finishQuiz = (
  service: Service,
  stage: Stage,
  nickname: string,
  language: Language,
  answers: Record<string, number>,
) =>
  request<QuizResult>(
    `${lessonPath(service)}/quiz/${stage}`,
    { nickname, language, answers },
    "PUT",
  );

export const getLearners = (service: Service) =>
  request<Learners>(`${lessonPath(service)}/learners`);

/** Deletes one learner's results, or everybody's. */
export const deleteLearners = (service: Service, id?: string) =>
  request<void>(`${lessonPath(service)}/learners${id ? `/${id}` : ""}`, undefined, "DELETE");

export const findSermons = (churchId: string, words: string) =>
  request<Sermon[]>(`/churches/${churchId}/sermons?words=${encodeURIComponent(words)}`);

export const listBackups = () => request<{ folder: string; backups: Backup[] }>("/backups");

export const makeBackup = () => request<Backup>("/backups", undefined, "PUT");

/** Copies a backup file into the list. It changes no records. */
export const addBackup = (file: File) => request<Backup>("/backups/file", file, "PUT");

/** Replaces all records. Answers with the backup of what was there before. */
export const restoreBackup = (backup: Backup) =>
  request<Backup | null>(`/backups/${backup.name}/restore`, undefined, "PUT");

export const backupFileAddress = (backup: Backup) => `/api/backups/${backup.name}/file`;

export const listModels = () => request<SpeechModels>("/models");

export const changeModel = (model: SpeechModel, action: "download" | "check") =>
  request<SpeechModels>(`/models/${model.name}/${action}`, undefined, "PUT");

export const removeModel = (model: SpeechModel) =>
  request<SpeechModels>(`/models/${model.name}`, undefined, "DELETE");

export const removeOldModels = () =>
  request<SpeechModels>("/models/old-files", undefined, "DELETE");

const cloudPath = (church: Church) => `/churches/${church.id}/cloud`;

export const getCloud = (church: Church) => request<CloudState>(cloudPath(church));

/** The address is used once and not saved. Status 412 means that the church is already online. */
export const setUpCloud = (church: Church, address: string, replace: boolean) =>
  request<CloudState>(`${cloudPath(church)}/set-up`, { address, replace, agreed: true }, "PUT");

export const joinCloud = (code: string) => request<Church>("/cloud/join", { code }, "PUT");

export const getCloudCode = (church: Church) =>
  request<{ code: string }>(`${cloudPath(church)}/code`, undefined, "PUT");

export const syncCloud = (church: Church) =>
  request<CloudState>(`${cloudPath(church)}/sync`, undefined, "PUT");

export const answerCloud = (church: Church, question: CloudQuestion, keep: "mine" | "theirs") =>
  request<CloudState>(`${cloudPath(church)}/questions/${question.id}`, { keep }, "PUT");

export const disconnectCloud = (church: Church, deleteCopy: boolean) =>
  request<CloudState>(
    `${cloudPath(church)}${deleteCopy ? "/online-copy" : ""}`,
    undefined,
    "DELETE",
  );

export const getSession = () => request<Session>("/session");

export const signIn = (username: string, password: string) =>
  request<Session>("/session", { username, password }, "PUT");

export const signOut = () => request<Session>("/session", undefined, "DELETE");

/** The first account. It turns sign-in on. */
export const makeOwner = (name: string, username: string, password: string) =>
  request<Session>("/session/owner", { name, username, password }, "PUT");

export const changePassword = (current: string, password: string) =>
  request<void>("/session/password", { current, new: password }, "PUT");

export const connectPhone = (code: string) => request<Session>("/session/phone", { code }, "PUT");

const peoplePath = (church: Church) => `/churches/${church.id}/people`;

export const listPeople = (church: Church) => request<Person[]>(peoplePath(church));

export const addPerson = (
  church: Church,
  person: { name: string; username: string; password: string | null; role: Role },
) => request<Person>(peoplePath(church), person, "PUT");

export const changePerson = (
  church: Church,
  person: Person,
  change: { role?: Role; password?: string },
) => request<Person>(`${peoplePath(church)}/${person.id}`, change, "PATCH");

export const removePerson = (church: Church, person: Person) =>
  request<void>(`${peoplePath(church)}/${person.id}`, undefined, "DELETE");

const phonesPath = (church: Church) => `/churches/${church.id}/phones`;

export const listPhones = (church: Church) => request<Phone[]>(phonesPath(church));

export const invitePhone = (church: Church, name: string, role: PhoneRole) =>
  request<PhoneCode>(phonesPath(church), { name, role }, "PUT");

export const disconnectPhone = (church: Church, phone: Phone) =>
  request<void>(`${phonesPath(church)}/${phone.id}`, undefined, "DELETE");

export const getNetwork = () => request<Network>("/network");

export const changeNetwork = (on: boolean) => request<Network>("/network", { on }, "PUT");

export const listAccessEvents = () => request<AccessEvent[]>("/access-events");

/** A sermon in the list on the Pastor's Desk. */
export interface SermonLine {
  id: string;
  title: string;
  /** Such as "2027-01-03". */
  preach_on: string | null;
  updated_at: string;
}

/** What a pastor writes before the service. Only the writer gets it from the backend. */
export interface SermonDraft extends SermonLine {
  /** Counts the changes, so that two windows cannot undo each other. */
  saves: number;
  message: string;
  /** Such as "John 3:16". The backend writes them all in the same way. */
  passages: string[];
  points: string[];
  body: string;
  application: string;
  prayer: string;
  private_notes: string;
}

export type SermonChange = Partial<Omit<SermonDraft, "id" | "saves" | "updated_at">>;

/** One passage in several Bibles, word for word. */
export interface StudyPassage {
  passage: string;
  texts: {
    label: string;
    translation: string;
    name: string;
    language: Language;
    verses: { number: number; text: string }[];
  }[];
}

const deskPath = (church: Church) => `/churches/${church.id}/desk`;

export const listDesk = (church: Church) => request<SermonLine[]>(deskPath(church));

export const startSermon = (church: Church) =>
  request<SermonDraft>(deskPath(church), undefined, "POST");

export const readSermon = (church: Church, id: string) =>
  request<SermonDraft>(`${deskPath(church)}/${id}`);

export const changeSermon = (church: Church, id: string, saves: number, change: SermonChange) =>
  request<SermonDraft>(`${deskPath(church)}/${id}`, { ...change, saves }, "PATCH");

export const deleteSermon = (church: Church, id: string) =>
  request<void>(`${deskPath(church)}/${id}`, undefined, "DELETE");

export const sermonFileAddress = (church: Church, id: string, privateNotes: boolean) =>
  `/api${deskPath(church)}/${id}/file.docx?private_notes=${privateNotes}`;

export const sendPassages = (church: Church, id: string, serviceId: string, language: Language) =>
  request<{ sent: number; already_there: number }>(
    `${deskPath(church)}/${id}/sent`,
    { service_id: serviceId, language },
    "PUT",
  );

export const studyPassage = (church: Church, passage: string, compare: string) =>
  request<StudyPassage>(
    `/churches/${church.id}/study?${new URLSearchParams(compare ? { passage, compare } : { passage })}`,
  );
