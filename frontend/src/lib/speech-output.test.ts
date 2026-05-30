import { describe, expect, it } from "vitest";
import { markdownToSpeakableText } from "@/lib/speech-output";

describe("markdownToSpeakableText", () => {
  it("strips code blocks and links", () => {
    const input = "见 [文档](https://example.com) 与 `code` 及 ```js\nx=1\n``` 正文";
    expect(markdownToSpeakableText(input)).toBe("见 文档 与 code 及 正文");
  });

  it("strips headings and emphasis", () => {
    expect(markdownToSpeakableText("## 标题\n**加粗** _斜体_")).toBe("标题 加粗 斜体");
  });
});
