export interface AuditLogRow {
  id: string;
  actor_id: string | null;
  actor_email: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  details: Record<string, unknown> | null;
  ip_address: string | null;
  created_at: string;
}

export interface Plan {
  id: string;
  slug: string;
  name: string;
  daily_token_quota: number;
  rate_limit_per_minute: number;
  price_usd_monthly: number;
  is_active: boolean;
}

export interface Subscription {
  id: string;
  user_id: string;
  user_email: string;
  plan_id: string;
  plan_name: string;
  plan_slug: string;
  status: string;
  started_at: string;
  ends_at: string | null;
  created_at: string;
}

export interface BillingRecord {
  id: string;
  user_id: string;
  user_email: string;
  subscription_id: string | null;
  period_start: string;
  period_end: string;
  amount_usd: number;
  tokens_used: number;
  status: string;
  created_at: string;
}
