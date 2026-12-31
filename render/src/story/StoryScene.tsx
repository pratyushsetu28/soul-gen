import React from "react";
import {
  AbsoluteFill, Img, interpolate, spring, staticFile,
  useCurrentFrame, useVideoConfig,
} from "remotion";
import { noise2D } from "@remotion/noise";
import { useTheme, useRole } from "../theme/ThemeProvider";
import type { ColorRole } from "../theme/types";

/**
 * A storybook scene: layered illustration with real motion.
 *
 * Deliberately NOT the diagram primitives -- those explain ML papers. A story
 * needs scenery and characters that move. Ink is an accent on top, not the
 * whole picture.
 *
 * Every layer moves independently, which is what makes it read as a world
 * rather than a slideshow: sky drifts slowest, hills faster, characters bob
 * and breathe on their own seeded noise.
 */

export interface StoryLayer {
  /** an image asset under public/ */
  src?: string;
  /** OR an HTML artboard, rendered live at 1080x1920.
   *  Remotion draws in headless Chrome, so HTML is the renderer's native
   *  format -- no export step and no raster round-trip. */
  html?: string;
  /** parallax depth: 0 = far (barely moves), 1 = near (moves most) */
  depth: number;
  x?: number; y?: number; w?: number; h?: number;
  motion?: "none" | "bob" | "drift" | "fall" | "sway" | "riseIn" | "popIn";
  delay?: number;
  flip?: boolean;
  opacity?: number;
}

export interface InkMark {
  kind: "circle" | "arrow" | "underline" | "sparkle" | "heart";
  x: number; y: number; w?: number; h?: number;
  role?: ColorRole;
  at?: number;
}

/** Continuous fall for the rain layer: wraps so it never visibly restarts. */
function fallOffset(t: number, period = 1.1, dist = 900): number {
  return ((t % period) / period) * dist;
}

export const StoryScene: React.FC<{
  layers: StoryLayer[];
  ink?: InkMark[];
  dur: number;
  cameraPush?: number;
  index: number;
}> = ({ layers, ink = [], dur, cameraPush = 0, index }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const t = frame / fps;
  const p = Math.min(1, Math.max(0, t / Math.max(0.001, dur)));
  const theme = useTheme();
  const ci = theme.skin.motion.cameraIntensity;

  // A slow continuous push keeps the frame alive even when nothing else moves.
  const camScale = 1 + cameraPush * ci * 0.1 * p;

  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      <AbsoluteFill style={{ transform: `scale(${camScale})`, transformOrigin: "50% 55%" }}>
        {layers.map((l, i) => (
          <Layer key={i} l={l} t={t} p={p} index={index} i={i}
                 fps={fps} width={width} height={height} ci={ci} />
        ))}
      </AbsoluteFill>
      {ink.length ? <InkLayer marks={ink} t={t} dur={dur} /> : null}
    </AbsoluteFill>
  );
};

const Layer: React.FC<{
  l: StoryLayer; t: number; p: number; index: number; i: number;
  fps: number; width: number; height: number; ci: number;
}> = ({ l, t, p, index, i, fps, width, ci }) => {
  const frame = useCurrentFrame();
  const delay = (l.delay ?? 0) * fps;
  const seed = index * 17 + i;

  // Parallax: near layers travel further across the scene than far ones.
  const parallax = (l.depth ?? 0) * 46 * ci * p;

  let dx = -parallax;
  let dy = 0;
  let scale = 1;
  let rot = 0;
  let opacity = l.opacity ?? 1;

  switch (l.motion) {
    case "bob":
      // organic float from seeded noise -- never a mechanical sine
      dy += noise2D(`bob${seed}`, t * 0.55, 0) * 22;
      dx += noise2D(`bobx${seed}`, t * 0.32, 0) * 16;
      rot = noise2D(`bobr${seed}`, t * 0.28, 0) * 2.2;
      break;
    case "drift":
      dx += interpolate(p, [0, 1], [0, 90 * ci]);
      dy += noise2D(`d${seed}`, t * 0.4, 0) * 12;
      break;
    case "sway":
      rot = Math.sin(t * 1.1 + seed) * 1.4;
      break;
    case "fall":
      dy += fallOffset(t);
      break;
    case "riseIn": {
      const s = spring({ frame: frame - delay, fps, config: { damping: 14, mass: 0.9 } });
      dy += (1 - s) * 220;
      opacity *= s;
      break;
    }
    case "popIn": {
      const s = spring({ frame: frame - delay, fps, config: { damping: 9, mass: 0.6 } });
      scale = 0.4 + s * 0.6;
      opacity *= Math.min(1, s * 1.6);
      break;
    }
  }

  const style: React.CSSProperties = {
    position: "absolute",
    left: l.x ?? 0,
    top: l.y ?? 0,
    width: l.w ?? width,
    height: l.h,
    opacity,
    transform: `translate(${dx}px, ${dy}px) scale(${scale}) rotate(${rot}deg)`
      + (l.flip ? " scaleX(-1)" : ""),
    transformOrigin: "50% 70%",
    objectFit: "cover",
  };

  if (l.html) {
    // A scene authored as HTML. It is trusted content from the operator's own
    // story file -- the same trust level as the React that renders it.
    return (
      <div
        style={{ ...style, overflow: "hidden" }}
        dangerouslySetInnerHTML={{ __html: l.html }}
      />
    );
  }
  return <Img src={staticFile(l.src!)} style={style} />;
};

/** Ink accents drawn over the illustration. Sparse by design: the picture
 * carries the scene, the ink only points at it. */
const InkLayer: React.FC<{ marks: InkMark[]; t: number; dur: number }> = ({ marks, t, dur }) => (
  <AbsoluteFill>
    <svg width="100%" height="100%" viewBox="0 0 1080 1920">
      {marks.map((m, i) => <Mark key={i} m={m} t={t} dur={dur} i={i} />)}
    </svg>
  </AbsoluteFill>
);

const Mark: React.FC<{ m: InkMark; t: number; dur: number; i: number }> = ({ m, t, dur, i }) => {
  const tok = useRole((m.role ?? "accent") as ColorRole);
  const start = m.at ?? dur * 0.45;
  const prog = interpolate(t, [start, start + 0.7], [0, 1], {
    extrapolateLeft: "clamp", extrapolateRight: "clamp",
  });
  if (prog <= 0) return null;

  const common = {
    stroke: tok.ink, strokeWidth: 8, fill: "none" as const,
    strokeLinecap: "round" as const, pathLength: 1,
    strokeDasharray: 1, strokeDashoffset: 1 - prog,
  };
  const w = m.w ?? 260, h = m.h ?? 220;

  if (m.kind === "circle") {
    const pts: string[] = [];
    for (let k = 0; k <= 30; k++) {
      const a = -0.4 + (k / 30) * Math.PI * 2.15;
      const wob = 1 + Math.sin(k * 1.7 + i) * 0.045;
      pts.push(
        `${(m.x + Math.cos(a) * (w / 2) * wob).toFixed(1)} ${(m.y + Math.sin(a) * (h / 2) * wob).toFixed(1)}`,
      );
    }
    return <path d={`M${pts[0]}L${pts.slice(1).join("L")}`} {...common} />;
  }
  if (m.kind === "underline") {
    return <path d={`M${m.x - w / 2} ${m.y}Q${m.x} ${m.y + 16} ${m.x + w / 2} ${m.y - 4}`} {...common} />;
  }
  if (m.kind === "arrow") {
    return (
      <>
        <path d={`M${m.x - w} ${m.y - h}Q${m.x - w / 2} ${m.y - h / 2} ${m.x} ${m.y}`} {...common} />
        <path d={`M${m.x} ${m.y}L${m.x - 26} ${m.y - 10}M${m.x} ${m.y}L${m.x - 10} ${m.y - 26}`} {...common} />
      </>
    );
  }
  if (m.kind === "heart") {
    const s = w / 2;
    return (
      <path
        d={`M${m.x} ${m.y + s * 0.6}C${m.x - s * 1.4} ${m.y - s * 0.5} ${m.x - s * 0.4} ${m.y - s * 1.2} ${m.x} ${m.y - s * 0.35}C${m.x + s * 0.4} ${m.y - s * 1.2} ${m.x + s * 1.4} ${m.y - s * 0.5} ${m.x} ${m.y + s * 0.6}Z`}
        {...common}
      />
    );
  }
  // sparkle: a burst of short strokes
  return (
    <g>
      {Array.from({ length: 7 }, (_, k) => {
        const a = (k / 7) * Math.PI * 2 + i;
        const r0 = w * 0.18, r1 = w * (0.32 + (k % 2) * 0.16);
        return (
          <path key={k}
            d={`M${m.x + Math.cos(a) * r0} ${m.y + Math.sin(a) * r0}L${m.x + Math.cos(a) * r1} ${m.y + Math.sin(a) * r1}`}
            {...common} strokeWidth={7} />
        );
      })}
    </g>
  );
};
