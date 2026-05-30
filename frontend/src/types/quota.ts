export interface QuotaStatus {
  exempt: boolean;
  plan_slug: string | null;
  plan_name: string | null;
  daily_token_limit: number | null;
  daily_tokens_used: number;
  daily_tokens_remaining: number | null;
  rate_limit_per_minute: number | null;
}
