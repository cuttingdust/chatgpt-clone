import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MessageBubble } from "@/components/chat/message-bubble";
import { useSettingsStore } from "@/stores/settings-store";
import type { Message } from "@/types/chat";

vi.mock("@/hooks/use-read-aloud", () => ({
  useReadAloud: () => ({
    supported: false,
    speaking: false,
    loading: false,
    toggleSpeak: vi.fn(),
  }),
}));

const streamingMessage: Message = {
  id: "streaming",
  conversation_id: "conversation-1",
  role: "assistant",
  content: "",
  status: "streaming",
  created_at: "2026-08-05T00:00:00.000Z",
};

describe("MessageBubble streaming states", () => {
  beforeEach(() => {
    useSettingsStore.setState({
      showReasoning: true,
      reasoningExpandedByDefault: true,
    });
  });

  it("moves from waiting to reasoning to answer output", () => {
    const { rerender } = render(
      <MessageBubble
        message={streamingMessage}
        streamingReasoning=""
        streamingContent=""
        streamingToolCalls={[]}
        isStreaming
      />,
    );

    expect(screen.getByTestId("model-waiting-indicator")).toHaveTextContent(
      "正在等待模型…",
    );
    expect(screen.queryByTestId("reasoning-block")).not.toBeInTheDocument();

    rerender(
      <MessageBubble
        message={streamingMessage}
        streamingReasoning="正在分析问题"
        streamingContent=""
        streamingToolCalls={[]}
        isStreaming
      />,
    );

    expect(screen.queryByTestId("model-waiting-indicator")).not.toBeInTheDocument();
    expect(screen.getByTestId("reasoning-toggle")).toHaveTextContent("思考中…");

    rerender(
      <MessageBubble
        message={streamingMessage}
        streamingReasoning="分析完成"
        streamingContent="这是最终回答"
        streamingToolCalls={[]}
        isStreaming
      />,
    );

    expect(screen.getByTestId("reasoning-toggle")).toHaveTextContent("查看思考过程");
    expect(screen.getByText("这是最终回答")).toBeInTheDocument();
  });
});
