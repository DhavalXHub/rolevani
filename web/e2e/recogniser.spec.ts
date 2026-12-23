import { expect, test } from "./visitor";

test.use({
  permissions: ["microphone"],
  launchOptions: { args: ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"] },
});

const FIRST = "Can you find me the internship";
const REST = "that is paid and looking for AI role and it should be at Ahmedabad or remote";
const WHOLE = `${FIRST} ${REST}`;

/** A stand-in for the browser's recogniser. It hears the second part only after a pause of 1.2 seconds. */
function pretend([first, rest, endsAtPause]: [string, string, boolean]) {
  let session = 0;
  class Recogniser {
    continuous = false;
    onresult: ((event: object) => void) | null = null;
    onend: (() => void) | null = null;
    onerror = null;
    start() {
      session += 1;
      const parts = endsAtPause ? [[first], [rest]][session - 1] : [first, rest];
      if (!parts) return;
      const heard: object[] = [];
      parts.forEach((part, index) => {
        setTimeout(
          () => {
            heard.push(Object.assign([{ transcript: part }], { isFinal: true }));
            this.onresult?.({ results: heard });
            if (endsAtPause || !this.continuous) this.onend?.();
          },
          200 + index * 1200,
        );
      });
    }
    stop() {
      setTimeout(() => this.onend?.());
    }
    abort() {}
  }
  Object.assign(window, { SpeechRecognition: Recogniser, webkitSpeechRecognition: Recogniser });
}

for (const endsAtPause of [false, true]) {
  const how = endsAtPause ? "even when the browser stops at each one" : "when the browser keeps listening";
  test(`a pause inside a spoken sentence does not cut it short, ${how}`, async ({ page }) => {
    const asked: string[] = [];
    page.on("request", (request) => {
      if (request.url().endsWith("/understand")) asked.push(request.postDataJSON().text);
    });
    await page.addInitScript(pretend, [FIRST, REST, endsAtPause] as [string, string, boolean]);
    await page.goto("/");
    await page.getByRole("button", { name: "Search by voice" }).click();
    await expect(page.getByRole("button", { name: "Within 50 km of Ahmedabad, or remote" })).toBeVisible({
      timeout: 10_000,
    });
    await expect(page.getByLabel("What are you looking for?")).toHaveValue(WHOLE);
    expect(asked).toEqual([WHOLE]);
    const found = page.locator("[aria-label='Matching openings'] li");
    await expect(found).toHaveText([/AI Intern/, /Machine Learning Intern/, /Computer Vision Intern/]);
  });
}

test("remote openings can be added to a place, and taken away", async ({ page }) => {
  await page.goto(
    `/?filters=${encodeURIComponent(JSON.stringify({ kind: "internship", topic: "ai", paid: true, city: "Ahmedabad" }))}`,
  );
  const found = page.locator("[aria-label='Matching openings'] li");
  await expect(found).toHaveCount(2);
  await page.getByRole("button", { name: "Within 50 km of Ahmedabad" }).click();
  await page.getByLabel("Include remote openings").press("Space");
  await expect(found).toHaveCount(3);
  await page.getByLabel("Include remote openings").press("Space");
  await expect(found).toHaveCount(2);
});
