import type { ModelInfo } from "@/types/model";

export interface AdminModelInfo extends ModelInfo {
  enabled: boolean;
}

export interface ProviderStatus {
  id: string;
  label: string;
  key_configured: boolean;
  key_hint?: string | null;
  base_url?: string | null;
}

export interface PlatformApiKey {
  id: string;
  user_id: string;
  name: string;
  key_prefix: string;
  is_active: boolean;
  created_at: string;
  last_used_at?: string | null;
}

export interface ApiKeyCreated {
  key: PlatformApiKey;
  secret: string;
}
