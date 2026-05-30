"use client";

import { useCallback, useEffect, useState } from "react";
import { Check, Copy, KeyRound, Loader2, Plus } from "lucide-react";
import { AdminPageHeader } from "@/components/admin/admin-shell";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  createPlatformApiKey,
  listAdminModels,
  listPlatformApiKeys,
  listProviders,
  revokePlatformApiKey,
  setModelEnabled,
} from "@/lib/admin-models";
import { useAuthStore } from "@/stores/auth-store";
import type { AdminModelInfo, PlatformApiKey, ProviderStatus } from "@/types/admin-models";
import { cn } from "@/lib/utils";

function formatTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleString("zh-CN", { hour12: false });
  } catch {
    return iso;
  }
}

export function ModelsApiKeysPanel() {
  const token = useAuthStore((s) => s.accessToken);
  const isSuperAdmin = useAuthStore((s) => s.user?.role === "super_admin");

  const [models, setModels] = useState<AdminModelInfo[]>([]);
  const [providers, setProviders] = useState<ProviderStatus[]>([]);
  const [apiKeys, setApiKeys] = useState<PlatformApiKey[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyModel, setBusyModel] = useState<string | null>(null);
  const [busyKey, setBusyKey] = useState<string | null>(null);
  const [newKeyName, setNewKeyName] = useState("");
  const [creatingKey, setCreatingKey] = useState(false);
  const [createdSecret, setCreatedSecret] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const load = useCallback(async () => {
    if (!token) return;
    setError(null);
    setLoading(true);
    try {
      const [m, p, k] = await Promise.all([
        listAdminModels(token),
        listProviders(token),
        listPlatformApiKeys(token),
      ]);
      setModels(m);
      setProviders(p);
      setApiKeys(k);
    } catch (e) {
      setError((e as Error).message || "加载失败");
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleToggleModel(model: AdminModelInfo) {
    if (!token || !isSuperAdmin) return;
    setBusyModel(model.id);
    setError(null);
    try {
      const updated = await setModelEnabled(model.id, !model.enabled, token);
      setModels((prev) => prev.map((m) => (m.id === updated.id ? updated : m)));
    } catch (e) {
      setError((e as Error).message || "更新失败");
    } finally {
      setBusyModel(null);
    }
  }

  async function handleCreateKey() {
    if (!token || !newKeyName.trim()) return;
    setCreatingKey(true);
    setError(null);
    try {
      const created = await createPlatformApiKey(newKeyName.trim(), token);
      setApiKeys((prev) => [created.key, ...prev]);
      setCreatedSecret(created.secret);
      setNewKeyName("");
    } catch (e) {
      setError((e as Error).message || "创建失败");
    } finally {
      setCreatingKey(false);
    }
  }

  async function handleRevokeKey(key: PlatformApiKey) {
    if (!token || !key.is_active) return;
    setBusyKey(key.id);
    setError(null);
    try {
      await revokePlatformApiKey(key.id, token);
      setApiKeys((prev) =>
        prev.map((k) => (k.id === key.id ? { ...k, is_active: false } : k)),
      );
    } catch (e) {
      setError((e as Error).message || "吊销失败");
    } finally {
      setBusyKey(null);
    }
  }

  async function handleCopySecret() {
    if (!createdSecret) return;
    try {
      await navigator.clipboard.writeText(createdSecret);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // ignore
    }
  }

  return (
    <>
      <AdminPageHeader
        title="模型与密钥"
        description="查看 LLM 模型目录、Provider 密钥配置状态，并管理平台 API Key（供外部 OpenAI 兼容调用）。"
        actions={
          <Button variant="outline" size="sm" onClick={() => void load()} data-testid="admin-models-refresh">
            刷新
          </Button>
        }
      />

      {error && (
        <div
          className="mb-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800 dark:border-red-900 dark:bg-red-950/40 dark:text-red-200"
          role="alert"
          data-testid="admin-models-error"
        >
          {error}
        </div>
      )}

      {loading ? (
        <div className="flex items-center gap-2 text-muted-foreground" data-testid="admin-models-loading">
          <Loader2 className="h-5 w-5 animate-spin" />
          加载中…
        </div>
      ) : (
        <div className="space-y-8">
          <section>
            <h2 className="mb-3 text-base font-medium">Provider 密钥状态</h2>
            <p className="mb-4 text-xs text-muted-foreground">
              读取自服务端环境变量（.env），此处仅展示是否已配置，无法在线修改。
            </p>
            <div className="grid gap-3 sm:grid-cols-2" data-testid="admin-providers-grid">
              {providers.map((p) => (
                <article key={p.id} className="rounded-lg border bg-card p-4" data-testid={`provider-${p.id}`}>
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="font-medium capitalize">{p.label}</h3>
                    <span
                      className={cn(
                        "rounded-full px-2 py-0.5 text-xs font-medium",
                        p.key_configured
                          ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300"
                          : "bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300",
                      )}
                    >
                      {p.key_configured ? "已配置" : "未配置"}
                    </span>
                  </div>
                  {p.key_hint && (
                    <p className="mt-2 font-mono text-xs text-muted-foreground">{p.key_hint}</p>
                  )}
                  {p.base_url && (
                    <p className="mt-1 truncate text-xs text-muted-foreground">{p.base_url}</p>
                  )}
                </article>
              ))}
            </div>
          </section>

          <section>
            <h2 className="mb-3 text-base font-medium">模型目录</h2>
            {!isSuperAdmin && (
              <p className="mb-3 text-xs text-amber-700 dark:text-amber-300">
                仅超级管理员可启用/禁用模型；当前为只读视图。
              </p>
            )}
            <div className="overflow-x-auto rounded-lg border" data-testid="admin-models-table">
              <table className="w-full min-w-[760px] text-left text-sm">
                <thead className="border-b bg-muted/40 text-xs text-muted-foreground">
                  <tr>
                    <th className="px-4 py-3 font-medium">模型</th>
                    <th className="px-4 py-3 font-medium">Provider</th>
                    <th className="px-4 py-3 font-medium">推理</th>
                    <th className="px-4 py-3 font-medium">可用</th>
                    <th className="px-4 py-3 font-medium">启用</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {models.map((model) => (
                    <tr key={model.id} data-testid={`admin-model-row-${model.id}`}>
                      <td className="px-4 py-3">
                        <div className="font-medium">{model.label}</div>
                        <div className="text-xs text-muted-foreground">{model.id}</div>
                      </td>
                      <td className="px-4 py-3">{model.provider}</td>
                      <td className="px-4 py-3">{model.supports_reasoning ? "是" : "否"}</td>
                      <td className="px-4 py-3">
                        <span
                          className={cn(
                            "rounded-full px-2 py-0.5 text-xs",
                            model.available
                              ? "bg-emerald-100 text-emerald-800"
                              : "bg-muted text-muted-foreground",
                          )}
                        >
                          {model.available ? (model.mock ? "Mock" : "可用") : "不可用"}
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        {isSuperAdmin ? (
                          <Button
                            variant="outline"
                            size="sm"
                            disabled={busyModel === model.id}
                            onClick={() => void handleToggleModel(model)}
                            data-testid={`admin-model-toggle-${model.id}`}
                          >
                            {busyModel === model.id ? (
                              <Loader2 className="h-3.5 w-3.5 animate-spin" />
                            ) : model.enabled ? (
                              "禁用"
                            ) : (
                              "启用"
                            )}
                          </Button>
                        ) : (
                          <span className="text-xs text-muted-foreground">
                            {model.enabled ? "已启用" : "已禁用"}
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section>
            <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-medium">平台 API Key</h2>
                <p className="text-xs text-muted-foreground">
                  创建后完整密钥仅显示一次，请妥善保存。
                </p>
              </div>
            </div>

            <div className="mb-4 flex flex-wrap gap-2">
              <Input
                className="max-w-xs"
                placeholder="密钥名称，如 prod-integration"
                value={newKeyName}
                onChange={(e) => setNewKeyName(e.target.value)}
                data-testid="admin-api-key-name"
              />
              <Button
                onClick={() => void handleCreateKey()}
                disabled={creatingKey || !newKeyName.trim()}
                data-testid="admin-api-key-create"
              >
                {creatingKey ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                ) : (
                  <Plus className="mr-2 h-4 w-4" />
                )}
                创建密钥
              </Button>
            </div>

            {createdSecret && (
              <div
                className="mb-4 rounded-lg border border-amber-300 bg-amber-50 p-4 dark:border-amber-800 dark:bg-amber-950/30"
                data-testid="admin-api-key-secret-banner"
              >
                <p className="mb-2 text-sm font-medium text-amber-900 dark:text-amber-200">
                  新密钥（仅此一次显示）：
                </p>
                <div className="flex flex-wrap items-center gap-2">
                  <code className="break-all rounded bg-background px-2 py-1 font-mono text-xs">
                    {createdSecret}
                  </code>
                  <Button variant="outline" size="sm" onClick={() => void handleCopySecret()}>
                    {copied ? <Check className="h-4 w-4" /> : <Copy className="h-4 w-4" />}
                  </Button>
                </div>
              </div>
            )}

            {apiKeys.length === 0 ? (
              <p className="text-sm text-muted-foreground" data-testid="admin-api-keys-empty">
                暂无 API Key
              </p>
            ) : (
              <div className="overflow-x-auto rounded-lg border" data-testid="admin-api-keys-table">
                <table className="w-full min-w-[640px] text-left text-sm">
                  <thead className="border-b bg-muted/40 text-xs text-muted-foreground">
                    <tr>
                      <th className="px-4 py-3 font-medium">名称</th>
                      <th className="px-4 py-3 font-medium">前缀</th>
                      <th className="px-4 py-3 font-medium">状态</th>
                      <th className="px-4 py-3 font-medium">创建时间</th>
                      <th className="px-4 py-3 font-medium">操作</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y">
                    {apiKeys.map((key) => (
                      <tr key={key.id} data-testid={`admin-api-key-row-${key.id}`}>
                        <td className="px-4 py-3 font-medium">{key.name}</td>
                        <td className="px-4 py-3 font-mono text-xs">
                          <span className="inline-flex items-center gap-1">
                            <KeyRound className="h-3.5 w-3.5 text-muted-foreground" />
                            {key.key_prefix}…
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          <span
                            className={cn(
                              "rounded-full px-2 py-0.5 text-xs",
                              key.is_active
                                ? "bg-emerald-100 text-emerald-800"
                                : "bg-red-100 text-red-800",
                            )}
                          >
                            {key.is_active ? "有效" : "已吊销"}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-muted-foreground">
                          {formatTime(key.created_at)}
                        </td>
                        <td className="px-4 py-3">
                          {key.is_active ? (
                            <Button
                              variant="outline"
                              size="sm"
                              disabled={busyKey === key.id}
                              onClick={() => void handleRevokeKey(key)}
                              data-testid={`admin-api-key-revoke-${key.id}`}
                            >
                              {busyKey === key.id ? (
                                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                              ) : (
                                "吊销"
                              )}
                            </Button>
                          ) : (
                            <span className="text-xs text-muted-foreground">—</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </div>
      )}
    </>
  );
}
