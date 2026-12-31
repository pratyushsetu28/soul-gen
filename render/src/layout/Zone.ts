/** Named regions of the 1080x1920 reel canvas. */
export interface Rect { x: number; y: number; w: number; h: number }

export const W = 1080;
export const H = 1920;

/** Pre-fit authoring coordinates. These do NOT place final pixels -- fit.ts
 * rescales into the zone. */
export const SAFE: Rect = { x: 64, y: 120, w: 952, h: 1680 };

/** Reserved so ink and labels can never scale down behind the running caption.
 * caption bottom 120 + fontSize 34*1.2 + padding. */
export const CAPTION_BAND = 173;

/** Vertical bands reserved by a template's own chrome. Ink zones are shrunk
 * by these so a headline can never be drawn over the diagram. */
export const HEADLINE_BAND = 210;

export const ZONES: Record<string, Rect> = {
  safe:       SAFE,
  fullBleed:  { x: 0, y: 0, w: W, h: H },
  hero:       { x: 64, y: 330, w: 952, h: 1060 },
  thirdUpper: { x: 64, y: 260, w: 952, h: 560 },
  thirdLower: { x: 64, y: 1080, w: 952, h: 520 },
  leftHalf:   { x: 48, y: 300, w: 480, h: 1000 },
  rightHalf:  { x: 552, y: 300, w: 480, h: 1000 },
};

// v1 capped at 2.2, tuned for diagrams authored at near-frame size. A data
// explainer authors a bar chart in a few hundred units and needs it to fill a
// 1080x1920 frame, so the cap has to allow real enlargement -- otherwise the
// chart sits small in a sea of paper regardless of its zone.
export const FIT_MAX_SCALE = 4.0;

export function zoneRect(name: string): Rect {
  return ZONES[name] ?? SAFE;
}

/** Shrink a zone from the top to clear a template's headline. */
export function withHeadline(r: Rect, reserve: number): Rect {
  return { x: r.x, y: r.y + reserve, w: r.w, h: Math.max(120, r.h - reserve) };
}
