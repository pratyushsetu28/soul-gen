import React from "react";
import { Composition } from "remotion";
import { SketchScene, type StoryboardProps } from "./SketchScene";
import { planTimings } from "./lib/duration";
import fixture from "../../fixtures/storyboard.rich.json";
import storyFixture from "../../fixtures/story.little-cloud.json";
import { StoryVideo, type StoryProps } from "./story/StoryVideo";

const props = fixture as unknown as StoryboardProps;

function durationOf(p: StoryboardProps): number {
  const t = p.theme.skin.transitions;
  const { totalFrames } = planTimings(
    p.scenes, p.fps, p.theme.skin.motion.drawFraction,
    (name, i) => {
      if (name) return (t.byBeatPair[name] ?? t.default).kind === "cut" ? 0 : (t.byBeatPair[name] ?? t.default).durationMs;
      const from = p.scenes[i]?.beat, to = p.scenes[i + 1]?.beat;
      const pair = from && to ? t.byBeatPair[`${from}->${to}`] : undefined;
      const spec = pair ?? t.default;
      return spec.kind === "cut" ? 0 : spec.durationMs;
    },
  );
  return totalFrames;
}

const storyProps = storyFixture as unknown as StoryProps;

export const RemotionRoot: React.FC = () => (
  <>
    <Composition
      id="Story"
      component={StoryVideo as unknown as React.FC<Record<string, unknown>>}
      durationInFrames={Math.round(storyProps.audio_duration * storyProps.fps)}
      fps={storyProps.fps}
      width={storyProps.width}
      height={storyProps.height}
      defaultProps={storyProps as unknown as Record<string, unknown>}
      calculateMetadata={({ props }) => {
        const p = props as unknown as StoryProps;
        return {
          durationInFrames: Math.round(p.audio_duration * p.fps),
          fps: p.fps,
          width: p.width,
          height: p.height,
        };
      }}
    />
    <Composition
      id="SketchScene"
      component={SketchScene as unknown as React.FC<Record<string, unknown>>}
      durationInFrames={durationOf(props)}
      fps={props.fps}
      width={props.width}
      height={props.height}
      defaultProps={props as unknown as Record<string, unknown>}
      calculateMetadata={({ props: given }) => {
        const p = given as unknown as StoryboardProps;
        return {
          durationInFrames: durationOf(p),
          fps: p.fps,
          width: p.width,
          height: p.height,
        };
      }}
    />
  </>
);
