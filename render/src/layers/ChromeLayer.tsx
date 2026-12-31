import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { useTheme, useRole } from "../theme/ThemeProvider";

/**
 * Pinned UI: progress, beat pips, credits. Deliberately OUTSIDE the camera
 * transform -- chrome that drifts with a push-in reads as a mistake, and the
 * credit must stay legible for attribution.
 */
export const ChromeLayer: React.FC<{
  progress: number;
  beats: string[];
  activeBeat?: string | null;
  credit?: string | null;
  showProgress: boolean;
}> = ({ progress, beats, activeBeat, credit, showProgress }) => {
  const theme = useTheme();
  const accent = useRole("accent");
  const muted = useRole("muted");

  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      {showProgress ? (
        <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: 6 }}>
          <div style={{
            width: `${Math.max(0, Math.min(1, progress)) * 100}%`,
            height: "100%", background: accent.ink, opacity: 0.9,
          }} />
        </div>
      ) : null}

      {beats.length ? (
        <div style={{
          position: "absolute", top: 26, left: 0, right: 0,
          display: "flex", justifyContent: "center", gap: 10,
        }}>
          {beats.map((b, i) => (
            <div key={i} style={{
              width: b === activeBeat ? 22 : 8, height: 8, borderRadius: 4,
              background: b === activeBeat ? accent.ink : muted.ink,
              opacity: b === activeBeat ? 0.95 : 0.4,
            }} />
          ))}
        </div>
      ) : null}

      {credit ? (
        <div style={{
          position: "absolute", bottom: 34, right: 30,
          fontFamily: `${theme.skin.type.mono.family}, ui-monospace, monospace`,
          fontSize: 17, color: muted.label, opacity: 0.75,
        }}>
          {credit}
        </div>
      ) : null}
    </AbsoluteFill>
  );
};
