/**
 * TS mirror of the Pydantic ThemeSkin in src/soul_gen/theme.py.
 *
 * These two definitions must agree field-for-field. They are deliberately NOT
 * generated from each other -- the Python/Node boundary is a subprocess with a
 * JSON wire format, and neither side imports the other. A contract test asserts
 * the agreement instead.
 */

export const ROLE_NAMES = [
  "neutral", "subject", "villain", "hero", "emphasis", "quantity",
  "contrastA", "contrastB", "muted", "accent", "surface", "warning",
] as const;
export type ColorRole = (typeof ROLE_NAMES)[number];

export type TransitionKind =
  | "cut" | "inkWipe" | "paperSlide" | "maskGrow"
  | "crossDissolve" | "pageTurn" | "flashCut";

export interface Ground {
  base: string;
  texture: "paper" | "toothed" | "graph" | "dark_slate" | "none";
  textureOpacity: number;
  vignette: number;
  grainSeed: number;
}

export interface Palette {
  fillAlpha: number;
  cvdSafeBy: "hue" | "texture" | "both";
  roles: Record<ColorRole, string>;
}

export interface Ink {
  color: string;
  widthScale: number;
  roughness: number;
  bowing: number;
  jitterSeed: number;
  pressureVariance: number;
}

export interface FontSpec {
  family: string;
  weight: number;
  letterSpacing: number;
  sizeScale: number;
}

export interface CaptionStyle {
  backing: "plate" | "marker" | "none";
  activeRole: ColorRole;
  spokenOpacity: number;
  upcomingOpacity: number;
  maxLines: number;
  fontSize: number;
}

export interface Typography {
  display: FontSpec;
  body: FontSpec;
  mono: FontSpec;
  captionStyle: CaptionStyle;
}

export interface MotionProfile {
  drawFraction: number;
  dwellGap: number;
  easing: "linear" | "outSketch" | "springLoose" | "snap";
  penNib: boolean;
  cameraIntensity: number;
  parallaxDepth: number;
}

export interface TransitionSpec {
  kind: TransitionKind;
  durationMs: number;
  direction?: "left" | "right" | "up" | "down";
}

export interface TransitionSet {
  default: TransitionSpec;
  allowed: TransitionKind[];
  byBeatPair: Record<string, TransitionSpec>;
}

export interface AssetPolicy {
  providers: Array<"local" | "openverse" | "wikimedia" | "generated">;
  allowed_licenses: string[];
  allow_generated_photo: boolean;
  photo_treatment: "duotone" | "halftone" | "mono" | "full" | "torn_paper";
  photo_frame: "none" | "drawn" | "torn" | "polaroid" | "tape";
  illustration_style_prompt: string;
  max_photos_per_video: number;
  max_photo_fraction: number;
  showCredit: boolean;
}

export interface ThemeSkin {
  ground: Ground;
  palette: Palette;
  ink: Ink;
  type: Typography;
  motion: MotionProfile;
  transitions: TransitionSet;
  assets: AssetPolicy;
}

/** Each role resolves to a triple, not one hex. */
export interface RoleTokens {
  ink: string;
  fill: string;
  label: string;
}

export interface ResolvedTheme {
  version: number;
  id: string;
  skin: ThemeSkin;
  roles: Record<ColorRole, RoleTokens>;
}
