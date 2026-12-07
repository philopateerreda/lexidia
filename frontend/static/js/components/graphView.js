import { clear, makeElement } from "../core/dom.js";

function readThemePalette() {
  const styles = getComputedStyle(document.documentElement);
  const token = (name, fallback) => styles.getPropertyValue(name).trim() || fallback;
  return {
    text: token("--color-text", "#1b1f2a"),
    muted: token("--color-text-muted", "#5f6677"),
    surface: token("--color-surface", "#ffffff"),
    surfaceAlt: token("--color-surface-2", "#f0f2f7"),
    border: token("--color-border-strong", "#cfd5e3"),
    accent: token("--color-accent", "#4f46e5"),
    onAccent: token("--color-on-accent", "#ffffff"),
    success: token("--color-success", "#138a5b"),
    warning: token("--color-warning", "#b7791f"),
    danger: token("--color-danger", "#c53030"),
  };
}

function buildCytoscapeStyle(palette) {
  return [
    {
      selector: "node",
      style: {
        label: "data(label)",
        "background-color": palette.surfaceAlt,
        "border-color": palette.border,
        "border-width": 2,
        color: palette.text,
        "font-size": "12px",
        "font-weight": 600,
        "text-valign": "bottom",
        "text-margin-y": 6,
        width: "data(size)",
        height: "data(size)",
      },
    },
    {
      selector: "node[inDeck = 'true']",
      style: {
        "background-color": palette.accent,
        "border-color": palette.accent,
        color: palette.text,
      },
    },
    {
      selector: "node[status = 'known']",
      style: {
        "background-color": palette.success,
        "border-color": palette.success,
      },
    },
    {
      selector: "node[center = 'true']",
      style: {
        "border-color": palette.text,
        "border-width": 3,
        "font-weight": 700,
      },
    },
    {
      selector: "edge",
      style: {
        width: 2,
        "line-color": palette.border,
        "curve-style": "bezier",
        opacity: 0.78,
      },
    },
    {
      selector: "edge[type = 'synonym']",
      style: { "line-color": palette.success, width: 3 },
    },
    {
      selector: "edge[type = 'antonym']",
      style: { "line-color": palette.danger, "line-style": "dashed", width: 2 },
    },
    {
      selector: "edge[type = 'hypernym'], edge[type = 'hyponym']",
      style: { "line-color": palette.accent, width: 2 },
    },
    {
      selector: "edge[type = 'cooccurrence']",
      style: { "line-color": palette.warning, width: 2.2 },
    },
    {
      selector: "edge[type = 'vector']",
      style: { "line-color": palette.muted, "line-style": "dotted", width: 1.5 },
    },
  ];
}

export function renderWordGraph({
  container,
  data,
  compact = false,
  onSelectNode,
  onRecenterNode,
}) {
  clear(container);
  const nodes = data.nodes || [];
  const edges = data.edges || [];
  if (!window.cytoscape || !nodes.length) {
    container.appendChild(
      makeElement("p", {
        className: "text-small text-muted wordmap-fallback-msg",
        text: nodes.length
          ? `${nodes.length} related words ready.`
          : "No lexical associations found for this word.",
      }),
    );
    return null;
  }

  const palette = readThemePalette();
  const elements = [
    ...nodes.map((node) => ({
      data: {
        id: node.id,
        label: node.label,
        inDeck: node.in_deck ? "true" : "false",
        status: node.status || "none",
        center: node.id === data.center ? "true" : "false",
        size: Math.round((compact ? 26 : 32) + (node.mastery || 0) * (compact ? 14 : 22)),
      },
    })),
    ...edges.map((edge, idx) => ({
      data: {
        id: `${edge.source}-${edge.target}-${edge.type}-${idx}`,
        source: edge.source,
        target: edge.target,
        type: edge.type,
        strength: edge.strength,
      },
    })),
  ];

  const cy = window.cytoscape({
    container,
    elements,
    style: buildCytoscapeStyle(palette),
    layout: {
      name: "cose",
      animate: false,
      nodeRepulsion: compact ? 5200 : 7500,
      idealEdgeLength: compact ? 68 : 95,
      padding: compact ? 18 : 28,
    },
    minZoom: 0.4,
    maxZoom: 2.2,
  });

  window.requestAnimationFrame(() => {
    window.requestAnimationFrame(() => {
      if (!cy || cy.destroyed()) return;
      cy.resize();
      cy.layout({
        name: "cose",
        animate: false,
        nodeRepulsion: compact ? 5200 : 7500,
        idealEdgeLength: compact ? 68 : 95,
        padding: compact ? 18 : 28,
      }).run();
      cy.fit(undefined, compact ? 18 : 28);
    });
  });

  let tapTimer = null;
  cy.on("tap", "node", (event) => {
    const id = event.target.id();
    if (tapTimer) window.clearTimeout(tapTimer);
    tapTimer = window.setTimeout(() => {
      tapTimer = null;
      if (onSelectNode) onSelectNode(id);
    }, 220);
  });

  cy.on("dbltap", "node", (event) => {
    if (tapTimer) {
      window.clearTimeout(tapTimer);
      tapTimer = null;
    }
    const id = event.target.id();
    if (onRecenterNode) onRecenterNode(id);
  });

  return cy;
}
