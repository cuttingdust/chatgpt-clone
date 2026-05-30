"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Loader2 } from "lucide-react";
import { AdminPageHeader } from "@/components/admin/admin-shell";
import { Button } from "@/components/ui/button";
import {
  assignSubscription,
  fetchBillingRecords,
  fetchPlans,
  fetchSubscriptions,
  generateBillingRecord,
} from "@/lib/admin-billing";
import { listAdminUsers } from "@/lib/admin-users";
import { formatTokens, formatUsd } from "@/lib/admin-usage";
import { useAuthStore } from "@/stores/auth-store";
import type { AdminUser } from "@/types/admin-user";
import type { BillingRecord, Plan, Subscription } from "@/types/admin-billing";

export function BillingPanel() {
  const token = useAuthStore((s) => s.accessToken);
  const isSuperAdmin = useAuthStore((s) => s.user?.role === "super_admin");
  const [plans, setPlans] = useState<Plan[]>([]);
  const [subs, setSubs] = useState<Subscription[]>([]);
  const [records, setRecords] = useState<BillingRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyUserId, setBusyUserId] = useState<string | null>(null);
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [assignUserId, setAssignUserId] = useState("");
  const [assignPlanId, setAssignPlanId] = useState("");
  const [assigning, setAssigning] = useState(false);

  const load = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const [p, s, r, u] = await Promise.all([
        fetchPlans(token),
        fetchSubscriptions(token),
        fetchBillingRecords(token),
        isSuperAdmin ? listAdminUsers({}, token) : Promise.resolve([]),
      ]);
      setPlans(p);
      setSubs(s);
      setRecords(r);
      setUsers(u);
    } catch (e) {
      setError((e as Error).message || "加载失败");
    } finally {
      setLoading(false);
    }
  }, [token, isSuperAdmin]);

  useEffect(() => {
    if (plans.length > 0 && !assignPlanId) {
      setAssignPlanId(plans[0].id);
    }
  }, [plans, assignPlanId]);

  async function handleAssign() {
    if (!token || !isSuperAdmin || !assignUserId || !assignPlanId) return;
    setAssigning(true);
    setError(null);
    try {
      await assignSubscription(assignUserId, assignPlanId, token);
      await load();
    } catch (e) {
      setError((e as Error).message || "分配套餐失败");
    } finally {
      setAssigning(false);
    }
  }

  const activeSubByUser = useMemo(() => {
    const map = new Map<string, Subscription>();
    for (const sub of subs) {
      if (sub.status === "active") map.set(sub.user_id, sub);
    }
    return map;
  }, [subs]);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleGenerate(userId: string) {
    if (!token || !isSuperAdmin) return;
    setBusyUserId(userId);
    setError(null);
    try {
      await generateBillingRecord(userId, token);
      await load();
    } catch (e) {
      setError((e as Error).message || "生成账单失败");
    } finally {
      setBusyUserId(null);
    }
  }

  return (
    <>
      <AdminPageHeader
        title="计费与套餐"
        description="套餐定义用户 Token/限流配额；账单按用量 + 月费估算（支付集成可选）。"
        actions={
          <Button variant="outline" size="sm" onClick={() => void load()} data-testid="billing-refresh">
            刷新
          </Button>
        }
      />

      {error && (
        <p className="mb-4 text-sm text-red-600" role="alert" data-testid="billing-error">
          {error}
        </p>
      )}

      {loading ? (
        <div className="flex items-center gap-2 text-muted-foreground">
          <Loader2 className="h-4 w-4 animate-spin" />
          加载中…
        </div>
      ) : (
        <div className="space-y-8">
          <section>
            <h2 className="mb-3 text-lg font-medium">套餐</h2>
            <div className="grid gap-3 sm:grid-cols-3" data-testid="billing-plans">
              {plans.map((plan) => (
                <div key={plan.id} className="rounded-lg border p-4">
                  <div className="font-medium">{plan.name}</div>
                  <div className="mt-1 text-xs text-muted-foreground">{plan.slug}</div>
                  <dl className="mt-3 space-y-1 text-sm">
                    <div className="flex justify-between">
                      <dt className="text-muted-foreground">月费</dt>
                      <dd>{formatUsd(plan.price_usd_monthly)}</dd>
                    </div>
                    <div className="flex justify-between">
                      <dt className="text-muted-foreground">日 Token</dt>
                      <dd>{plan.daily_token_quota > 0 ? formatTokens(plan.daily_token_quota) : "不限"}</dd>
                    </div>
                    <div className="flex justify-between">
                      <dt className="text-muted-foreground">限流</dt>
                      <dd>{plan.rate_limit_per_minute}/分钟</dd>
                    </div>
                  </dl>
                </div>
              ))}
            </div>
          </section>

          <section>
            <h2 className="mb-3 text-lg font-medium">订阅</h2>
            {isSuperAdmin && (
              <div
                className="mb-4 flex flex-wrap items-end gap-3 rounded-lg border bg-muted/20 p-4"
                data-testid="billing-assign-form"
              >
                <label className="flex min-w-[200px] flex-1 flex-col gap-1 text-xs">
                  <span className="text-muted-foreground">用户</span>
                  <select
                    className="h-10 rounded-md border bg-background px-3 text-sm"
                    value={assignUserId}
                    onChange={(e) => setAssignUserId(e.target.value)}
                    data-testid="billing-assign-user"
                  >
                    <option value="">选择用户…</option>
                    {users.map((u) => (
                      <option key={u.id} value={u.id}>
                        {u.email}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="flex min-w-[160px] flex-col gap-1 text-xs">
                  <span className="text-muted-foreground">套餐</span>
                  <select
                    className="h-10 rounded-md border bg-background px-3 text-sm"
                    value={assignPlanId}
                    onChange={(e) => setAssignPlanId(e.target.value)}
                    data-testid="billing-assign-plan"
                  >
                    {plans.map((plan) => (
                      <option key={plan.id} value={plan.id}>
                        {plan.name}
                      </option>
                    ))}
                  </select>
                </label>
                <Button
                  disabled={assigning || !assignUserId || !assignPlanId}
                  onClick={() => void handleAssign()}
                  data-testid="billing-assign-submit"
                >
                  {assigning ? <Loader2 className="h-4 w-4 animate-spin" /> : "分配套餐"}
                </Button>
              </div>
            )}
            <div className="overflow-x-auto rounded-lg border" data-testid="billing-subscriptions">
              <table className="w-full text-sm">
                <thead className="border-b bg-muted/40 text-left text-muted-foreground">
                  <tr>
                    <th className="px-3 py-2">用户</th>
                    <th className="px-3 py-2">套餐</th>
                    <th className="px-3 py-2">状态</th>
                    <th className="px-3 py-2">开始</th>
                    {isSuperAdmin && <th className="px-3 py-2">操作</th>}
                  </tr>
                </thead>
                <tbody>
                  {subs.length === 0 ? (
                    <tr>
                      <td colSpan={isSuperAdmin ? 5 : 4} className="px-3 py-6 text-center text-muted-foreground">
                        暂无订阅（可在上方为用户分配套餐）
                      </td>
                    </tr>
                  ) : (
                    subs.map((sub) => (
                      <tr key={sub.id} className="border-b last:border-0">
                        <td className="px-3 py-2">{sub.user_email}</td>
                        <td className="px-3 py-2">
                          {sub.plan_name}
                          {activeSubByUser.get(sub.user_id)?.id === sub.id && sub.status === "active" && (
                            <span className="ml-1 text-xs text-muted-foreground">(当前)</span>
                          )}
                        </td>
                        <td className="px-3 py-2">{sub.status}</td>
                        <td className="px-3 py-2">{new Date(sub.started_at).toLocaleDateString("zh-CN")}</td>
                        {isSuperAdmin && (
                          <td className="px-3 py-2">
                            <Button
                              variant="outline"
                              size="sm"
                              disabled={busyUserId === sub.user_id}
                              onClick={() => void handleGenerate(sub.user_id)}
                            >
                              生成账单
                            </Button>
                          </td>
                        )}
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </section>

          <section>
            <h2 className="mb-3 text-lg font-medium">账单记录</h2>
            <div className="overflow-x-auto rounded-lg border" data-testid="billing-records">
              <table className="w-full text-sm">
                <thead className="border-b bg-muted/40 text-left text-muted-foreground">
                  <tr>
                    <th className="px-3 py-2">周期</th>
                    <th className="px-3 py-2">用户</th>
                    <th className="px-3 py-2">Token</th>
                    <th className="px-3 py-2">金额</th>
                    <th className="px-3 py-2">状态</th>
                  </tr>
                </thead>
                <tbody>
                  {records.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="px-3 py-6 text-center text-muted-foreground">
                        暂无账单
                      </td>
                    </tr>
                  ) : (
                    records.map((rec) => (
                      <tr key={rec.id} className="border-b last:border-0">
                        <td className="px-3 py-2">
                          {rec.period_start} ~ {rec.period_end}
                        </td>
                        <td className="px-3 py-2">{rec.user_email}</td>
                        <td className="px-3 py-2">{formatTokens(rec.tokens_used)}</td>
                        <td className="px-3 py-2">{formatUsd(rec.amount_usd)}</td>
                        <td className="px-3 py-2">{rec.status}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}
    </>
  );
}
