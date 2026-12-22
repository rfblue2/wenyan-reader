from wenyan_models.artifacts.segment import GrammarNoteDraft, GrammarNoteItem, TokenizationArtifact


def normalize_grammar_notes(
    notes: tuple[GrammarNoteDraft, ...],
    tokenization: TokenizationArtifact,
) -> tuple[GrammarNoteItem, ...]:
    token_ids = {token.id for token in tokenization.tokens}
    seen_note_ids: set[str] = set()
    normalized: list[GrammarNoteItem] = []
    for note in notes:
        if not note.body.strip() or not note.anchor_token_ids:
            continue
        if not all(token_id in token_ids for token_id in note.anchor_token_ids):
            continue
        if note.id in seen_note_ids:
            continue
        seen_note_ids.add(note.id)
        normalized.append(GrammarNoteItem.model_validate(note.model_dump()))
    return tuple(normalized)
