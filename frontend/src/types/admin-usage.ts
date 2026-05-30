export interface UsageSummary {
  days: number;
  total_requests: number;
  total_tokens: number;
  total_cost_usd: number;
  active_users: number;
  tokens_today: number;
}

export interface UsageByModel {
  model: string;
  requests: number;
  tokens: number;
  cost_usd: number;
}

export interface UsageDailyPoint {
  date: string;
  requests: number;
  tokens: number;
  cost_usd: number;
}

export interface UsageRecentRow {
  id: string;
  user_email: string;
  model: string;
  total_tokens: number;
  cost_usd: number;
  latency_ms?: number | null;
  created_at: string;
}

export interface UsageReport {
  summary: UsageSummary;
  by_model: UsageByModel[];
  daily: UsageDailyPoint[];
  recent: UsageRecentRow[];
}
