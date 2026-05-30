"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { AuthGuard } from "@/components/auth/auth-guard";
import { useAuthStore } from "@/stores/auth-store";

export function AdminGuard({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const isAdmin = useAuthStore((s) => s.isAdmin());
  const [hydrated, setHydrated] = useState(false);

  useEffect(() => {
    setHydrated(true);
  }, []);

  useEffect(() => {
    if (hydrated && !isAdmin) router.replace("/chat");
  }, [hydrated, isAdmin, router]);

  return (
    <AuthGuard>
      {!hydrated || !isAdmin ? (
        <div className="flex min-h-screen items-center justify-center text-muted-foreground">
          加载中…
        </div>
      ) : (
        children
      )}
    </AuthGuard>
  );
}
