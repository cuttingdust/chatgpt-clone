"use client";

import { cn } from "@/lib/utils";
import { formatTokens } from "@/lib/admin-usage";
import { quotaUsagePercent, quotaUsageTone } from "@/lib/quota-messages";
import type { QuotaStatus } from "@/types/quota";

export function ChatQuotaBanner({ quota }: { quota: QuotaStatus }) {
  if (quota.exempt) return null;

  const hasDaily = quota.daily_token_limit != null && quota.daily_token_limit > 0;
  const percent = hasDaily
    ? quotaUsagePercent(quota.daily_tokens_used, quota.daily_token_limit)
    : null;
  const tone = quotaUsageTone(percent);

  if (!hasDaily && !quota.rate_limit_per_minute) return null;

  return (
    <div
      className={cn(
        "border-b px-4 py-2 text-xs",
        tone === "danger" && "border-red-200 bg-red-50 text-red-800",
        tone === "warn" && "border-amber-200 bg-amber-50 text-amber-900",
        tone === "normal" && "border-border bg-muted/40 text-muted-foreground",
      )}
      data-testid="chat-quota-banner"
    >
      <div className="mx-auto flex max-w-3xl flex-wrap items-center gap-x-3 gap-y-1">
        {quota.plan_name && (
          <span className="font-medium text-foreground">{quota.plan_name}</span>
        )}
        {hasDaily && (
          <>
            <span>
              今日 Token {formatTokens(quota.daily_tokens_used)} /{" "}
              {formatTokens(quota.daily_token_limit!)}
              {quota.daily_tokens_remaining != null && (
                <>（剩余 {formatTokens(quota.daily_tokens_remaining)}）</>
              )}
            </span>
            <div className="h-1.5 min-w-[120px] flex-1 overflow-hidden rounded-full bg-background/80">
              <div
                className={cn(
                  "h-full rounded-full transition-all",
                  tone === "danger" && "bg-red-500",
                  tone === "warn" && "bg-amber-500",
                  tone === "normal" && "bg-primary/70",
                )}
                style={{ width: `${percent ?? 0}%` }}
              />
            </div>
          </>
        )}
        {quota.rate_limit_per_minute != null && (
          <span>限流 {quota.rate_limit_per_minute}/分钟</span>
        )}
      </div>
    </div>
  );
}
