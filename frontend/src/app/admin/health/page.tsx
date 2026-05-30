"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Loader2, RefreshCw } from "lucide-react";
import { AdminPageHeader } from "@/components/admin/admin-shell";
import {
  formatCheckedAt,
  HealthCheckCard,
  HealthStatusBadge,
} from "@/components/admin/health-check-card";
import { Button } from "@/components/ui/button";
import { fetchHealthSummary } from "@/lib/health";
import { cn } from "@/lib/utils";
import type { HealthSummary } from "@/types/health";

const AUTO_REFRESH_MS = Number(process.env.NEXT_PUBLIC_HEALTH_REFRESH_MS) || 15_000;

export default function AdminHealthPage() {
  const [summary, setSummary] = useState<HealthSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [countdown, setCountdown] = useState(AUTO_REFRESH_MS / 1000);
  const [statusFlash, setStatusFlash] = useState(false);
  const [pageVisible, setPageVisible] = useState(true);
  const prevStatusRef = useRef<string | null>(null);

  useEffect(() => {
    const onVisibility = () => setPageVisible(document.visibilityState === "visible");
    onVisibility();
    document.addEventListener("visibilitychange", onVisibility);
    return () => document.removeEventListener("visibilitychange", onVisibility);
  }, []);

  const load = useCallback(async (silent = false) => {
    if (!silent) setLoading(true);
    else setRefreshing(true);
    setError(null);
    try {
      const data = await fetchHealthSummary();
      if (prevStatusRef.current && prevStatusRef.current !== data.status) {
        setStatusFlash(true);
        window.setTimeout(() => setStatusFlash(false), 2500);
      }
      prevStatusRef.current = data.status;
      setSummary(data);
      setCountdown(AUTO_REFRESH_MS / 1000);
    } catch (e) {
      setError((e as Error).message || "加载失败");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    const refreshTimer = window.setInterval(() => {
      if (document.visibilityState !== "visible") return;
      void load(true);
    }, AUTO_REFRESH_MS);

    const tickTimer = window.setInterval(() => {
      if (document.visibilityState !== "visible") return;
      setCountdown((c) => (c > 1 ? c - 1 : AUTO_REFRESH_MS / 1000));
    }, 1000);

    return () => {
      window.clearInterval(refreshTimer);
      window.clearInterval(tickTimer);
    };
  }, [load]);

  const checks = summary ? Object.entries(summary.checks) : [];

  return (
    <>
      <AdminPageHeader
        title="健康看板"
        description="实时反映后端各组件状态，数据来自 /health/summary。"
        backHref="/chat"
        backLabel="返回对话"
        actions={
          <Button
            variant="outline"
            size="sm"
            onClick={() => void load(true)}
            disabled={refreshing}
            data-testid="health-refresh-btn"
          >
            {refreshing ? (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            ) : (
              <RefreshCw className="mr-2 h-4 w-4" />
            )}
            刷新
          </Button>
        }
      />

      {loading && !summary && (
        <div className="flex items-center gap-2 text-muted-foreground" data-testid="health-loading">
          <Loader2 className="h-5 w-5 animate-spin" />
          正在拉取健康状态…
        </div>
      )}

      {error && (
        <div
          className="mb-6 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800 dark:border-red-900 dark:bg-red-950/40 dark:text-red-200"
          role="alert"
          data-testid="health-error"
        >
          {error}
        </div>
      )}

      {summary && (
        <>
          <section
            className={cn(
              "mb-6 rounded-lg border bg-card p-5 transition-shadow",
              statusFlash && "ring-2 ring-amber-400 ring-offset-2",
            )}
            data-testid="health-overall"
          >
            <div className="flex flex-wrap items-center gap-3">
              <span className="text-sm text-muted-foreground">整体状态</span>
              <HealthStatusBadge status={summary.status} />
              <span className="text-sm text-muted-foreground">
                v{summary.version} · {summary.env}
              </span>
              {refreshing && (
                <Loader2 className="h-4 w-4 animate-spin text-muted-foreground" data-testid="health-refreshing" />
              )}
            </div>
            <p className="mt-2 text-xs text-muted-foreground">
              上次检测：{formatCheckedAt(summary.checked_at)} · 约 {countdown}s 后自动刷新
              {!pageVisible && "（标签页不可见时已暂停）"}
            </p>
          </section>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {checks.map(([name, check]) => (
              <HealthCheckCard key={name} name={name} check={check} />
            ))}
          </div>
        </>
      )}
    </>
  );
}
