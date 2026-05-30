/** User-facing copy for quota / rate-limit errors (Phase 4.C). */

export function isQuotaError(status: number | undefined, message?: string): boolean {
  if (status === 429) return true;
  const m = (message ?? "").toLowerCase();
  return m.includes("配额") || m.includes("过于频繁") || m.includes("rate limit");
}

export function formatQuotaError(message: string, status?: number): string {
  if (status === 429 || message.includes("过于频繁")) {
    const sec = message.match(/(\d+)\s*秒/);
    if (sec) {
      return `发送太快了，请 ${sec[1]} 秒后再试。`;
    }
    return "发送太快了，请稍后再试。";
  }
  if (message.includes("配额") || message.includes("Token")) {
    return "今日 Token 配额已用完，请明天再试或联系管理员升级套餐。";
  }
  return message || "请求受限，请稍后再试。";
}

export function quotaUsagePercent(used: number, limit: number | null): number | null {
  if (!limit || limit <= 0) return null;
  return Math.min(100, Math.round((used / limit) * 100));
}

export function quotaUsageTone(percent: number | null): "normal" | "warn" | "danger" {
  if (percent == null) return "normal";
  if (percent >= 95) return "danger";
  if (percent >= 80) return "warn";
  return "normal";
}
