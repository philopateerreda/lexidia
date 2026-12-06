export function byId(id) {
  const element = document.getElementById(id);
  if (!element) throw new Error(`Required element #${id} is missing.`);
  return element;
}

export function clear(element) {
  element.replaceChildren();
}

export function makeElement(tag, { className = "", text = "", attributes = {} } = {}) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== "") element.textContent = text;
  Object.entries(attributes).forEach(([name, value]) => element.setAttribute(name, String(value)));
  return element;
}

export function showOnly(states, visibleId) {
  Object.entries(states).forEach(([name, element]) => {
    element.hidden = name !== visibleId;
  });
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

export function renderMarked(element, value) {
  const escaped = escapeHtml(value);
  element.innerHTML = escaped.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
}

export function formatDue(value) {
  if (!value) return "Not scheduled";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Unknown";
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(date);
}

export function friendlyError(error) {
  return error instanceof Error ? error.message : "Something went wrong. Please try again.";
}
