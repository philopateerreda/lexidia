let selectedText = "";
let selectedContext = "";

function isInteractive(target) {
  return target instanceof Element && Boolean(target.closest("button, a, input, select, textarea"));
}

function selectionDetails() {
  const selection = window.getSelection();
  if (!selection || selection.isCollapsed) return null;
  const text = selection.toString().trim().replace(/\s+/g, " ");
  const words = text.split(" ").filter(Boolean);
  if (!text || words.length < 1 || words.length > 3) return null;
  const anchor = selection.anchorNode;
  const parent = anchor instanceof Element ? anchor : anchor?.parentElement;
  return { text, context: parent?.textContent?.trim() || "" };
}

function lookupChip() {
  return document.getElementById("selection-lookup");
}

function hideChip() {
  const chip = lookupChip();
  if (chip) chip.hidden = true;
}

async function openSelection(text, context) {
  hideChip();
  window.getSelection()?.removeAllRanges();
  const { openWordModal } = await import("./wordModal.js");
  openWordModal(text, context);
}

function showChip(details) {
  const chip = lookupChip();
  if (!chip) return;
  selectedText = details.text;
  selectedContext = details.context;
  const activeDialog = document.querySelector("dialog[open]");
  (activeDialog || document.body).appendChild(chip);
  document.getElementById("selection-text").textContent = details.text;
  chip.hidden = false;
}

export function attachWordCapture(container) {
  container.addEventListener("dblclick", (event) => {
    if (isInteractive(event.target)) return;
    const details = selectionDetails();
    if (details) openSelection(details.text, details.context);
  });
  container.addEventListener("mouseup", (event) => {
    if (isInteractive(event.target)) return;
    const details = selectionDetails();
    if (details) showChip(details);
    else hideChip();
  });
  const chip = lookupChip();
  chip?.addEventListener("click", () => openSelection(selectedText, selectedContext));
  document.addEventListener("selectionchange", () => {
    if (!window.getSelection() || window.getSelection().isCollapsed) hideChip();
  });
}
