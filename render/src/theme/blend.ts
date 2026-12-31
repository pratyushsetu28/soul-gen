/**
 * Ink blend mode depends on the ground.
 *
 * `multiply` is what makes colored ink sit *in* the paper -- the texture shows
 * through the stroke, so it reads as ink rather than flat vector clip-art. But
 * multiply can only ever darken: on a dark ground, light ink multiplied against
 * near-black becomes invisible. Dark themes need `screen`, the dual operation.
 */
export function inkBlendMode(groundHex: string): "multiply" | "screen" {
  const n = parseInt(groundHex.slice(1, 7), 16);
  const r = (n >> 16) / 255, g = ((n >> 8) & 255) / 255, b = (n & 255) / 255;
  // Rec. 709 relative luminance
  const lum = 0.2126 * r + 0.7152 * g + 0.0722 * b;
  return lum > 0.45 ? "multiply" : "screen";
}
