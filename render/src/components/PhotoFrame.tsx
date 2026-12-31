import React from "react";
import { interpolate, random, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { useTheme, useRole } from "../theme/ThemeProvider";
import { inkBlendMode } from "../theme/blend";
import { seedFor, makeRng } from "../lib/rng";
import type { ColorRole } from "../theme/types";

/**
 * A photo inside a drawn edge. The frame is *drawn on* with the same pen while
 * the image cross-fades in behind it -- ink and photo share a reveal, which is
 * what makes the picture feel authored rather than pasted.
 */
export const PhotoFrame: React.FC<{
  src: string;
  x: number; y: number; w: number; h: number;
  fit: string;
  frame: string;
  treatment: string;
  role: ColorRole;
  kenBurns: string;
  sceneStart: number;
  sceneDur: number;
  seed: number;
}> = ({ src, x, y, w, h, fit, frame, treatment, role, kenBurns, sceneStart, sceneDur, seed }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const theme = useTheme();
  const tokens = useRole(role);
  const t = f / fps - sceneStart;
  const p = Math.max(0, Math.min(1, t / Math.max(0.001, sceneDur)));

  const reveal = interpolate(t, [0, 0.55], [0, 1], {
    extrapolateLeft: "clamp", extrapolateRight: "clamp",
  });
  if (reveal <= 0) return null;

  // Ken Burns: slow and small, scaled by the theme's one camera dial.
  const ki = theme.skin.motion.cameraIntensity;
  const kb = kenBurns === "none" ? 1 : interpolate(p, [0, 1], [1, 1 + 0.09 * ki]);
  const kx = kenBurns === "panL" ? interpolate(p, [0, 1], [0, -28 * ki])
           : kenBurns === "panR" ? interpolate(p, [0, 1], [0, 28 * ki]) : 0;
  const scale = kenBurns === "pullOut" ? 1 + 0.09 * ki - (kb - 1) : kb;

  const uid = `pf${seed}`;
  const rot = (makeRng(seed)() - 0.5) * (frame === "polaroid" || frame === "tape" ? 3.4 : 1.2);

  const filter =
    treatment === "mono" ? "grayscale(1) contrast(1.08)"
    : treatment === "halftone" ? "grayscale(1) contrast(1.6)"
    : treatment === "duotone" ? `grayscale(1) contrast(1.15) sepia(0.4) hue-rotate(${hueFor(tokens.ink)}deg) saturate(2.2)`
    : "none";

  const pad = frame === "polaroid" ? 18 : 0;
  const bottomPad = frame === "polaroid" ? 62 : 0;

  return (
    <div
      style={{
        position: "absolute", left: x, top: y, width: w, height: h + bottomPad,
        transform: `rotate(${rot}deg)`, opacity: reveal,
      }}
    >
      {frame === "polaroid" ? (
        <div style={{
          position: "absolute", inset: 0, background: "#FBFAF6",
          boxShadow: "0 10px 34px rgba(0,0,0,0.22)",
        }} />
      ) : null}
      <div style={{
        position: "absolute", left: pad, top: pad,
        width: w - pad * 2, height: h - pad * 2, overflow: "hidden",
        borderRadius: fit === "circleCrop" ? "50%" : 0,
        clipPath: frame === "torn" ? `url(#${uid}-torn)` : undefined,
      }}>
        <img
          src={src.startsWith("http") ? src : staticFile(src)}
          style={{
            width: "100%", height: "100%",
            objectFit: fit === "contain" ? "contain" : "cover",
            filter,
            transform: `scale(${scale}) translateX(${kx}px)`,
            transformOrigin: "center",
          }}
        />
      </div>

      <svg width={w} height={h + bottomPad} style={{ position: "absolute", inset: 0, overflow: "visible" }}>
        {frame === "torn" ? (
          <defs>
            <clipPath id={`${uid}-torn`} clipPathUnits="objectBoundingBox">
              <path d={tornEdge(seed)} />
            </clipPath>
          </defs>
        ) : null}
        {frame === "drawn" ? <DrawnRect w={w} h={h} color={tokens.ink} reveal={reveal} seed={seed} blend={inkBlendMode(theme.skin.ground.base)} /> : null}
        {frame === "tape" ? (
          <>
            <rect x={-16} y={-10} width={92} height={30} fill={tokens.ink} opacity={0.16} transform="rotate(-8)" />
            <rect x={w - 74} y={h - 20} width={92} height={30} fill={tokens.ink} opacity={0.16} transform="rotate(6)" />
          </>
        ) : null}
      </svg>
    </div>
  );
};

function hueFor(hex: string): number {
  const n = parseInt(hex.slice(1, 7), 16);
  const r = (n >> 16) / 255, g = ((n >> 8) & 255) / 255, b = (n & 255) / 255;
  const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn;
  if (!d) return 0;
  let h = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4;
  return Math.round(h * 60) - 40;
}

/** Deterministic jagged edge from the seed, so it is stable across renders. */
function tornEdge(seed: number): string {
  const rng = makeRng(seed);
  const pts: string[] = [];
  const n = 26;
  for (let i = 0; i <= n; i++) pts.push(`${i / n},${(rng() * 0.035).toFixed(4)}`);
  for (let i = 0; i <= n; i++) pts.push(`${(1 - rng() * 0.035).toFixed(4)},${i / n}`);
  for (let i = n; i >= 0; i--) pts.push(`${i / n},${(1 - rng() * 0.035).toFixed(4)}`);
  for (let i = n; i >= 0; i--) pts.push(`${(rng() * 0.035).toFixed(4)},${i / n}`);
  return `M${pts.join("L")}Z`;
}

const DrawnRect: React.FC<{ w: number; h: number; color: string; reveal: number; seed: number; blend: "multiply" | "screen" }> = ({
  w, h, color, reveal, seed, blend,
}) => {
  const rng = makeRng(seed);
  const j = () => (rng() - 0.5) * 5;
  const d = `M${j()} ${j()}L${w + j()} ${j()}L${w + j()} ${h + j()}L${j()} ${h + j()}Z`;
  return (
    <path
      d={d} fill="none" stroke={color} strokeWidth={3.4} strokeLinecap="round"
      pathLength={1} strokeDasharray={1} strokeDashoffset={1 - reveal}
      style={{ mixBlendMode: blend }}
    />
  );
};
