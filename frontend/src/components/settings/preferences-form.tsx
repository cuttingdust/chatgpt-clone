"use client";

import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api-client";
import type { ThemeMode } from "@/lib/theme";
import { useAuthStore } from "@/stores/auth-store";
import { useSettingsStore } from "@/stores/settings-store";
import type { ModelInfo, ModelsResponse } from "@/types/model";

function ToggleRow({
  label,
  description,
  checked,
  onChange,
  testId,
}: {
  label: string;
  description?: string;
  checked: boolean;
  onChange: (v: boolean) => void;
  testId?: string;
}) {
  return (
    <label className="flex cursor-pointer items-start justify-between gap-4 py-3">
      <span>
        <span className="block text-sm font-medium">{label}</span>
        {description && (
          <span className="mt-0.5 block text-xs text-muted-foreground">
            {description}
          </span>
        )}
      </span>
      <input
        type="checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        className="mt-1 h-4 w-4 shrink-0 rounded border-input accent-primary"
        data-testid={testId}
      />
    </label>
  );
}

const THEME_OPTIONS: { value: ThemeMode; label: string }[] = [
  { value: "light", label: "浅色" },
  { value: "dark", label: "深色" },
  { value: "system", label: "跟随系统" },
];

export function PreferencesForm() {
  const token = useAuthStore((s) => s.accessToken);
  const showReasoning = useSettingsStore((s) => s.showReasoning);
  const reasoningExpandedByDefault = useSettingsStore(
    (s) => s.reasoningExpandedByDefault,
  );
  const defaultModel = useSettingsStore((s) => s.defaultModel);
  const theme = useSettingsStore((s) => s.theme);
  const setShowReasoning = useSettingsStore((s) => s.setShowReasoning);
  const setReasoningExpandedByDefault = useSettingsStore(
    (s) => s.setReasoningExpandedByDefault,
  );
  const setDefaultModel = useSettingsStore((s) => s.setDefaultModel);
  const setTheme = useSettingsStore((s) => s.setTheme);

  const [models, setModels] = useState<ModelInfo[]>([]);
  const [apiDefault, setApiDefault] = useState<string>("");

  useEffect(() => {
    if (!token) return;
    let alive = true;
    apiFetch<ModelsResponse>("/api/v1/models", {}, token)
      .then((res) => {
        if (!alive) return;
        setModels(res.models.filter((m) => m.available));
        setApiDefault(res.default);
      })
      .catch(() => {
        if (alive) setModels([]);
      });
    return () => {
      alive = false;
    };
  }, [token]);

  return (
    <div className="divide-y">
      <div className="py-1">
        <label className="block py-3 text-sm font-medium" htmlFor="default-model">
          默认模型
        </label>
        <p className="mb-2 text-xs text-muted-foreground">
          新建对话时使用此模型。当前后端默认：
          {apiDefault ? ` ${apiDefault.split("/").pop()}` : " —"}
        </p>
        <select
          id="default-model"
          value={defaultModel ?? ""}
          onChange={(e) =>
            setDefaultModel(e.target.value === "" ? null : e.target.value)
          }
          className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
          data-testid="settings-default-model"
        >
          <option value="">跟随系统默认</option>
          {models.map((m) => (
            <option key={m.id} value={m.id}>
              {m.label}
              {m.mock ? " (Mock)" : ""}
            </option>
          ))}
        </select>
      </div>

      <ToggleRow
        label="显示思考过程"
        description="关闭后 assistant 消息不再展示 reasoning 区块"
        checked={showReasoning}
        onChange={setShowReasoning}
        testId="settings-show-reasoning"
      />

      <ToggleRow
        label="默认展开思考过程"
        description="开启后，思考区块初始为展开状态（流式时始终展开）"
        checked={reasoningExpandedByDefault}
        onChange={setReasoningExpandedByDefault}
        testId="settings-reasoning-expanded"
      />

      <div className="py-3">
        <p className="mb-2 text-sm font-medium">主题</p>
        <div
          className="inline-flex rounded-lg border p-0.5"
          role="radiogroup"
          aria-label="主题"
          data-testid="settings-theme"
        >
          {THEME_OPTIONS.map((opt) => (
            <button
              key={opt.value}
              type="button"
              role="radio"
              aria-checked={theme === opt.value}
              onClick={() => setTheme(opt.value)}
              className={`rounded-md px-3 py-1.5 text-sm transition ${
                theme === opt.value
                  ? "bg-primary text-primary-foreground shadow-sm"
                  : "text-muted-foreground hover:text-foreground"
              }`}
              data-testid={`settings-theme-${opt.value}`}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
