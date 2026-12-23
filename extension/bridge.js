// Runs on Rolevani only. Passes a fill request from the page to the extension.
document.documentElement.dataset.rolevaniExtension = "ready";

window.addEventListener("message", (event) => {
  if (event.source !== window || event.origin !== window.location.origin) return;
  if (event.data?.type !== "rolevani:fill") return;
  chrome.runtime.sendMessage(event.data);
});
