export interface ModelInfo {
  id: string;
  label: string;
  provider: string;
  supports_reasoning: boolean;
  supports_vision: boolean;
  context_window: number;
  description: string;
  available: boolean;
  mock: boolean;
}

export interface ModelsResponse {
  default: string;
  models: ModelInfo[];
}
