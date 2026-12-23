// Runs on application forms. Fills known fields, marks the rest, and never submits.

const TEXT_TYPES = new Set(["text", "email", "tel", "url", "number", "search", ""]);
const MARK = "2px solid #b45309";

function labelOf(field) {
  const byId = (field.getAttribute("aria-labelledby") ?? "")
    .split(/\s+/)
    .map((id) => id && document.getElementById(id)?.textContent)
    .filter(Boolean)
    .join(" ");
  const label = field.labels?.[0];
  if (label) {
    const copy = label.cloneNode(true);
    for (const inner of copy.querySelectorAll("input, textarea, select, button, svg, script, style"))
      inner.remove();
    if (copy.textContent.trim()) return copy.textContent;
  }
  return byId || field.getAttribute("aria-label") || "";
}

function isUsable(field) {
  return !field.disabled && !field.readOnly && field.getClientRects().length > 0;
}

function setValue(field, value) {
  // The page's framework listens for the browser's own setter, not for a direct assignment.
  const prototype =
    field instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
  Object.getOwnPropertyDescriptor(prototype, "value").set.call(field, value);
  for (const type of ["input", "change", "blur"]) field.dispatchEvent(new Event(type, { bubbles: true }));
}

function chooseOption(select, value) {
  const wanted = value.trim().toLowerCase();
  const option = [...select.options].find((entry) => entry.textContent.trim().toLowerCase() === wanted);
  if (!option) return false;
  select.value = option.value;
  select.dispatchEvent(new Event("change", { bubbles: true }));
  return true;
}

function attachResume(field, resume) {
  const accepts = field.accept.toLowerCase();
  if (!resume || (accepts && !accepts.includes("pdf"))) return false;
  const bytes = Uint8Array.from(atob(resume.base64), (character) => character.charCodeAt(0));
  const files = new DataTransfer();
  files.items.add(new File([bytes], resume.name, { type: "application/pdf" }));
  field.files = files.files;
  field.dispatchEvent(new Event("change", { bubbles: true }));
  return true;
}

function fillField(field, request) {
  const label = labelOf(field);
  if (field instanceof HTMLInputElement && field.type === "file") {
    return (
      /\b(resume|cv)\b/i.test(`${label} ${field.name} ${field.id}`) && attachResume(field, request.resume)
    );
  }
  // A combobox only looks like a text field: typing in it chooses nothing.
  if (field.getAttribute("role") === "combobox") return false;
  const value = answerFor(label, request);
  if (!value) return false;
  if (field instanceof HTMLSelectElement) return chooseOption(field, value);
  if (field.maxLength > 0 && value.length > field.maxLength) return false;
  setValue(field, value);
  return true;
}

function fillForm(request) {
  const result = { filled: 0, left: 0 };
  const groups = new Set();
  for (const field of document.querySelectorAll("form input, form textarea, form select")) {
    const type = field instanceof HTMLInputElement ? field.type : "";
    if (type === "file") {
      if (!field.files.length && fillField(field, request)) result.filled += 1;
      continue;
    }
    if (type === "password" || !isUsable(field)) continue;
    if (type === "radio" || type === "checkbox") {
      const group = field.name || field;
      if (groups.has(group)) continue;
      groups.add(group);
      mark(field.closest("fieldset") ?? field.closest("label") ?? field);
      result.left += 1;
      continue;
    }
    if (field instanceof HTMLInputElement && !TEXT_TYPES.has(type)) continue;
    if (field.value.trim()) continue;
    if (fillField(field, request)) result.filled += 1;
    else {
      mark(field);
      result.left += 1;
    }
  }
  return result;
}

function mark(element) {
  element.style.outline = MARK;
  element.style.outlineOffset = "2px";
}

function report(message) {
  document.getElementById("rolevani-report")?.remove();
  const box = document.createElement("div");
  box.id = "rolevani-report";
  box.setAttribute("role", "status");
  box.style.cssText =
    "position:fixed;right:16px;bottom:16px;z-index:2147483647;max-width:320px;padding:14px 16px;background:#141b1d;color:#fff;font:15px/1.45 system-ui,sans-serif;border-radius:6px";
  box.textContent = message;
  document.body.append(box);
}

function summary({ filled, left }) {
  const rest = left ? `${left} outlined ${left === 1 ? "one is" : "ones are"} for you.` : "";
  return `Rolevani filled ${filled} ${filled === 1 ? "field" : "fields"}. ${rest} Check everything, then submit the form yourself.`;
}

/** Wait for the form, because these pages draw it after they load. */
function whenFormIsReady(action, triesLeft = 40) {
  if (document.querySelector("form input[type=email], form input[name*=email i], form input[id*=email i]"))
    action();
  else if (triesLeft > 0) setTimeout(() => whenFormIsReady(action, triesLeft - 1), 250);
  else report("Rolevani could not find the form on this page. Copy your details from Rolevani instead.");
}

async function start() {
  const request = await chrome.runtime.sendMessage({ type: "rolevani:take" });
  if (request) whenFormIsReady(() => report(summary(fillForm(request))));
}

start();
