import { useState } from "react";

export type Look = "light" | "dark";

const SAVED = "sautinexa.look";

/** The look that was chosen on this device. A phone that has no choice follows its own setting. */
export function savedLook(phone = false): Look {
  const saved = localStorage.getItem(SAVED);
  if (saved === "light" || saved === "dark") return saved;
  return phone && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

export function showLook(look: Look) {
  document.documentElement.dataset.look = look;
}

export function useLook() {
  const [look, setLook] = useState(() => savedLook());
  const change = () => {
    const next = look === "dark" ? "light" : "dark";
    localStorage.setItem(SAVED, next);
    showLook(next);
    setLook(next);
  };
  return { look, change };
}
