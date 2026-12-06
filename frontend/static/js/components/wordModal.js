import { get, post } from "../core/api.js";
import { byId, clear, friendlyError, makeElement } from "../core/dom.js";
import { showToast } from "./toast.js";

let currentLookup = null;
let currentContext = "";
let currentSource = "manual";
let currentSourceRefId = null;

function chip(text, accent = false) {
  return makeElement("span", { className: `chip${accent ? " chip--accent" : ""}`, text });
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
    meta.appendChild(chip(`${first.cefr_is_approximate ? "Approx. " : ""}${first.cefr_level}`, true));
  }
  byId("word-modal-ipa").textContent = first?.ipa || "Pronunciation unavailable";
}

function appendDefinition(entry) {
  const item = makeElement("li", { className: "modal__definition" });
  item.appendChild(makeElement("p", { text: entry.definition, attributes: { "data-capture": "" } }));
  if (entry.example_sentence) {
    item.appendChild(makeElement("p", {
      className: "modal__example",
      text: `Example: ${entry.example_sentence}`,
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
  const button = byId("word-modal-add");
  button.disabled = payload.in_deck;
  button.textContent = payload.in_deck ? `In deck · ${payload.status}` : "Add to deck";
  byId("word-modal-deck-status").textContent = payload.in_deck
    ? "This lemma is already on your vocabulary spine."
    : "Save it as a learning card due immediately.";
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
  byId("word-modal-add").disabled = true;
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
    updateDeckState(currentLookup);
    showToast(payload.created ? `${payload.word.lemma} added to your deck.` : "This word is already in your deck.");
    document.dispatchEvent(new CustomEvent("lexidia:review-changed"));
  } catch (error) {
    button.disabled = false;
    button.textContent = "Add to deck";
    showToast(friendlyError(error), "error");
  }
}

function initializeWordModal() {
  const dialog = byId("word-modal");
  byId("word-modal-close").addEventListener("click", () => dialog.close());
  byId("word-modal-add").addEventListener("click", addCurrentWord);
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
