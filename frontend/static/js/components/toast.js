import { byId, makeElement } from "../core/dom.js";

export function showToast(message, type = "success") {
  const activeDialog = document.querySelector("dialog[open]");
  const region = byId("toast-region");
  (activeDialog || document.body).appendChild(region);
  const toast = makeElement("div", {
    className: `toast toast--${type}`,
    text: message,
    attributes: { role: type === "error" ? "alert" : "status" },
  });
  region.appendChild(toast);
  window.setTimeout(() => toast.remove(), 4500);
}
