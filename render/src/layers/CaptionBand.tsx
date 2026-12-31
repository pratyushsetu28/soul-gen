import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { useTheme, useRole } from "../theme/ThemeProvider";
import { CAPTION_BAND } from "../layout/Zone";

interface Word { word: string; start: number; end: number }

/**
 * Word-synced narration caption, driven by the alignment word timings.
 *
 * Position is fixed and reserved by CAPTION_BAND -- ink can never scale down
 * behind it. The active word takes the theme's accent role; already-spoken
 * words stay at full opacity and upcoming ones sit back, so the eye tracks the
 * voice without hunting.
 */
export const CaptionBand: React.FC<{
  words: Word[];
  caption: string;
  sceneStart: number;
  sceneEnd: number;
}> = ({ words, caption, sceneStart, sceneEnd }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const theme = useTheme();
  const cs = theme.skin.type.captionStyle;
  const accent = useRole(cs.activeRole);
  const neutral = useRole("neutral");
  const t = frame / fps;

  const inScene = words.filter((w) => w.end > sceneStart && w.start < sceneEnd);
  const shown = inScene.length ? inScene : captionWords(caption, sceneStart, sceneEnd);
  if (!shown.length) return null;

  // Chunk to at most maxLines worth of words so a long sentence never
  // overflows the band.
  const perChunk = 7;
  const idx = shown.findIndex((w) => t >= w.start && t < w.end);
  const active = idx === -1 ? (t >= (shown.at(-1)?.end ?? 0) ? shown.length - 1 : 0) : idx;
  const chunk = Math.floor(active / perChunk);
  const visible = shown.slice(chunk * perChunk, (chunk + 1) * perChunk);

  const f = theme.skin.type.body;
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <div style={{
        position: "absolute", left: 0, right: 0, bottom: 120,
        display: "flex", justifyContent: "center", padding: "0 56px",
      }}>
        <div style={{
          display: "flex", flexWrap: "wrap", justifyContent: "center", gap: "0 12px",
          maxWidth: 940,
          padding: cs.backing === "plate" ? "18px 28px" : 0,
          borderRadius: 18,
          background: cs.backing === "plate"
            ? hexA(theme.skin.ground.base, 0.86)
            : "transparent",
          boxShadow: cs.backing === "plate" ? "0 6px 26px rgba(0,0,0,0.13)" : undefined,
          maxHeight: CAPTION_BAND,
        }}>
          {visible.map((w, i) => {
            const isActive = t >= w.start && t < w.end;
            const spoken = t >= w.end;
            return (
              <span key={i} style={{
                fontFamily: `${f.family}, ui-sans-serif, system-ui`,
                fontWeight: f.weight,
                fontSize: cs.fontSize * f.sizeScale,
                lineHeight: 1.2,
                color: isActive ? accent.label : neutral.label,
                opacity: isActive || spoken ? cs.spokenOpacity : cs.upcomingOpacity,
                transform: isActive ? "scale(1.06)" : "scale(1)",
                display: "inline-block",
                transition: "none",
              }}>
                {w.word}
              </span>
            );
          })}
        </div>
      </div>
    </AbsoluteFill>
  );
};

/** Fallback when no word alignment exists: spread the caption evenly. */
function captionWords(caption: string, start: number, end: number): Word[] {
  const ws = caption.trim().split(/\s+/).filter(Boolean);
  if (!ws.length) return [];
  const step = (end - start) / ws.length;
  return ws.map((word, i) => ({
    word, start: start + i * step, end: start + (i + 1) * step,
  }));
}

function hexA(hex: string, a: number): string {
  const n = parseInt(hex.slice(1, 7), 16);
  return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`;
}
