import AxeBuilder from "@axe-core/playwright";
import { Pool } from "pg";
import { expect, type Page, test } from "./visitor";

const results = "[aria-label='Matching openings'] li";
// The nine internships of the test data. The start page leaves out jobs that ask for experience.
const ON_START_PAGE = 9;
const everything = "/?filters=%7B%7D";

/** Choose an option once the menu has settled. A click during its first moments would scroll the page instead. */
async function choose(page: Page, name: string, option: string) {
  await page.getByRole("combobox", { name }).click();
  const choice = page.getByRole("option", { name: option });
  await expect(choice).toBeInViewport({ ratio: 1 });
  await choice.click();
}

test("a guest types a request, sees filters and opens a listing", async ({ page }) => {
  const problems: string[] = [];
  page.on("console", (message) => message.type() === "error" && problems.push(message.text()));
  page.on("pageerror", (error) => problems.push(error.message));
  await page.goto("/");
  await expect(page.locator(results)).toHaveCount(ON_START_PAGE);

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
  await choose(page, "Sort", "Highest pay");
  await expect(page.locator(results).first()).toContainText("₹22,000");
  await choose(page, "Sort", "Oldest first");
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
  await page.goto(`/?filters=${encodeURIComponent(JSON.stringify({ topic: "software" }))}`);
  await expect(page.locator(results)).toHaveCount(25);
  await page.getByRole("button", { name: "Show more" }).click();
  await expect(page.locator(results)).toHaveCount(30);
  const ids = await page
    .locator(`${results} [data-listing]`)
    .evaluateAll((rows) => rows.map((row) => row.getAttribute("data-listing")));
  expect(new Set(ids).size).toBe(30);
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
  // The plain page brings its first openings with it, so this asks for another order.
  await page.goto(`/?filters=${encodeURIComponent('{"sort":"oldest"}')}`);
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
  await expect(page.locator(results)).toHaveCount(ON_START_PAGE);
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

test("an open page shows a new opening and drops a closed one", async ({ page }, info) => {
  // Each browser changes its own place, so that no other test sees the difference.
  const place = { chromium: "Kochi", phone: "Jaipur", firefox: "Nagpur", webkit: "Bhopal" }[
    info.project.name
  ];
  const database = new Pool({ connectionString: process.env.TEST_MIGRATION_DATABASE_URL, max: 1 });
  const add = async (title: string) => {
    const { rows } = await database.query(
      `INSERT INTO listings (feed_id, external_id, company, title, description, listing_url, apply_url, topics, cities,
         location_text, in_india, pay_status, warnings, content_hash, posted_at)
       SELECT feed_id, $1, company, $2, description, listing_url, apply_url, '{}', $3, '', true, pay_status, '[]', $1, now()
       FROM listings WHERE external_id = 'more-1' RETURNING id`,
      [`${title}-${place}-${Date.now()}`, title, [place]],
    );
    await database.query(
      "INSERT INTO listing_places (listing_id, city, state, lat, lon) VALUES ($1, '', '', $2, $3)",
      [rows[0].id, ...spot],
    );
    return rows[0].id;
  };
  const city = await (await page.request.get("/api/py/places")).json();
  expect(Object.keys(city.cities)).toContain(place);
  const spot = {
    Kochi: [9.94, 76.26],
    Jaipur: [26.92, 75.79],
    Nagpur: [21.15, 79.08],
    Bhopal: [23.25, 77.4],
  }[place as string] as number[];
  const first = await add("Opening that will close");
  await page.clock.install();
  await page.goto(`/?filters=${encodeURIComponent(JSON.stringify({ city: place }))}`);
  await expect(page.locator(results)).toContainText(["Opening that will close"]);
  await add("Opening that is new");
  await database.query("UPDATE listings SET closed_at = now() WHERE id = $1", [first]);
  await page.clock.runFor(61_000);
  await expect(page.locator(results).filter({ hasText: "Opening that will close" })).toHaveCount(0);
  await page.getByRole("button", { name: "Show 1 new opening" }).click();
  await expect(page.locator(results)).toContainText(["Opening that is new"]);
  await database.query("DELETE FROM listings WHERE $1 = ANY(cities)", [place]);
  await database.end();
});

for (const colorScheme of ["light", "dark"] as const) {
  test(`public pages have no accessibility faults (${colorScheme})`, async ({ page }) => {
    await page.emulateMedia({ colorScheme, reducedMotion: "reduce" });
    for (const path of ["/", "/profile", "/privacy", "/extension", "/nothing-here"]) {
      await page.goto(path);
      if (path === "/") await page.locator("[data-listing]").first().click();
      await page.waitForLoadState("networkidle");
      const { violations } = await new AxeBuilder({ page }).analyze();
      expect(violations.map(({ id, nodes }) => [path, id, nodes[0]?.html.slice(0, 200)])).toEqual([]);
    }
  });
}

test("the first openings come with the page, before any script runs", async ({ browser }) => {
  const context = await browser.newContext({ javaScriptEnabled: false });
  const page = await context.newPage();
  await page.goto("http://localhost:3123/");
  await expect(page.locator(results)).toHaveCount(ON_START_PAGE);
  await context.close();
});

test("the start page shows internships and fresher jobs, with a filter that can be removed", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.getByRole("combobox", { name: "Experience" })).toContainText("Student or fresher");
  await expect(page.locator(results)).toHaveCount(ON_START_PAGE);
  await page.getByRole("button", { name: "Clear all" }).click();
  await expect(page).toHaveURL(/filters=%7B%7D/);
  await expect(page.locator(results)).toHaveCount(25);
  await page.reload();
  await expect(page.locator(results)).toHaveCount(25);
  await expect(page.getByRole("combobox", { name: "Experience" })).toBeHidden();
});

test("more openings that arrive late do not mix into a newer search", async ({ page }) => {
  await page.route(/offset=25/, async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 1500));
    await route.continue().catch(() => undefined);
  });
  await page.goto(everything);
  await page.getByRole("button", { name: "Show more" }).first().click();
  const box = page.getByLabel("What are you looking for?");
  await box.fill("design internships");
  await box.press("Enter");
  await expect(page.locator(results)).toHaveCount(1);
  await page.waitForTimeout(2000);
  await expect(page.locator(results)).toHaveCount(1);
});

test("trying again repeats the request that failed", async ({ page }) => {
  let failures = 1;
  await page.route("**/api/py/understand", (route) =>
    failures-- > 0 ? route.fulfill({ status: 500, json: { detail: "It failed." } }) : route.continue(),
  );
  await page.goto("/");
  await page.getByLabel("What are you looking for?").fill("design internships");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("alert").getByText("It failed.")).toBeVisible();
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.locator(results)).toHaveCount(1);
  await expect(page.locator(results)).toContainText("Design Intern");
});

test("the keyboard returns to the opening after its details close, and cannot leave them on a phone", async ({
  page,
}, info) => {
  await page.goto("/");
  const row = page.locator(results).nth(2).getByRole("button");
  await row.focus();
  await page.keyboard.press("Enter");
  const details = page.getByRole("complementary", { name: "Opening details" });
  await expect(details.getByRole("heading").first()).toBeVisible();
  await expect(details).toBeFocused();
  if (info.project.name === "phone") {
    for (let presses = 0; presses < 15; presses++) await page.keyboard.press("Tab");
    expect(await details.evaluate((panel) => panel.contains(document.activeElement))).toBe(true);
  }
  await page.keyboard.press("Escape");
  await expect(row).toBeFocused();
});

test("the details name the opening at once, before the full text arrives", async ({ page }) => {
  await page.goto("/");
  await page.route(/\/api\/py\/listings\/\d+$/, async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 1500));
    await route.continue();
  });
  const row = page.locator("[data-listing]").first();
  const title = (await row.innerText()).split("\n")[0];
  await row.click();
  const panel = page.getByRole("complementary", { name: "Opening details" });
  await expect(panel.getByRole("heading", { name: title })).toBeVisible({ timeout: 1000 });
  await expect(panel).toHaveAttribute("aria-busy", "true");
  await expect(panel).toHaveAttribute("aria-busy", "false");
});

test("the place filter takes older city names and states", async ({ page }) => {
  await page.goto("/");
  const choose = async (place: string) => {
    await page
      .getByRole("button", { name: /^(Place|Within|In )/ })
      .first()
      .click();
    await page.getByLabel("City or state").fill(place);
    // The panel moves with the page, so a click that has to scroll first can land beside it.
    await page.getByLabel("City or state").press("Enter");
  };
  await choose("Bangalore");
  await expect(page.getByRole("button", { name: "Within 50 km of Bengaluru" })).toBeVisible();
  await expect(page.getByLabel("City or state")).toBeHidden();
  await choose("gujarat");
  await expect(page.getByRole("button", { name: "In Gujarat" })).toBeVisible();
  await expect(page.getByLabel("City or state")).toBeHidden();
  await choose("Atlantis");
  await expect(page.getByText("That place is not in our list.")).toBeVisible();
});

test("a place chosen before the list of places has loaded still works", async ({ page }) => {
  let failOnce = true;
  await page.route("**/api/py/places", async (route) => {
    if (failOnce) {
      failOnce = false;
      return route.fulfill({ status: 503, json: { detail: "Not now." } });
    }
    await new Promise((resolve) => setTimeout(resolve, 1500));
    return route.continue();
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Place", exact: true }).click();
  await page.getByLabel("City or state").fill("Bangalore");
  await page.getByRole("button", { name: "Show openings here" }).click();
  await expect(page.getByRole("button", { name: "Within 50 km of Bengaluru" })).toBeVisible();
});

test("going back keeps the search that is in the address", async ({ page }) => {
  await page.goto("/");
  const box = page.getByLabel("What are you looking for?");
  await box.fill("marketing internships");
  await box.press("Enter");
  await expect(page).toHaveURL(/marketing/);
  const titles = page.locator("[data-listing]");
  await expect(titles.first()).toContainText("Marketing");
  const before = await titles.allInnerTexts();
  await page.getByRole("link", { name: "Privacy" }).click();
  await expect(page.getByRole("heading", { level: 1, name: /privacy/i })).toBeVisible();
  await page.goBack();
  await expect(page).toHaveURL(/marketing/);
  await expect(titles).toHaveCount(before.length);
  await expect(titles.first()).toContainText("Marketing");
});

test("near me points to the location button", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("What are you looking for?").fill("internships near me");
  await page.keyboard.press("Enter");
  await expect(page.getByText("To search near you, choose Place")).toBeVisible();
});

test("searching near the device keeps its position out of every address", async ({ page, context }) => {
  await context.grantPermissions(["geolocation"]);
  await context.setGeolocation({ latitude: 23.0258, longitude: 72.5873 });
  await page.goto("/");
  await page.getByRole("button", { name: "Place", exact: true }).click();
  const asked = page.waitForRequest((request) => request.url().includes("/api/py/listings?"));
  await page.getByRole("button", { name: "Use my location" }).click();
  const request = await asked;
  expect(request.headers()["x-position"]).toBe("23.03,72.59");
  expect(request.url()).not.toContain("23.0");
  expect(page.url()).not.toContain("23.0");
  await expect(page.getByRole("button", { name: /Within 50 km of you/ })).toBeVisible();
});
