import React, { createContext, useContext } from "react";
import type { ColorRole, ResolvedTheme, RoleTokens } from "./types";
import { roleTokens } from "./resolve";

const ThemeCtx = createContext<ResolvedTheme | null>(null);

export const ThemeProvider: React.FC<{
  theme: ResolvedTheme;
  children: React.ReactNode;
}> = ({ theme, children }) => (
  <ThemeCtx.Provider value={theme}>{children}</ThemeCtx.Provider>
);

export function useTheme(): ResolvedTheme {
  const t = useContext(ThemeCtx);
  if (!t) throw new Error("useTheme must be used inside <ThemeProvider>");
  return t;
}

export function useRole(role: ColorRole | undefined): RoleTokens {
  return roleTokens(useTheme(), role);
}
