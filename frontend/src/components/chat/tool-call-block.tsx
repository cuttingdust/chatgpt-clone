"use client";

import { ChevronDown, ChevronRight, Wrench } from "lucide-react";
import { useState } from "react";
import { cn } from "@/lib/utils";
import { TOOL_LABELS, type ToolCallStep } from "@/types/tool";

function toolLabel(name: string): string {
  return TOOL_LABELS[name] ?? name;
}

function formatArgs(args: Record<string, unknown>): string {
  const expr = args.expression;
  if (typeof expr === "string") return expr;
  return JSON.stringify(args);
}

export function ToolCallBlock({ steps }: { steps: ToolCallStep[] }) {
  const [open, setOpen] = useState(true);
  if (steps.length === 0) return null;

  return (
    <div
      className="mb-2 rounded-lg border border-border/80 bg-background/60 text-xs"
      data-testid="tool-call-block"
    >
      <button
        type="button"
        className="flex w-full items-center gap-2 px-3 py-2 text-left font-medium text-muted-foreground hover:bg-muted/40"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
      >
        {open ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
        <Wrench className="h-3.5 w-3.5" />
        工具调用 ({steps.length})
      </button>
      {open && (
        <ol className="space-y-2 border-t px-3 py-2">
          {steps.map((step) => (
            <li key={step.id} className="rounded-md bg-muted/30 px-2 py-1.5" data-testid={`tool-step-${step.id}`}>
              <div className="flex items-center gap-2">
                <span className="font-medium text-foreground">{toolLabel(step.name)}</span>
                <span
                  className={cn(
                    "rounded px-1.5 py-0.5 text-[10px]",
                    step.phase === "start" && "bg-blue-100 text-blue-800",
                    step.phase === "result" && !step.error && "bg-emerald-100 text-emerald-800",
                    step.error && "bg-red-100 text-red-800",
                  )}
                >
                  {step.phase === "start" ? "执行中" : step.error ? "失败" : "完成"}
                </span>
              </div>
              <p className="mt-1 font-mono text-[11px] text-muted-foreground">
                {formatArgs(step.arguments)}
              </p>
              {step.result != null && (
                <p className="mt-1 text-foreground">→ {step.result}</p>
              )}
              {step.error && <p className="mt-1 text-red-600">{step.error}</p>}
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
