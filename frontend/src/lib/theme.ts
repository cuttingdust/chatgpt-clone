export type ThemeMode = "light" | "dark" | "system";

export function resolveDark(theme: ThemeMode, prefersDark: boolean): boolean {
  if (theme === "dark") return true;
  if (theme === "light") return false;
  return prefersDark;
}

export function applyThemeClass(theme: ThemeMode, prefersDark: boolean): void {
  if (typeof document === "undefined") return;
  document.documentElement.classList.toggle(
    "dark",
    resolveDark(theme, prefersDark),
  );
}
