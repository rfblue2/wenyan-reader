# Web App

> **Architecture** — the reader app as built. UX: [Reader UX](../product/reader-ux.md). Data: [Reader Package](../spec/reader-package.md).

One static page, `web/index.html`: inline CSS and vanilla JS, no build step, no dependencies beyond Google Fonts (Noto Serif TC, Inter).

## Running

`uv run wenyan serve` (default port 8000) serves the repo root and prints the `/web/` URL. Any static server also works for reading, but the status view needs `serve`. The page fetches `content/` relative to itself (`content/` if present beside it, else `../content/`), so the same file works when `web/index.html` and `content/` are deployed side by side.

## Behavior

- **Routing:** the position lives in the hash, `#r-<document-id>` or `#r-<document-id>-<paragraph-id>-<segment-ordinal>`; no hash shows the library from `content/index.json`. Hashes use only ASCII letters, digits, and hyphens so they survive hosts that restrict fragments.
- **Loading:** opening a document fetches `document.json`, the gloss index, and every `chapter.json`; paragraph files load on demand and are cached.
- **Reading:** one segment at a time, set vertically in ruled columns (right to left) by default; **Horizontal** switches the layout for the session. Tokens are buttons; trailing punctuation is kept with its token so no column or line starts with it. Clicking a token shows the gloss for its `glossId` in the commentary pane, which sits beside the text (below it under 900px wide) and never overlaps it. **New words** lists `newGlossIds`; **Notes** dots the anchored tokens, adds a marker after each note's last anchor, and lists the notes; selecting a marker or note highlights its anchors. Arrow keys page in reading direction (← is next when vertical); Esc clears the selection.
- **Status:** each library entry links to `#s-<document-id>`, with chapter, paragraph, and segment UUIDs appended for deeper levels. The page fetches `/api/status/<document>?chapter=&paragraph=&segment=` from `wenyan serve`, which returns the same payload as `status --json` plus `handles` (ordinals). It is derived on every request, so it's always current.
- **No user state:** nothing is stored in the browser.

## Not decided yet

Shared TypeScript types, tests, and a framework are deferred until the page outgrows one file.
