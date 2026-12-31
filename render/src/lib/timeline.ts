/**
 * Ink-length-weighted draw windows.
 *
 * The being-drawn effect is dash-offset animation over sequential windows --
 * NOT progressive path-appending. Each stroke's `d` is frozen at prepare time;
 * only its dash offset changes per frame, so ink appears to flow from
 * pen-start to pen-end.
 *
 * Windows are weighted by ink length so a long stroke takes proportionally
 * longer to draw than a short one -- that is what makes the pen read as a
 * physical hand rather than a metronome.
 */
import { getLength, getSubpaths } from "@remotion/paths";
import type { Stroke } from "./primitives";

export interface Window {
  start: number;
  end: number;
}

export interface PreparedStroke {
  /** one continuous subpath -- evolvePath's dash math is only correct per subpath */
  d: string;
  role: string;
  width: number;
  fill: boolean;
  group: number;
  length: number;
  win: Window;
}

/**
 * rough.js emits multiple disjoint subpaths per shape (its sketchy double
 * stroke). evolvePath assumes ONE continuous subpath: run it over a disjoint
 * path and the dash offset spans the gaps, so the "drawing" visibly jumps.
 * Splitting first is what keeps the pen continuous.
 */
export function prepareStrokes(
  strokes: Stroke[],
  sceneDur: number,
  drawFraction: number,
  dwellGap: number,
): PreparedStroke[] {
  const flat: Omit<PreparedStroke, "win">[] = [];
  for (const s of strokes) {
    if (s.fill) {
      flat.push({ ...s, d: s.d, fill: true, length: 0 });
      continue;
    }
    for (const sub of getSubpaths(s.d)) {
      let len = 0;
      try { len = getLength(sub); } catch { len = 0; }
      if (len <= 0) continue;
      flat.push({ d: sub, role: s.role, width: s.width, fill: false, group: s.group, length: len });
    }
  }

  const drawable = flat.filter((s) => !s.fill);
  const totalInk = drawable.reduce((a, s) => a + s.length, 0) || 1;
  // The final ~28% of a scene is a hold, so the completed drawing sits long
  // enough to actually be read.
  const drawSpan = sceneDur * drawFraction;
  const gaps = Math.max(0, drawable.length - 1) * dwellGap;
  const inkSpan = Math.max(0.001, drawSpan - gaps);

  let t = 0;
  return flat.map((s) => {
    if (s.fill) return { ...s, win: { start: 0, end: 0.001 } };
    const dur = (s.length / totalInk) * inkSpan;
    const win = { start: t, end: t + dur };
    t += dur + dwellGap;
    return { ...s, win };
  });
}

/** A label fades in over the latter part of its OWN sub-shape's window, so
 * words land as their box completes -- not after the whole scene draws. */
export function labelWindow(strokes: PreparedStroke[], group: number): Window {
  const own = strokes.filter((s) => s.group === group && !s.fill);
  if (!own.length) return { start: 0, end: 0.3 };
  const end = Math.max(...own.map((s) => s.win.end));
  const start = Math.min(...own.map((s) => s.win.start));
  return { start: start + (end - start) * 0.55, end };
}
