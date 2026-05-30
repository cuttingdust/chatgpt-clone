"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuthStore } from "@/stores/auth-store";

export function AuthGuard({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const user = useAuthStore((s) => s.user);
  const [hydrated, setHydrated] = useState(false);

  // Zustand persist hydrates from localStorage on the client after first paint.
  // Only act on the auth state once we've hydrated so we don't redirect away
  // before the persisted user has loaded (which would break direct-URL access).
  useEffect(() => {
    setHydrated(true);
  }, []);

  useEffect(() => {
    if (hydrated && !user) router.replace("/login");
  }, [hydrated, user, router]);

  const accessToken = useAuthStore((s) => s.accessToken);
  useEffect(() => {
    // Persisted user without refresh token (old sessions) — force re-login.
    if (hydrated && user && !accessToken) router.replace("/login");
  }, [hydrated, user, accessToken, router]);

  if (!hydrated || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center text-muted-foreground">
        加载中…
      </div>
    );
  }

  return <>{children}</>;
}
