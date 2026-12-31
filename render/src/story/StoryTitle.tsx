import React from "react";
import { AbsoluteFill, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { useTheme, useRole } from "../theme/ThemeProvider";

/** A storybook title: one word at a time, bouncing in. Kept above the art and
 * below the caption band. */
export const StoryTitle: React.FC<{ text: string }> = ({ text }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const theme = useTheme();
  const tok = useRole("accent");
  const f = theme.skin.type.display;
  const words = text.split(/\s+/);
  // A bare numeral is the whole point of a counting line, so it gets to be
  // huge; words stay smaller so they never crowd the character.
  const isCount = /^[0-9\s]+$/.test(text);
  const size = isCount ? 300 : 92;

  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <div style={{
        position: "absolute", top: isCount ? 190 : 120, left: 50, right: 50,
        display: "flex", flexWrap: "wrap", justifyContent: "center",
        gap: isCount ? "0 70px" : "0 20px",
      }}>
        {words.map((w, i) => {
          const s = spring({
            frame: frame - i * 4, fps,
            config: { damping: 11, mass: 0.7 },
          });
          return (
            <span key={i} style={{
              fontFamily: `${f.family}, ui-rounded, system-ui`,
              fontWeight: f.weight,
              fontSize: size * f.sizeScale,
              lineHeight: 1.1,
              color: tok.label,
              WebkitTextStroke: `${isCount ? 20 : 9}px ${theme.skin.ground.base}`,
              paintOrder: "stroke",
              display: "inline-block",
              opacity: Math.min(1, s * 1.4),
              transform: `translateY(${(1 - s) * 40}px) scale(${0.8 + s * 0.2}) rotate(${(1 - s) * (i % 2 ? 5 : -5)}deg)`,
            }}>
              {w}
            </span>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
