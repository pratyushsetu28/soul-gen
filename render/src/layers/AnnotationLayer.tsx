import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { useTheme, useRole } from "../theme/ThemeProvider";
import { makeRng, seedFor } from "../lib/rng";
import { ASSET_PRIMITIVES } from "../lib/primitives";
import type { ColorRole } from "../theme/types";

/**
 * Ink drawn ON TOP of a photo -- the highest-value new visual in v2.
 *
 * Annotation coordinates are 0..1 normalized IMAGE space, never pixels. That
 * is what lets a director say "circle the thing in the upper-left" without
 * inventing a coordinate inside someone else's picture (DEF-0001), and it is
 * resolution-independent by construction.
 *
 * Annotations land in the LAST THIRD of the scene so the photo reads first and
 * the ink arrives as punctuation.
 */
export const AnnotationLayer: React.FC<{
  elements: any[];
  sceneStart: number;
  sceneDur: number;
  sceneIndex: number;
}> = ({ elements, sceneStart, sceneDur, sceneIndex }) => {
  const assets = elements.filter(
    (e) => ASSET_PRIMITIVES.has(e.params.kind) && e.params.src && e.params.annotate?.length,
  );
  if (!assets.length) return null;

  return (
    <AbsoluteFill>
      <svg width="100%" height="100%" viewBox="0 0 1080 1920">
        {assets.map((el, ai) =>
          el.params.annotate.map((a: any, i: number) => (
            <Annot
              key={`${ai}-${i}`}
              a={a}
              host={el.params}
              sceneStart={sceneStart}
              sceneDur={sceneDur}
              seed={seedFor(sceneIndex, ai, i, a.kind)}
            />
          )),
        )}
      </svg>
    </AbsoluteFill>
  );
};

const Annot: React.FC<{
  a: any; host: any; sceneStart: number; sceneDur: number; seed: number;
}> = ({ a, host, sceneStart, sceneDur, seed }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const theme = useTheme();
  const tokens = useRole((a.role ?? "emphasis") as ColorRole);
  const t = f / fps - sceneStart;

  const start = sceneDur * 0.62;
  const end = Math.min(sceneDur * 0.92, start + 0.75);
  const prog = interpolate(t, [start, end], [0, 1], {
    extrapolateLeft: "clamp", extrapolateRight: "clamp",
  });
  if (prog <= 0) return null;

  // normalized image space -> canvas pixels
  const px = host.x + a.atX * host.w;
  const py = host.y + a.atY * host.h;
  const pw = (a.atW ?? 0.28) * host.w;
  const ph = (a.atH ?? 0.2) * host.h;
  const rng = makeRng(seed);
  const j = () => (rng() - 0.5) * 6;

  const common = {
    stroke: tokens.ink, strokeWidth: 6, fill: "none" as const,
    // annotations sit over a photo: normal blend, plus a halo for legibility
    style: { paintOrder: "stroke" as const },
    strokeLinecap: "round" as const, pathLength: 1,
    strokeDasharray: 1, strokeDashoffset: 1 - prog,
  };

  if (a.kind === "circle") {
    const rx = pw / 2, ry = ph / 2;
    const d = ellipsePath(px, py, rx, ry, rng);
    return <path d={d} {...common} />;
  }
  if (a.kind === "underline") {
    return <path d={`M${px - pw / 2} ${py}Q${px + j()} ${py + 9} ${px + pw / 2} ${py + j()}`} {...common} />;
  }
  if (a.kind === "crossOut") {
    return (
      <>
        <path d={`M${px - pw / 2} ${py - ph / 2}L${px + pw / 2 + j()} ${py + ph / 2}`} {...common} />
        <path d={`M${px + pw / 2} ${py - ph / 2}L${px - pw / 2 + j()} ${py + ph / 2}`} {...common} />
      </>
    );
  }
  if (a.kind === "bracket") {
    return <path d={`M${px + 18} ${py - ph / 2}L${px} ${py - ph / 2}L${px} ${py + ph / 2}L${px + 18} ${py + ph / 2}`} {...common} />;
  }
  if (a.kind === "arrow") {
    const sx = px - pw, sy = py - ph;
    return (
      <>
        <path d={`M${sx} ${sy}Q${(sx + px) / 2 + j() * 4} ${(sy + py) / 2} ${px} ${py}`} {...common} />
        <path d={`M${px} ${py}L${px - 20} ${py - 8}M${px} ${py}L${px - 8} ${py - 20}`} {...common} />
      </>
    );
  }
  // label
  const fnt = theme.skin.type.display;
  return (
    <text
      x={px} y={py}
      fill={tokens.label} opacity={prog}
      stroke={theme.skin.ground.base}
      strokeWidth={7}
      paintOrder="stroke"
      strokeLinejoin="round"
      fontFamily={`${fnt.family}, ui-sans-serif`} fontWeight={fnt.weight}
      fontSize={40} textAnchor="middle"
    >
      {a.text}
    </text>
  );
};

/** A hand-drawn circle overshoots and does not quite close. */
function ellipsePath(cx: number, cy: number, rx: number, ry: number, rng: () => number): string {
  const pts: string[] = [];
  const start = -0.4;
  const sweep = Math.PI * 2.12;
  const n = 26;
  for (let i = 0; i <= n; i++) {
    const a = start + (i / n) * sweep;
    const w = 1 + (rng() - 0.5) * 0.07;
    pts.push(`${(cx + Math.cos(a) * rx * w).toFixed(1)} ${(cy + Math.sin(a) * ry * w).toFixed(1)}`);
  }
  return `M${pts[0]}L${pts.slice(1).join("L")}`;
}
