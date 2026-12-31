import React from "react";
import { AbsoluteFill } from "remotion";
import { PhotoFrame } from "../components/PhotoFrame";
import { useTheme } from "../theme/ThemeProvider";
import { ASSET_PRIMITIVES } from "../lib/primitives";
import { seedFor } from "../lib/rng";

export const AssetLayer: React.FC<{
  elements: any[];
  sceneStart: number;
  sceneDur: number;
  sceneIndex: number;
}> = ({ elements, sceneStart, sceneDur, sceneIndex }) => {
  const { skin } = useTheme();
  const assets = elements.filter((e) => ASSET_PRIMITIVES.has(e.params.kind));
  if (!assets.length) return null;

  return (
    <AbsoluteFill>
      {assets.map((el, i) => {
        const p = el.params;
        if (!p.src) return null; // fell back to ink; nothing to draw here
        return (
          <PhotoFrame
            key={i}
            src={p.src}
            x={p.x} y={p.y} w={p.w} h={p.h}
            fit={p.fit}
            frame={p.frame ?? skin.assets.photo_frame}
            treatment={p.treatment === "theme" ? skin.assets.photo_treatment : p.treatment}
            role={el.role ?? "neutral"}
            kenBurns={p.kenBurns ?? "none"}
            sceneStart={sceneStart}
            sceneDur={sceneDur}
            seed={seedFor(skin.ground.grainSeed, sceneIndex, i, p.subject)}
          />
        );
      })}
    </AbsoluteFill>
  );
};
