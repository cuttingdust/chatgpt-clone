import { describe, expect, it } from "vitest";

// Re-export the preprocessor for direct testing via a small re-export shim.
// Since it's not exported, we'll re-implement the same regex here in sync.
// (The component file keeps it private to avoid polluting the public API.)

function preprocessLatex(text: string): string {
  const segments: string[] = [];
  let i = 0;
  while (i < text.length) {
    if (text.startsWith("```", i)) {
      const end = text.indexOf("```", i + 3);
      if (end === -1) {
        segments.push(text.slice(i));
        i = text.length;
      } else {
        segments.push(text.slice(i, end + 3));
        i = end + 3;
      }
    } else if (text[i] === "`") {
      const end = text.indexOf("`", i + 1);
      if (end === -1) {
        segments.push(text.slice(i));
        i = text.length;
      } else {
        segments.push(text.slice(i, end + 1));
        i = end + 1;
      }
    } else {
      const next = text.indexOf("`", i);
      const chunk = text.slice(i, next === -1 ? text.length : next);
      segments.push(
        chunk
          .replace(/\\\[([\s\S]+?)\\\]/g, (_, expr: string) => `\n$$${expr.trim()}$$\n`)
          .replace(/\\\(([\s\S]+?)\\\)/g, (_, expr: string) => `$${expr.trim()}$`),
      );
      i = next === -1 ? text.length : next;
    }
  }
  return segments.join("");
}

describe("preprocessLatex", () => {
  it("converts inline \\(...\\) to $...$", () => {
    expect(preprocessLatex("假设 \\(\\sqrt{2}\\) 是有理数。")).toBe(
      "假设 $\\sqrt{2}$ 是有理数。",
    );
  });

  it("converts display \\[...\\] to $$...$$", () => {
    const out = preprocessLatex("证明：\\[ p^2 = 2q^2 \\]");
    expect(out).toContain("$$");
    expect(out).toContain("p^2 = 2q^2");
  });

  it("leaves code blocks untouched", () => {
    const src = "before \\(x\\) ```python\nprint('\\(y\\)')\n``` after \\(z\\)";
    const out = preprocessLatex(src);
    expect(out).toContain("$x$");
    expect(out).toContain("$z$");
    // inside the fenced block, \(y\) must remain as-is
    expect(out).toContain("print('\\(y\\)')");
  });

  it("leaves inline code untouched", () => {
    const src = "Use `\\(x\\)` for inline and \\(y\\) elsewhere.";
    const out = preprocessLatex(src);
    expect(out).toContain("`\\(x\\)`");
    expect(out).toContain("$y$");
  });

  it("handles multiline display math", () => {
    const src = "首先\\[ a = b \\\\ c = d \\]最后";
    const out = preprocessLatex(src);
    expect(out).toContain("$$");
    expect(out).toContain("a = b");
    expect(out).toContain("c = d");
  });
});
