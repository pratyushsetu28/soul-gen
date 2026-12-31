import React from "react";
import { AbsoluteFill, random } from "remotion";
import { useTheme } from "../theme/ThemeProvider";
import { moodTint } from "../theme/resolve";

/** Paper base + texture + vignette + per-scene mood tint. */
export const GroundLayer: React.FC<{ mood: string }> = ({ mood }) => {
  const { skin } = useTheme();
  const g = skin.ground;
  const tint = moodTint(mood);
  const vig = Math.max(0, Math.min(1, g.vignette + tint.vignetteBoost));

  return (
    <AbsoluteFill style={{ backgroundColor: g.base }}>
      {g.texture !== "none" ? <Texture kind={g.texture} opacity={g.textureOpacity} seed={g.grainSeed} /> : null}
      {tint.overlay !== "transparent" ? (
        <AbsoluteFill style={{ backgroundColor: tint.overlay }} />
      ) : null}
      {vig > 0 ? (
        <AbsoluteFill
          style={{
            background: `radial-gradient(ellipse at center, transparent 45%, rgba(0,0,0,${vig}) 100%)`,
          }}
        />
      ) : null}
    </AbsoluteFill>
  );
};

/** Textures are static SVG, never per-frame filters -- render cost matters
 * because the optimize loop re-renders repeatedly. */
const Texture: React.FC<{ kind: string; opacity: number; seed: number }> = ({
  kind, opacity, seed,
}) => {
  if (kind === "graph") {
    return (
      <AbsoluteFill style={{ opacity: opacity * 0.5 }}>
        <svg width="100%" height="100%">
          <defs>
            <pattern id="grid" width="48" height="48" patternUnits="userSpaceOnUse">
              <path d="M48 0H0V48" fill="none" stroke="#5B6B8A" strokeWidth="1" />
            </pattern>
          </defs>
          <rect width="100%" height="100%" fill="url(#grid)" />
        </svg>
      </AbsoluteFill>
    );
  }
  // paper / toothed / dark_slate: seeded speckle, stable across renders
  const n = kind === "toothed" ? 900 : 420;
  const dots = Array.from({ length: n }, (_, i) => ({
    x: random(`gx${seed}${i}`) * 1080,
    y: random(`gy${seed}${i}`) * 1920,
    r: random(`gr${seed}${i}`) * 1.7 + 0.3,
    o: random(`go${seed}${i}`) * 0.5 + 0.2,
  }));
  const ink = kind === "dark_slate" ? "#FFFFFF" : "#000000";
  return (
    <AbsoluteFill style={{ opacity }}>
      <svg width="100%" height="100%" viewBox="0 0 1080 1920">
        {dots.map((d, i) => (
          <circle key={i} cx={d.x} cy={d.y} r={d.r} fill={ink} opacity={d.o} />
        ))}
      </svg>
    </AbsoluteFill>
  );
};
