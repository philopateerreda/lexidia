import { attachWordCapture } from "../components/wordCapture.js";
import { get } from "./api.js";
import { byId } from "./dom.js";

const THEME_KEY = "lexidia-theme";

function updateThemeLabel() {
  const dark = document.documentElement.dataset.theme === "dark";
  byId("theme-label").textContent = dark ? "Light theme" : "Dark theme";
  byId("theme-toggle").setAttribute("aria-label", `Switch to ${dark ? "light" : "dark"} theme`);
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
  updateThemeLabel();
  refreshDueCount();
  refreshCefrBadge();
}

initializeShell();
