"use client";

import { useEffect, useRef, useState } from "react";
import { Check, ChevronDown, Eye, Sparkles, Brain } from "lucide-react";
import { cn } from "@/lib/utils";
import { DropdownPanel } from "@/components/ui/dropdown-panel";
import { apiFetch } from "@/lib/api-client";
import { useAuthStore } from "@/stores/auth-store";
import type { ModelInfo, ModelsResponse } from "@/types/model";

interface ModelPickerProps {
  value: string;
  onChange: (modelId: string) => void;
  disabled?: boolean;
}

export function ModelPicker({ value, onChange, disabled = false }: ModelPickerProps) {
  const token = useAuthStore((s) => s.accessToken);
  const [models, setModels] = useState<ModelInfo[]>([]);
  const [open, setOpen] = useState(false);
  const triggerRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!token) return;
    let alive = true;
    apiFetch<ModelsResponse>("/api/v1/models", {}, token)
      .then((res) => {
        if (alive) setModels(res.models);
      })
      .catch(() => {
        if (alive) setModels([]);
      });
    return () => {
      alive = false;
    };
  }, [token]);

  const current = models.find((m) => m.id === value);

  return (
    <div className="relative shrink-0">
      <button
        ref={triggerRef}
        type="button"
        onClick={() => !disabled && setOpen((v) => !v)}
        disabled={disabled}
        className={cn(
          "flex items-center gap-1.5 rounded-md border bg-background px-2.5 py-1.5 text-sm font-medium hover:bg-accent",
          disabled && "cursor-not-allowed opacity-60",
        )}
        data-testid="model-picker-trigger"
      >
        {current?.supports_reasoning ? (
          <Brain className="h-3.5 w-3.5 text-purple-500" />
        ) : (
          <Sparkles className="h-3.5 w-3.5 text-blue-500" />
        )}
        <span className="max-w-[140px] truncate sm:max-w-[200px]">{current?.label ?? value}</span>
        <ChevronDown className="h-3.5 w-3.5 opacity-60" />
      </button>
      <DropdownPanel
        open={open}
        onClose={() => setOpen(false)}
        anchorRef={triggerRef}
        width={320}
        testId="model-picker-menu"
      >
        <ul className="max-h-[min(400px,60vh)] overflow-y-auto p-1">
          {models.length === 0 && (
            <li className="px-3 py-2 text-xs text-muted-foreground">没有可用模型</li>
          )}
          {models.map((m) => {
            const active = m.id === value;
            const picksDisabled = !m.available;
            return (
              <li key={m.id}>
                <button
                  type="button"
                  onClick={() => {
                    if (picksDisabled) return;
                    onChange(m.id);
                    setOpen(false);
                  }}
                  disabled={picksDisabled}
                  className={cn(
                    "flex w-full items-start gap-2 rounded-md px-3 py-2 text-left text-sm hover:bg-accent",
                    picksDisabled && "cursor-not-allowed opacity-60 hover:bg-transparent",
                  )}
                  data-testid={`model-option-${m.id}`}
                >
                  <div className="mt-0.5 shrink-0">
                    {m.supports_reasoning ? (
                      <Brain className="h-4 w-4 text-purple-500" />
                    ) : m.supports_vision ? (
                      <Eye className="h-4 w-4 text-sky-500" />
                    ) : (
                      <Sparkles className="h-4 w-4 text-blue-500" />
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="truncate font-medium">{m.label}</span>
                      {m.mock && (
                        <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-medium text-amber-700">
                          Mock
                        </span>
                      )}
                      {m.supports_reasoning && (
                        <span className="rounded bg-purple-100 px-1.5 py-0.5 text-[10px] font-medium text-purple-700">
                          思考
                        </span>
                      )}
                      {m.supports_vision && (
                        <span className="rounded bg-sky-100 px-1.5 py-0.5 text-[10px] font-medium text-sky-700">
                          Vision
                        </span>
                      )}
                    </div>
                    <p className="mt-0.5 truncate text-xs text-muted-foreground">{m.description}</p>
                  </div>
                  {active && <Check className="mt-1 h-4 w-4 shrink-0 text-foreground" />}
                </button>
              </li>
            );
          })}
        </ul>
      </DropdownPanel>
    </div>
  );
}
