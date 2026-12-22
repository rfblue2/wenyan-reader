## Task

Draft grammar notes for the reviewed tokenization below.

## Grammar rules

- Explain **salient Classical Chinese constructions** in this segment only.
- Anchor each note to one or more `anchorTokenIds` from the tokenization.
- Write for an English-speaking learner. Avoid generic textbook filler.
- Explain each construction **once per book**. The reader reads in order and has seen everything under "Already explained", so skip those.
- Write about an already explained construction only if this sentence needs help: a hard parse, an ambiguity, an unusual sense, or a disputed reading. Say only what is new.
- Return `grammarNotes: []` when the segment has no construction worth calling out.
- Generate a new UUID v4 for each note `id`.
- In `constructions`, list a key for each construction the note is first to explain; use `[]` if it only helps with this sentence.
- Key format: the construction's Chinese characters, a hyphen, and its function in short English, e.g. `凡-general-rule`, `非X不Y-only-if`. If it has no fixed characters, use English only, e.g. `implied-if`. Different functions of one character are different constructions: `必-certainly`, `必-must`.

## Output

Submit one result with the `submit` tool, matching its schema.

- List drafted notes in `grammarNotes`.

Segment text:
{{segment_text}}

Tokenization:
{{tokenization_json}}

Already explained (key: note):
{{explained_constructions_json}}

Local context:
{{local_context_json}}

