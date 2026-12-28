import { useEffect, useState } from "react";
import type { Listen } from "../api";
import { listMicrophones } from "../microphone";

const SAVED_LANGUAGE = "sautinexa.listen";
const SAVED_MICROPHONE = "sautinexa.microphone";

export const CHOICES: Record<Listen, string> = {
  auto: "Automatic",
  en: "English only",
  sw: "Kiswahili only",
  sheng: "Automatic with Sheng (trial)",
};

function savedLanguage(): Listen {
  const saved = localStorage.getItem(SAVED_LANGUAGE);
  return saved && saved in CHOICES ? (saved as Listen) : "auto";
}

/** The microphone and language. The same choice is used for services and for reading aloud. */
export function useSoundChoice() {
  const [microphones, setMicrophones] = useState<MediaDeviceInfo[]>([]);
  const [deviceId, setDeviceId] = useState(() => localStorage.getItem(SAVED_MICROPHONE) ?? "");
  const [language, setLanguage] = useState<Listen>(savedLanguage);

  useEffect(() => {
    const refresh = () => listMicrophones().then(setMicrophones);
    refresh();
    navigator.mediaDevices?.addEventListener("devicechange", refresh);
    return () => navigator.mediaDevices?.removeEventListener("devicechange", refresh);
  }, []);

  /** Call it with the microphone that is really in use, once it has been opened. */
  async function remember(used: string) {
    localStorage.setItem(SAVED_LANGUAGE, language);
    localStorage.setItem(SAVED_MICROPHONE, used);
    setMicrophones(await listMicrophones());
    setDeviceId(used);
  }

  return { microphones, deviceId, setDeviceId, language, setLanguage, remember };
}

interface Props {
  choice: ReturnType<typeof useSoundChoice>;
  disabled: boolean;
}

export function SoundFields({ choice, disabled }: Props) {
  const known = choice.microphones.some((m) => m.deviceId === choice.deviceId);
  return (
    <>
      <label className="min-w-48 flex-1">
        <span className="mb-1 block text-xs text-muted">Microphone</span>
        <select
          className="field py-1.5"
          value={known ? choice.deviceId : ""}
          disabled={disabled}
          onChange={(event) => choice.setDeviceId(event.target.value)}
        >
          {!known && <option value="">Computer's default microphone</option>}
          {choice.microphones.map((m) => (
            <option key={m.deviceId} value={m.deviceId}>
              {m.label}
            </option>
          ))}
        </select>
      </label>
      <label>
        <span className="mb-1 block text-xs text-muted">Spoken language</span>
        <select
          className="field py-1.5"
          value={choice.language}
          disabled={disabled}
          onChange={(event) => choice.setLanguage(event.target.value as Listen)}
        >
          {Object.entries(CHOICES).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </label>
    </>
  );
}
