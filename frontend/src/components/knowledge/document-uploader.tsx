"use client";

import { useRef, useState } from "react";
import { Loader2, Upload } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  DOC_ACCEPT,
  DOC_MAX_BYTES,
  uploadDocument,
} from "@/lib/document-upload";
import type { Document } from "@/types/knowledge";

interface DocumentUploaderProps {
  kbId: string;
  token: string;
  onUploaded: (doc: Document) => void;
}

export function DocumentUploader({ kbId, token, onUploaded }: DocumentUploaderProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);

  async function handleFile(file: File) {
    setError(null);
    setUploading(true);
    setProgress(0);
    try {
      const doc = await uploadDocument({
        token,
        kbId,
        file,
        onProgress: (loaded, total) =>
          setProgress(Math.round((loaded / total) * 100)),
      });
      onUploaded(doc);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setUploading(false);
      setProgress(0);
    }
  }

  return (
    <div className="space-y-3">
      <div>
        <h3 className="text-sm font-medium">上传文档</h3>
        <p className="text-xs text-muted-foreground">
          支持 PDF、Markdown、纯文本，最大 {DOC_MAX_BYTES / 1024 / 1024} MiB。
          上传后自动解析并切片（当前为模拟流程）。
        </p>
      </div>

      <div className="flex items-center gap-2">
        <input
          ref={inputRef}
          type="file"
          accept={DOC_ACCEPT}
          className="hidden"
          data-testid="doc-file-input"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) void handleFile(f);
            e.target.value = "";
          }}
        />
        <Button
          type="button"
          variant="outline"
          size="sm"
          disabled={uploading}
          onClick={() => inputRef.current?.click()}
          data-testid="doc-upload-btn"
        >
          {uploading ? (
            <>
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              上传中 {progress}%
            </>
          ) : (
            <>
              <Upload className="mr-2 h-4 w-4" />
              选择文件
            </>
          )}
        </Button>
        {uploading && (
          <div className="h-2 flex-1 max-w-xs overflow-hidden rounded-full bg-muted">
            <div
              className="h-full bg-primary transition-all"
              style={{ width: `${progress}%` }}
              data-testid="doc-upload-progress"
            />
          </div>
        )}
      </div>

      {error && (
        <p className="text-xs text-red-600" role="alert" data-testid="doc-upload-error">
          {error}
        </p>
      )}
    </div>
  );
}
