import { get, post } from "../core/api.js";
import { byId, clear, friendlyError, makeElement, renderMarked } from "../core/dom.js";
import { openWordModal } from "../components/wordModal.js";

let lastPayload = null;

function pickerState(visible) {
  ["loading", "empty", "error"].forEach((name) => {
    byId(`story-picker-${name}`).hidden = name !== visible;
  });
}

function pickerItem(word) {
  const label = makeElement("label", { className: "story-picker__item" });
  const checkbox = makeElement("input", {
    attributes: { type: "checkbox", value: word.id, name: "word_ids" },
  });
  const copy = makeElement("span", { className: "story-picker__copy" });
  copy.appendChild(makeElement("strong", { text: word.lemma }));
  const details = [word.pos, word.cefr_level].filter(Boolean).join(" · ");
  copy.appendChild(makeElement("span", {
    className: "text-muted",
    text: details || word.definition || "Learning word",
  }));
  label.appendChild(checkbox);
  label.appendChild(copy);
  return label;
}

async function loadDeck() {
  pickerState("loading");
  clear(byId("story-picker-list"));
  try {
    const payload = await get("/api/words", { status: "learning", page_size: 100 });
    const list = byId("story-picker-list");
    payload.items.forEach((word) => list.appendChild(pickerItem(word)));
    pickerState(payload.items.length ? "none" : "empty");
  } catch (error) {
    byId("story-picker-error-text").textContent = friendlyError(error);
    pickerState("error");
  }
}

function resultState(visible) {
  byId("story-loading").hidden = visible !== "loading";
  byId("story-error").hidden = visible !== "error";
  byId("story-initial").hidden = visible !== "initial";
  byId("story-result").hidden = visible !== "result";
}

function chips(target, values, kind) {
  clear(target);
  if (!values.length) {
    target.appendChild(makeElement("span", { className: "text-muted", text: "None" }));
    return;
  }
  values.forEach((value) => target.appendChild(makeElement("span", {
    className: `chip${kind === "missing" ? " chip--warning" : " chip--accent"}`,
    text: value,
  })));
}

function selectedWord(word) {
  const button = makeElement("button", {
    className: "story-word",
    attributes: { type: "button" },
  });
  button.appendChild(makeElement("strong", { text: word.lemma }));
  const metadata = [word.pos, word.cefr_level].filter(Boolean).join(" · ");
  button.appendChild(makeElement("span", { text: metadata || "Learning word" }));
  if (word.definition) button.appendChild(makeElement("span", { text: word.definition }));
  button.addEventListener("click", () => openWordModal(
    word.lemma,
    word.context_sentence || "",
    { source: "story" },
  ));
  return button;
}

function renderStory(payload) {
  renderMarked(byId("story-output"), payload.story);
  chips(byId("story-found"), payload.found, "found");
  chips(byId("story-missing"), payload.missing, "missing");
  const words = byId("story-words");
  clear(words);
  payload.words.forEach((word) => words.appendChild(selectedWord(word)));
  byId("story-attempts").textContent = payload.attempts === 2
    ? "One correction applied"
    : "First draft";
  byId("story-validation-summary").textContent = payload.missing.length
    ? `${payload.missing.length} target(s) still missing after NLP validation.`
    : `All ${payload.found.length} targets validated with NLP.`;
  resultState("result");
}

async function generate(payload) {
  if (!payload) return;
  lastPayload = payload;
  byId("story-generate").disabled = true;
  resultState("loading");
  try {
    const story = await post("/api/stories", payload);
    renderStory(story);
  } catch (error) {
    byId("story-error-text").textContent = friendlyError(error);
    resultState("error");
  } finally {
    byId("story-generate").disabled = false;
  }
}

function initializeStories() {
  byId("story-form").addEventListener("submit", (event) => {
    event.preventDefault();
    const wordIds = [...byId("story-picker-list").querySelectorAll("input:checked")]
      .map((input) => Number(input.value));
    const payload = {
      genre: byId("story-genre").value,
      word_count: Number(byId("story-word-count").value),
    };
    if (wordIds.length) payload.word_ids = wordIds;
    generate(payload);
  });
  byId("story-retry").addEventListener("click", () => generate(lastPayload));
  byId("story-picker-retry").addEventListener("click", loadDeck);
  byId("story-picker-clear").addEventListener("click", () => {
    byId("story-picker-list").querySelectorAll("input:checked").forEach((box) => { box.checked = false; });
  });
  loadDeck();
}

initializeStories();
