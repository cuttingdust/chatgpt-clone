/**
 * Phase 5.C E2E — tools, speech UI, model picker, mobile shell.
 *
 * Prerequisite: backend on :8000 (calculator agent works without LLM mock).
 */

import { expect, test } from "@playwright/test";
import { login, startNewChat, waitForStreamFinished } from "./helpers";

test.describe.configure({ mode: "serial" });

test("calculator message shows tool call block", async ({ page }) => {
  await login(page);
  await startNewChat(page);

  await page.getByTestId("chat-input").fill("计算 99+1");
  await page.getByTestId("chat-send-btn").click();

  const messages = page.getByTestId("chat-messages");
  await expect(messages.getByTestId("tool-call-block").first()).toBeVisible({
    timeout: 60_000,
  });
  await expect(messages).toContainText(/100/, { timeout: 60_000 });
  await waitForStreamFinished(page);
});

test("chat input exposes voice and read-aloud affordances", async ({ page }) => {
  await login(page);
  await startNewChat(page);

  await expect(page.getByTestId("chat-voice-btn")).toBeVisible();
  await page.getByTestId("chat-input").fill("phase5 ui smoke");
  await page.getByTestId("chat-send-btn").click();

  await expect(page.getByTestId("chat-messages")).not.toBeEmpty({ timeout: 60_000 });
  await waitForStreamFinished(page);
  await expect(page.getByTestId("read-aloud-btn").first()).toBeVisible({ timeout: 10_000 });
});

test("model picker opens via portal", async ({ page }) => {
  await login(page);
  await startNewChat(page);

  await page.getByTestId("model-picker-trigger").click();
  await expect(page.getByTestId(/^model-option-/).first()).toBeVisible({ timeout: 5_000 });
});

test("mobile menu toggles sidebar drawer", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await login(page);

  const sidebar = page.getByTestId("chat-sidebar");
  await expect(sidebar).not.toBeInViewport();

  await page.getByTestId("chat-menu-btn").click();
  await expect(sidebar).toBeInViewport({ timeout: 5_000 });

  await page.getByTestId("chat-sidebar-backdrop").click({ force: true });
  await expect(sidebar).not.toBeInViewport({ timeout: 5_000 });
});
