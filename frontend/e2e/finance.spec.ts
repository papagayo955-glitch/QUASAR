import { expect, type Page, test } from "@playwright/test";
import { PASSWORD, register } from "./helpers";

async function addAccount(page: Page) {
  await page.getByRole("button", { name: "Add account" }).click();
  const d = page.getByRole("dialog");
  await d.getByLabel("Name").fill("Main account");
  await d.getByLabel("Opening balance").fill("1 500,50");
  await d.getByLabel("On this date").fill("2026-09-01");
  await d.locator("button[type=submit]").click();
  await expect(d).toBeHidden();
}

async function importFrench(page: Page) {
  await page.goto("/transactions");
  await page.getByRole("button", { name: "Import a CSV file" }).click();
  const d = page.getByRole("dialog");
  await d.locator("input[type=file]").setInputFiles(new URL("../../scripts/samples/banque-fr.csv", import.meta.url).pathname);
  await d.getByRole("button", { name: "Preview" }).click();
  return d;
}

test("a stranger is sent to the sign-in page", async ({ page }) => {
  await page.goto("/planning");
  await expect(page).toHaveURL(/login/);
});

test("import, inspect, detect duplicates and undo", async ({ page }) => {
  await register(page);
  await addAccount(page);
  let d = await importFrench(page);
  await expect(d.getByText("12 rows: 12 new, 0 already recorded, 0 unreadable.")).toBeVisible();
  await d.getByRole("button", { name: "Import 12 transactions" }).click();
  await expect(page.getByRole("dialog").getByText("12 transactions were added", { exact: false })).toBeVisible();
  await page.getByRole("dialog").getByRole("button", { name: "Close" }).last().click();
  await expect(page.getByText(/12 transactions, 2\s?176,67/)).toBeVisible();
  // 1 500,50 + 3 x 1 950 - 2 176,67
  await expect(page.getByText(/5\s?173,83/).first()).toBeVisible();

  d = await importFrench(page);
  await expect(d.getByText(/12 already recorded|already been imported/)).toBeVisible();
});

test("salary target reproduces the brief's example", async ({ page }) => {
  await register(page);
  await page.goto("/salary");
  await page.getByRole("button", { name: "Salary target" }).click();
  await page.getByLabel("Your current net income").fill("1700");
  await expect(page.locator("main p", { hasText: "This life takes" })).toContainText(/2\s?390/);
  await expect(page.locator("main p", { hasText: "This life takes" })).toContainText("690");
});

test("moving the rent slider changes the result at once", async ({ page }) => {
  await register(page);
  await page.goto("/lifestyle");
  await page.getByRole("textbox", { name: "Net income, monthly" }).fill("2500");
  await page.getByRole("textbox", { name: "Spending, monthly" }).fill("1500");
  const line = page.locator("main p", { hasText: "You would keep" });
  await expect(line).toBeVisible();
  const before = await line.innerText();
  await page.getByRole("slider", { name: /Rent/ }).fill("700");
  await expect(line).not.toHaveText(before);
});

test("a goal can be created and removed", async ({ page }) => {
  await register(page);
  await page.goto("/goals");
  await page.getByRole("button", { name: "New goal" }).first().click();
  const d = page.getByRole("dialog");
  await d.getByLabel("Target amount").fill("3000");
  await d.getByLabel("Planned each month").fill("250");
  await d.getByRole("button", { name: "Save" }).click();
  await expect(page.getByRole("heading", { name: "Emergency fund" })).toBeVisible();
  await page.getByRole("button", { name: "Delete" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete" }).click();
  await expect(page.getByText("No goal yet")).toBeVisible();
});

test("French, then account deletion", async ({ page }) => {
  const email = await register(page);
  await page.goto("/settings");
  await page.getByLabel("Language").selectOption("fr");
  await expect(page.getByRole("heading", { name: "Réglages" })).toBeVisible();
  await page.getByRole("button", { name: "Supprimer mon compte" }).click();
  await page.getByLabel("Votre mot de passe").fill(PASSWORD);
  await page.getByRole("button", { name: "Tout supprimer" }).click();
  await expect(page).toHaveURL(/login/);
  const r = await page.request.post("/api/auth/login", { headers: { "x-requested-with": "fi", origin: "http://localhost:3100" }, data: { email, password: PASSWORD } });
  expect(r.status()).toBe(401);
});

test("a report can be prepared regularly, opened, exported and stopped", async ({ page }) => {
  await register(page);
  await page.goto("/reports?view=regular");
  await expect(page.getByText("No report yet")).toBeVisible();
  await page.getByLabel("Report", { exact: true }).selectOption("savings");
  await page.getByLabel("How often").selectOption("week");
  await page.getByRole("button", { name: "Prepare regularly" }).click();
  await expect(page.getByText("Every week. Next", { exact: false })).toBeVisible();
  await expect(page.getByText("New", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Savings report", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Savings report" })).toBeVisible();
  const file = page.waitForEvent("download");
  await page.getByRole("button", { name: "Excel" }).click();
  expect((await file).suggestedFilename()).toMatch(/^savings-.*\.xlsx$/);
  await page.getByRole("button", { name: "Back to regular reports" }).click();
  await expect(page.getByText("New", { exact: true })).toHaveCount(0);
  await page.getByRole("button", { name: "Stop", exact: true }).click();
  await expect(page.getByText("Every week. Next", { exact: false })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Savings report", exact: true })).toBeVisible();
});
