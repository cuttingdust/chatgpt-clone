import { Activity, BarChart3, ClipboardList, Cpu, CreditCard, Users, type LucideIcon } from "lucide-react";

export interface AdminNavItem {
  href: string;
  label: string;
  icon: LucideIcon;
  /** Shown in nav but not yet implemented */
  comingSoon?: boolean;
}

export const ADMIN_NAV: AdminNavItem[] = [
  { href: "/admin/health", label: "健康看板", icon: Activity },
  { href: "/admin/users", label: "用户管理", icon: Users },
  { href: "/admin/models", label: "模型与密钥", icon: Cpu },
  { href: "/admin/usage", label: "用量报表", icon: BarChart3 },
  { href: "/admin/billing", label: "计费与套餐", icon: CreditCard },
  { href: "/admin/audit", label: "审计日志", icon: ClipboardList },
];
