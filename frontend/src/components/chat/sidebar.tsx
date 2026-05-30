"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { MessageSquarePlus, Settings, Shield, LogOut, BookOpen } from "lucide-react";
import { Avatar } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { useAuthStore } from "@/stores/auth-store";
import type { Conversation } from "@/types/chat";
import { cn } from "@/lib/utils";

interface SidebarProps {
  conversations: Conversation[];
  onNewChat: () => void;
  className?: string;
  onNavigate?: () => void;
}

export function Sidebar({ conversations, onNewChat, className, onNavigate }: SidebarProps) {
  const pathname = usePathname();
  const router = useRouter();
  const user = useAuthStore((s) => s.user);
  const logout = useAuthStore((s) => s.logout);
  const isAdmin = useAuthStore((s) => s.isAdmin());

  return (
    <aside
      className={cn(
        "flex h-full w-64 shrink-0 flex-col border-r bg-background",
        className,
      )}
      data-testid="chat-sidebar"
    >
      <div className="border-b p-3">
        <Button
          className="w-full justify-start gap-2"
          variant="outline"
          onClick={() => {
            onNewChat();
            onNavigate?.();
          }}
        >
          <MessageSquarePlus className="h-4 w-4" />
          新对话
        </Button>
      </div>

      <div className="flex-1 overflow-y-auto p-2">
        {conversations.length === 0 ? (
          <p className="px-2 py-4 text-xs text-muted-foreground">暂无会话</p>
        ) : (
          conversations.map((conv) => (
            <Link
              key={conv.id}
              href={`/chat/${conv.id}`}
              onClick={() => onNavigate?.()}
              className={cn(
                "mb-1 block truncate rounded-lg px-3 py-2 text-sm hover:bg-accent",
                pathname === `/chat/${conv.id}` && "bg-accent font-medium",
              )}
            >
              {conv.title}
            </Link>
          ))
        )}
      </div>

      <div className="space-y-1 border-t p-3">
        <div className="mb-2 flex items-center gap-2 px-1">
          <Avatar
            src={user?.avatar_url ?? undefined}
            alt={user?.email ?? "user"}
            fallback={user?.email?.[0]}
            size={28}
            previewable
          />
          <p className="truncate text-xs text-muted-foreground">{user?.email}</p>
        </div>
        {isAdmin && (
          <Link
            href="/admin"
            onClick={() => onNavigate?.()}
            className={cn(
              "inline-flex h-9 w-full items-center justify-start gap-2 rounded-md px-3 text-sm font-medium hover:bg-accent hover:text-accent-foreground",
              pathname.startsWith("/admin") && "bg-accent",
            )}
            data-testid="admin-nav-link"
          >
            <Shield className="h-4 w-4" />
            管理后台
          </Link>
        )}
        <Link
          href="/knowledge"
          onClick={() => onNavigate?.()}
          className={cn(
            "inline-flex h-9 w-full items-center justify-start gap-2 rounded-md px-3 text-sm font-medium hover:bg-accent hover:text-accent-foreground",
            pathname.startsWith("/knowledge") && "bg-accent",
          )}
        >
          <BookOpen className="h-4 w-4" />
          知识库
        </Link>
        <Link
          href="/settings"
          onClick={() => onNavigate?.()}
          className={cn(
            "inline-flex h-9 w-full items-center justify-start gap-2 rounded-md px-3 text-sm font-medium hover:bg-accent hover:text-accent-foreground",
            pathname === "/settings" && "bg-accent",
          )}
        >
          <Settings className="h-4 w-4" />
          设置
        </Link>
        <Button
          variant="ghost"
          size="sm"
          className="w-full justify-start gap-2 text-red-600"
          onClick={() => {
            logout();
            router.push("/login");
          }}
        >
          <LogOut className="h-4 w-4" />
          退出登录
        </Button>
      </div>
    </aside>
  );
}
