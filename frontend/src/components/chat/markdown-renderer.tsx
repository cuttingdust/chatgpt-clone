"use client";

import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import rehypeKatex from "rehype-katex";
import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { oneDark } from "react-syntax-highlighter/dist/esm/styles/prism";
import { Check, Copy } from "lucide-react";
import { cn } from "@/lib/utils";

/**
 * DeepSeek-R1 (and other models) frequently emit LaTeX with `\(...\)` and
 * `\[...\]` delimiters, which `remark-math` ignores by default. Pre-process
 * the markdown so they become canonical `$...$` and `$$...$$` blocks.
 *
 * We only touch text outside of fenced code blocks (``` ```) and inline code
 * spans (`...`) so math syntax in code samples is preserved verbatim.
 */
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

interface CodeBlockProps {
  language: string;
  code: string;
}

function CodeBlock({ language, code }: CodeBlockProps) {
  const [copied, setCopied] = useState(false);
  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // ignore
    }
  }

  return (
    <div className="my-2 overflow-hidden rounded-md border bg-zinc-900 text-sm">
      <div className="flex items-center justify-between border-b border-zinc-700 bg-zinc-800 px-3 py-1 text-xs text-zinc-400">
        <span>{language || "text"}</span>
        <button
          type="button"
          onClick={handleCopy}
          className="flex items-center gap-1 rounded px-2 py-0.5 transition hover:bg-zinc-700"
          aria-label="复制代码"
        >
          {copied ? (
            <>
              <Check className="h-3 w-3" />
              已复制
            </>
          ) : (
            <>
              <Copy className="h-3 w-3" />
              复制
            </>
          )}
        </button>
      </div>
      <SyntaxHighlighter
        language={language || "text"}
        style={oneDark}
        customStyle={{
          margin: 0,
          padding: "0.75rem 1rem",
          background: "transparent",
          fontSize: "0.8125rem",
          lineHeight: 1.6,
        }}
        codeTagProps={{ style: { fontFamily: "var(--font-mono, monospace)" } }}
        PreTag="div"
      >
        {code}
      </SyntaxHighlighter>
    </div>
  );
}

interface MarkdownRendererProps {
  content: string;
  className?: string;
}

export function MarkdownRenderer({ content, className }: MarkdownRendererProps) {
  const processed = preprocessLatex(content);

  return (
    <div
      className={cn(
        "prose-sm max-w-none break-words text-sm leading-relaxed text-foreground",
        "[&_p]:my-2 [&_p:first-child]:mt-0 [&_p:last-child]:mb-0",
        "[&_ol]:my-2 [&_ol]:list-decimal [&_ol]:pl-5",
        "[&_ul]:my-2 [&_ul]:list-disc [&_ul]:pl-5",
        "[&_li]:my-0.5",
        "[&_strong]:font-semibold",
        "[&_blockquote]:border-l-4 [&_blockquote]:border-muted-foreground/30 [&_blockquote]:pl-3 [&_blockquote]:text-muted-foreground",
        "[&_h1]:mt-3 [&_h1]:text-lg [&_h1]:font-semibold",
        "[&_h2]:mt-3 [&_h2]:text-base [&_h2]:font-semibold",
        "[&_h3]:mt-2 [&_h3]:text-sm [&_h3]:font-semibold",
        "[&_table]:my-2 [&_table]:w-full [&_table]:border-collapse [&_table]:text-xs",
        "[&_th]:border [&_th]:border-border [&_th]:bg-muted/60 [&_th]:px-2 [&_th]:py-1 [&_th]:text-left",
        "[&_td]:border [&_td]:border-border [&_td]:px-2 [&_td]:py-1",
        "[&_:not(pre)>code]:rounded [&_:not(pre)>code]:bg-muted [&_:not(pre)>code]:px-1 [&_:not(pre)>code]:py-0.5 [&_:not(pre)>code]:text-[0.85em] [&_:not(pre)>code]:font-mono",
        "[&_a]:text-blue-600 [&_a]:underline",
        className,
      )}
    >
      <ReactMarkdown
        remarkPlugins={[remarkGfm, remarkMath]}
        rehypePlugins={[rehypeKatex]}
        components={{
          code({ inline, className, children, ...props }: any) {
            const match = /language-(\w+)/.exec(className || "");
            const code = String(children).replace(/\n$/, "");
            if (!inline && match) {
              return <CodeBlock language={match[1]} code={code} />;
            }
            return (
              <code className={className} {...props}>
                {children}
              </code>
            );
          },
        }}
      >
        {processed}
      </ReactMarkdown>
    </div>
  );
}
