# Web App

> **Architecture** — the reader app as built. UX: [Reader UX](../product/reader-ux.md). Data: [Reader Package](../spec/reader-package.md).

One static page, `web/index.html`: inline CSS and vanilla JS, no build step, no dependencies beyond Google Fonts (Noto Serif TC, Inter).

## Running

`uv run wenyan serve` (default port 8000) serves the repo root and prints the `/web/` URL. Any static server also works for reading, but the status view needs `serve`. The page fetches `content/` relative to itself (`content/` if present beside it, else `../content/`), so the same file works when `web/index.html` and `content/` are deployed side by side.

## Behavior

- **Routing:** the position lives in the hash, `#r-<document-id>` or `#r-<document-id>-<paragraph-id>-<segment-ordinal>`; no hash shows the library from `content/index.json`. Hashes use only ASCII letters, digits, and hyphens so they survive hosts that restrict fragments.
- **Loading:** opening a document fetches `document.json`, the gloss index, and every `chapter.json`; paragraph files load on demand and are cached.
- **Reading:** one segment at a time. Tokens are buttons; punctuation is plain text. Clicking a token shows the gloss for its `glossId`. **New words** lists `newGlossIds`; **Notes** marks anchored tokens and adds a marker after each note's last anchor that opens it. Arrow keys page; Esc closes the gloss.
- **Status:** each library entry links to `#s-<document-id>`, with chapter, paragraph, and segment UUIDs appended for deeper levels. The page fetches `/api/status/<document>?chapter=&paragraph=&segment=` from `wenyan serve`, which returns the same payload as `status --json` plus `handles` (ordinals). It is derived on every request, so it's always current.
- **No user state:** nothing is stored in the browser.

## Not decided yet

Shared TypeScript types, tests, and a framework are deferred until the page outgrows one file.
