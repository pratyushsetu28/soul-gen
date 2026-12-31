import { CAPTION_BAND, FIT_MAX_SCALE, H, W, zoneRect, withHeadline } from "./Zone";

export interface BBox { minX: number; minY: number; maxX: number; maxY: number }

/**
 * Per-zone fit.
 *
 * v1 fitted the whole scene into SAFE minus CAPTION_BAND. That is correct for
 * "one diagram alone on paper" and wrong the moment a scene has a background
 * photo AND foreground ink: fitting them jointly either shrinks the ink or
 * crops the photo. So fit now runs per zone, and `safe` is bit-for-bit the old
 * behavior -- the change is additive and regression-testable.
 *
 * The caption-band reservation stays absolute for anything carrying a label.
 */
export function fitTransform(
  bbox: BBox,
  zone: string,
  opts: { reserveCaption?: boolean; headlineReserve?: number } = {},
): string {
  const r0 = zoneRect(zone);
  const r = opts.headlineReserve ? withHeadline(r0, opts.headlineReserve) : r0;
  const reserve = opts.reserveCaption ?? zone !== "fullBleed";
  const availH = r.h - (reserve ? Math.max(0, r.y + r.h - (H - CAPTION_BAND)) : 0);

  const bw = Math.max(1, bbox.maxX - bbox.minX);
  const bh = Math.max(1, bbox.maxY - bbox.minY);
  const scale = Math.min(FIT_MAX_SCALE, Math.min(r.w / bw, availH / bh));

  const cx = (bbox.minX + bbox.maxX) / 2;
  const cy = (bbox.minY + bbox.maxY) / 2;
  const tx = r.x + r.w / 2 - cx * scale;
  const ty = r.y + availH / 2 - cy * scale;
  return `translate(${tx} ${ty}) scale(${scale})`;
}

export function unionBBox(boxes: BBox[]): BBox {
  if (!boxes.length) return { minX: 0, minY: 0, maxX: W, maxY: H };
  return {
    minX: Math.min(...boxes.map((b) => b.minX)),
    minY: Math.min(...boxes.map((b) => b.minY)),
    maxX: Math.max(...boxes.map((b) => b.maxX)),
    maxY: Math.max(...boxes.map((b) => b.maxY)),
  };
}
