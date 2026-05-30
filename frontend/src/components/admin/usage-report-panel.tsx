"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Loader2 } from "lucide-react";
import { AdminPageHeader } from "@/components/admin/admin-shell";
import { Button } from "@/components/ui/button";
import { fetchUsageReport, formatTokens, formatUsd } from "@/lib/admin-usage";
import { useAuthStore } from "@/stores/auth-store";
import type { UsageReport } from "@/types/admin-usage";

const DAY_OPTIONS = [7, 14, 30] as const;

function formatTime(iso: string): string {
  try {
    return new Date(iso).toLocaleString("zh-CN", { hour12: false });
  } catch {
    return iso;
  }
}

export function UsageReportPanel() {
  const token = useAuthStore((s) => s.accessToken);
  const [days, setDays] = useState<number>(7);
  const [report, setReport] = useState<UsageReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      setReport(await fetchUsageReport(days, token));
    } catch (e) {
      setError((e as Error).message || "加载失败");
    } finally {
      setLoading(false);
    }
  }, [token, days]);

  useEffect(() => {
    void load();
  }, [load]);

  const maxDailyTokens = useMemo(
    () => Math.max(1, ...(report?.daily.map((d) => d.tokens) ?? [1])),
    [report],
  );
  const maxModelTokens = useMemo(
    () => Math.max(1, ...(report?.by_model.map((m) => m.tokens) ?? [1])),
    [report],
  );

  return (
    <>
      <AdminPageHeader
        title="用量报表"
        description="Token 消耗、估算成本与模型分布。新对话完成后自动写入 usage_logs。"
        actions={
          <div className="flex items-center gap-2">
            <select
              className="h-9 rounded-md border bg-background px-3 text-sm"
              value={days}
              onChange={(e) => setDays(Number(e.target.value))}
              data-testid="usage-days-filter"
            >
              {DAY_OPTIONS.map((d) => (
                <option key={d} value={d}>
                  近 {d} 天
                </option>
              ))}
            </select>
            <Button variant="outline" size="sm" onClick={() => void load()} data-testid="usage-refresh">
              刷新
            </Button>
          </div>
        }
      />

      {error && (
        <div
          className="mb-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800 dark:border-red-900 dark:bg-red-950/40 dark:text-red-200"
          role="alert"
          data-testid="usage-error"
        >
          {error}
        </div>
      )}

      {loading && !report ? (
        <div className="flex items-center gap-2 text-muted-foreground" data-testid="usage-loading">
          <Loader2 className="h-5 w-5 animate-spin" />
          加载用量数据…
        </div>
      ) : report ? (
        <div className="space-y-8">
          <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4" data-testid="usage-summary-cards">
            {[
              { label: "总请求数", value: String(report.summary.total_requests) },
              { label: "总 Token", value: formatTokens(report.summary.total_tokens) },
              { label: "估算成本", value: formatUsd(report.summary.total_cost_usd) },
              { label: "今日 Token", value: formatTokens(report.summary.tokens_today) },
            ].map((card) => (
              <article key={card.label} className="rounded-lg border bg-card p-4">
                <p className="text-xs text-muted-foreground">{card.label}</p>
                <p className="mt-1 text-2xl font-semibold">{card.value}</p>
              </article>
            ))}
          </section>

          <section>
            <h2 className="mb-3 text-base font-medium">每日 Token 趋势</h2>
            {report.daily.length === 0 ? (
              <p className="text-sm text-muted-foreground">暂无数据 — 先发起几轮对话</p>
            ) : (
              <div className="rounded-lg border bg-card p-4" data-testid="usage-daily-chart">
                <div className="flex h-40 items-end gap-2">
                  {report.daily.map((point) => (
                    <div key={point.date} className="flex flex-1 flex-col items-center gap-1">
                      <div
                        className="w-full rounded-t bg-primary/80 transition-all"
                        style={{ height: `${Math.max(4, (point.tokens / maxDailyTokens) * 100)}%` }}
                        title={`${point.date}: ${formatTokens(point.tokens)}`}
                      />
                      <span className="text-[10px] text-muted-foreground">
                        {point.date.slice(5)}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </section>

          <section>
            <h2 className="mb-3 text-base font-medium">按模型分布</h2>
            {report.by_model.length === 0 ? (
              <p className="text-sm text-muted-foreground">暂无数据</p>
            ) : (
              <div className="space-y-3" data-testid="usage-by-model">
                {report.by_model.map((row) => (
                  <div key={row.model} className="rounded-lg border bg-card p-3">
                    <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-sm">
                      <span className="font-medium">{row.model}</span>
                      <span className="text-muted-foreground">
                        {row.requests} 次 · {formatTokens(row.tokens)} · {formatUsd(row.cost_usd)}
                      </span>
                    </div>
                    <div className="h-2 overflow-hidden rounded-full bg-muted">
                      <div
                        className="h-full rounded-full bg-primary/70"
                        style={{ width: `${(row.tokens / maxModelTokens) * 100}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section>
            <h2 className="mb-3 text-base font-medium">最近请求</h2>
            {report.recent.length === 0 ? (
              <p className="text-sm text-muted-foreground">暂无记录</p>
            ) : (
              <div className="overflow-x-auto rounded-lg border" data-testid="usage-recent-table">
                <table className="w-full min-w-[640px] text-left text-sm">
                  <thead className="border-b bg-muted/40 text-xs text-muted-foreground">
                    <tr>
                      <th className="px-4 py-3 font-medium">时间</th>
                      <th className="px-4 py-3 font-medium">用户</th>
                      <th className="px-4 py-3 font-medium">模型</th>
                      <th className="px-4 py-3 font-medium">Token</th>
                      <th className="px-4 py-3 font-medium">成本</th>
                      <th className="px-4 py-3 font-medium">延迟</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y">
                    {report.recent.map((row) => (
                      <tr key={row.id}>
                        <td className="px-4 py-3 text-muted-foreground">{formatTime(row.created_at)}</td>
                        <td className="px-4 py-3">{row.user_email}</td>
                        <td className="px-4 py-3 font-mono text-xs">{row.model}</td>
                        <td className="px-4 py-3">{formatTokens(row.total_tokens)}</td>
                        <td className="px-4 py-3">{formatUsd(row.cost_usd)}</td>
                        <td className="px-4 py-3 text-muted-foreground">
                          {row.latency_ms != null ? `${row.latency_ms} ms` : "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <p className="text-xs text-muted-foreground">
            活跃用户数（近 {report.summary.days} 天）：{report.summary.active_users} ·
            成本为基于公开单价的估算值，仅供参考。
          </p>
        </div>
      ) : null}
    </>
  );
}
