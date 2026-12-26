import { type CSSProperties, useLayoutEffect, useRef, useState } from "react";
import {
  type Font,
  imageAddress,
  type Passage,
  type ScreenState,
  type TextSize,
  type Theme,
} from "../api";

export const THEMES: Record<Theme, { name: string; background: string; ink: string; accent: string }> = {
  night: { name: "Black", background: "#000000", ink: "#ffffff", accent: "#f0bf62" },
  blue: {
    name: "Deep blue",
    background: "linear-gradient(160deg, #0b2447, #07152b)",
    ink: "#ffffff",
    accent: "#9cc9ff",
  },
  green: {
    name: "Forest green",
    background: "linear-gradient(160deg, #123a2b, #08201a)",
    ink: "#ffffff",
    accent: "#f0cf7a",
  },
  wine: {
    name: "Wine red",
    background: "linear-gradient(160deg, #4a1226, #240813)",
    ink: "#ffffff",
    accent: "#f5c9a0",
  },
  paper: { name: "White", background: "#ffffff", ink: "#16181a", accent: "#7a3b10" },
  picture: { name: "My picture", background: "#000000", ink: "#ffffff", accent: "#ffd98a" },
};

// All of these come with Windows, so nothing is downloaded.
export const FONTS: Record<Font, { name: string; family: string }> = {
  clean: { name: "Clean", family: '"Segoe UI", system-ui, sans-serif' },
  classic: { name: "Classic", family: 'Georgia, "Times New Roman", serif' },
  round: { name: "Wide", family: 'Verdana, "DejaVu Sans", sans-serif' },
};

/** Letter height as a percentage of the screen's height. */
export const SIZES: Record<TextSize, { name: string; height: number }> = {
  medium: { name: "Medium", height: 6.2 },
  large: { name: "Large", height: 7.6 },
  extra: { name: "Extra large", height: 9.6 },
};
const OBS_HEIGHT = 4.6;
/** Two languages side by side have narrow columns, so their letters are smaller. */
const BESIDE = 0.75;

/** A size that keeps its place on wide and on square screens. */
const size = (height: number) => `min(${height}cqh, ${(height * 9) / 16}cqw)`;

/** Makes the text smaller when it does not fit, so that no words are ever cut off. */
function useFit(...changes: unknown[]) {
  const box = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const element = box.current;
    if (!element) return;
    const fit = () => {
      for (let scale = 1; scale >= 0.3; scale -= 0.05) {
        element.style.setProperty("--fit", String(scale));
        if (element.scrollHeight <= element.clientHeight + 1) break;
      }
    };
    fit();
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(fit);
    observer.observe(element);
    return () => observer.disconnect();
  }, changes);
  return box;
}

interface Props {
  churchId: string;
  state: ScreenState;
  /** A bar at the bottom on a see-through page, for putting over video. */
  overVideo?: boolean;
}

/** What the congregation sees. The operator's preview is this too, only smaller. */
export function Slide({ churchId, state, overVideo = false }: Props) {
  const { slide, hidden, style } = state;
  const theme = THEMES[style.theme];
  const [brokenLogo, setBrokenLogo] = useState<string | null>(null);
  const second = slide?.second;
  const usual = overVideo ? OBS_HEIGHT : SIZES[style.text_size].height;
  const height = second ? usual * BESIDE : usual;
  const page =
    slide &&
    `${slide.translation} ${second?.translation} ${slide.label} ${slide.page}/${slide.pages}`;
  const box = useFit(page, hidden, style.font, style.text_size, overVideo);

  const logo =
    style.logo && style.logo !== brokenLogo ? (
      <img
        src={imageAddress(churchId, "logo", style.logo)}
        alt=""
        className="max-h-full max-w-full object-contain"
        onError={() => setBrokenLogo(style.logo)}
      />
    ) : null;

  // Kiswahili is always on the left, so that everybody keeps reading in the same place.
  const passages: Passage[] = slide ? (second ? [slide, second] : [slide]) : [];
  passages.sort((one, other) => other.language.localeCompare(one.language));
  const columns = second ? "grid grid-cols-2 gap-x-[4cqw]" : "";

  const text = slide && !hidden && (
    <div key={page} className="slide-in flex min-h-0 flex-1 flex-col justify-center">
      <div ref={box} className={`min-h-0 overflow-hidden ${columns}`}>
        {passages.map((passage) => (
          <p
            key={passage.language}
            lang={passage.language}
            className="leading-[1.35] text-pretty"
            style={{ fontSize: `calc(${size(height)} * var(--fit, 1))` }}
          >
            {passage.pieces.map((piece) => (
              <span key={piece.verse}>
                {passage.pieces.length > 1 && (
                  <sup className="mr-[0.15em] text-[0.55em]" style={{ color: theme.accent }}>
                    {piece.verse}
                  </sup>
                )}
                {piece.text}{" "}
              </span>
            ))}
          </p>
        ))}
      </div>
      <div
        className={`shrink-0 ${columns}`}
        style={{
          color: theme.accent,
          fontSize: size((overVideo ? 3.4 : 5) * (second ? BESIDE : 1)),
          marginTop: size(overVideo ? 1 : 3),
        }}
      >
        {passages.map((passage, index) => (
          <p key={passage.language} lang={passage.language} className="font-semibold">
            {passage.label}{" "}
            <span className="text-[0.7em] font-normal opacity-85">{passage.translation_name}</span>
            {index === 0 && slide.pages > 1 && (
              <span className="ml-[0.8em] text-[0.7em] font-normal opacity-85">
                {slide.page}/{slide.pages}
              </span>
            )}
          </p>
        ))}
      </div>
    </div>
  );

  const font: CSSProperties = { fontFamily: FONTS[style.font].family, color: theme.ink };

  if (overVideo)
    return (
      <div className="@container-size relative h-full w-full overflow-hidden" style={font}>
        {text && (
          <div
            className="absolute inset-x-[4%] bottom-[5%] flex max-h-[45%] flex-col rounded-[1cqh] px-[3cqw] py-[2.5cqh]"
            style={{ background: style.theme === "paper" ? "#ffffffeb" : "#000000c7" }}
          >
            {text}
          </div>
        )}
      </div>
    );

  const picture =
    style.theme === "picture" && style.background
      ? // Darkened, so that white letters can be read on any picture.
        `linear-gradient(#0000008c, #0000008c), url("${imageAddress(churchId, "background", style.background)}") center / cover, #000`
      : theme.background;

  return (
    <div
      className="@container-size relative h-full w-full overflow-hidden"
      style={{ ...font, background: picture }}
    >
      {text ? (
        <>
          <div className="flex h-full flex-col px-[7cqw] pt-[6cqh] pb-[9cqh]">{text}</div>
          {logo && (
            <div className="absolute right-[2.5cqw] bottom-[2.5cqh] flex h-[9cqh] w-[16cqw] items-end justify-end">
              {logo}
            </div>
          )}
        </>
      ) : (
        logo && <div className="mx-auto flex h-full w-[50cqw] items-center justify-center py-[28cqh]">{logo}</div>
      )}
    </div>
  );
}
