import type { HealthCheck, HealthStatus } from "@/types/health";
import { cn } from "@/lib/utils";

const STATUS_LABEL: Record<HealthStatus, string> = {
  ok: "正常",
  degraded: "降级",
  down: "不可用",
};

const STATUS_CLASS: Record<HealthStatus, string> = {
  ok: "bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300",
  degraded: "bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300",
  down: "bg-red-100 text-red-800 dark:bg-red-900/40 dark:text-red-300",
};

const CHECK_LABELS: Record<string, string> = {
  db: "PostgreSQL",
  redis: "Redis",
  vector: "pgvector",
  embedding: "Embedding",
  celery: "Celery Worker",
  "tools:calculator": "Calculator 工具",
  "tools:web_search": "联网搜索",
};

function checkLabel(name: string): string {
  if (CHECK_LABELS[name]) return CHECK_LABELS[name];
  if (name.startsWith("llm:")) return `LLM (${name.slice(4)})`;
  return name;
}

export function HealthStatusBadge({ status }: { status: HealthStatus }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium",
        STATUS_CLASS[status],
      )}
      data-testid={`health-status-${status}`}
    >
      {STATUS_LABEL[status]}
    </span>
  );
}

export function HealthCheckCard({ name, check }: { name: string; check: HealthCheck }) {
  return (
    <article
      className="rounded-lg border bg-card p-4 shadow-sm"
      data-testid={`health-check-${name}`}
    >
      <div className="mb-2 flex items-center justify-between gap-2">
        <h3 className="font-medium">{checkLabel(name)}</h3>
        <HealthStatusBadge status={check.status} />
      </div>
      {check.latency_ms != null && (
        <p className="text-sm text-muted-foreground">延迟 {check.latency_ms.toFixed(1)} ms</p>
      )}
      {check.detail && (
        <p className="mt-2 text-xs leading-relaxed text-muted-foreground">{check.detail}</p>
      )}
    </article>
  );
}

export function formatCheckedAt(iso: string): string {
  try {
    return new Date(iso).toLocaleString("zh-CN", { hour12: false });
  } catch {
    return iso;
  }
}
