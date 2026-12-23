import { expect, test } from "./visitor";

const results = "[aria-label='Matching openings'] li";

test("a guest types a request, sees filters and opens a listing", async ({ page }) => {
  const problems: string[] = [];
  page.on("console", (message) => message.type() === "error" && problems.push(message.text()));
  page.on("pageerror", (error) => problems.push(error.message));
  await page.goto("/");
  await expect(page.locator(results)).toHaveCount(25);

  await page.getByLabel("What are you looking for?").fill("paid ai internships near ahmedebad");
  await page.keyboard.press("Enter");
  await expect(page.getByText("Read “ahmedebad” as “Ahmedabad”.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Within 50 km of Ahmedabad" })).toBeVisible();
  await expect(page.locator(results)).toHaveCount(2);
  await expect(page.locator(results).first()).toContainText("AI Intern");
  await expect(page.locator(results).first()).toContainText("₹15,000 a month");
  const unstated = page.getByLabel("Openings that leave something out").locator("li");
  await expect(unstated).toHaveCount(1);
  await expect(unstated).toContainText("Pay not stated");

  await page.locator(results).first().getByRole("button").click();
  const details = page.getByRole("complementary", { name: "Opening details" });
  await expect(details.getByRole("heading", { name: "AI Intern" })).toBeVisible();
  await expect(details.getByRole("link", { name: /application page/ })).toHaveAttribute(
    "href",
    /jobs\.lever\.co/,
  );
  await page.keyboard.press("Escape");
  await expect(details).toBeHidden();
  expect(problems).toEqual([]);
});

test("a follow-up changes the current search", async ({ page }) => {
  await page.goto("/");
  const box = page.getByLabel("What are you looking for?");
  await box.fill("ai internships near ahmedabad");
  await box.press("Enter");
  await expect(page.locator(results)).toHaveCount(3);
  await box.fill("only remote ones");
  await box.press("Enter");
  await expect(page.locator(results)).toHaveCount(1);
  await expect(page.locator(results)).toContainText("Computer Vision Intern");
});

test("sorting by pay and by oldest, with missing dates last", async ({ page }) => {
  await page.goto(`/?filters=${encodeURIComponent(JSON.stringify({ kind: "internship" }))}`);
  await expect(page.locator(results)).toHaveCount(9);
  await expect(page.locator(results).last()).toContainText("Date not stated");
  await page.getByRole("combobox", { name: "Sort" }).click();
  await page.getByRole("option", { name: "Highest pay" }).click();
  await expect(page.locator(results).first()).toContainText("₹22,000");
  await page.getByRole("combobox", { name: "Sort" }).click();
  await page.getByRole("option", { name: "Oldest first" }).click();
  await expect(page.locator(results).first()).toContainText("Data Entry Intern");
  await expect(page.locator(results).last()).toContainText("Date not stated");
});

test("no results offers changes with counts, and never widens by itself", async ({ page }) => {
  await page.goto(
    `/?filters=${encodeURIComponent(JSON.stringify({ kind: "internship", topic: "design", city: "Surat" }))}`,
  );
  await expect(page.getByText("Nothing matches all of these filters right now.")).toBeVisible();
  await page.getByRole("button", { name: "Search all of India (1)" }).click();
  await expect(page.locator(results)).toHaveCount(1);
  await expect(page.locator(results)).toContainText("Design Intern");
});

test("show more adds the next page without repeats", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator(results)).toHaveCount(25);
  await page.getByRole("button", { name: "Show more" }).click();
  await expect(page.locator(results)).toHaveCount(39);
  const ids = await page
    .locator(`${results} [data-listing]`)
    .evaluateAll((rows) => rows.map((row) => row.getAttribute("data-listing")));
  expect(new Set(ids).size).toBe(39);
});

test("a listing that asks for a fee shows a warning with the reason", async ({ page }) => {
  await page.goto(`/?filters=${encodeURIComponent(JSON.stringify({ city: "Delhi" }))}`);
  await page.locator(results).first().getByRole("button").click();
  await expect(page.getByText("Check this before you apply")).toBeVisible();
  await expect(page.getByText("This is a warning from fixed rules")).toBeVisible();
});

test("a failed search says so and can be tried again", async ({ page }) => {
  let isDown = true;
  await page.route("**/api/py/listings?*", (route) =>
    isDown
      ? route.fulfill({
          status: 500,
          json: { detail: "Something went wrong on our side. Please try again." },
        })
      : route.continue(),
  );
  await page.goto("/");
  await expect(page.getByRole("alert").getByText("Something went wrong")).toBeVisible();
  isDown = false;
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.locator(results)).toHaveCount(25);
});

test("pages for guests: sign-in prompts, privacy and 404", async ({ page }) => {
  for (const path of ["/interested", "/apply", "/tracker", "/profile", "/admin"]) {
    await page.goto(path);
    await expect(page.getByRole("button", { name: "Sign in with Google" })).toBeVisible();
  }
  await page.goto("/privacy");
  await expect(page.getByRole("heading", { name: "Privacy" })).toBeVisible();
  const missing = await page.goto("/nothing-here");
  expect(missing?.status()).toBe(404);
  await expect(page.getByRole("heading", { name: "This page does not exist" })).toBeVisible();
});

test("a search sent before the scripts load still works", async ({ page }) => {
  await page.goto("/?q=design+internships");
  await expect(page.getByLabel("What are you looking for?")).toHaveValue("design internships");
  await expect(page.locator(results)).toHaveCount(1);
  await expect(page.locator(results)).toContainText("Design Intern");
});

test("asking twice quickly shows only the last answer", async ({ page }) => {
  let isFirst = true;
  await page.route("**/api/py/understand", async (route) => {
    if (isFirst) {
      isFirst = false;
      await new Promise((resolve) => setTimeout(resolve, 1500));
    }
    await route.continue().catch(() => undefined);
  });
  await page.goto("/");
  await expect(page.locator(results)).toHaveCount(25);
  const box = page.getByLabel("What are you looking for?");
  await box.fill("marketing internships");
  await box.press("Enter");
  await box.fill("design internships");
  await box.press("Enter");
  await expect(page.locator(results)).toHaveCount(1);
  await expect(page.locator(results)).toContainText("Design Intern");
  await page.waitForTimeout(2000);
  await expect(page.locator(results)).toContainText("Design Intern");
});
