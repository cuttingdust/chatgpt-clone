"use client";

import { useRef, useState } from "react";
import { Loader2, Upload } from "lucide-react";
import { Avatar } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { useAuthStore } from "@/stores/auth-store";
import {
  AVATAR_ALLOWED_TYPES,
  AVATAR_MAX_BYTES,
  uploadAvatar,
} from "@/lib/upload";

export function AvatarUploader() {
  const user = useAuthStore((s) => s.user);
  const token = useAuthStore((s) => s.accessToken);
  const updateUser = useAuthStore((s) => s.updateUser);

  const inputRef = useRef<HTMLInputElement>(null);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);

  async function handleFile(file: File) {
    if (!token) return;
    setError(null);
    setUploading(true);
    setProgress(0);
    try {
      const url = await uploadAvatar({
        token,
        file,
        onProgress: (loaded, total) =>
          setProgress(Math.round((loaded / total) * 100)),
      });
      updateUser({ avatar_url: url });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setUploading(false);
    }
  }

  return (
    <div className="flex items-start gap-6">
      <Avatar
        src={user?.avatar_url ?? undefined}
        alt={user?.email ?? "user"}
        fallback={user?.email?.[0]}
        size={88}
        previewable
        data-testid="avatar-preview"
      />

      <div className="flex-1 space-y-3">
        <div>
          <h3 className="text-sm font-medium">头像</h3>
          <p className="text-xs text-muted-foreground">
            支持 JPG / PNG / WebP,最大 {AVATAR_MAX_BYTES / 1024 / 1024} MiB。上传到 MinIO 后会替换当前头像。点击头像可放大查看。
          </p>
        </div>

        <div className="flex items-center gap-2">
          <input
            ref={inputRef}
            type="file"
            accept={AVATAR_ALLOWED_TYPES.join(",")}
            className="hidden"
            data-testid="avatar-file-input"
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
            data-testid="avatar-upload-btn"
          >
            {uploading ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                上传中 {progress}%
              </>
            ) : (
              <>
                <Upload className="mr-2 h-4 w-4" />
                上传新头像
              </>
            )}
          </Button>
        </div>

        {error && (
          <p
            className="text-xs text-red-600"
            role="alert"
            data-testid="avatar-error"
          >
            {error}
          </p>
        )}
      </div>
    </div>
  );
}
