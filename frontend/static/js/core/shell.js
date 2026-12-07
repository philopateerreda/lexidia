import { attachWordCapture } from "../components/wordCapture.js";
import { openWordModal } from "../components/wordModal.js";
import { get } from "./api.js";
import { byId, clear, makeElement } from "./dom.js";

const THEME_KEY = "lexidia-theme";

const NAV_COMMANDS = [
  { title: "Dictionary", meta: "Study · Look up words & collocations", href: "/dictionary", keywords: "search lookup define" },
  { title: "Review", meta: "Study · FSRS flashcard queue", href: "/review", keywords: "flashcards srs memory due" },
  { title: "Words", meta: "Study · Manage saved vocabulary deck", href: "/words", keywords: "deck list mastery" },
  { title: "Chat", meta: "Practice · Conversational tutor", href: "/chat", keywords: "conversation speak tutor" },
  { title: "Stories", meta: "Practice · Generated reading passages", href: "/stories", keywords: "reading generate prose" },
  { title: "Calibration", meta: "Practice · Estimate CEFR level", href: "/calibration", keywords: "level cefr test" },
  { title: "Import", meta: "Practice · Extract words from media", href: "/media", keywords: "subtitles upload srt media" },
  { title: "Characters", meta: "Practice · Custom chat personas", href: "/characters", keywords: "persona roleplay" },
  { title: "Faults", meta: "Practice · Mistake patterns & drills", href: "/faults", keywords: "grammar errors mistakes" },
  { title: "Word Map", meta: "Practice · Lexical association graph", href: "/wordmap", keywords: "graph synonyms network" },
  { title: "Phonetics", meta: "Practice · IPA chart & minimal pairs", href: "/phonetics", keywords: "ipa pronunciation sound" },
];

function updateThemeLabel() {
  const dark = document.documentElement.dataset.theme === "dark";
  byId("theme-label").textContent = dark ? "Light theme" : "Dark theme";
  byId("theme-toggle").setAttribute("aria-label", `Switch to ${dark ? "light" : "dark"} theme`);
  const sun = document.getElementById("theme-icon-sun");
  const moon = document.getElementById("theme-icon-moon");
  if (sun) sun.hidden = !dark;
  if (moon) moon.hidden = dark;
}

function toggleTheme() {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  try {
    localStorage.setItem(THEME_KEY, next);
  } catch (error) {
    // The selected theme still applies for this page when storage is unavailable.
  }
  updateThemeLabel();
  document.dispatchEvent(new CustomEvent("lexidia:theme-changed", { detail: { theme: next } }));
}

function setMenu(open) {
  const button = byId("menu-open");
  byId("sidebar").classList.toggle("shell__sidebar--open", open);
  byId("menu-backdrop").hidden = !open;
  button.setAttribute("aria-expanded", String(open));
  if (open) byId("menu-close").focus();
  else if (document.activeElement === byId("menu-close")) button.focus();
}

async function refreshDueCount() {
  const badge = byId("review-due-badge");
  try {
    const stats = await get("/api/review/stats");
    badge.textContent = String(stats.due);
    badge.setAttribute("aria-label", `${stats.due} cards due`);
  } catch (error) {
    badge.textContent = "—";
    badge.setAttribute("aria-label", "Due count unavailable");
  }
}

async function refreshCefrBadge() {
  const badge = document.getElementById("shell-cefr-badge");
  if (!badge) return;
  try {
    const status = await get("/api/calibration/status");
    badge.textContent = status.label ? status.label : "Calibrate level";
  } catch (error) {
    badge.textContent = "Calibrate level";
  }
}

function initializeCommandPalette() {
  const dialog = document.getElementById("cmd-palette");
  const input = document.getElementById("cmd-input");
  const list = document.getElementById("cmd-list");
  if (!dialog || !input || !list) return;

  const shortcutHint = document.getElementById("cmd-shortcut-hint");
  if (shortcutHint && !/Mac|iPhone|iPad/i.test(navigator.platform || "")) {
    shortcutHint.textContent = "Ctrl K";
  }

  let items = [];
  let selectedIndex = 0;

  function buildItems(rawQuery) {
    const query = rawQuery.trim();
    const lowered = query.toLowerCase();
    const next = [];

    if (query.length >= 2 && /^[a-zA-Z][a-zA-Z' -]{1,40}$/.test(query)) {
      next.push({
        title: `Look up “${query}”`,
        meta: "Word Modal",
        run: () => openWordModal(query),
      });
    }

    NAV_COMMANDS.forEach((cmd) => {
      const hay = `${cmd.title} ${cmd.meta} ${cmd.keywords}`.toLowerCase();
      if (!lowered || hay.includes(lowered)) {
        next.push({
          title: cmd.title,
          meta: cmd.meta,
          run: () => {
            window.location.href = cmd.href;
          },
        });
      }
    });

    const isDark = document.documentElement.dataset.theme === "dark";
    const themeTitle = isDark ? "Switch to Light theme" : "Switch to Dark theme";
    if (!lowered || "theme dark light mode appearance".includes(lowered) || themeTitle.toLowerCase().includes(lowered)) {
      next.push({
        title: themeTitle,
        meta: "Appearance",
        run: () => toggleTheme(),
      });
    }

    return next;
  }

  function renderList() {
    clear(list);
    items = buildItems(input.value);
    if (selectedIndex >= items.length) selectedIndex = 0;
    if (!items.length) {
      list.appendChild(
        makeElement("li", {
          className: "cmd-palette__item-meta",
          text: "No matching pages or actions.",
        }),
      );
      return;
    }

    items.forEach((item, index) => {
      const li = makeElement("li");
      const btn = makeElement("button", {
        className: "cmd-palette__item",
        attributes: {
          type: "button",
          role: "option",
          "aria-selected": String(index === selectedIndex),
        },
      });
      const main = makeElement("span", { className: "cmd-palette__item-main" });
      main.appendChild(makeElement("span", { className: "cmd-palette__item-title", text: item.title }));
      btn.appendChild(main);
      btn.appendChild(makeElement("span", { className: "cmd-palette__item-meta", text: item.meta }));
      btn.addEventListener("mouseenter", () => {
        selectedIndex = index;
        updateSelection();
      });
      btn.addEventListener("click", () => executeItem(index));
      li.appendChild(btn);
      list.appendChild(li);
    });
  }

  function updateSelection() {
    const buttons = list.querySelectorAll(".cmd-palette__item");
    buttons.forEach((btn, idx) => {
      btn.setAttribute("aria-selected", String(idx === selectedIndex));
      if (idx === selectedIndex) btn.scrollIntoView({ block: "nearest" });
    });
  }

  function executeItem(index) {
    const item = items[index];
    if (!item) return;
    dialog.close();
    item.run();
  }

  function openPalette() {
    if (dialog.open) return;
    input.value = "";
    selectedIndex = 0;
    renderList();
    dialog.showModal();
    input.focus();
  }

  document.getElementById("cmd-open")?.addEventListener("click", openPalette);
  document.getElementById("cmd-open-mobile")?.addEventListener("click", openPalette);

  input.addEventListener("input", () => {
    selectedIndex = 0;
    renderList();
  });

  input.addEventListener("keydown", (event) => {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      if (items.length) {
        selectedIndex = (selectedIndex + 1) % items.length;
        updateSelection();
      }
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      if (items.length) {
        selectedIndex = (selectedIndex - 1 + items.length) % items.length;
        updateSelection();
      }
    } else if (event.key === "Enter") {
      event.preventDefault();
      executeItem(selectedIndex);
    }
  });

  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) dialog.close();
  });

  document.addEventListener("keydown", (event) => {
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
      event.preventDefault();
      if (dialog.open) dialog.close();
      else openPalette();
    }
  });
}

function initializeShell() {
  byId("theme-toggle").addEventListener("click", toggleTheme);
  byId("menu-open").addEventListener("click", () => setMenu(true));
  byId("menu-close").addEventListener("click", () => setMenu(false));
  byId("menu-backdrop").addEventListener("click", () => setMenu(false));
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && byId("menu-backdrop").hidden === false) setMenu(false);
  });
  document.addEventListener("lexidia:review-changed", refreshDueCount);
  document.addEventListener("lexidia:calibration-changed", refreshCefrBadge);
  attachWordCapture(document);
  initializeCommandPalette();
  updateThemeLabel();
  refreshDueCount();
  refreshCefrBadge();
}

initializeShell();
