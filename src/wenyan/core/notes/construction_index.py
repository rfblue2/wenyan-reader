from wenyan.core.ports.artifact_ref import SegmentArtifactKind, SegmentRef
from wenyan.core.ports.artifact_store import ArtifactStore
from wenyan.core.run.segment_pipeline import read_review_component
from wenyan.core.run.work_queue import iter_segments_in_document_order
from wenyan_models.artifacts.segment import GrammarNotesArtifact
from wenyan_models.domain.enums import ComponentKind, ReviewStatus
from wenyan_models.domain.ids import DocumentId, SegmentId


def explained_constructions(
    artifacts: ArtifactStore,
    document_id: DocumentId,
    before: SegmentId,
    segment_text: str,
    *,
    approved_only: bool,
) -> dict[str, str]:
    """Construction key → body of the first note explaining it, from segments earlier in the document.

    Keeps only keys that could apply to `segment_text`. Drafting uses approved notes only, so consuming one
    batched draft does not change the prompts (and agent request keys) of the rest; reviews use every note.
    """
    explained: dict[str, str] = {}
    for segment_id in iter_segments_in_document_order(artifacts, document_id):
        if segment_id == before:
            break
        ref = SegmentRef(SegmentArtifactKind.GRAMMAR_NOTES, document_id, segment_id)
        if not artifacts.exists(ref):
            continue
        if approved_only:
            review = read_review_component(artifacts, document_id, segment_id, ComponentKind.REVIEW_SEGMENT_GRAMMAR)
            if review is None or review.status != ReviewStatus.APPROVED:
                continue
        for note in artifacts.read(ref, GrammarNotesArtifact).grammar_notes:
            for key in note.constructions:
                if could_apply(key, segment_text):
                    explained.setdefault(key, note.body)
    return explained


def could_apply(key: str, segment_text: str) -> bool:
    """True if every Chinese character before the key's first hyphen is in the text (so always, if there are none)."""
    pattern = key.partition("-")[0]
    return all(char in segment_text for char in pattern if "\u3400" <= char <= "\u9fff")
