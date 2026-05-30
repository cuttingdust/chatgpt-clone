import { expect, type Page } from "@playwright/test";

export const ADMIN_EMAIL = "admin@test.local";
export const ADMIN_PASS = "Admin@123456";

export async function login(page: Page) {
  await page.goto("/login");
  await page.getByLabel(/邮箱|Email/i).fill(ADMIN_EMAIL);
  await page.getByLabel(/密码|Password/i).fill(ADMIN_PASS);
  await page.getByRole("button", { name: /登录/ }).click();
  await page.waitForURL(/\/chat/, { timeout: 15_000 });
}

export async function startNewChat(page: Page) {
  await page.getByRole("button", { name: /新对话/ }).click();
  await expect(page).toHaveURL(/\/chat\/.+/, { timeout: 10_000 });
}

/** While streaming, send is replaced by a stop button; wait until send reappears. */
export async function waitForStreamFinished(page: Page, timeout = 60_000) {
  await expect(page.getByTestId("chat-send-btn")).toBeVisible({ timeout });
}
