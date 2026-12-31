import type { ColorRole, ResolvedTheme, RoleTokens } from "./types";

/**
 * Role -> {ink, fill, label}. The map arrives on the wire already resolved by
 * Python (which owns the APCA/dE gates), so this is a lookup with a safe
 * fallback rather than a second implementation of the color math.
 */
export function roleTokens(theme: ResolvedTheme, role: ColorRole | undefined): RoleTokens {
  const r = role ?? "neutral";
  return (
    theme.roles[r] ?? {
      ink: theme.skin.ink.color,
      fill: theme.skin.ink.color + "1F",
      label: theme.skin.ink.color,
    }
  );
}

/**
 * An arrow's color follows from its existing `style` enum when the director
 * says nothing: a crossed arrow is a retired path (villain), a dashed one is a
 * residual (muted). Richness for free, with zero extra burden on the LLM.
 */
export function arrowRoleDefault(style: string, explicit?: ColorRole): ColorRole {
  if (explicit && explicit !== "neutral") return explicit;
  if (style === "crossed") return "villain";
  if (style === "dashed") return "muted";
  return "neutral";
}

/** Ground tint per scene mood -- emotional color without touching elements. */
export function moodTint(mood: string): { overlay: string; vignetteBoost: number } {
  switch (mood) {
    case "tense":      return { overlay: "#B3261E10", vignetteBoost: 0.18 };
    case "revelation": return { overlay: "#FFC85714", vignetteBoost: -0.06 };
    case "payoff":     return { overlay: "#1F8E5B10", vignetteBoost: -0.04 };
    case "calm":       return { overlay: "#1F4B8E08", vignetteBoost: 0.04 };
    default:           return { overlay: "transparent", vignetteBoost: 0 };
  }
}
