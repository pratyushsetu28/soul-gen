/**
 * Transition-aware timing.
 *
 * CRITICAL: TransitionSeries SHORTENS a composition -- total frames =
 * sum(scenes) - sum(transitions), because both scenes render during the
 * overlap. Set the composition duration from the naive scene sum and every
 * transition desyncs the audio by its own length, cumulatively.
 *
 * So: transitions are allowed to eat only into the OUTGOING scene's hold tail
 * (the final ~28% of a scene, which is dwell time, not drawing), and the
 * composition duration is computed with the subtraction applied.
 */
export interface SceneTiming {
  startFrame: number;
  durFrames: number;
  transitionOutFrames: number;
}

export function planTimings(
  scenes: Array<{ start: number; end: number; transitionOut?: string | null }>,
  fps: number,
  drawFraction: number,
  resolveMs: (name: string | null | undefined, i: number) => number,
): { timings: SceneTiming[]; totalFrames: number } {
  const timings: SceneTiming[] = [];

  for (let i = 0; i < scenes.length; i++) {
    const s = scenes[i];
    const durFrames = Math.max(1, Math.round((s.end - s.start) * fps));
    const isLast = i === scenes.length - 1;

    let tf = 0;
    if (!isLast) {
      const ms = resolveMs(s.transitionOut, i);
      // The hold tail is the part of a scene where nothing is being drawn.
      // A transition may consume at most half of it, so it never clips ink.
      const holdFrames = durFrames * (1 - drawFraction);
      tf = Math.min(Math.round((ms / 1000) * fps), Math.floor(holdFrames * 0.5));
      tf = Math.max(0, tf);
    }
    timings.push({ startFrame: 0, durFrames, transitionOutFrames: tf });
  }

  // Sequential starts with the overlap subtracted.
  let acc = 0;
  for (const t of timings) {
    t.startFrame = acc;
    acc += t.durFrames - t.transitionOutFrames;
  }
  const last = timings.at(-1);
  const totalFrames = last ? last.startFrame + last.durFrames : 1;
  return { timings, totalFrames };
}
