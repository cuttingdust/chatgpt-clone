"use client";

import { useEffect, useRef, useState } from "react";
import { BookOpen, Check, ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";
import { DropdownPanel } from "@/components/ui/dropdown-panel";
import { listKnowledgeBases } from "@/lib/knowledge";
import { useAuthStore } from "@/stores/auth-store";
import type { KnowledgeBase } from "@/types/knowledge";

interface KbPickerProps {
  value: string | null | undefined;
  onChange: (kbId: string | null) => void;
  disabled?: boolean;
}

export function KbPicker({ value, onChange, disabled = false }: KbPickerProps) {
  const token = useAuthStore((s) => s.accessToken);
  const [kbs, setKbs] = useState<KnowledgeBase[]>([]);
  const [open, setOpen] = useState(false);
  const triggerRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!token) return;
    let alive = true;
    listKnowledgeBases(token)
      .then((rows) => {
        if (alive) setKbs(rows);
      })
      .catch(() => {
        if (alive) setKbs([]);
      });
    return () => {
      alive = false;
    };
  }, [token]);

  const current = value ? kbs.find((kb) => kb.id === value) : null;
  const label = current?.name ?? "无知识库";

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
        data-testid="kb-picker-trigger"
      >
        <BookOpen className="h-3.5 w-3.5 text-emerald-600" />
        <span className="max-w-[120px] truncate sm:max-w-[160px]">{label}</span>
        <ChevronDown className="h-3.5 w-3.5 opacity-60" />
      </button>
      <DropdownPanel
        open={open}
        onClose={() => setOpen(false)}
        anchorRef={triggerRef}
        width={288}
        testId="kb-picker-menu"
      >
        <ul className="max-h-[min(320px,60vh)] overflow-y-auto p-1">
          <li>
            <button
              type="button"
              onClick={() => {
                onChange(null);
                setOpen(false);
              }}
              className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-left text-sm hover:bg-accent"
              data-testid="kb-option-none"
            >
              <span className="flex-1 text-muted-foreground">无知识库</span>
              {!value && <Check className="h-4 w-4 shrink-0" />}
            </button>
          </li>
          {kbs.length === 0 && (
            <li className="px-3 py-2 text-xs text-muted-foreground">暂无知识库</li>
          )}
          {kbs.map((kb) => {
            const active = kb.id === value;
            const empty = kb.chunk_count === 0;
            return (
              <li key={kb.id}>
                <button
                  type="button"
                  onClick={() => {
                    onChange(kb.id);
                    setOpen(false);
                  }}
                  className="flex w-full items-start gap-2 rounded-md px-3 py-2 text-left text-sm hover:bg-accent"
                  data-testid={`kb-option-${kb.id}`}
                >
                  <BookOpen className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="truncate font-medium">{kb.name}</span>
                      {empty && (
                        <span className="rounded bg-muted px-1.5 py-0.5 text-[10px] text-muted-foreground">
                          空
                        </span>
                      )}
                    </div>
                    <p className="mt-0.5 truncate text-xs text-muted-foreground">
                      {kb.document_count} 文档 · {kb.chunk_count} 切片
                    </p>
                  </div>
                  {active && <Check className="mt-1 h-4 w-4 shrink-0" />}
                </button>
              </li>
            );
          })}
        </ul>
      </DropdownPanel>
    </div>
  );
}
