## Task

Tokenize the segment text below for a Classical Chinese reader.

## Tokenization rules

- Tokens identify **glossable** text only. Do not create tokens for punctuation or whitespace.
- Punctuation (for example `，。、；：？！` and quotation marks) stays in `text` and appears between tokens in the reader; it is never glossed.
- List tokens in reading order. Each surface must be copied exactly from the text; together they cover every non-punctuation character once.

### Prefer single characters

- **Default to one character per token** for ordinary words and grammatical particles (`之`, `也`, `而`, `以`, `於`, `其`, `不`, `可`, and similar).
- Use **multi-character tokens sparingly**, only when the reader should gloss the span as one unit:
  - Personal names and titles (`孫子`)
  - Place names
  - Fixed binomes or compounds whose sense is not the sum of parts (`大事`, `死生`, `存亡`)
  - Established idioms or set phrases in context (`兵者` when it functions as a topic label)
- **Do not merge across grammar particles.** Split `國/之/大事`, not `國之大事`. Split `死生/之/地`, not `死生之地`.
- **Do not produce long phrase tokens** that span multiple clauses or several content words joined only by `之` or punctuation.

### Example

For `孫子曰：兵者，國之大事，死生之地，存亡之道，不可不察也。` (punctuation omitted from tokens):

`孫子` / `曰` / `兵者` / `國` / `之` / `大事` / `死生` / `之` / `地` / `存亡` / `之` / `道` / `不` / `可` / `不` / `察` / `也`

## Output

Submit one result with the `submit` tool, matching its schema.

- `surfaces`: the token surfaces in reading order, nothing else. Offsets and ids are computed by code.

Segment text:
{{segment_text}}

