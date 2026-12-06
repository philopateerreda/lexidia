import { get, post, put, remove } from "../core/api.js";
import { byId, clear, formatDue, friendlyError, makeElement, showOnly } from "../core/dom.js";
import { openWordModal } from "../components/wordModal.js";
import { showToast } from "../components/toast.js";

let page = 1;
let pages = 0;
let pageSize = 25;

function states() {
  return {
    loading: byId("words-loading"),
    empty: byId("words-empty"),
    error: byId("words-error"),
    content: byId("words-table"),
  };
}

function statusSelect(word) {
  const select = makeElement("select", {
    className: "input__select words__status",
    attributes: { "aria-label": `Status for ${word.lemma}` },
  });
  ["learning", "known", "ignored"].forEach((status) => {
    const option = makeElement("option", { text: status[0].toUpperCase() + status.slice(1), attributes: { value: status } });
    option.selected = word.status === status;
    select.appendChild(option);
  });
  select.addEventListener("change", () => changeStatus(word.id, select.value));
  return select;
}

function actionButton(text, className, handler) {
  const button = makeElement("button", {
    className: `button button--small ${className}`,
    text,
    attributes: { type: "button" },
  });
  button.addEventListener("click", () => handler(button));
  return button;
}

function wordRow(word) {
  const row = makeElement("tr");
  const wordCell = makeElement("td");
  const button = makeElement("button", {
    className: "words__word",
    text: word.lemma,
    attributes: { type: "button" },
  });
  button.addEventListener("click", () => openWordModal(word.lemma, word.context_sentence || ""));
  wordCell.appendChild(button);
  if (word.definition) wordCell.appendChild(makeElement("div", { className: "words__definition", text: word.definition }));
  row.appendChild(wordCell);
  const statusCell = makeElement("td");
  statusCell.appendChild(statusSelect(word));
  row.appendChild(statusCell);
  row.appendChild(makeElement("td", { className: "text-small text-muted", text: formatDue(word.due) }));
  const sourceCell = makeElement("td");
  sourceCell.appendChild(makeElement("span", { className: "chip", text: word.source }));
  row.appendChild(sourceCell);
  const actions = makeElement("td", { className: "words__actions" });
  actions.appendChild(actionButton("Ignore", "button--ghost", (control) => {
    control.disabled = true;
    changeStatus(word.id, "ignored");
  }));
  actions.appendChild(actionButton("Remove", "button--ghost", (control) => {
    control.disabled = true;
    removeWord(word.id);
  }));
  row.appendChild(actions);
  return row;
}

async function changeStatus(wordId, status) {
  try {
    await put(`/api/words/${wordId}/status`, { status });
    showToast(`Word moved to ${status}.`);
    document.dispatchEvent(new CustomEvent("lexidia:review-changed"));
    await loadWords();
  } catch (error) {
    showToast(friendlyError(error), "error");
    await loadWords();
  }
}

async function removeWord(wordId) {
  try {
    await remove(`/api/words/${wordId}`);
    showToast("Word and its review history removed.");
    document.dispatchEvent(new CustomEvent("lexidia:review-changed"));
    await loadWords();
  } catch (error) {
    showToast(friendlyError(error), "error");
    await loadWords();
  }
}

async function loadWords() {
  showOnly(states(), "loading");
  byId("words-pagination").hidden = true;
  try {
    const payload = await get("/api/words", {
      q: byId("words-query").value.trim(),
      status: byId("words-status").value,
      page,
      page_size: pageSize,
    });
    pages = payload.pages;
    if (payload.total > 0 && payload.items.length === 0 && page > pages) {
      page = Math.max(1, pages);
      await loadWords();
      return;
    }
    clear(byId("words-body"));
    payload.items.forEach((word) => byId("words-body").appendChild(wordRow(word)));
    showOnly(states(), payload.items.length ? "content" : "empty");
    byId("words-pagination").hidden = payload.total === 0;
    byId("words-page-label").textContent = `Page ${payload.page} of ${Math.max(1, payload.pages)} · ${payload.total} words`;
    byId("words-previous").disabled = payload.page <= 1;
    byId("words-next").disabled = payload.page >= payload.pages;
  } catch (error) {
    byId("words-error-text").textContent = friendlyError(error);
    showOnly(states(), "error");
  }
}

function initializeWords() {
  byId("words-filters").addEventListener("submit", (event) => {
    event.preventDefault();
    page = 1;
    loadWords();
  });
  byId("words-query").addEventListener("input", () => {
    page = 1;
    loadWords();
  });
  byId("words-status").addEventListener("change", () => {
    page = 1;
    loadWords();
  });
  byId("words-retry").addEventListener("click", loadWords);
  byId("words-previous").addEventListener("click", () => { page -= 1; loadWords(); });
  byId("words-next").addEventListener("click", () => { page += 1; loadWords(); });
  loadWords();
}

initializeWords();
