import React, { useMemo } from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { getBoundingBox } from "@remotion/paths";
import { buildPrimitive, INK_PRIMITIVES, type Built } from "../lib/primitives";
import { prepareStrokes, labelWindow, type PreparedStroke } from "../lib/timeline";
import { DrawnStroke, DrawnFill } from "../components/DrawnStroke";
import { fitTransform, unionBBox, type BBox } from "../layout/fit";
import { useTheme, useRole } from "../theme/ThemeProvider";
import { arrowRoleDefault } from "../theme/resolve";
import { seedFor } from "../lib/rng";
import type { ColorRole } from "../theme/types";

interface Props {
  elements: any[];
  sceneStart: number;
  sceneDur: number;
  sceneIndex: number;
  zone: string;
  headlineReserve?: number;
}

export const DiagramLayer: React.FC<Props> = ({
  elements, sceneStart, sceneDur, sceneIndex, zone, headlineReserve = 0,
}) => {
  const theme = useTheme();
  const { skin } = theme;

  // Memoized on geometry, NOT on frame. rough.js re-rolls its randomness on
  // every call unless the seed is pinned -- rebuilding per frame would make
  // the lines boil violently.
  const { prepared, bbox } = useMemo(() => {
    const all: PreparedStroke[] = [];
    const labels: Array<Built["labels"][number] & { gOffset: number }> = [];
    let gOffset = 0;
    const boxes: BBox[] = [];

    elements.forEach((el, i) => {
      if (!INK_PRIMITIVES.has(el.params.kind)) return;
      const role: ColorRole =
        el.params.kind === "arrow"
          ? arrowRoleDefault(el.params.style ?? "solid", el.role)
          : (el.role ?? "neutral");
      const built = buildPrimitive(el.params, {
        roughness: skin.ink.roughness,
        bowing: skin.ink.bowing,
        seed: seedFor(skin.ink.jitterSeed, sceneIndex, i),
        role,
        widthScale: skin.ink.widthScale,
      });
      const p = prepareStrokes(
        built.strokes.map((s) => ({ ...s, group: s.group + gOffset })),
        sceneDur, skin.motion.drawFraction, skin.motion.dwellGap,
      );
      all.push(...p);
      built.labels.forEach((l) => labels.push({ ...l, group: l.group + gOffset, gOffset }));
      for (const s of built.strokes) {
        try { boxes.push(toBBox(getBoundingBox(s.d))); } catch { /* skip */ }
      }
      // Labels must be inside the fit bbox too. Fitting on strokes alone
      // scales a drawing until its own value labels run off the canvas --
      // the numbers are the point of a chart, so they cannot be the part
      // that gets clipped.
      for (const l of built.labels) {
        const w = l.text.length * l.size * 0.58;
        const half = l.anchor === "middle" ? w / 2 : l.anchor === "end" ? w : 0;
        boxes.push({
          minX: l.x - half, maxX: l.x - half + w,
          minY: l.y - l.size, maxY: l.y + l.size * 0.35,
        });
      }
      gOffset += 64;
    });

    (all as any).labels = labels;
    return { prepared: all, bbox: unionBBox(boxes), labels };
  }, [elements, sceneIndex, sceneDur, skin]);

  const labels = (prepared as any).labels as Array<Built["labels"][number]>;
  if (!prepared.length) return null;

  // The whole ink group is fitted together into the scene's zone. Fitting each
  // element separately is what leaves a scene with a dead middle and mismatched
  // stroke weights -- the parts must scale as one drawing.
  const transform = fitTransform(bbox, zone, { headlineReserve });

  return (
    <AbsoluteFill>
      <svg width="100%" height="100%" viewBox="0 0 1080 1920">
        <g transform={transform}>
          {/* fills first: a later fill would otherwise cover an earlier stroke */}
          {prepared.filter((s) => s.fill).map((s, i) => (
            <DrawnFill key={`f${i}`} stroke={s} sceneStart={sceneStart} />
          ))}
          {prepared.filter((s) => !s.fill).map((s, i) => (
            <DrawnStroke
              key={`s${i}`}
              stroke={s}
              sceneStart={sceneStart}
              penNib={skin.motion.penNib}
              pressureVariance={skin.ink.pressureVariance}
            />
          ))}
          {labels.map((l, i) => (
            <SceneLabel key={`l${i}`} label={l} strokes={prepared} sceneStart={sceneStart} />
          ))}
        </g>
      </svg>
    </AbsoluteFill>
  );
};

function toBBox(b: { x1: number; y1: number; x2: number; y2: number }): BBox {
  return { minX: b.x1, minY: b.y1, maxX: b.x2, maxY: b.y2 };
}

const SceneLabel: React.FC<{
  label: Built["labels"][number];
  strokes: PreparedStroke[];
  sceneStart: number;
}> = ({ label, strokes, sceneStart }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const theme = useTheme();
  const tokens = useRole(label.role as ColorRole);
  const t = frame / fps - sceneStart;
  const win = labelWindow(strokes, label.group);
  const o = interpolate(t, [win.start, win.end], [0, 1], {
    extrapolateLeft: "clamp", extrapolateRight: "clamp",
  });
  if (o <= 0) return null;
  const f = label.mono ? theme.skin.type.mono : theme.skin.type.body;
  return (
    <text
      x={label.x} y={label.y}
      fill={tokens.label}
      opacity={o}
      fontFamily={`${f.family}, ui-sans-serif, system-ui`}
      fontWeight={f.weight}
      fontSize={label.size * f.sizeScale}
      textAnchor={label.anchor ?? "middle"}
    >
      {label.text}
    </text>
  );
};
