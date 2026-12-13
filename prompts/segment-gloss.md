## Task

Select or propose glosses for each token in the reviewed tokenization below.

## Gloss rules

- Provide **one `decisions` entry per token** in the tokenization. Do not merge, split, or skip tokens.
- Gloss the **local sense of each token surface** as tokenized. If tokenization used single characters (`國`, `之`, `不`), gloss each character separately; do not gloss a multi-word phrase unless that exact surface appears as one token.
- **Reuse before creating.** The candidate glosses list contains only entries whose surface appears among this segment's token surfaces (not the entire document glossary). When a token's local sense matches an existing entry (same surface, pinyin, and gloss sense), you **must** reuse it: set `reuseGlossId` to that entry's `id`.
- Use `newGloss` only for senses not already in candidate glosses. Distinct senses of the same character still get separate gloss entries.
- A gloss is a dictionary-style equivalent of the token alone ("the Way; moral law", "topic marker (nominalizer)"), never a fragment of a sentence translation. Never end a gloss with an ellipsis or a dangling verb such as "is…"; for a `X者` token gloss `X` plus the topic function, e.g. `道者` → "the Way (as topic)".
- **Pinyin must match local sense**, especially for polyphonic characters. Use tone-marked Hanyu Pinyin (`jiàng`, not `jiang`).
  - In `四曰將` (commander as one of the five factors), `將` → **`jiàng`**, gloss “general; commander”.
  - In `將聽吾計` (if/when [the ruler] will hear my plan), `將` → **`jiāng`**, gloss the future auxiliary, not “general”.

## Output

Submit one result with the `submit` tool, matching its schema.

- One entry per token: `tokenId` plus exactly one of `reuseGlossId` (an existing candidate `id`) or `newGloss` (`pinyin`, concise English `gloss`).
- Do not invent ids; new gloss ids are assigned by code.

Segment text:
{{segment_text}}

Tokenization:
{{tokenization_json}}

Candidate glosses:
{{candidate_glosses_json}}

