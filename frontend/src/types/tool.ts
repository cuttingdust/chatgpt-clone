export type ToolCallPhase = "start" | "result";

export interface ToolCallStep {
  id: string;
  name: string;
  arguments: Record<string, unknown>;
  phase: ToolCallPhase;
  result?: string;
  error?: string;
}

export const TOOL_LABELS: Record<string, string> = {
  calculator: "计算器",
  web_search: "联网搜索",
};
