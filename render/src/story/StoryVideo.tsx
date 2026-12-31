import React from "react";
import { AbsoluteFill, Audio, Sequence, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { ThemeProvider } from "../theme/ThemeProvider";
import { StoryScene, type InkMark, type StoryLayer } from "./StoryScene";
import { DiagramLayer } from "../layers/DiagramLayer";
import { TypographyLayer } from "../layers/TypographyLayer";
import { CaptionBand } from "../layers/CaptionBand";
import { ChromeLayer } from "../layers/ChromeLayer";
import { StoryTitle } from "./StoryTitle";
import type { ResolvedTheme } from "../theme/types";

export interface StoryShot {
  start: number;
  end: number;
  caption: string;
  headline?: string | null;
  layers: StoryLayer[];
  ink?: InkMark[];
  cameraPush?: number;
  /** diagram primitives: counters, bars, dot quantities, timelines */
  elements?: any[];
}

export interface StoryProps {
  fps: number;
  width: number;
  height: number;
  theme: ResolvedTheme;
  audio_duration: number;
  audio?: string | null;
  scenes: StoryShot[];
  words: Array<{ word: string; start: number; end: number }>;
}

export const StoryVideo: React.FC<StoryProps> = (props) => {
  const { fps } = useVideoConfig();
  const scenes = props.scenes ?? [];
  const total = props.audio_duration;

  return (
    <ThemeProvider theme={props.theme}>
      <AbsoluteFill style={{ backgroundColor: props.theme.skin.ground.base }}>
        {props.audio ? <Audio src={staticFile(props.audio)} /> : null}

        {scenes.map((s, i) => {
          const from = Math.round(s.start * fps);
          const dur = Math.max(1, Math.round((s.end - s.start) * fps));
          return (
            <Sequence key={i} from={from} durationInFrames={dur}>
              <StoryScene
                layers={s.layers}
                ink={s.ink ?? []}
                dur={s.end - s.start}
                cameraPush={s.cameraPush ?? 0}
                index={i}
              />
              {s.elements?.length ? (
                <>
                  <DiagramLayer
                    elements={s.elements}
                    sceneStart={0}
                    sceneDur={s.end - s.start}
                    sceneIndex={i}
                    zone="safe"
                    headlineReserve={s.headline ? 200 : 0}
                  />
                  <TypographyLayer
                    elements={s.elements}
                    sceneStart={0}
                    sceneDur={s.end - s.start}
                  />
                </>
              ) : null}
              {s.headline ? <StoryTitle text={s.headline} /> : null}
            </Sequence>
          );
        })}

        {/* Caption and chrome sit outside every scene so they never move with
            the camera and never get clipped by a scene's overflow. */}
        <CaptionRunner words={props.words} scenes={scenes} />
        <ChromeLayer
          progress={0}
          beats={[]}
          activeBeat={null}
          credit={null}
          showProgress={false}
        />
      </AbsoluteFill>
    </ThemeProvider>
  );
};

/** Captions run on the GLOBAL timeline, never inside a per-scene Sequence:
 * a Sequence resets frame to 0, and CaptionBand reads absolute time to match
 * the narration. Nesting it would restart every caption at each cut. */
const CaptionRunner: React.FC<{
  words: StoryProps["words"];
  scenes: StoryShot[];
}> = ({ words, scenes }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const cur = scenes.find((s) => t >= s.start && t < s.end) ?? scenes[scenes.length - 1];
  if (!cur) return null;
  return (
    <CaptionBand
      words={words}
      caption={cur.caption}
      sceneStart={cur.start}
      sceneEnd={cur.end}
    />
  );
};
