import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { ThemeMode } from "@/lib/theme";

interface SettingsState {
  /** Master toggle — hide reasoning blocks entirely when false */
  showReasoning: boolean;
  /** When reasoning is shown, start expanded vs collapsed */
  reasoningExpandedByDefault: boolean;
  /** Preferred model for new conversations; null = backend default */
  defaultModel: string | null;
  theme: ThemeMode;
  setShowReasoning: (value: boolean) => void;
  setReasoningExpandedByDefault: (value: boolean) => void;
  setDefaultModel: (modelId: string | null) => void;
  setTheme: (theme: ThemeMode) => void;
}

export const useSettingsStore = create<SettingsState>()(
  persist(
    (set) => ({
      showReasoning: true,
      reasoningExpandedByDefault: true,
      defaultModel: null,
      theme: "system",
      setShowReasoning: (value) => set({ showReasoning: value }),
      setReasoningExpandedByDefault: (value) =>
        set({ reasoningExpandedByDefault: value }),
      setDefaultModel: (modelId) => set({ defaultModel: modelId }),
      setTheme: (theme) => set({ theme }),
    }),
    { name: "chatgpt-clone-settings" },
  ),
);
