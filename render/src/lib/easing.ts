import { Easing } from "remotion";

/** Theme easing curves. `outSketch` is the default: a hand slows as it
 * finishes a stroke, it does not stop abruptly. */
export function themeEasing(kind: string) {
  switch (kind) {
    case "linear":      return Easing.linear;
    case "snap":        return Easing.bezier(0.2, 0.9, 0.1, 1);
    case "springLoose": return Easing.bezier(0.34, 1.4, 0.64, 1);
    case "outSketch":
    default:            return Easing.bezier(0.22, 0.75, 0.25, 1);
  }
}
