"use client";

import { useState } from "react";
import Link from "next/link";
import { ExternalLink } from "lucide-react";
import { cn } from "@/lib/utils";
import type { Citation } from "@/types/chat";

interface CitationBadgesProps {
  citations: Citation[];
}

export function CitationBadges({ citations }: CitationBadgesProps) {
  const [activeIndex, setActiveIndex] = useState<number | null>(null);

  if (!citations.length) return null;

  const active = citations.find((c) => c.index === activeIndex) ?? null;

  return (
    <div className="mt-3 border-t border-border/50 pt-2" data-testid="citation-badges">
      <p className="mb-1.5 text-[11px] font-medium uppercase tracking-wide text-muted-foreground">
        引用来源
      </p>
      <div className="flex flex-wrap gap-1.5">
        {citations.map((c) => {
          const selected = activeIndex === c.index;
          return (
            <button
              key={`${c.chunk_id}-${c.index}`}
              type="button"
              onClick={() => setActiveIndex(selected ? null : c.index)}
              className={cn(
                "inline-flex h-6 min-w-[1.75rem] items-center justify-center rounded-md border px-1.5 text-xs font-medium transition-colors",
                selected
                  ? "border-emerald-500 bg-emerald-50 text-emerald-800"
                  : "border-border bg-background text-muted-foreground hover:bg-accent hover:text-foreground",
              )}
              title={c.document_filename ?? `引用 ${c.index}`}
              data-testid={`citation-badge-${c.index}`}
            >
              [{c.index}]
            </button>
          );
        })}
      </div>
      {active && (
        <div
          className="mt-2 rounded-lg border border-emerald-200/80 bg-emerald-50/50 px-3 py-2 text-xs"
          data-testid="citation-detail"
        >
          <div className="mb-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-muted-foreground">
            <span className="font-medium text-foreground">
              {active.document_filename ?? "文档片段"}
            </span>
            {active.page != null && <span>第 {active.page} 页</span>}
            <Link
              href={`/knowledge/${active.knowledge_base_id}`}
              className="inline-flex items-center gap-0.5 text-emerald-700 hover:underline"
            >
              查看知识库
              <ExternalLink className="h-3 w-3" />
            </Link>
          </div>
          <p className="whitespace-pre-wrap leading-relaxed text-foreground/90">{active.snippet}</p>
        </div>
      )}
    </div>
  );
}
