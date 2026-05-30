"use client";

import { useCallback, useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { AdminPageHeader } from "@/components/admin/admin-shell";
import { Button } from "@/components/ui/button";
import { ACTION_LABELS, fetchAuditLogs } from "@/lib/admin-billing";
import { useAuthStore } from "@/stores/auth-store";
import type { AuditLogRow } from "@/types/admin-billing";

function formatTime(iso: string): string {
  try {
    return new Date(iso).toLocaleString("zh-CN", { hour12: false });
  } catch {
    return iso;
  }
}

export function AuditLogPanel() {
  const token = useAuthStore((s) => s.accessToken);
  const [rows, setRows] = useState<AuditLogRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      setRows(await fetchAuditLogs(token));
    } catch (e) {
      setError((e as Error).message || "加载失败");
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <>
      <AdminPageHeader
        title="审计日志"
        description="记录管理员对用户、API Key、模型、套餐等的关键操作。"
        actions={
          <Button variant="outline" size="sm" onClick={() => void load()} data-testid="audit-refresh">
            刷新
          </Button>
        }
      />

      {error && (
        <p className="mb-4 text-sm text-red-600" role="alert" data-testid="audit-error">
          {error}
        </p>
      )}

      {loading ? (
        <div className="flex items-center gap-2 text-muted-foreground">
          <Loader2 className="h-4 w-4 animate-spin" />
          加载中…
        </div>
      ) : (
        <div className="overflow-x-auto rounded-lg border" data-testid="audit-log-table">
          <table className="w-full text-sm">
            <thead className="border-b bg-muted/40 text-left text-muted-foreground">
              <tr>
                <th className="px-3 py-2">时间</th>
                <th className="px-3 py-2">操作者</th>
                <th className="px-3 py-2">动作</th>
                <th className="px-3 py-2">资源</th>
                <th className="px-3 py-2">IP</th>
              </tr>
            </thead>
            <tbody>
              {rows.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-3 py-8 text-center text-muted-foreground">
                    暂无审计记录
                  </td>
                </tr>
              ) : (
                rows.map((row) => (
                  <tr key={row.id} className="border-b last:border-0">
                    <td className="whitespace-nowrap px-3 py-2">{formatTime(row.created_at)}</td>
                    <td className="px-3 py-2">{row.actor_email ?? "—"}</td>
                    <td className="px-3 py-2">{ACTION_LABELS[row.action] ?? row.action}</td>
                    <td className="px-3 py-2">
                      {row.resource_type}
                      {row.resource_id ? ` / ${row.resource_id.slice(0, 8)}…` : ""}
                    </td>
                    <td className="px-3 py-2 text-muted-foreground">{row.ip_address ?? "—"}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
