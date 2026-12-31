import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { GroundLayer } from "../layers/GroundLayer";
import { AssetLayer } from "../layers/AssetLayer";
import { DiagramLayer } from "../layers/DiagramLayer";
import { AnnotationLayer } from "../layers/AnnotationLayer";
import { TypographyLayer } from "../layers/TypographyLayer";
import { CaptionBand } from "../layers/CaptionBand";
import { ChromeLayer } from "../layers/ChromeLayer";
import { cameraTransform } from "../lib/camera";
import { useTheme } from "../theme/ThemeProvider";
import { templateFor } from "../templates/templates";

const BEATS = ["hook", "curiosity_gap", "villain", "reframe", "mechanism", "payoff", "close"];

/** Elements declaring their own zone are fitted in that zone; the rest fall
 * back to the template's. Returned in stable order so keys are stable. */
function groupByZone(elements: any[], fallback: string): Array<[string, any[]]> {
  const by = new Map<string, any[]>();
  for (const e of elements) {
    const z = e.zone && e.zone !== "safe" ? e.zone : fallback;
    if (!by.has(z)) by.set(z, []);
    by.get(z)!.push(e);
  }
  return [...by.entries()];
}

/**
 * One scene = a stack of layers, not one diagram.
 *
 * Camera moves Ground/Parallax/Asset/Diagram but NEVER the caption or chrome:
 * those must stay pinned and legible. That requirement is the whole reason the
 * layers are split.
 */
export const SceneRoot: React.FC<{
  scene: any;
  index: number;
  words: any[];
  totalDuration: number;
  credit?: string | null;
}> = ({ scene, index, words, totalDuration, credit }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const theme = useTheme();

  const dur = Math.max(0.001, scene.end - scene.start);
  // Local time: each scene renders inside its own Sequence, so frame 0 is the
  // scene's own start.
  const localT = frame / fps;
  const p = Math.max(0, Math.min(1, localT / dur));

  const tpl = templateFor(scene.template);
  const cam = cameraTransform(
    scene.camera ?? { kind: "none", amount: 0 },
    p,
    theme.skin.motion.cameraIntensity,
  );

  return (
    <AbsoluteFill>
      <GroundLayer mood={scene.mood ?? "neutral"} />
      <AbsoluteFill style={cam ? { transform: cam, transformOrigin: "0 0" } : undefined}>
        <AssetLayer elements={tpl.elements(scene)} sceneStart={0} sceneDur={dur} sceneIndex={index} />
        {groupByZone(tpl.elements(scene), tpl.zone(scene)).map(([zone, els]) => (
          <DiagramLayer
            key={zone}
            elements={els}
            sceneStart={0}
            sceneDur={dur}
            sceneIndex={index}
            zone={zone}
            headlineReserve={
              scene.headline && zone === tpl.zone(scene) ? (tpl.headlineReserve ?? 0) : 0
            }
          />
        ))}
        <AnnotationLayer elements={tpl.elements(scene)} sceneStart={0} sceneDur={dur} sceneIndex={index} />
      </AbsoluteFill>
      <TypographyLayer elements={tpl.elements(scene)} sceneStart={0} sceneDur={dur} />
      {tpl.headline ? <tpl.headline scene={scene} /> : null}
      <CaptionBand
        words={words}
        caption={scene.caption ?? ""}
        sceneStart={scene.start}
        sceneEnd={scene.end}
      />
      <ChromeLayer
        progress={totalDuration > 0 ? (scene.start + localT) / totalDuration : 0}
        beats={BEATS}
        activeBeat={scene.beat}
        credit={credit}
        showProgress
      />
    </AbsoluteFill>
  );
};
