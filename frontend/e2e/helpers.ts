import { expect, type Page } from "@playwright/test";

export const PASSWORD = "a-long-test-password";

export async function register(page: Page) {
  const email = `t${Date.now()}${Math.random().toString(36).slice(2, 8)}@example.com`;
  await page.goto("/login");
  await page.getByRole("button", { name: "Create an account" }).click();
  await page.getByLabel("Name").fill("Test");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Start with your own numbers" })).toBeVisible();
  return email;
}
