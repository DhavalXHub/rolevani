import { fileURLToPath } from "node:url";
import AxeBuilder from "@axe-core/playwright";
import { Pool } from "pg";
import { signInAs } from "./signIn";
import { expect, type Page, test } from "./visitor";

const resume = fileURLToPath(new URL("../../api/tests/files/resume.pdf", import.meta.url));

async function confirmProfile(page: Page) {
  await page.goto("/profile");
  await page.getByRole("checkbox", { name: /Store my resume/ }).check();
  await page.getByLabel("Resume file").setInputFiles(resume);
  await expect(page.getByText("We filled the empty fields from your resume.")).toBeVisible();
  await expect(page.getByLabel("Skills")).toHaveValue(/Python, SQL/);
  await page.getByRole("button", { name: "Everything here is correct" }).click();
  await expect(page.getByText("Your profile is confirmed.")).toBeVisible();
}

async function save(page: Page, city: string) {
  await page.goto(`/?filters=${encodeURIComponent(JSON.stringify({ kind: "internship", city }))}`);
  await page.locator("[data-listing]").first().click();
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByRole("link", { name: "Saved. Prepare it" })).toBeVisible();
}

test("profile, match reasons, saving and preparing two applications together", async ({ page }) => {
  await signInAs(page, "Asha");
  await confirmProfile(page);
  await save(page, "Mumbai");
  await expect(page.getByText(/out of 100 for your profile/)).toBeVisible();
  await save(page, "Surat");
  await page.goto("/interested");
  await expect(page.getByRole("checkbox")).toHaveCount(2);
  for (const box of await page.getByRole("checkbox").all()) await box.check();
  await page.getByRole("button", { name: "Prepare 2 applications" }).click();
  await page.waitForURL("**/apply");
  await expect(page.getByLabel("Your note")).toHaveValue(/I am interested in the/);
  // Looking at the other application must not lose what was typed here.
  await page.getByLabel("Your note").fill("My own words, not saved yet.");
  const listed = page.getByRole("navigation", { name: "Applications" }).getByRole("button");
  await listed.nth(1).click();
  await expect(page.getByLabel("Your note")).toHaveValue(/I am interested in the/);
  await listed.nth(0).click();
  await expect(page.getByLabel("Your note")).toHaveValue("My own words, not saved yet.");
  // Nor must a look at another page.
  await page.getByRole("link", { name: "Profile" }).click();
  await expect(page.getByRole("heading", { name: "Profile" })).toBeVisible();
  await page.getByRole("link", { name: "Apply", exact: true }).click();
  await expect(page.getByLabel("Your note")).toHaveValue("My own words, not saved yet.");
  await page.getByText("Where each claim in the draft comes from").click();
  await expect(page.getByText("B.Tech in Computer Engineering").first()).toBeVisible();
});

test("applying by email shows the exact message and offers Gmail", async ({ page }) => {
  await signInAs(page, "Bilal");
  await confirmProfile(page);
  await save(page, "Pune");
  await page.getByRole("link", { name: "Saved. Prepare it" }).click();
  await page.getByLabel("Subject").fill("My own subject");
  await page.getByRole("button", { name: "Write a draft from my profile" }).click();
  await expect(page.getByLabel("Your note")).not.toHaveValue("");
  await expect(page.getByLabel("Subject")).toHaveValue("My own subject");
  await page.getByLabel("Your note").fill("I would like to join your marketing team.");
  await expect(page.getByRole("button", { name: "Review the email" })).toBeHidden();
  await page.getByRole("button", { name: "Save changes" }).click();
  await page.getByRole("button", { name: "Review the email" }).click();
  const message = page.getByLabel("The email that will be sent");
  await expect(message).toContainText("jobs@acme.test");
  await expect(message).toContainText("I would like to join your marketing team.");
  await expect(message).toContainText("resume.pdf");
  await expect(message.getByRole("link", { name: "Open in Gmail" })).toHaveAttribute(
    "href",
    /^https:\/\/mail\.google\.com\/mail\/\?.*jobs%40acme\.test/,
  );
  await message.getByRole("button", { name: "I sent it" }).click();
  await expect(page.getByText("Marked as applied.")).toBeVisible();
  await expect(page.getByRole("button", { name: /Marketing Intern/ })).toHaveAttribute(
    "aria-current",
    "true",
  );
  await page.goto("/tracker");
  await expect(page.getByRole("combobox", { name: "Status of Marketing Intern" })).toContainText("Applied");
});

test("applying on a site: the link, copy buttons, and applied only when confirmed", async ({
  page,
  context,
}) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await signInAs(page, "Chitra");
  await confirmProfile(page);
  await save(page, "Mumbai");
  await page.getByRole("link", { name: "Saved. Prepare it" }).click();
  await expect(page.getByRole("link", { name: "Open the application page" })).toHaveAttribute(
    "href",
    "https://acme.recruitee.com/o/on-site",
  );
  await page.getByRole("button", { name: "Copy phone" }).click();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe("+91 98765 43210");
  await page.goto("/tracker");
  const status = page.getByRole("combobox", { name: "Status of Design Intern" });
  await expect(status).toContainText("Interested");
  await page.getByRole("link", { name: "Design Intern" }).click();
  await page.getByRole("button", { name: "I submitted it" }).click();
  await page.goto("/tracker");
  await expect(status).toContainText("Applied");
});

test("a form listing explains the extension when it is missing", async ({ page }) => {
  await signInAs(page, "Dev");
  await confirmProfile(page);
  await save(page, "Surat");
  await page.getByRole("link", { name: "Saved. Prepare it" }).click();
  await page.waitForURL("**/apply?id=*");
  await page.getByRole("button", { name: "Fill the form for me", exact: true }).click();
  await expect(page.getByText("Filling forms needs the Rolevani browser extension.")).toBeVisible();
});

test("a pasted listing with an email address becomes an email application", async ({ page }) => {
  await signInAs(page, "Esha");
  await page.goto("/interested");
  await page.getByRole("button", { name: "Paste a listing" }).click();
  await page.getByLabel("Title").fill("Content Writing and Social Media Intern for the Student Magazine");
  await page.getByLabel("Company").fill("Small Studio");
  await page
    .getByLabel("Text of the listing")
    .fill("Write for our blog for two months. To apply, send your resume to hello@studio.test.");
  await page.getByRole("button", { name: "Save listing" }).click();
  await expect(page.getByText("Pay not stated").or(page.getByText("Not stated"))).toBeVisible();
  await expect(page.getByText("Apply from here")).toBeVisible();
  // A long title once squeezed this button until it read "Remo...".
  await page.setViewportSize({ width: 360, height: 740 });
  const remove = page.getByRole("button", { name: "Remove" }).first();
  await expect(remove).toBeVisible();
  expect(
    await remove.evaluate((button) =>
      [button, ...button.querySelectorAll("*")].some(
        (part) => part.scrollWidth > part.clientWidth + 1 && part.clientWidth > 0,
      ),
    ),
  ).toBe(false);
});

test("a damaged resume gives a clear message", async ({ page }) => {
  await signInAs(page, "Farah");
  await page.goto("/profile");
  await page.getByRole("checkbox", { name: /Store my resume/ }).check();
  await page.getByLabel("Resume file").setInputFiles({
    name: "broken.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("%PDF-1.7 broken"),
  });
  await expect(page.getByRole("alert").getByText("The PDF could not be read.")).toBeVisible();
});

test("the admin sees admin controls and other users do not", async ({ page, browser }) => {
  await signInAs(page, "Admin", "admin@example.test");
  await page.goto("/admin");
  await expect(page.getByRole("switch", { name: "Sending email" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Admin" })).toBeVisible();
  const other = await browser.newPage();
  await signInAs(other, "Gita");
  await other.goto("/admin");
  await expect(other.getByRole("alert").getByText("Not found.")).toBeVisible();
  await expect(other.getByRole("link", { name: "Admin" })).toHaveCount(0);
  await other.close();
});

test("deleting the account removes everything and signs out", async ({ page }) => {
  await signInAs(page, "Hari");
  await page.goto("/profile");
  await page.getByRole("button", { name: "Delete my account" }).click();
  await page.getByRole("alertdialog").getByRole("button", { name: "Delete everything" }).click();
  await page.waitForURL("**/");
  expect((await page.request.get("/api/py/profile")).status()).toBe(401);
});

for (const colorScheme of ["light", "dark"] as const) {
  test(`account pages have no accessibility faults (${colorScheme})`, async ({ page }) => {
    await page.emulateMedia({ colorScheme, reducedMotion: "reduce" });
    await signInAs(page, "Admin", `admin@example.test`);
    await confirmProfile(page);
    await save(page, colorScheme === "light" ? "Mumbai" : "Pune");
    for (const path of ["/interested", "/apply", "/tracker", "/profile", "/admin"]) {
      await page.goto(path);
      await page.waitForLoadState("networkidle");
      const { violations } = await new AxeBuilder({ page }).analyze();
      expect(violations.map(({ id, nodes }) => [path, id, nodes[0]?.html.slice(0, 200)])).toEqual([]);
    }
  });
}

test("typing is kept when a resume is added, and years can be a fraction", async ({ page }) => {
  await signInAs(page, "Gita");
  await page.goto("/profile");
  await page.getByLabel("Phone").fill("+91 90000 11111");
  await page.getByLabel("Years of work experience").pressSequentially("1.5");
  await page.getByRole("checkbox", { name: /Store my resume/ }).check();
  await page.getByLabel("Resume file").setInputFiles(resume);
  await expect(page.getByText("We filled the empty fields from your resume.")).toBeVisible();
  await expect(page.getByLabel("Phone")).toHaveValue("+91 90000 11111");
  await expect(page.getByLabel("Years of work experience")).toHaveValue("1.5");
  await page.getByLabel("Years of work experience").fill("one");
  await page.getByRole("button", { name: "Everything here is correct" }).click();
  await expect(page.getByText("Write years as numbers")).toBeVisible();
  await page.getByLabel("Years of work experience").fill("1.5");
  await page.getByRole("button", { name: "Everything here is correct" }).click();
  await expect(page.getByText("Your profile is confirmed.")).toBeVisible();
});

test("connecting Gmail asks for a permission that lasts, to send mail only", async ({ page }) => {
  let asked: { scopes?: string[]; additionalParams?: Record<string, string> } = {};
  await page.route("**/api/auth/link-social", (route) => {
    asked = route.request().postDataJSON();
    return route.fulfill({ status: 500, json: { message: "Not in tests" } });
  });
  await signInAs(page, "Admin", "admin@example.test");
  await confirmProfile(page);
  await save(page, "Pune");
  await page.getByRole("link", { name: "Saved. Prepare it" }).click();
  await page.getByLabel("Your note").fill("I would like to join your marketing team.");
  await page.getByRole("button", { name: "Save changes" }).click();
  await page.getByRole("button", { name: "Review the email" }).click();
  await page.getByRole("button", { name: "Connect Gmail to send from here" }).click();
  await expect(page.getByText("Gmail did not open.")).toBeVisible();
  expect(asked.scopes).toEqual(["https://www.googleapis.com/auth/gmail.send"]);
  expect(asked.additionalParams).toEqual({ access_type: "offline", prompt: "consent" });
});

test("signing in stores no address and no browser details", async ({ page }) => {
  const email = await signInAs(page, "Ishan");
  const database = new Pool({ connectionString: process.env.TEST_MIGRATION_DATABASE_URL, max: 1 });
  const { rows } = await database.query(
    `SELECT coalesce(session."ipAddress", '') AS address, coalesce(session."userAgent", '') AS browser, person.image
     FROM session JOIN "user" person ON person.id = session."userId" WHERE person.email = $1`,
    [email],
  );
  await database.end();
  expect(rows).toEqual([{ address: "", browser: "", image: null }]);
});

test("removing the first entry leaves the second one's year", async ({ page }) => {
  await signInAs(page, "Jaya");
  await page.goto("/profile");
  const add = page.getByRole("button", { name: "Add education" });
  const years = page.getByLabel("Year of finishing");
  await add.click();
  await years.nth(0).fill("2027");
  await add.click();
  await years.nth(1).fill("2022");
  await page
    .getByRole("button", { name: /^Remove/ })
    .first()
    .click();
  await expect(years).toHaveCount(1);
  await expect(years).toHaveValue("2022");
});

test("a refused profile says why, beside the button", async ({ page }) => {
  await signInAs(page, "Kiran");
  await page.goto("/profile");
  await page.getByLabel("City").fill("Manali");
  const confirm = page.getByRole("button", { name: "Everything here is correct" });
  await confirm.click();
  const reason = page.getByText("That place is not in our list. Try the nearest larger city");
  await expect(reason).toBeInViewport();
  await page.getByLabel("City").fill("Shimla");
  await confirm.click();
  await expect(page.getByText("Your profile is confirmed.")).toBeAttached();
  await expect(reason).toBeHidden();
});
