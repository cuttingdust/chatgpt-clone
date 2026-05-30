"use client";

import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { AuthGuard } from "@/components/auth/auth-guard";
import { AvatarUploader } from "@/components/settings/avatar-uploader";
import { PreferencesForm } from "@/components/settings/preferences-form";
import { useAuthStore } from "@/stores/auth-store";

export default function SettingsPage() {
  const user = useAuthStore((s) => s.user);

  return (
    <AuthGuard>
      <div className="mx-auto max-w-2xl px-6 py-10">
        <Link
          href="/chat"
          className="mb-6 inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
        >
          <ArrowLeft className="h-4 w-4" />
          返回对话
        </Link>

        <h1 className="mb-1 text-2xl font-semibold">设置</h1>
        <p className="mb-8 text-sm text-muted-foreground">
          管理你的账号、外观和默认偏好。修改会保存在本机浏览器中。
        </p>

        <section className="mb-6 rounded-lg border bg-card p-6">
          <h2 className="mb-4 text-base font-medium">账号</h2>
          <dl className="mb-6 grid grid-cols-3 gap-2 text-sm">
            <dt className="text-muted-foreground">邮箱</dt>
            <dd className="col-span-2">{user?.email}</dd>
            <dt className="text-muted-foreground">角色</dt>
            <dd className="col-span-2">
              <span className="inline-flex items-center rounded bg-muted px-2 py-0.5 text-xs">
                {user?.role}
              </span>
            </dd>
          </dl>

          <div className="border-t pt-6">
            <AvatarUploader />
          </div>
        </section>

        <section className="rounded-lg border bg-card p-6">
          <h2 className="mb-2 text-base font-medium">偏好</h2>
          <p className="mb-4 text-xs text-muted-foreground">
            默认模型仅影响「新对话」；已有会话可在顶栏随时切换。
          </p>
          <PreferencesForm />
        </section>
      </div>
    </AuthGuard>
  );
}
