import { fileURLToPath } from "node:url";
import { expect, test } from "./visitor";

const clip = fileURLToPath(new URL("./clips/paid-ai-internships-near-ahmedabad.wav", import.meta.url));

test.use({
  permissions: ["microphone"],
  launchOptions: {
    args: [
      "--use-fake-ui-for-media-stream",
      "--use-fake-device-for-media-stream",
      `--use-file-for-fake-audio-capture=${clip}`,
    ],
  },
});

test("a spoken request gives the same filters as a typed one", async ({ page }) => {
  let recorded = 0;
  // The recording is real. The speech service is replaced, so that the test needs no key.
  await page.route("**/api/py/transcribe", (route) => {
    recorded = route.request().postDataBuffer()?.length ?? 0;
    return route.fulfill({ json: { text: "Paid AI internships near Ahmedabad." } });
  });
  await page.addInitScript(() => {
    Object.assign(window, { SpeechRecognition: undefined, webkitSpeechRecognition: undefined });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Search by voice" }).click();
  await expect(page.getByText("Listening.")).toBeVisible();
  await expect(page.locator("i[data-lit]").first()).toBeVisible({ timeout: 10_000 });
  await page.waitForTimeout(1500);
  await page.getByRole("button", { name: "Stop listening" }).click();
  await expect(page.getByLabel("What are you looking for?")).toHaveValue(
    "Paid AI internships near Ahmedabad.",
  );
  await expect(page.getByRole("button", { name: "Within 50 km of Ahmedabad" })).toBeVisible();
  await expect(page.locator("[aria-label='Matching openings'] li")).toHaveCount(2);
  expect(recorded).toBeGreaterThan(1000);
});

test("a blocked microphone is explained, and typing still works", async ({ page }) => {
  await page.addInitScript(() => {
    navigator.mediaDevices.getUserMedia = () => Promise.reject(new DOMException("denied", "NotAllowedError"));
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Search by voice" }).click();
  await expect(page.getByText("The microphone is blocked.")).toBeVisible();
  await page.getByLabel("What are you looking for?").fill("design internships");
  await page.keyboard.press("Enter");
  await expect(page.locator("[aria-label='Matching openings'] li")).toHaveCount(1);
});

test("a voice service that is off says so, and leaving the page stops the microphone", async ({ page }) => {
  await page.route("**/api/py/transcribe", (route) =>
    route.fulfill({ status: 503, json: { detail: "Voice search is not available right now." } }),
  );
  await page.addInitScript(() => {
    Object.assign(window, { SpeechRecognition: undefined, webkitSpeechRecognition: undefined, tracks: [] });
    const ask = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
    navigator.mediaDevices.getUserMedia = async (wanted) => {
      await new Promise((resolve) => setTimeout(resolve, 300));
      const stream = await ask(wanted);
      (window as unknown as { tracks: MediaStreamTrack[] }).tracks.push(...stream.getTracks());
      return stream;
    };
  });
  const states = () =>
    page.evaluate(() =>
      (window as unknown as { tracks: MediaStreamTrack[] }).tracks.map((track) => track.readyState),
    );
  await page.goto("/");
  await page.getByRole("button", { name: "Search by voice" }).click();
  await expect(page.getByRole("button", { name: "Search by voice" })).toBeDisabled();
  await expect(page.getByText("Listening.")).toBeVisible();
  await page.waitForTimeout(400);
  await page.getByRole("button", { name: "Stop listening" }).click();
  await expect(page.getByText("Voice search is not available right now.")).toBeVisible();
  await page.getByRole("button", { name: "Search by voice" }).click();
  await page.getByRole("link", { name: "Tracker" }).click();
  await page.waitForTimeout(700);
  expect(await states()).toEqual(["ended", "ended"]);
});
