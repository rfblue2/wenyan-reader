# Web App

> **Architecture** — the reader app as built. UX: [Reader UX](../product/reader-ux.md). Data: [Reader Package](../spec/reader-package.md).

One static page, `web/index.html`: inline CSS and vanilla JS, no build step, no dependencies beyond Google Fonts (Noto Serif TC, Inter).

## Running

`uv run wenyan serve` (default port 8000) serves the repo root and prints the `/web/` URL. Any static server also works for reading, but the status view needs `serve`. The page fetches `content/` relative to itself (`content/` if present beside it, else `../content/`), so the same file works when `web/index.html` and `content/` are deployed side by side.

## Behavior

- **Routing:** the position lives in the hash, `#r-<document-id>` or `#r-<document-id>-<paragraph-id>-<segment-ordinal>`; no hash shows the library from `content/index.json`. Hashes use only ASCII letters, digits, and hyphens so they survive hosts that restrict fragments.
- **Loading:** opening a document fetches `document.json`, the gloss index, and every `chapter.json`; paragraph files load on demand and are cached.
- **Reading:** one segment at a time, in ruled lines; **Vertical** switches to ruled columns read right to left, for the session. Tokens are buttons; trailing punctuation is kept with its token so no column or line starts with it. Clicking a token shows the gloss for its `glossId` in a small box next to it. **New words** lists `newGlossIds` and **Notes** lists the notes in a commentary pane beside the text (below it under 900px wide), shown only while one is on; beside the text one button, **New words and notes**, shows both, while below it each has its own button and turning one on turns the other off; notes mode also dots the anchored tokens and adds a marker after each note's last anchor, and selecting a marker or note highlights its anchors. Tokens whose gloss matches a common-word sense (same surface and pinyin) are drawn in lighter ink. Contents, on the side opposite the commentary pane, is a column 1100px wide and up, which an arrow tab on its edge hides and shows, for the session; narrower, the **Contents** button opens it as a drawer. It lists every chapter, each folding open to its paragraphs, numbered as in `status` and named by their first segment (fetched only when the chapter is open), with paragraphs not ready yet shown as gaps; entering a chapter opens it, and the current paragraph is marked. Selecting a paragraph jumps there. Arrow keys page in reading direction (← is next when vertical); Esc clears the selection.
- **Common words:** `#w` lists `content/common-words.json` (from `commonWordsPath` in `index.json`); the library points new readers to it.
- **Status:** each library entry links to `#s-<document-id>`, with chapter, paragraph, and segment UUIDs appended for deeper levels. The page fetches `/api/status/<document>?chapter=&paragraph=&segment=` from `wenyan serve`, which returns the same payload as `status --json` plus `handles` (ordinals). It is derived on every request, so it's always current.
- **No user state:** nothing is stored in the browser.

## Not decided yet

Shared TypeScript types, tests, and a framework are deferred until the page outgrows one file.
