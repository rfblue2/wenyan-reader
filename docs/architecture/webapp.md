# Web App

> **Architecture** — the reader app as built. UX: [Reader UX](../product/reader-ux.md). Data: [Reader Package](../spec/reader-package.md).

One static page, `web/index.html`: inline CSS and vanilla JS, no build step for local reading. Google Fonts (Noto Serif TC and LXGW WenKai TC) fall back to system fonts offline.

## Running

`uv run wenyan serve` (default port 8000) serves the repo root and prints the `/web/` URL. Any static server also works for reading, but the status view needs `serve`. The page fetches `content/` relative to itself (`content/` if present beside it, else `../content/`), so the same file works when `web/index.html` and `content/` are deployed side by side.

## GitHub Pages

In **Settings → Pages**, choose **GitHub Actions** as the source. The **Publish reader** workflow runs on pushes to `main` that change `web/`, `content/` or the workflow. To publish manually, run it on `main`. It runs `web/build.py` in a clean checkout and deploys only `_site/`. After deployment it compares the live HTML, catalog, manifest and service worker with the staged files. The public library omits Progress links because Pages has no Python API.

### Offline reading

The build copies the reader and packaged JSON, then generates gzip bundles for each chapter and a separate bundle for the indexes. The service worker stores the compressed bytes in Cache Storage under versioned URLs. It checks each download before installation, reuses unchanged files and removes old versions on activation. It inflates the indexes and a chapter in memory on demand. The canonical JSON remains available to ordinary browsers. The local `/web/` preview does not install a worker.

To try the installable site locally, run `uv run python web/build.py` from the repository root with no existing `_site/`, then `uv run python -m http.server 3000 --directory _site`. Visit the site on localhost, wait for **Ready offline**, disconnect, reload and open a chapter. Non-local deployments require HTTPS. With a new build available, return to Library and choose **Update library** if prompted. Closing all reader windows also lets a waiting version take over.

## Behavior

- **Routing:** the position lives in the hash, `#r-<document-id>` or `#r-<document-id>-<paragraph-id>-<segment-ordinal>`; no hash shows the library from `content/index.json`. Hashes use only ASCII letters, digits, and hyphens so they survive hosts that restrict fragments.
- **Loading:** opening a document fetches `document.json`, the gloss index, and every `chapter.json`; paragraph files load on demand and are cached.
- **Reading:** one segment at a time, laid out as a book page; Clicking beside the text on the left or right half of the page turns it back or forward; the header shows the chapter and position. Tokens are buttons; trailing punctuation is kept with its token so no line starts with it. Pointing at a token (or focusing or tapping it) shows the gloss for its `glossId` in a small box next to it. **New words** lists `newGlossIds` and **Notes** lists the notes each in its own pane, hidden by default: New words to the right of the page and Notes below it, each a panel outside the page hidden and shown by an arrow tab on its edge. At 900px wide and under, both use one pane below the text, and footer buttons show one at a time; notes mode also dots the anchored tokens and adds a marker after each note's last anchor, and selecting a marker or note highlights its anchors. Tokens whose gloss matches a common-word sense (same surface and pinyin) are drawn in lighter ink. Contents, on the side opposite the new words pane, is a column 1100px wide and up, hidden by default, with the same kind of tab; narrower, the **Contents** button opens it as a drawer. It lists every chapter, each folding open to its paragraphs, numbered as in `status` and named by their first segment (fetched only when the chapter is open), with paragraphs not ready yet shown as gaps; entering a chapter opens it, and the current paragraph is marked. Selecting a paragraph jumps there. ← and → also turn the page; Esc closes the box and clears the selected note.
- **Common words:** `#w` lists `content/common-words.json` (from `commonWordsPath` in `index.json`); the library points new readers to it.
- **Status:** under `wenyan serve`, each library entry links to `#s-<document-id>`, with chapter, paragraph, and segment UUIDs appended for deeper levels. The page fetches `/api/status/<document>?chapter=&paragraph=&segment=` from `wenyan serve`, which returns the same payload as `status --json` plus `handles` (ordinals). It is derived on every request, so it's always current.
- **Light and dark:** follows the system; the header button switches, and the choice is kept in the browser (`localStorage.theme`).
- **No reading state:** nothing else is stored in the browser.

## Not decided yet

Shared TypeScript types, tests, and a framework are deferred until the page outgrows one file.
