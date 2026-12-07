import { get, post, put } from "../core/api.js";
import { byId, clear, friendlyError, makeElement } from "../core/dom.js";
import { showToast } from "./toast.js";

let currentLookup = null;
let currentContext = "";
let currentSource = "manual";
let currentSourceRefId = null;

function cefrChipClass(level) {
  if (!level) return "chip--accent";
  if (level.startsWith("A")) return "chip--cefr-a";
  if (level.startsWith("B")) return "chip--cefr-b";
  return "chip--cefr-c";
}

function chip(text, variant = "") {
  return makeElement("span", { className: `chip${variant ? ` ${variant}` : ""}`, text });
}

function setView(view) {
  byId("word-modal-loading").hidden = view !== "loading";
  byId("word-modal-error").hidden = view !== "error";
  byId("word-modal-content").hidden = view !== "content";
}

function addMetadata(payload) {
  const meta = byId("word-modal-meta");
  clear(meta);
  const first = payload.definitions[0];
  if (first?.pos) meta.appendChild(chip(first.pos));
  if (first?.cefr_level) {
    const label = `${first.cefr_is_approximate ? "Approx. " : ""}${first.cefr_level}`;
    meta.appendChild(chip(label, cefrChipClass(first.cefr_level)));
  }
  if (payload.in_deck) {
    meta.appendChild(chip(`In deck · ${payload.status}`, "chip--success"));
  }
  const ipa = byId("word-modal-ipa");
  ipa.textContent = first?.ipa || "";
  ipa.hidden = !first?.ipa;
}

function appendDefinition(entry, index) {
  const item = makeElement("li", { className: "modal__definition" });
  const head = makeElement("div", { className: "modal__def-head" });
  head.appendChild(makeElement("span", { className: "modal__def-num", text: String(index + 1) }));
  head.appendChild(makeElement("p", { text: entry.definition, attributes: { "data-capture": "" } }));
  item.appendChild(head);
  if (entry.example_sentence) {
    item.appendChild(makeElement("p", {
      className: "modal__example",
      text: entry.example_sentence,
      attributes: { "data-capture": "" },
    }));
  }
  byId("word-modal-definitions").appendChild(item);
}

function renderCollocations(payload) {
  const collocations = [...new Set(payload.definitions.flatMap((entry) => entry.collocations))];
  const section = byId("word-modal-collocations-section");
  const list = byId("word-modal-collocations");
  clear(list);
  section.hidden = collocations.length === 0;
  collocations.forEach((text) => list.appendChild(chip(text)));
}

function updateDeckState(payload) {
  const addBtn = byId("word-modal-add");
  const targetBtn = byId("word-modal-target");
  const masteryWrap = byId("word-modal-mastery-wrap");
  const statusText = byId("word-modal-deck-status");

  addBtn.hidden = payload.in_deck;
  addBtn.disabled = payload.in_deck;
  addBtn.textContent = "Add to deck";

  const showTargetControls = payload.in_deck && payload.status === "learning" && payload.user_word_id;
  masteryWrap.hidden = !payload.in_deck;
  targetBtn.hidden = !showTargetControls;
  statusText.hidden = payload.in_deck;
  statusText.textContent = payload.in_deck ? "" : "Save as an FSRS learning card.";

  if (payload.in_deck) {
    const pct = Math.round((payload.mastery_weight || 0) * 100);
    byId("word-modal-mastery-label").textContent = `Mastery ${pct}%`;
    byId("word-modal-mastery-bar").value = pct;
  }
  if (showTargetControls) {
    targetBtn.disabled = false;
    targetBtn.classList.toggle("button--pinned", Boolean(payload.is_target));
    targetBtn.textContent = payload.is_target ? "Pinned target" : "Pin target";
    targetBtn.setAttribute("aria-pressed", String(Boolean(payload.is_target)));
  }
}

function renderLookup(payload) {
  currentLookup = payload;
  byId("word-modal-title").textContent = payload.lemma;
  addMetadata(payload);
  clear(byId("word-modal-definitions"));
  payload.definitions.forEach(appendDefinition);
  byId("word-modal-not-found").hidden = payload.found;
  renderCollocations(payload);
  updateDeckState(payload);
  setView("content");
}

export async function openWordModal(word, context = "", options = {}) {
  const dialog = byId("word-modal");
  currentLookup = null;
  currentContext = context;
  currentSource = options.source || "manual";
  currentSourceRefId = options.sourceRefId || null;
  byId("word-modal-title").textContent = word;
  byId("word-modal-ipa").hidden = true;
  clear(byId("word-modal-meta"));
  byId("word-modal-add").disabled = true;
  byId("word-modal-target").hidden = true;
  byId("word-modal-mastery-wrap").hidden = true;
  byId("word-modal-deck-status").textContent = "";
  setView("loading");
  if (!dialog.open) dialog.showModal();
  try {
    const payload = await get("/api/dictionary/lookup", { word });
    renderLookup(payload);
  } catch (error) {
    byId("word-modal-error-text").textContent = friendlyError(error);
    setView("error");
  }
}

async function addCurrentWord() {
  if (!currentLookup) return;
  const button = byId("word-modal-add");
  const first = currentLookup.definitions[0];
  button.disabled = true;
  button.textContent = "Adding…";
  try {
    const payload = await post("/api/words", {
      lemma: currentLookup.lemma,
      dictionary_entry_id: first?.id,
      pos: first?.pos,
      context_sentence: currentContext || first?.example_sentence,
      source: currentSource,
      source_ref_id: currentSourceRefId,
    });
    currentLookup.in_deck = true;
    currentLookup.user_word_id = payload.word.id;
    currentLookup.status = payload.word.status;
    currentLookup.is_target = payload.word.is_target;
    currentLookup.mastery_weight = payload.word.mastery_weight;
    addMetadata(currentLookup);
    updateDeckState(currentLookup);
    showToast(payload.created ? `${payload.word.lemma} added to your deck.` : "This word is already in your deck.");
    document.dispatchEvent(new CustomEvent("lexidia:review-changed"));
    document.dispatchEvent(new CustomEvent("lexidia:words-changed"));
  } catch (error) {
    button.disabled = false;
    button.textContent = "Add to deck";
    showToast(friendlyError(error), "error");
  }
}

async function toggleTargetPin() {
  if (!currentLookup?.user_word_id) return;
  const button = byId("word-modal-target");
  button.disabled = true;
  try {
    const updated = await put(`/api/words/${currentLookup.user_word_id}/target`, {
      is_target: !currentLookup.is_target,
    });
    currentLookup.is_target = updated.is_target;
    updateDeckState(currentLookup);
    showToast(updated.is_target ? `${updated.lemma} pinned as active target.` : `${updated.lemma} unpinned.`);
    document.dispatchEvent(new CustomEvent("lexidia:words-changed"));
  } catch (error) {
    button.disabled = false;
    showToast(friendlyError(error), "error");
  }
}

function initializeWordModal() {
  const dialog = byId("word-modal");
  byId("word-modal-close").addEventListener("click", () => dialog.close());
  byId("word-modal-add").addEventListener("click", addCurrentWord);
  byId("word-modal-target").addEventListener("click", toggleTargetPin);
  byId("word-modal-retry").addEventListener("click", () => {
    const options = { source: currentSource, sourceRefId: currentSourceRefId };
    if (currentLookup?.query) openWordModal(currentLookup.query, currentContext, options);
    else openWordModal(byId("word-modal-title").textContent, currentContext, options);
  });
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) dialog.close();
  });
}

initializeWordModal();
