import type { Application, Profile } from "./account";

/** The extension's bridge script marks the page, so we know whether it is installed. */
export const hasExtension = () => document.documentElement.dataset.rolevaniExtension === "ready";

/** Hand the confirmed details for one form to the extension, which opens the form and fills it. */
export async function fillForm(application: Application, { facts, resume }: Profile) {
  const message = {
    type: "rolevani:fill",
    url: application.snapshot.form_url,
    facts,
    note: application.note,
    answers: application.answers,
    resume: resume ? { name: resume.filename, base64: await readResume() } : null,
  };
  window.postMessage(message, window.location.origin);
}

async function readResume(): Promise<string> {
  const response = await fetch("/api/py/resume");
  if (!response.ok) throw new Error("Your resume could not be read. Try again.");
  const bytes = new Uint8Array(await response.arrayBuffer());
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary);
}
