import type { UserRole } from "@/types/auth";

/** Admin user row — matches backend UserPublic */
export interface AdminUser {
  id: string;
  email: string;
  role: UserRole;
  is_active: boolean;
  avatar_url?: string | null;
  created_at: string;
  last_login_at?: string | null;
}

export interface AdminUserUpdatePayload {
  role?: UserRole;
  is_active?: boolean;
}

export const ROLE_LABELS: Record<UserRole, string> = {
  super_admin: "超级管理员",
  admin: "管理员",
  user: "普通用户",
};

export function roleBadgeClass(role: UserRole): string {
  if (role === "super_admin") {
    return "bg-purple-100 text-purple-800 dark:bg-purple-900/40 dark:text-purple-300";
  }
  if (role === "admin") {
    return "bg-blue-100 text-blue-800 dark:bg-blue-900/40 dark:text-blue-300";
  }
  return "bg-muted text-muted-foreground";
}

export function assignableRoles(actorRole: UserRole): UserRole[] {
  if (actorRole === "super_admin") return ["user", "admin", "super_admin"];
  return ["user"];
}

export function canManageUser(actorRole: UserRole, target: AdminUser): boolean {
  if (actorRole === "super_admin") return true;
  if (actorRole === "admin") return target.role === "user";
  return false;
}
