import React, { useMemo } from "react";
import { interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { evolvePath, getPointAtLength, getTangentAtLength } from "@remotion/paths";
import type { PreparedStroke } from "../lib/timeline";
import { useRole, useTheme } from "../theme/ThemeProvider";
import { inkBlendMode } from "../theme/blend";
import type { ColorRole } from "../theme/types";

/**
 * One stroke, drawn on. Only the dash OFFSET changes frame to frame -- the
 * path `d` is frozen -- so the ink flows from pen-start to pen-end.
 */
export const DrawnStroke: React.FC<{
  stroke: PreparedStroke;
  sceneStart: number;
  penNib: boolean;
  pressureVariance: number;
}> = ({ stroke, sceneStart, penNib, pressureVariance }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps - sceneStart;
  const tokens = useRole(stroke.role as ColorRole);
  const blend = inkBlendMode(useTheme().skin.ground.base);

  const progress = interpolate(t, [stroke.win.start, stroke.win.end], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const evolved = useMemo(
    () => evolvePath(progress, stroke.d),
    [progress, stroke.d],
  );

  if (progress <= 0) return null;

  // Pressure variance: a real pen bears down mid-stroke. Cheap, and it is a
  // large part of why the line reads as drawn rather than plotted.
  const pressure = 1 + Math.sin(progress * Math.PI) * pressureVariance;

  const nib =
    penNib && progress > 0.02 && progress < 0.995
      ? getPointAtLength(stroke.d, stroke.length * progress)
      : null;
  const tan = nib ? getTangentAtLength(stroke.d, stroke.length * progress) : null;

  return (
    <>
      <path
        d={stroke.d}
        stroke={tokens.ink}
        strokeWidth={stroke.width * pressure}
        strokeLinecap="round"
        strokeLinejoin="round"
        fill="none"
        style={{ mixBlendMode: blend }}
        {...evolved}
      />
      {nib ? (
        <g
          transform={`translate(${nib.x} ${nib.y}) rotate(${
            tan ? (Math.atan2(tan.y, tan.x) * 180) / Math.PI : 0
          })`}
        >
          <ellipse rx={5} ry={2.6} fill={tokens.ink} opacity={0.85} />
        </g>
      ) : null}
    </>
  );
};

/** Fills render in a pre-pass beneath every stroke: a later fill would
 * otherwise cover an earlier stroke of the same scene. */
export const DrawnFill: React.FC<{ stroke: PreparedStroke; sceneStart: number }> = ({
  stroke,
  sceneStart,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps - sceneStart;
  const tokens = useRole(stroke.role as ColorRole);
  const o = interpolate(t, [0, 0.45], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  if (o <= 0) return null;
  return <path d={stroke.d} fill={tokens.fill} opacity={o} stroke="none" />;
};
