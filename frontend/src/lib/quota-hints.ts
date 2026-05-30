import type { UserRole } from "@/types/auth";

/** Dev-only quota/rate-limit badges; super_admin always sees them. */
export function shouldShowQuotaHints(role: UserRole | undefined): boolean {
  if (role === "super_admin") return true;
  return process.env.NEXT_PUBLIC_SHOW_QUOTA_HINTS === "true";
}
