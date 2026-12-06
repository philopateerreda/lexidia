# Frontend and design-system rules

- Use Jinja2 HTML, BEM CSS with tokens, and vanilla JavaScript ES modules. No frontend framework, jQuery, Tailwind, Bootstrap, npm, or bundler.
- Preserve the exact token set and values in `frontend/static/css/base/tokens.css`; extensions may only add tokens. Elsewhere use variables rather than raw colors, spacing, or radii.
- The theme lives on `<html data-theme="light|dark">`. The sole inline JavaScript is the tiny head script restoring theme before paint. Static CSS/JS URLs include the app version query parameter.
- The shell has a 248px sidebar, a centered maximum 920px content column, a responsive top bar below 800px, theme toggle, mock-provider badge, and Review due count. Link only implemented pages.
- Components use their specified CSS files. Dialogs use `<dialog>`; icon buttons have accessible labels; chrome icons are inline SVG, never emoji.
- Respect keyboard access, visible focus, reduced motion, WCAG AA contrast, 360px layouts, and loading/empty/error states. Review supports Space to reveal and keys 1-4 to rate.
- `js/core/api.js` is the only module that calls fetch. `wordCapture.js` handles double-click words and 1-3 word mouseup selections, then opens the shared word modal.
- Treat user and LLM content as untrusted. Insert it with textContent. The only permitted HTML rendering is `renderMarked()` in `js/core/dom.js`, which escapes first and converts only `**word**` to `<strong>`.
- Do not use onclick attributes, console.log, inline styles, or innerHTML outside that single helper.
- Browser speechSynthesis is the only TTS mechanism. Handle unavailable speech/voices cleanly and persist user controls locally.
- YouGlish is gated by configuration and has an external-link fallback. Generated images use escaped SVG or provider output and editable prompts.
- Cytoscape is one pinned vendored UMD file. Graph clicks open the word modal and double-clicks recenter; expose edge legends and deck/mastery styling.
- `/dev/styleguide` exists only in dev mode. Verify golden paths and responsive/keyboard behavior in the built-in browser when available; report anything not actually exercised.
