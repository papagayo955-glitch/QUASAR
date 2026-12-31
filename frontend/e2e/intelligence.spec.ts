import { expect, type Page, test } from "@playwright/test";
import { register } from "./helpers";

async function agree(page: Page, path: string) {
  await page.goto(path);
  await page.getByRole("button", { name: "I agree, start" }).click();
  await expect(page.getByRole("button", { name: "I agree, start" })).toBeHidden();
}

test("nothing about ideas is available before consent, world events are", async ({ page }) => {
  await register(page);
  for (const path of ["/worldview", "/library", "/learn", "/companion"]) {
    await page.goto(path);
    await expect(page.getByRole("heading", { name: "Before you write down what you think" })).toBeVisible();
  }
  await page.goto("/observatory");
  await expect(page.getByText("No news has been fetched yet")).toBeVisible();
});

test("a conversation leads to a position only when it is saved, and it can be erased", async ({ page }) => {
  await register(page);
  await agree(page, "/worldview");
  await page.getByRole("button", { name: "Ask me something" }).click();
  await page.getByLabel("Your answer").fill("I think a claim is true only when we can test it, because untested claims are often wrong.");
  await page.getByRole("button", { name: "Answer", exact: true }).click();
  await expect(page.getByText("I think a claim is true only when we can test it", { exact: false }).first()).toBeVisible();
  await expect(page.getByLabel("Your answer")).toHaveValue("");
  await page.goto("/worldview?view=profile");
  await expect(page.getByText("Our claims need tests")).toHaveCount(0);
  await page.getByRole("button", { name: "Write one" }).first().click();
  const d = page.getByRole("dialog");
  await d.getByLabel("Topic").fill("Knowledge");
  await d.getByLabel("Your position, in your words").fill("Our claims need tests");
  await d.getByRole("button", { name: "Save" }).click();
  await expect(d).toBeHidden();
  await expect(page.getByText("Our claims need tests")).toBeVisible();
  await page.goto("/worldview?view=memory");
  await page.getByRole("button", { name: "Erase all of it" }).click();
  await page.getByRole("dialog").getByRole("textbox").fill("ERASE");
  await page.getByRole("dialog").getByRole("button", { name: "Erase", exact: true }).click();
  await expect(page.getByRole("button", { name: "I agree, start" })).toBeVisible();
});

test("a work entered by hand holds notes with a page", async ({ page }) => {
  await register(page);
  await agree(page, "/library");
  await page.getByRole("button", { name: "Add a work" }).first().click();
  const d = page.getByRole("dialog");
  await d.getByRole("button", { name: "Enter it by hand" }).click();
  await d.getByLabel("Title", { exact: true }).fill("My own reader");
  await d.getByRole("button", { name: "Add", exact: true }).click();
  await expect(page.getByRole("heading", { name: "My own reader" })).toBeVisible();
  await page.getByLabel("Text", { exact: true }).fill("Duty is not habit.");
  await page.getByLabel("Page", { exact: true }).fill("12");
  await page.getByRole("button", { name: "Add note" }).click();
  await expect(page.getByText("Duty is not habit.")).toBeVisible();
  await expect(page.getByText(/page 12/)).toBeVisible();
});

test("the analysis of an argument appears only after an attempt", async ({ page }) => {
  await register(page);
  await agree(page, "/learn?exercise=a_induction");
  await expect(page.getByText("One reconstruction")).toHaveCount(0);
  await page.getByLabel("The premises").fill("Every past day had a sunrise");
  await page.getByLabel("The conclusion").fill("Tomorrow will have one");
  await page.getByRole("button", { name: "Compare with the analysis" }).click();
  await expect(page.getByText("One reconstruction")).toBeVisible();
});

test("the companion answers in both modes", async ({ page }) => {
  await register(page);
  await agree(page, "/companion");
  await page.getByRole("main").getByRole("textbox").fill("Compare Kant and Hume");
  await page.getByRole("button", { name: "Send" }).click();
  await expect(page.getByText("Kant took up Hume's challenge", { exact: false })).toBeVisible();
  await page.getByRole("button", { name: "Critical challenge" }).click();
  await page.getByRole("main").getByRole("textbox").fill("Morality is only what a society agrees on, because every culture has its own rules.");
  await page.getByRole("button", { name: "Send" }).click();
  await expect(page.getByText("Sweeping claim", { exact: false })).toBeVisible();
});

test("fields can be removed, put back and added", async ({ page }) => {
  await register(page);
  await page.goto("/observatory");
  await page.getByText("Add or remove fields").click();
  await page.getByRole("button", { name: "Remove Space and astronomy" }).click();
  await expect(page.getByLabel("Field", { exact: true }).locator("option", { hasText: "Space and astronomy" })).toHaveCount(0);
  await page.getByRole("button", { name: "Put back Space and astronomy" }).click();
  await expect(page.getByRole("button", { name: "Remove Space and astronomy" })).toBeVisible();
  await page.getByLabel("New field").fill("Water");
  await page.getByLabel("Words to look for, separated by commas").fill("river, drinking water");
  await page.getByRole("button", { name: "Add", exact: true }).click();
  await expect(page.getByLabel("Field", { exact: true }).locator("option", { hasText: "Water" })).toHaveCount(1);
});

test("the knowledge map opens an idea with its sources", async ({ page }) => {
  await register(page);
  await agree(page, "/knowledge?concept=kant");
  await expect(page.getByRole("heading", { name: "Immanuel Kant" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Stanford Encyclopedia of Philosophy" }).first()).toHaveAttribute("href", /^https:\/\/plato\.stanford\.edu/);
});
