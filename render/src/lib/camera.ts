import { interpolate } from "remotion";
import { W, H } from "../layout/Zone";
import { zoneRect } from "../layout/Zone";

export interface CameraSpec {
  kind: "none" | "pushIn" | "pullOut" | "panTo" | "whipTo";
  target?: string | null;
  amount: number;
}

/**
 * Slow continuous motion is the retention device -- not zoom stunts. A push-in
 * runs 1.00 -> 1.08 across a whole scene. `intensity` is the theme's single
 * dial: 0 disables all camera motion (accessibility).
 */
export function cameraTransform(
  spec: CameraSpec,
  progress: number,
  intensity: number,
): string {
  if (spec.kind === "none" || intensity <= 0) return "";
  const a = spec.amount * intensity;

  switch (spec.kind) {
    case "pushIn": {
      const s = interpolate(progress, [0, 1], [1, 1 + 0.1 * a]);
      return `translate(${(W / 2) * (1 - s)} ${(H / 2) * (1 - s)}) scale(${s})`;
    }
    case "pullOut": {
      const s = interpolate(progress, [0, 1], [1 + 0.1 * a, 1]);
      return `translate(${(W / 2) * (1 - s)} ${(H / 2) * (1 - s)}) scale(${s})`;
    }
    case "panTo":
    case "whipTo": {
      const r = zoneRect(spec.target ?? "safe");
      const dx = (W / 2 - (r.x + r.w / 2)) * a;
      const dy = (H / 2 - (r.y + r.h / 2)) * a;
      const ease = spec.kind === "whipTo" ? Math.pow(progress, 0.35) : progress;
      return `translate(${dx * ease} ${dy * ease})`;
    }
    default:
      return "";
  }
}
