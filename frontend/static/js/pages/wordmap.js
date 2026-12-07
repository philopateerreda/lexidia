import { renderWordGraph } from "../components/graphView.js";
import { openWordModal } from "../components/wordModal.js";
import { get } from "../core/api.js";
import { byId, clear, friendlyError, makeElement } from "../core/dom.js";

let currentWord = "";
let currentDepth = 1;
let currentMaxNodes = 60;
let activeCy = null;

function setDepthButtons(depth) {
  currentDepth = depth;
  byId("wordmap-depth-1").setAttribute("aria-pressed", String(depth === 1));
  byId("wordmap-depth-2").setAttribute("aria-pressed", String(depth === 2));
}

function renderNeighborPills(data) {
  const list = byId("wordmap-neighbors");
  clear(list);
  data.nodes.slice(0, 24).forEach((node) => {
    const chip = makeElement("button", {
      className: `chip${node.in_deck ? " chip--success" : ""}`,
      text: node.label,
      attributes: { type: "button" },
    });
    chip.addEventListener("click", () => openWordModal(node.id));
    list.appendChild(chip);
  });
}

async function loadMap(word) {
  const cleaned = word.trim();
  if (!cleaned) return;
  currentWord = cleaned;
  byId("wordmap-query").value = cleaned;
  byId("wordmap-empty").hidden = true;
  byId("wordmap-error").hidden = true;
  byId("wordmap-loading").hidden = false;
  byId("wordmap-stage").hidden = true;
  try {
    const data = await get(`/api/wordmap/${encodeURIComponent(cleaned)}`, {
      depth: currentDepth,
      max_nodes: currentMaxNodes,
    });
    byId("wordmap-title").textContent = data.center;
    byId("wordmap-counts").textContent = `${data.nodes.length} nodes · ${data.edges.length} edges`;
    byId("wordmap-stage").hidden = false;
    activeCy = renderWordGraph({
      container: byId("wordmap-canvas"),
      data,
      compact: false,
      onSelectNode: (id) => openWordModal(id),
      onRecenterNode: (id) => loadMap(id),
    });
    renderNeighborPills(data);
  } catch (error) {
    byId("wordmap-error-text").textContent = friendlyError(error);
    byId("wordmap-error").hidden = false;
  } finally {
    byId("wordmap-loading").hidden = true;
  }
}

async function initialize() {
  byId("wordmap-search-form").addEventListener("submit", (event) => {
    event.preventDefault();
    loadMap(byId("wordmap-query").value);
  });
  byId("wordmap-depth-1").addEventListener("click", () => {
    setDepthButtons(1);
    if (currentWord) loadMap(currentWord);
  });
  byId("wordmap-depth-2").addEventListener("click", () => {
    setDepthButtons(2);
    if (currentWord) loadMap(currentWord);
  });
  byId("wordmap-limit").addEventListener("change", (event) => {
    currentMaxNodes = Number(event.target.value) || 60;
    if (currentWord) loadMap(currentWord);
  });
  document.addEventListener("lexidia:theme-changed", () => {
    if (currentWord && !activeCy) loadMap(currentWord);
  });

  const queryWord = new URLSearchParams(window.location.search).get("word");
  if (queryWord) {
    await loadMap(queryWord);
    return;
  }
  try {
    const deck = await get("/api/words", { page: 1, page_size: 1 });
    const seedWord = deck.items?.[0]?.lemma || "resilient";
    await loadMap(seedWord);
  } catch {
    byId("wordmap-empty").hidden = false;
  }
}

initialize();
