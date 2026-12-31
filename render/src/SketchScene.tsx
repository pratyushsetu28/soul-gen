import React from "react";
import { AbsoluteFill, Sequence, useVideoConfig } from "remotion";
import { TransitionSeries, linearTiming, type TransitionPresentation } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { slide } from "@remotion/transitions/slide";
import { wipe } from "@remotion/transitions/wipe";
import { clockWipe } from "@remotion/transitions/clock-wipe";
import { ThemeProvider } from "./theme/ThemeProvider";
import { SceneRoot } from "./scene/SceneRoot";
import { planTimings } from "./lib/duration";
import type { ResolvedTheme } from "./theme/types";

export interface StoryboardProps {
  fps: number;
  width: number;
  height: number;
  theme_id: string;
  theme: ResolvedTheme;
  audio_duration: number;
  scenes: any[];
  words: any[];
  credits: string[];
}

function presentation(kind: string, w: number, h: number): TransitionPresentation<any> {
  switch (kind) {
    case "paperSlide":     return slide();
    case "inkWipe":        return wipe();
    case "pageTurn":       return clockWipe({ width: w, height: h });
    case "maskGrow":       return clockWipe({ width: w, height: h });
    case "flashCut":       return fade();
    case "crossDissolve":  return fade();
    default:               return fade();
  }
}

export const SketchScene: React.FC<StoryboardProps> = (props) => {
  const { width, height, fps } = useVideoConfig();
  const theme = props.theme;
  const scenes = props.scenes ?? [];

  const resolveMs = (name: string | null | undefined, i: number) => {
    const t = theme.skin.transitions;
    if (name) {
      const spec = t.byBeatPair[name] ?? t.default;
      return spec.kind === "cut" ? 0 : spec.durationMs;
    }
    const from = scenes[i]?.beat, to = scenes[i + 1]?.beat;
    const pair = from && to ? t.byBeatPair[`${from}->${to}`] : undefined;
    const spec = pair ?? t.default;
    return spec.kind === "cut" ? 0 : spec.durationMs;
  };

  const { timings, totalFrames } = planTimings(
    scenes, fps, theme.skin.motion.drawFraction, resolveMs,
  );
  const totalDuration = totalFrames / fps;
  const credit = props.credits?.length ? props.credits[0] : null;

  const kindFor = (i: number): string => {
    const t = theme.skin.transitions;
    const name = scenes[i]?.transitionOut;
    if (name) return (t.byBeatPair[name] ?? t.default).kind;
    const from = scenes[i]?.beat, to = scenes[i + 1]?.beat;
    const pair = from && to ? t.byBeatPair[`${from}->${to}`] : undefined;
    return (pair ?? t.default).kind;
  };

  const anyTransition = timings.some((t) => t.transitionOutFrames > 0);

  return (
    <ThemeProvider theme={theme}>
      <AbsoluteFill style={{ backgroundColor: theme.skin.ground.base }}>
        {anyTransition ? (
          <TransitionSeries>
            {scenes.map((scene, i) => {
              const t = timings[i];
              const nodes = [
                <TransitionSeries.Sequence key={`s${i}`} durationInFrames={t.durFrames}>
                  <SceneRoot
                    scene={scene} index={i} words={props.words ?? []}
                    totalDuration={totalDuration} credit={credit}
                  />
                </TransitionSeries.Sequence>,
              ];
              if (t.transitionOutFrames > 0) {
                nodes.push(
                  <TransitionSeries.Transition
                    key={`t${i}`}
                    presentation={presentation(kindFor(i), width, height)}
                    timing={linearTiming({ durationInFrames: t.transitionOutFrames })}
                  />,
                );
              }
              return nodes;
            })}
          </TransitionSeries>
        ) : (
          scenes.map((scene, i) => (
            <Sequence key={i} from={timings[i].startFrame} durationInFrames={timings[i].durFrames}>
              <SceneRoot
                scene={scene} index={i} words={props.words ?? []}
                totalDuration={totalDuration} credit={credit}
              />
            </Sequence>
          ))
        )}
      </AbsoluteFill>
    </ThemeProvider>
  );
};
