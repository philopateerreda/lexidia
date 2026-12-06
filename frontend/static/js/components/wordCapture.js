let selectedText = "";
let selectedContext = "";
let selectedOptions = {};

function isInteractive(target) {
  return target instanceof Element && Boolean(target.closest("button, a, input, select, textarea"));
}

function sentenceContext(container, selected) {
  const fullText = container?.textContent?.trim().replace(/\s+/g, " ") || "";
  const index = fullText.indexOf(selected);
  if (index < 0) return fullText;
  const before = fullText.slice(0, index);
  const after = fullText.slice(index + selected.length);
  const left = Math.max(before.lastIndexOf(". "), before.lastIndexOf("! "), before.lastIndexOf("? "));
  const endings = [after.indexOf(". "), after.indexOf("! "), after.indexOf("? ")]
    .filter((position) => position >= 0);
  const right = endings.length ? Math.min(...endings) + 1 : after.length;
  return `${before.slice(left >= 0 ? left + 2 : 0)}${selected}${after.slice(0, right)}`.trim();
}

function selectionDetails() {
  const selection = window.getSelection();
  if (!selection || selection.isCollapsed) return null;
  const text = selection.toString().trim().replace(/\s+/g, " ");
  const words = text.split(" ").filter(Boolean);
  if (!text || words.length < 1 || words.length > 3) return null;
  const anchor = selection.anchorNode;
  const parent = anchor instanceof Element ? anchor : anchor?.parentElement;
  const contextRoot = parent?.closest("[data-capture-context]") || parent;
  const sourceRoot = parent?.closest("[data-capture-source]");
  const sourceRef = sourceRoot?.getAttribute("data-source-ref-id");
  return {
    text,
    context: sentenceContext(contextRoot, text),
    options: {
      source: sourceRoot?.getAttribute("data-capture-source") || "manual",
      sourceRefId: sourceRef ? Number(sourceRef) : null,
    },
  };
}

function lookupChip() {
  return document.getElementById("selection-lookup");
}

function hideChip() {
  const chip = lookupChip();
  if (chip) chip.hidden = true;
}

async function openSelection(text, context, options = {}) {
  hideChip();
  window.getSelection()?.removeAllRanges();
  const { openWordModal } = await import("./wordModal.js");
  openWordModal(text, context, options);
}

function showChip(details) {
  const chip = lookupChip();
  if (!chip) return;
  selectedText = details.text;
  selectedContext = details.context;
  selectedOptions = details.options;
  const activeDialog = document.querySelector("dialog[open]");
  (activeDialog || document.body).appendChild(chip);
  document.getElementById("selection-text").textContent = details.text;
  chip.hidden = false;
}

export function attachWordCapture(container) {
  container.addEventListener("dblclick", (event) => {
    if (isInteractive(event.target)) return;
    const details = selectionDetails();
    if (details) openSelection(details.text, details.context, details.options);
  });
  container.addEventListener("mouseup", (event) => {
    if (isInteractive(event.target)) return;
    const details = selectionDetails();
    if (details) showChip(details);
    else hideChip();
  });
  const chip = lookupChip();
  chip?.addEventListener("click", () => {
    openSelection(selectedText, selectedContext, selectedOptions);
  });
  document.addEventListener("selectionchange", () => {
    if (!window.getSelection() || window.getSelection().isCollapsed) hideChip();
  });
}
