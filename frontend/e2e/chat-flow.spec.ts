/**
 * End-to-end chat flow against the live backend (mock LLM mode).
 *
 * Prerequisite (the Playwright webServer launches frontend; backend must be up):
 *   cd backend && LLM_MOCK_MODE=always uvicorn app.main:app --reload --port 8000
 */

import { expect, test } from "@playwright/test";
import { ADMIN_EMAIL, ADMIN_PASS, login, waitForStreamFinished } from "./helpers";

test.describe.configure({ mode: "serial" });

test("login → new chat → stream reply with reasoning", async ({ page }) => {
  await login(page);

  await page.getByRole("button", { name: /新对话/ }).click();
  await expect(page).toHaveURL(/\/chat\/.+/, { timeout: 10_000 });

  await page.getByTestId("chat-input").fill("hello e2e");
  await page.getByTestId("chat-send-btn").click();

  const messages = page.getByTestId("chat-messages");
  await expect(messages).toContainText(/mock LLM|hello|RAG|mock/i, {
    timeout: 60_000,
  });
  await waitForStreamFinished(page);

  const reasoningBlock = messages.getByTestId("reasoning-block").last();
  if (await reasoningBlock.isVisible().catch(() => false)) {
    const content = reasoningBlock.getByTestId("reasoning-content");
    const toggle = reasoningBlock.getByTestId("reasoning-toggle");
    if (!(await content.isVisible().catch(() => false))) {
      await toggle.click();
    }
    await expect(content).toBeVisible({ timeout: 5_000 });
    await toggle.click();
    await expect(content).toBeHidden({ timeout: 5_000 });
    await toggle.click();
    await expect(content).toBeVisible({ timeout: 5_000 });
  }

  await expect(page.getByTestId("chat-error-banner")).toHaveCount(0);
});

test("wrong password shows inline error", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel(/邮箱|Email/i).fill(ADMIN_EMAIL);
  await page.getByLabel(/密码|Password/i).fill("wrong-password-xx");
  await page.getByRole("button", { name: /登录/ }).click();
  await expect(page.locator("text=/邮箱或密码错误|Invalid|失败|Unauthorized/")).toBeVisible({
    timeout: 10_000,
  });
});

test("loading a non-existent conversation surfaces an error banner", async ({ page }) => {
  await login(page);
  const ghost = "/chat/00000000-0000-0000-0000-000000000000";
  const [resp] = await Promise.all([
    page.waitForResponse(
      (r) => r.url().includes("/00000000-0000-0000-0000-000000000000/messages"),
      { timeout: 15_000 },
    ),
    page.goto(ghost),
  ]);
  expect(resp.status()).toBe(404);
  await expect(page.getByTestId("chat-error-banner")).toBeVisible({ timeout: 5_000 });
});
