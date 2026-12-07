import { get, post, remove, upload } from "../core/api.js";
import { byId, clear, friendlyError, makeElement, renderMarked } from "../core/dom.js";
import { openWordModal } from "../components/wordModal.js";
import { showToast } from "../components/toast.js";

let activeMedia = null;
let selectedFile = null;

function highlightSentence(sentence, lemma) {
  if (!sentence) return "";
  const escaped = lemma.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const pattern = new RegExp(`\\b(${escaped}[a-z]*)\\b`, "gi");
  return sentence.replace(pattern, "**$1**");
}

function setFile(file) {
  selectedFile = file || null;
  byId("media-file-name").textContent = selectedFile
    ? `${selectedFile.name} (${Math.max(1, Math.round(selectedFile.size / 1024))} KB)`
    : "No file selected · UTF-8 / UTF-8-SIG / Latin-1 supported";
  if (selectedFile && !byId("media-title").value.trim()) {
    byId("media-title").value = selectedFile.name.replace(/\.(srt|txt)$/i, "");
  }
}

function renderHistory(items) {
  const list = byId("media-history-list");
  clear(list);
  byId("media-list-empty").hidden = items.length > 0;
  items.forEach((item) => {
    const row = makeElement("li", { className: "media-history__item" });
    const info = makeElement("div", { className: "media-history__info" });
    info.appendChild(makeElement("strong", { text: item.title }));
    info.appendChild(makeElement("span", {
      className: "text-small text-muted",
      text: `${item.kind} · ${item.word_count} words · ${item.extracted_words_count} candidates · ${item.encoding}`,
    }));
    const actions = makeElement("div", { className: "media-history__actions" });
    const openBtn = makeElement("button", {
      className: "button button--secondary button--small",
      text: "Open",
      attributes: { type: "button" },
    });
    openBtn.addEventListener("click", () => loadMediaDetail(item.id));
    const delBtn = makeElement("button", {
      className: "button button--danger-ghost button--small",
      text: "Delete",
      attributes: { type: "button" },
    });
    delBtn.addEventListener("click", () => deleteMedia(item.id));
    actions.append(openBtn, delBtn);
    row.append(info, actions);
    list.appendChild(row);
  });
}

async function loadHistory() {
  byId("media-list-loading").hidden = false;
  byId("media-list-error").hidden = true;
  try {
    const payload = await get("/api/media");
    renderHistory(payload.items);
  } catch (error) {
    byId("media-list-error-text").textContent = friendlyError(error);
    byId("media-list-error").hidden = false;
  } finally {
    byId("media-list-loading").hidden = true;
  }
}

function renderSummary(summary) {
  const card = byId("media-summary-card");
  if (!summary) {
    card.hidden = true;
    return;
  }
  byId("media-summary-tone").textContent = summary.tone;
  byId("media-summary-synopsis").textContent = summary.synopsis;
  const themes = byId("media-summary-themes");
  clear(themes);
  summary.themes.forEach((theme) => themes.appendChild(makeElement("span", { className: "chip", text: theme })));
  byId("media-summary-characters").textContent = summary.key_characters?.length
    ? `Key characters: ${summary.key_characters.join(", ")}`
    : "";
  card.hidden = false;
}

function renderWords(media) {
  activeMedia = media;
  byId("media-preview-empty").hidden = true;
  byId("media-preview-content").hidden = false;
  byId("media-preview-title").textContent = media.title;
  byId("media-preview-meta").textContent =
    `${media.kind} · ${media.original_filename} · ${media.encoding} · ${media.word_count} words`;
  renderSummary(media.summary);

  const tbody = byId("media-words-body");
  clear(tbody);
  media.words.forEach((word, index) => {
    const row = makeElement("tr");
    const checkCell = makeElement("td");
    const checkbox = makeElement("input", {
      attributes: {
        type: "checkbox",
        value: word.id,
        "aria-label": `Select ${word.lemma}`,
      },
    });
    checkbox.checked = !word.in_deck && index < 25;
    checkbox.disabled = word.in_deck;
    checkCell.appendChild(checkbox);
    row.appendChild(checkCell);

    const wordCell = makeElement("td");
    const wordBtn = makeElement("button", {
      className: "media-word__btn",
      text: word.lemma,
      attributes: { type: "button" },
    });
    wordBtn.addEventListener("click", () => openWordModal(word.lemma, word.context_sentence || "", {
      source: "srt",
      sourceRefId: media.id,
    }));
    wordCell.appendChild(wordBtn);
    const meta = [word.pos, word.in_deck ? "In deck" : ""].filter(Boolean).join(" · ");
    if (meta) wordCell.appendChild(makeElement("div", { className: "text-small text-muted", text: meta }));
    if (word.definition) {
      wordCell.appendChild(makeElement("div", { className: "text-small text-muted", text: word.definition }));
    }
    row.appendChild(wordCell);

    const badgeCell = makeElement("td");
    badgeCell.appendChild(makeElement("span", {
      className: `chip ${word.cefr_level ? "chip--accent" : ""}`,
      text: word.cefr_level ? word.cefr_level : `Zipf ${word.zipf_score.toFixed(1)}`,
    }));
    row.appendChild(badgeCell);

    row.appendChild(makeElement("td", { className: "text-small", text: `${word.count_in_media}x` }));

    const contextCell = makeElement("td");
    const contextEl = makeElement("div", {
      className: "media-word__context",
      attributes: { "data-capture-context": "", "data-capture-source": "srt", "data-source-ref-id": media.id },
    });
    renderMarked(contextEl, highlightSentence(word.context_sentence || "", word.lemma));
    contextCell.appendChild(contextEl);
    row.appendChild(contextCell);

    tbody.appendChild(row);
  });
}

async function loadMediaDetail(mediaId) {
  byId("media-preview-loading").hidden = false;
  byId("media-preview-content").hidden = true;
  byId("media-preview-empty").hidden = true;
  try {
    const media = await get(`/api/media/${mediaId}`);
    renderWords(media);
  } catch (error) {
    showToast(friendlyError(error), "error");
    byId("media-preview-empty").hidden = false;
  } finally {
    byId("media-preview-loading").hidden = true;
  }
}

async function uploadMedia(event) {
  event.preventDefault();
  const inputFile = byId("media-file").files?.[0] || selectedFile;
  if (!inputFile) {
    showToast("Choose a .srt or .txt file first.", "error");
    return;
  }
  const btn = byId("media-upload-btn");
  btn.disabled = true;
  btn.textContent = "Importing…";
  byId("media-preview-loading").hidden = false;
  try {
    const formData = new FormData();
    formData.append("file", inputFile);
    formData.append("title", byId("media-title").value.trim());
    formData.append("kind", byId("media-kind").value);
    const media = await upload("/api/media", formData);
    renderWords(media);
    await loadHistory();
    showToast(`Imported "${media.title}" (${media.words.length} i+1 words).`);
  } catch (error) {
    showToast(friendlyError(error), "error");
  } finally {
    btn.disabled = false;
    btn.textContent = "Import & extract";
    byId("media-preview-loading").hidden = true;
  }
}

async function addSelectedWords() {
  if (!activeMedia) return;
  const wordIds = [...byId("media-words-body").querySelectorAll("input:checked:not(:disabled)")]
    .map((box) => Number(box.value));
  if (!wordIds.length) {
    showToast("Select at least one word to add.", "error");
    return;
  }
  const btn = byId("media-add-words");
  btn.disabled = true;
  try {
    const result = await post(`/api/media/${activeMedia.id}/add-words`, { word_ids: wordIds });
    showToast(`Added ${result.added} word${result.added === 1 ? "" : "s"} to your deck.`);
    document.dispatchEvent(new CustomEvent("lexidia:review-changed"));
    await loadMediaDetail(activeMedia.id);
  } catch (error) {
    showToast(friendlyError(error), "error");
  } finally {
    btn.disabled = false;
  }
}

async function deleteMedia(mediaId) {
  try {
    await remove(`/api/media/${mediaId}`);
    if (activeMedia?.id === mediaId) {
      activeMedia = null;
      byId("media-preview-content").hidden = true;
      byId("media-preview-empty").hidden = false;
    }
    showToast("Media import deleted.");
    await loadHistory();
  } catch (error) {
    showToast(friendlyError(error), "error");
  }
}

function initializeMedia() {
  const dropzone = byId("media-dropzone");
  const fileInput = byId("media-file");
  fileInput.addEventListener("change", () => setFile(fileInput.files?.[0]));
  dropzone.addEventListener("dragover", (event) => {
    event.preventDefault();
    dropzone.classList.add("media-dropzone--drag");
  });
  dropzone.addEventListener("dragleave", () => dropzone.classList.remove("media-dropzone--drag"));
  dropzone.addEventListener("drop", (event) => {
    event.preventDefault();
    dropzone.classList.remove("media-dropzone--drag");
    const dropped = event.dataTransfer?.files?.[0];
    if (dropped) setFile(dropped);
  });
  byId("media-upload-form").addEventListener("submit", uploadMedia);
  byId("media-add-words").addEventListener("click", addSelectedWords);
  byId("media-summarize-btn").addEventListener("click", async () => {
    if (!activeMedia) return;
    const btn = byId("media-summarize-btn");
    btn.disabled = true;
    btn.textContent = "Summarizing…";
    try {
      const updated = await post(`/api/media/${activeMedia.id}/summarize`, {});
      renderWords(updated);
      showToast("Summary generated and saved.");
    } catch (error) {
      showToast(friendlyError(error), "error");
    } finally {
      btn.disabled = false;
      btn.textContent = "Summarize";
    }
  });
  byId("media-chat-btn").addEventListener("click", async () => {
    if (!activeMedia) return;
    const btn = byId("media-chat-btn");
    btn.disabled = true;
    try {
      const session = await post("/api/chat/sessions", {
        mode: "media",
        media_source_id: activeMedia.id,
        title: `About: ${activeMedia.title}`,
      });
      window.location.assign(`/chat?session_id=${session.id}`);
    } catch (error) {
      btn.disabled = false;
      showToast(friendlyError(error), "error");
    }
  });
  byId("media-list-retry").addEventListener("click", loadHistory);
  byId("media-select-top25").addEventListener("click", () => {
    byId("media-words-body").querySelectorAll("input:not(:disabled)").forEach((box, idx) => {
      box.checked = idx < 25;
    });
  });
  byId("media-select-none").addEventListener("click", () => {
    byId("media-words-body").querySelectorAll("input").forEach((box) => { box.checked = false; });
  });
  loadHistory();
}

initializeMedia();
