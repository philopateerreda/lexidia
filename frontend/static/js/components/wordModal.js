import { get, post, put } from "../core/api.js";
import { byId, clear, friendlyError, makeElement } from "../core/dom.js";
import { isTtsSupported, speakText } from "../core/tts.js";
import { renderWordGraph } from "./graphView.js";
import { showToast } from "./toast.js";
import { buildYouglishUrl, mountYouglishWatch } from "./youglish.js";

let currentLookup = null;
let currentContext = "";
let currentSource = "manual";
let currentSourceRefId = null;
let activeTab = "definition";
let watchLoadedForLemma = "";
let relatedLoadedForLemma = "";
let imagesState = null;
let selectedPreviewImageId = null;

const TABS = ["definition", "context", "watch", "image", "related"];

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

function resetInsights() {
  byId("word-modal-compare").value = "";
  byId("word-modal-insight-loading").hidden = true;
  byId("word-modal-insight-error").hidden = true;
  byId("word-modal-contrast-panel").hidden = true;
  byId("word-modal-scene-panel").hidden = true;
}

function resetTabStates() {
  watchLoadedForLemma = "";
  relatedLoadedForLemma = "";
  imagesState = null;
  selectedPreviewImageId = null;
  byId("word-modal-youglish-frame").hidden = true;
  clear(byId("word-modal-youglish-mount"));
  clear(byId("word-modal-related-canvas"));
  clear(byId("word-modal-related-chips"));
  byId("word-modal-related-error").hidden = true;
  byId("word-modal-related-loading").hidden = true;
  byId("word-modal-image-preview").hidden = true;
  byId("word-modal-image-preview").src = "";
  byId("word-modal-image-empty").hidden = false;
  byId("word-modal-image-loading").hidden = true;
  byId("word-modal-image-error").hidden = true;
  byId("word-modal-image-notice").hidden = true;
  byId("word-modal-image-prompt").value = "";
  byId("word-modal-image-cache-note").textContent = "";
  byId("word-modal-image-generate").textContent = "Generate image";
  byId("word-modal-image-generate").disabled = false;
  clear(byId("word-modal-image-thumbs"));
  byId("word-modal-image-thumbs").hidden = true;
}

function switchTab(tabName) {
  activeTab = TABS.includes(tabName) ? tabName : "definition";
  TABS.forEach((name) => {
    const tab = byId(`word-tab-${name}`);
    const panel = byId(`word-panel-${name}`);
    const selected = name === activeTab;
    tab.setAttribute("aria-selected", String(selected));
    tab.tabIndex = selected ? 0 : -1;
    panel.hidden = !selected;
  });
  if (!currentLookup) return;
  if (activeTab === "watch" && watchLoadedForLemma !== currentLookup.lemma) {
    watchLoadedForLemma = currentLookup.lemma;
    mountYouglishWatch({
      lemma: currentLookup.lemma,
      linkEl: byId("word-modal-youglish-link"),
      statusEl: byId("word-modal-youglish-status"),
      frameEl: byId("word-modal-youglish-frame"),
      mountEl: byId("word-modal-youglish-mount"),
    });
  }
  if (activeTab === "image" && !imagesState) {
    loadWordImages();
  }
  if (activeTab === "related" && relatedLoadedForLemma !== currentLookup.lemma) {
    relatedLoadedForLemma = currentLookup.lemma;
    loadWordRelated();
  }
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
  byId("word-modal-speak").hidden = !isTtsSupported();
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

function renderContextPanel(payload) {
  const sentenceEl = byId("word-modal-context-sentence");
  const emptyEl = byId("word-modal-context-empty");
  const metaEl = byId("word-modal-context-meta");
  const savedSentence = payload.context_sentence || currentContext || payload.definitions[0]?.example_sentence || "";
  sentenceEl.textContent = savedSentence;
  sentenceEl.hidden = !savedSentence;
  emptyEl.hidden = Boolean(savedSentence);
  clear(metaEl);
  if (payload.in_deck) {
    metaEl.appendChild(chip(`Status: ${payload.status}`, "chip--success"));
    metaEl.appendChild(chip(`Mastery ${Math.round((payload.mastery_weight || 0) * 100)}%`));
    if (payload.due) {
      metaEl.appendChild(chip(`Due ${new Date(payload.due).toLocaleDateString()}`));
    }
  } else {
    metaEl.appendChild(chip(`Capture source: ${currentSource}`));
  }
  byId("word-modal-youglish-link").href = buildYouglishUrl(payload.lemma);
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

function renderImagesState(data, cacheNote = "") {
  imagesState = data;
  const noticeEl = byId("word-modal-image-notice");
  if (data.provider === "placeholder") {
    noticeEl.textContent = "Offline placeholder mode active · Configure IMAGE_PROVIDER for AI illustrations, or customize the prompt below.";
    noticeEl.hidden = false;
  } else {
    noticeEl.hidden = true;
  }
  const promptInput = byId("word-modal-image-prompt");
  const activeId = data.chosen_image_id ?? selectedPreviewImageId ?? data.items[0]?.id ?? null;
  const activeItem = data.items.find((item) => item.id === activeId) || data.items[0] || null;
  selectedPreviewImageId = activeItem?.id ?? null;
  promptInput.value = activeItem ? activeItem.prompt : data.default_prompt;

  const preview = byId("word-modal-image-preview");
  const empty = byId("word-modal-image-empty");
  if (activeItem) {
    preview.src = activeItem.url;
    preview.alt = `Illustration for ${data.lemma}`;
    preview.hidden = false;
    empty.hidden = true;
    byId("word-modal-image-generate").textContent = "Regenerate";
  } else {
    preview.hidden = true;
    preview.src = "";
    empty.hidden = false;
    byId("word-modal-image-generate").textContent = "Generate image";
  }
  byId("word-modal-image-cache-note").textContent = cacheNote;
  renderImageThumbnails(data.items, selectedPreviewImageId);
}

function renderImageThumbnails(items, activeId) {
  const list = byId("word-modal-image-thumbs");
  clear(list);
  list.hidden = items.length === 0;
  items.forEach((item) => {
    const button = makeElement("button", {
      className: "modal__image-thumb",
      attributes: {
        type: "button",
        role: "listitem",
        "aria-label": `Select illustration: ${item.prompt}`,
        "aria-pressed": String(item.id === activeId),
      },
    });
    const img = makeElement("img", {
      className: "modal__image-thumb-img",
      attributes: { src: item.url, alt: item.prompt },
    });
    button.appendChild(img);
    button.addEventListener("click", () => selectWordImage(item.id));
    list.appendChild(button);
  });
}

async function loadWordImages() {
  if (!currentLookup) return;
  byId("word-modal-image-error").hidden = true;
  byId("word-modal-image-loading").hidden = false;
  byId("word-modal-image-empty").hidden = true;
  try {
    const data = await get(`/api/words/${encodeURIComponent(currentLookup.lemma)}/images`);
    renderImagesState(data);
  } catch (error) {
    byId("word-modal-image-error-text").textContent = friendlyError(error);
    byId("word-modal-image-error").hidden = false;
  } finally {
    byId("word-modal-image-loading").hidden = true;
  }
}

async function generateWordImage() {
  if (!currentLookup) return;
  const button = byId("word-modal-image-generate");
  const prompt = byId("word-modal-image-prompt").value.trim();
  byId("word-modal-image-error").hidden = true;
  byId("word-modal-image-loading").hidden = false;
  byId("word-modal-image-empty").hidden = true;
  button.disabled = true;
  try {
    const generated = await post(`/api/words/${encodeURIComponent(currentLookup.lemma)}/images`, {
      prompt: prompt || null,
    });
    selectedPreviewImageId = generated.image.id;
    const updated = await get(`/api/words/${encodeURIComponent(currentLookup.lemma)}/images`);
    renderImagesState(
      updated,
      generated.cached ? "Loaded from local image cache." : "Generated and cached locally.",
    );
  } catch (error) {
    byId("word-modal-image-error-text").textContent = friendlyError(error);
    byId("word-modal-image-error").hidden = false;
  } finally {
    byId("word-modal-image-loading").hidden = true;
    button.disabled = false;
  }
}

async function selectWordImage(imageId) {
  if (!currentLookup || !imagesState) return;
  selectedPreviewImageId = imageId;
  if (!currentLookup.in_deck) {
    renderImagesState({ ...imagesState, chosen_image_id: imageId }, "Save word to deck to persist selection.");
    return;
  }
  try {
    const updated = await put(`/api/words/${encodeURIComponent(currentLookup.lemma)}/images/${imageId}/select`, {});
    renderImagesState(updated, "Selected for this vocabulary card.");
  } catch (error) {
    showToast(friendlyError(error), "error");
  }
}

async function loadWordRelated() {
  if (!currentLookup) return;
  const lemma = currentLookup.lemma;
  byId("word-modal-wordmap-link").href = `/wordmap?word=${encodeURIComponent(lemma)}`;
  byId("word-modal-related-error").hidden = true;
  byId("word-modal-related-loading").hidden = false;
  clear(byId("word-modal-related-canvas"));
  clear(byId("word-modal-related-chips"));
  try {
    const data = await get(`/api/wordmap/${encodeURIComponent(lemma)}`, {
      depth: 1,
      max_nodes: 20,
    });
    renderWordGraph({
      container: byId("word-modal-related-canvas"),
      data,
      compact: true,
      onSelectNode: (id) => openWordModal(id),
      onRecenterNode: (id) => openWordModal(id, "", { tab: "related" }),
    });
    const chips = byId("word-modal-related-chips");
    data.nodes
      .filter((node) => node.id !== data.center)
      .slice(0, 10)
      .forEach((node) => {
        const chipBtn = makeElement("button", {
          className: `chip${node.in_deck ? " chip--success" : ""}`,
          text: node.label,
          attributes: { type: "button" },
        });
        chipBtn.addEventListener("click", () => openWordModal(node.id));
        chips.appendChild(chipBtn);
      });
  } catch (error) {
    byId("word-modal-related-error-text").textContent = friendlyError(error);
    byId("word-modal-related-error").hidden = false;
  } finally {
    byId("word-modal-related-loading").hidden = true;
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
  renderContextPanel(payload);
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
  byId("word-modal-speak").hidden = true;
  clear(byId("word-modal-meta"));
  byId("word-modal-add").disabled = true;
  byId("word-modal-target").hidden = true;
  byId("word-modal-mastery-wrap").hidden = true;
  byId("word-modal-deck-status").textContent = "";
  resetInsights();
  resetTabStates();
  switchTab(options.tab || "definition");
  setView("loading");
  if (!dialog.open) dialog.showModal();
  try {
    const payload = await get("/api/dictionary/lookup", { word });
    renderLookup(payload);
    if (activeTab !== "definition") switchTab(activeTab);
  } catch (error) {
    byId("word-modal-error-text").textContent = friendlyError(error);
    setView("error");
  }
}

async function loadContrast() {
  if (!currentLookup) return;
  const compare = byId("word-modal-compare").value.trim();
  byId("word-modal-insight-error").hidden = true;
  byId("word-modal-insight-loading").hidden = false;
  byId("word-modal-contrast-btn").disabled = true;
  try {
    const payload = await post(`/api/words/${encodeURIComponent(currentLookup.lemma)}/contrast`, {
      compare_with: compare || null,
    });
    byId("word-modal-contrast-summary").textContent = payload.summary;
    const list = byId("word-modal-contrast-list");
    clear(list);
    payload.entries.forEach((entry) => {
      const box = makeElement("div", { className: "modal__contrast-item" });
      box.appendChild(makeElement("strong", { text: entry.word }));
      box.appendChild(makeElement("span", { className: "text-small text-muted", text: `${entry.register_note} · ${entry.tone}` }));
      if (entry.collocations?.length) {
        box.appendChild(makeElement("span", { className: "text-small", text: `Collocations: ${entry.collocations.join(", ")}` }));
      }
      box.appendChild(makeElement("p", { className: "modal__example", text: entry.example_sentence }));
      list.appendChild(box);
    });
    byId("word-modal-contrast-panel").hidden = false;
  } catch (error) {
    byId("word-modal-insight-error-text").textContent = friendlyError(error);
    byId("word-modal-insight-error").hidden = false;
  } finally {
    byId("word-modal-insight-loading").hidden = true;
    byId("word-modal-contrast-btn").disabled = false;
  }
}

async function loadScene() {
  if (!currentLookup) return;
  byId("word-modal-insight-error").hidden = true;
  byId("word-modal-insight-loading").hidden = false;
  byId("word-modal-scene-btn").disabled = true;
  try {
    const payload = await post(`/api/words/${encodeURIComponent(currentLookup.lemma)}/scene`, {});
    byId("word-modal-scene-title").textContent = payload.scene_title;
    byId("word-modal-scene-body").textContent = payload.scene;
    const prompts = byId("word-modal-scene-prompts");
    clear(prompts);
    payload.visualization_prompts.forEach((line) => prompts.appendChild(makeElement("li", { text: line })));
    byId("word-modal-scene-anchor").textContent = payload.anchor_sentence;
    byId("word-modal-scene-panel").hidden = false;
  } catch (error) {
    byId("word-modal-insight-error-text").textContent = friendlyError(error);
    byId("word-modal-insight-error").hidden = false;
  } finally {
    byId("word-modal-insight-loading").hidden = true;
    byId("word-modal-scene-btn").disabled = false;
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
    currentLookup.context_sentence = payload.word.context_sentence;
    if (selectedPreviewImageId) {
      await put(`/api/words/${encodeURIComponent(currentLookup.lemma)}/images/${selectedPreviewImageId}/select`, {});
    }
    addMetadata(currentLookup);
    renderContextPanel(currentLookup);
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

function bindTabKeyboard(tablist) {
  tablist.addEventListener("keydown", (event) => {
    const index = TABS.indexOf(activeTab);
    if (index < 0) return;
    let next = -1;
    if (event.key === "ArrowRight") next = (index + 1) % TABS.length;
    if (event.key === "ArrowLeft") next = (index - 1 + TABS.length) % TABS.length;
    if (next < 0) return;
    event.preventDefault();
    const targetName = TABS[next];
    switchTab(targetName);
    byId(`word-tab-${targetName}`).focus();
  });
}

function initializeWordModal() {
  const dialog = byId("word-modal");
  const tablist = byId("word-modal-tabs");
  TABS.forEach((name) => {
    byId(`word-tab-${name}`).addEventListener("click", () => switchTab(name));
  });
  bindTabKeyboard(tablist);
  byId("word-modal-close").addEventListener("click", () => dialog.close());
  byId("word-modal-add").addEventListener("click", addCurrentWord);
  byId("word-modal-target").addEventListener("click", toggleTargetPin);
  byId("word-modal-image-generate").addEventListener("click", generateWordImage);
  byId("word-modal-speak").addEventListener("click", () => {
    if (currentLookup?.lemma) speakText(currentLookup.lemma);
  });
  byId("word-modal-contrast-btn").addEventListener("click", loadContrast);
  byId("word-modal-scene-btn").addEventListener("click", loadScene);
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
