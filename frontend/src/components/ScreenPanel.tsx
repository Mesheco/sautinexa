import { ChevronLeft, ChevronRight, Copy, Eye, EyeOff, MonitorUp, X } from "lucide-react";
import { type ChangeEvent, useState } from "react";
import {
  changeScreen,
  changeStyle,
  type Church,
  deleteImage,
  type Font,
  type ImageKind,
  projectorAddress,
  saveImage,
  type ScreenAction,
  type ScreenState,
  type TextSize,
  type Theme,
} from "../api";
import { hasSecondScreen, openProjector } from "../projectorWindow";
import { Panel } from "./Panel";
import { FONTS, SIZES, Slide, THEMES } from "./Slide";

const PICTURES: Record<ImageKind, string> = { logo: "Church logo", background: "Background picture" };

/** "John 3:17" as "3:17". The buttons never leave the book, and long names do not fit on them. */
const numbers = (label?: string | null) => label?.split(" ").at(-1);

interface Props {
  church: Church;
  state: ScreenState | null;
  connected: boolean;
  /** Opened over the Wi-Fi. The projector is on the church computer, so this cannot open it. */
  away: boolean;
}

/** What the congregation sees now, and the buttons that change it. */
export function ScreenPanel({ church, state, connected, away }: Props) {
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const [copied, setCopied] = useState(false);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setProblem("");
    try {
      await action();
    } catch (error) {
      setProblem((error as Error).message);
    }
    setBusy(false);
  }

  if (!state)
    return (
      <Panel title="Projector" small>
        <p className="px-4 py-3 text-muted">Connecting to the projector…</p>
      </Panel>
    );

  const { slide, hidden, style, version } = state;
  const press = (action: ScreenAction) => run(() => changeScreen(church.id, action, version));
  const disabled = busy || !connected || !slide;
  const obsAddress = projectorAddress(church.id, "obs");

  function choosePicture(kind: ImageKind, event: ChangeEvent<HTMLInputElement>) {
    const input = event.currentTarget;
    const file = input.files?.[0];
    if (!file) return;
    run(async () => {
      try {
        (await createImageBitmap(file)).close();
      } catch {
        throw new Error("This picture cannot be opened. Choose a PNG, JPEG or WebP picture.");
      } finally {
        input.value = "";
      }
      await saveImage(church.id, kind, file);
      if (kind === "background") await changeStyle(church.id, { theme: "picture" });
    });
  }

  function choice<Key extends string>(
    label: string,
    value: Key,
    choices: Record<Key, { name: string }>,
    save: (key: Key) => Promise<void>,
  ) {
    return (
      <label className="min-w-28 flex-1">
        <span className="mb-1 block text-xs text-muted">{label}</span>
        <select
          className="field py-1.5"
          value={value}
          disabled={busy}
          onChange={(event) => run(() => save(event.target.value as Key))}
        >
          {(Object.keys(choices) as Key[]).map((key) => (
            <option key={key} value={key} disabled={key === "picture" && !style.background}>
              {choices[key].name}
            </option>
          ))}
        </select>
      </label>
    );
  }

  const windowButton = (
    <>
      <span className={`ml-auto ${state.projectors ? "text-ok" : "text-muted"}`}>
        {state.projectors ? "Window open" : "Window not open"}
        {state.obs > 0 && ", OBS connected"}
      </span>
      {!away && (
        <button className="button-quiet py-1" onClick={() => run(() => openProjector(church.id))}>
          <MonitorUp size={16} aria-hidden /> Open projector window
        </button>
      )}
    </>
  );

  return (
    <Panel title="Projector" small action={windowButton}>
      <div className="flex flex-wrap gap-4 p-4">
        <div className="w-56 shrink-0">
          <div
            role="img"
            aria-label={slide && !hidden ? `On screen: ${slide.label}` : "The screen has no text"}
            className="aspect-video overflow-hidden rounded border border-line"
          >
            <Slide churchId={church.id} state={state} />
          </div>
        </div>
        <div className="flex min-w-48 flex-1 flex-col gap-2">
          <p role="status">
            {!slide ? (
              <span className="text-muted">Nothing on screen. Press Project beside a passage.</span>
            ) : (
              <>
                <strong className="font-semibold">{slide.label}</strong>{" "}
                <span className={hidden ? "text-gold" : "text-ok"}>
                  {hidden ? "hidden" : "on screen"}
                </span>
                {slide.pages > 1 && (
                  <span className="text-muted">
                    , {slide.page} of {slide.pages}
                  </span>
                )}
              </>
            )}
          </p>
          <div className="grid grid-cols-2 gap-2">
            <button
              className="button-quiet justify-center"
              aria-label="Previous slide"
              title={slide?.previous ?? undefined}
              disabled={disabled || !slide?.previous}
              onClick={() => press("previous")}
            >
              <ChevronLeft size={16} className="shrink-0" aria-hidden />
              <span className="truncate">{numbers(slide?.previous) ?? "Previous"}</span>
            </button>
            <button
              className="button-quiet justify-center"
              aria-label="Next slide"
              title={slide?.next ?? undefined}
              disabled={disabled || !slide?.next}
              onClick={() => press("next")}
            >
              <span className="truncate">{numbers(slide?.next) ?? "Next"}</span>
              <ChevronRight size={16} className="shrink-0" aria-hidden />
            </button>
            <button
              className="button-quiet justify-center"
              disabled={disabled}
              onClick={() => press(hidden ? "show" : "hide")}
            >
              {hidden ? <Eye size={15} aria-hidden /> : <EyeOff size={15} aria-hidden />}
              {hidden ? "Show text" : "Hide text"}
            </button>
            <button
              className="button-quiet justify-center"
              disabled={disabled}
              onClick={() => press("clear")}
            >
              <X size={15} aria-hidden /> Clear
            </button>
          </div>
        </div>
      </div>

      <label className="flex cursor-pointer items-center gap-2 border-t border-line px-4 py-2">
        <input
          type="checkbox"
          className="size-4 accent-gold"
          checked={style.both_languages}
          disabled={busy}
          onChange={(event) => {
            const both_languages = event.target.checked;
            run(() => changeStyle(church.id, { both_languages }));
          }}
        />
        Show Kiswahili and English together
      </label>

      {!away && !hasSecondScreen() && !state.projectors && (
        <p className="border-t border-line px-4 py-2 text-xs text-muted">
          This computer has one screen now. Connect the projector, press the Windows key and P
          together, and choose Extend.
        </p>
      )}
      {!connected && (
        <p role="alert" className="border-t border-line px-4 py-2 text-alert">
          The connection to the projector was lost. Trying again…
        </p>
      )}
      {problem && (
        <p role="alert" className="border-t border-line px-4 py-2 text-alert">
          {problem}
        </p>
      )}

      <details className="border-t border-line px-4 py-2">
        <summary className="cursor-pointer text-muted">{away ? "Slide design" : "Slide design and OBS"}</summary>
        <div className="mt-3 space-y-3 pb-2">
          <div className="flex flex-wrap gap-3">
            {choice<Theme>("Theme", style.theme, THEMES, (theme) => changeStyle(church.id, { theme }))}
            {choice<Font>("Font", style.font, FONTS, (font) => changeStyle(church.id, { font }))}
            {choice<TextSize>("Text size", style.text_size, SIZES, (text_size) =>
              changeStyle(church.id, { text_size }),
            )}
          </div>
          {(["logo", "background"] as const).map((kind) => (
            <div key={kind} className="flex flex-wrap items-center gap-2">
              <span className="w-36">{PICTURES[kind]}</span>
              <label className="button-quiet cursor-pointer focus-within:outline-2 focus-within:outline-gold">
                {style[kind] ? "Change" : "Choose"}
                <input
                  type="file"
                  className="sr-only"
                  aria-label={`Choose ${PICTURES[kind].toLowerCase()}`}
                  accept="image/png,image/jpeg,image/webp"
                  disabled={busy}
                  onChange={(event) => choosePicture(kind, event)}
                />
              </label>
              {style[kind] && (
                <button
                  className="button-quiet"
                  aria-label={`Remove ${PICTURES[kind].toLowerCase()}`}
                  disabled={busy}
                  onClick={() => run(() => deleteImage(church.id, kind))}
                >
                  Remove
                </button>
              )}
            </div>
          ))}
          <div hidden={away}>
            <p className="text-xs text-muted">
              For a live stream, add a Browser source in OBS with this address, 1920 wide and 1080
              high. The verse appears over your video.
            </p>
            <div className="mt-1 flex gap-2">
              <input
                className="field py-1.5 text-xs"
                aria-label="Address for OBS"
                readOnly
                value={obsAddress}
                onFocus={(event) => event.target.select()}
              />
              <button
                className="button-quiet shrink-0"
                onClick={() =>
                  run(async () => {
                    await navigator.clipboard.writeText(obsAddress);
                    setCopied(true);
                  })
                }
              >
                <Copy size={14} aria-hidden /> {copied ? "Copied" : "Copy"}
              </button>
            </div>
          </div>
        </div>
      </details>
    </Panel>
  );
}
