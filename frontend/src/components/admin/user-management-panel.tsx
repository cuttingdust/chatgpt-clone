"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Loader2, Search } from "lucide-react";
import { AdminPageHeader } from "@/components/admin/admin-shell";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { listAdminUsers, updateAdminUser } from "@/lib/admin-users";
import { useAuthStore } from "@/stores/auth-store";
import {
  assignableRoles,
  canManageUser,
  ROLE_LABELS,
  roleBadgeClass,
  type AdminUser,
} from "@/types/admin-user";
import type { UserRole } from "@/types/auth";
import { cn } from "@/lib/utils";

function formatTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleString("zh-CN", { hour12: false });
  } catch {
    return iso;
  }
}

export function UserManagementPanel() {
  const token = useAuthStore((s) => s.accessToken);
  const currentUser = useAuthStore((s) => s.user);
  const actorRole = currentUser?.role ?? "user";

  const [users, setUsers] = useState<AdminUser[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [queryInput, setQueryInput] = useState("");
  const [query, setQuery] = useState("");
  const [roleFilter, setRoleFilter] = useState<UserRole | "">("");
  const [statusFilter, setStatusFilter] = useState<"" | "active" | "inactive">("");

  useEffect(() => {
    const timer = window.setTimeout(() => setQuery(queryInput), 300);
    return () => window.clearTimeout(timer);
  }, [queryInput]);

  const load = useCallback(async () => {
    if (!token) return;
    setError(null);
    setLoading(true);
    try {
      const data = await listAdminUsers(
        {
          q: query || undefined,
          role: roleFilter || undefined,
          is_active:
            statusFilter === "active" ? true : statusFilter === "inactive" ? false : undefined,
        },
        token,
      );
      setUsers(data);
    } catch (e) {
      setError((e as Error).message || "加载失败");
    } finally {
      setLoading(false);
    }
  }, [token, query, roleFilter, statusFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  const roleOptions = useMemo(() => assignableRoles(actorRole), [actorRole]);

  async function handleRoleChange(user: AdminUser, role: UserRole) {
    if (!token || role === user.role) return;
    setBusyId(user.id);
    setError(null);
    try {
      const updated = await updateAdminUser(user.id, { role }, token);
      setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
    } catch (e) {
      setError((e as Error).message || "更新失败");
    } finally {
      setBusyId(null);
    }
  }

  async function handleToggleActive(user: AdminUser) {
    if (!token) return;
    setBusyId(user.id);
    setError(null);
    try {
      const updated = await updateAdminUser(user.id, { is_active: !user.is_active }, token);
      setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
    } catch (e) {
      setError((e as Error).message || "更新失败");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <>
      <AdminPageHeader
        title="用户管理"
        description="查看账号、调整角色与启用状态。超级管理员可管理所有账号；管理员仅可管理普通用户。"
      />

      <div className="mb-4 flex flex-wrap gap-3">
        <div className="relative min-w-[200px] flex-1">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            className="pl-9"
            placeholder="搜索邮箱…"
            value={queryInput}
            onChange={(e) => setQueryInput(e.target.value)}
            data-testid="admin-users-search"
          />
        </div>
        <select
          className="h-10 rounded-md border bg-background px-3 text-sm"
          value={roleFilter}
          onChange={(e) => setRoleFilter(e.target.value as UserRole | "")}
          data-testid="admin-users-role-filter"
        >
          <option value="">全部角色</option>
          <option value="user">普通用户</option>
          <option value="admin">管理员</option>
          <option value="super_admin">超级管理员</option>
        </select>
        <select
          className="h-10 rounded-md border bg-background px-3 text-sm"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value as "" | "active" | "inactive")}
          data-testid="admin-users-status-filter"
        >
          <option value="">全部状态</option>
          <option value="active">已启用</option>
          <option value="inactive">已禁用</option>
        </select>
        <Button variant="outline" onClick={() => void load()} data-testid="admin-users-refresh">
          刷新
        </Button>
      </div>

      {error && (
        <div
          className="mb-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800 dark:border-red-900 dark:bg-red-950/40 dark:text-red-200"
          role="alert"
          data-testid="admin-users-error"
        >
          {error}
        </div>
      )}

      {loading ? (
        <div className="flex items-center gap-2 text-muted-foreground" data-testid="admin-users-loading">
          <Loader2 className="h-5 w-5 animate-spin" />
          加载用户列表…
        </div>
      ) : users.length === 0 ? (
        <p className="text-sm text-muted-foreground" data-testid="admin-users-empty">
          没有匹配的用户
        </p>
      ) : (
        <div className="overflow-x-auto rounded-lg border" data-testid="admin-users-table">
          <table className="w-full min-w-[720px] text-left text-sm">
            <thead className="border-b bg-muted/40 text-xs text-muted-foreground">
              <tr>
                <th className="px-4 py-3 font-medium">邮箱</th>
                <th className="px-4 py-3 font-medium">角色</th>
                <th className="px-4 py-3 font-medium">状态</th>
                <th className="px-4 py-3 font-medium">注册时间</th>
                <th className="px-4 py-3 font-medium">最近登录</th>
                <th className="px-4 py-3 font-medium">操作</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {users.map((user) => {
                const manageable = canManageUser(actorRole, user);
                const isSelf = user.id === currentUser?.id;
                const rowBusy = busyId === user.id;

                return (
                  <tr key={user.id} data-testid={`admin-user-row-${user.id}`}>
                    <td className="px-4 py-3 font-medium">
                      {user.email}
                      {isSelf && (
                        <span className="ml-2 text-xs text-muted-foreground">(当前账号)</span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      {manageable && !isSelf ? (
                        <select
                          className="rounded-md border bg-background px-2 py-1 text-xs"
                          value={user.role}
                          disabled={rowBusy}
                          onChange={(e) =>
                            void handleRoleChange(user, e.target.value as UserRole)
                          }
                          data-testid={`admin-user-role-${user.id}`}
                        >
                          {roleOptions.map((r) => (
                            <option key={r} value={r}>
                              {ROLE_LABELS[r]}
                            </option>
                          ))}
                        </select>
                      ) : (
                        <span
                          className={cn(
                            "inline-flex rounded-full px-2 py-0.5 text-xs font-medium",
                            roleBadgeClass(user.role),
                          )}
                        >
                          {ROLE_LABELS[user.role]}
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={cn(
                          "inline-flex rounded-full px-2 py-0.5 text-xs font-medium",
                          user.is_active
                            ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300"
                            : "bg-red-100 text-red-800 dark:bg-red-900/40 dark:text-red-300",
                        )}
                      >
                        {user.is_active ? "已启用" : "已禁用"}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-muted-foreground">{formatTime(user.created_at)}</td>
                    <td className="px-4 py-3 text-muted-foreground">
                      {formatTime(user.last_login_at)}
                    </td>
                    <td className="px-4 py-3">
                      {manageable && !isSelf ? (
                        <Button
                          variant="outline"
                          size="sm"
                          disabled={rowBusy}
                          onClick={() => void handleToggleActive(user)}
                          data-testid={`admin-user-toggle-${user.id}`}
                        >
                          {rowBusy ? (
                            <Loader2 className="h-3.5 w-3.5 animate-spin" />
                          ) : user.is_active ? (
                            "禁用"
                          ) : (
                            "启用"
                          )}
                        </Button>
                      ) : (
                        <span className="text-xs text-muted-foreground">—</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
