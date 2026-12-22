## Task

Review the grammar notes below for a Classical Chinese reader.

## Review checklist

- Grammar notes must describe constructions **actually present** in the segment.
- Anchors must point to the correct token IDs.
- Notes should be useful for comprehension, not generic filler.
- Reject notes that **repeat** a construction under "Already explained", or in another note here, without help this sentence needs (a hard parse, an ambiguity, an unusual sense, a disputed reading).
- `constructions` must name what the note is first to explain (`[]` if it only helps with this sentence). Each key is the construction's Chinese characters, a hyphen, and its function in short English, or English only if it has no fixed characters. Reject keys that are missing, wrong, or a new name for one already explained.
- Do not reject for leaving an already explained construction without a note.
- When glosses are provided, reject notes that **conflict with selected gloss senses**.
- Reject notes with empty bodies, missing anchors, or anchors outside the tokenization.
- Approve `grammarNotes: []` when no salient construction was worth annotating.

## Output

Submit one result with the `submit` tool, matching its schema.

- Set `status` to `approved` only when grammar notes pass the checklist; otherwise set `status` to `rejected`.
- When rejecting, include one or more objects in `findings`; use an empty `findings` array when approved.

Segment text:
{{segment_text}}

Tokenization:
{{tokenization_json}}

Grammar notes:
{{grammar_notes_json}}

Glosses chosen per token (null when not yet drafted):
{{glosses_json}}

Already explained in earlier segments (key: note):
{{explained_constructions_json}}

Local context:
{{local_context_json}}

