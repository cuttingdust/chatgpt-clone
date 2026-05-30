import { describe, expect, it } from "vitest";
import { assignableRoles, canManageUser } from "@/types/admin-user";
import type { AdminUser } from "@/types/admin-user";

const baseUser: AdminUser = {
  id: "u1",
  email: "a@test.local",
  role: "user",
  is_active: true,
  created_at: "2026-01-01T00:00:00Z",
};

describe("admin-user helpers", () => {
  it("super_admin can assign all roles", () => {
    expect(assignableRoles("super_admin")).toEqual(["user", "admin", "super_admin"]);
  });

  it("admin can only assign user role", () => {
    expect(assignableRoles("admin")).toEqual(["user"]);
  });

  it("admin can manage regular users only", () => {
    expect(canManageUser("admin", baseUser)).toBe(true);
    expect(canManageUser("admin", { ...baseUser, role: "admin" })).toBe(false);
    expect(canManageUser("super_admin", { ...baseUser, role: "admin" })).toBe(true);
  });
});
