import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { useTheme, useRole } from "../theme/ThemeProvider";

/**
 * Scene archetypes.
 *
 * This is DEF-0001 escalated from primitive to scene level: the director picks
 * a NAME, and the template computes the layout. The LLM's degrees of freedom go
 * DOWN while the output's richness goes UP -- which is why adding richness here
 * reduces the "LLM emits invalid visuals" risk instead of aggravating it.
 */
export interface SceneTemplate {
  /** which elements this template renders (usually all of them) */
  elements: (scene: any) => any[];
  /** which zone the ink fits into */
  zone: (scene: any) => string;
  /** optional headline chrome owned by the template */
  headline?: React.FC<{ scene: any }>;
  /** vertical space the template's own headline occupies, so the ink fit can
   * clear it. A headline at a fixed y with the ink fitted independently is
   * exactly how text ends up drawn on top of a diagram. */
  headlineReserve?: number;
}

const all = (s: any) => s.elements ?? [];

const Headline: React.FC<{ scene: any; y: number; size: number; align?: string }> = ({
  scene, y, size,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const theme = useTheme();
  const tok = useRole("accent");
  if (!scene.headline) return null;
  const o = interpolate(frame / fps, [0, 0.5], [0, 1], {
    extrapolateLeft: "clamp", extrapolateRight: "clamp",
  });
  const f = theme.skin.type.display;
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <div style={{
        position: "absolute", top: y, left: 60, right: 60, textAlign: "center",
        fontFamily: `${f.family}, ui-sans-serif`, fontWeight: f.weight,
        fontSize: size * f.sizeScale, lineHeight: 1.08, color: tok.label,
        opacity: o, transform: `translateY(${(1 - o) * 22}px)`,
      }}>
        {scene.headline}
      </div>
    </AbsoluteFill>
  );
};

const TEMPLATES: Record<string, SceneTemplate> = {
  centerDiagram: { elements: all, zone: () => "safe" },

  titleImpact: {
    elements: all,
    zone: () => "fullBleed",
    headline: ({ scene }) => <Headline scene={scene} y={210} size={104} />,
    headlineReserve: 0,
  },

  questionCard: {
    elements: all,
    zone: () => "hero",
    headline: ({ scene }) => <Headline scene={scene} y={300} size={82} />,
    headlineReserve: 200,
  },

  // ink fills the frame between headline and caption
  splitContrast: { elements: all, zone: () => "safe" },

  stackedSteps: { elements: all, zone: () => "safe" },

  photoAnnotated: {
    elements: all,
    zone: () => "thirdLower",
    headline: ({ scene }) => <Headline scene={scene} y={150} size={70} />,
    headlineReserve: 0,
  },

  dataReveal: {
    elements: all,
    zone: () => "hero",
    headline: ({ scene }) => <Headline scene={scene} y={230} size={76} />,
    headlineReserve: 150,
  },

  timelineWalk: { elements: all, zone: () => "safe" },

  quoteCard: {
    elements: all,
    zone: () => "thirdLower",
    headline: ({ scene }) => <Headline scene={scene} y={520} size={86} />,
  },

  buttonClose: {
    elements: all,
    zone: () => "hero",
    headline: ({ scene }) => <Headline scene={scene} y={1380} size={78} />,
  },
};

export function templateFor(name: string): SceneTemplate {
  return TEMPLATES[name] ?? TEMPLATES.centerDiagram;
}

export const TEMPLATE_NAMES = Object.keys(TEMPLATES);
