"use client";

import { useEffect } from "react";
import { applyThemeClass } from "@/lib/theme";
import { useSettingsStore } from "@/stores/settings-store";

/**
 * Applies light/dark class on <html> from persisted settings.
 * Must live inside client tree (Providers).
 */
export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const theme = useSettingsStore((s) => s.theme);

  useEffect(() => {
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const sync = () => applyThemeClass(theme, mq.matches);
    sync();
    mq.addEventListener("change", sync);
    return () => mq.removeEventListener("change", sync);
  }, [theme]);

  return <>{children}</>;
}
