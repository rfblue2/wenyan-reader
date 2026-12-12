from dataclasses import dataclass

from wenyan.core.ports.artifact_ref import SegmentArtifactKind, SegmentRef
from wenyan.core.hashing import sha256_text
from wenyan.core.ports.artifact_store import ArtifactStore
from wenyan_models.artifacts.segment import (
    ContextNotesArtifact,
    ContextReviewArtifact,
    GlossesArtifact,
    GrammarNotesArtifact,
    SegmentArtifact,
    SegmentInput,
    SegmentReview,
    TokenizationArtifact,
)
from wenyan_models.domain.enums import ComponentKind, ReviewStatus, UnitStatus
from wenyan_models.domain.ids import ContentHash, DocumentId, SegmentId


@dataclass(frozen=True)
class SegmentStage:
    draft: ComponentKind
    review: ComponentKind
    draft_kind: SegmentArtifactKind
    review_kind: SegmentArtifactKind
    review_model: type[SegmentReview]
    draft_model: type[SegmentArtifact]
    tracks_staleness: bool = True


TOKENIZATION_STAGE = SegmentStage(
    ComponentKind.TOKENIZE_SEGMENT,
    ComponentKind.REVIEW_SEGMENT_TOKENIZATION,
    SegmentArtifactKind.TOKENIZATION,
    SegmentArtifactKind.TOKENIZATION_REVIEW,
    SegmentReview,
    TokenizationArtifact,
)
GLOSS_STAGE = SegmentStage(
    ComponentKind.GLOSS_SEGMENT,
    ComponentKind.REVIEW_SEGMENT_GLOSS,
    SegmentArtifactKind.GLOSSES,
    SegmentArtifactKind.GLOSS_REVIEW,
    SegmentReview,
    GlossesArtifact,
)
GRAMMAR_STAGE = SegmentStage(
    ComponentKind.ANNOTATE_SEGMENT_GRAMMAR,
    ComponentKind.REVIEW_SEGMENT_GRAMMAR,
    SegmentArtifactKind.GRAMMAR_NOTES,
    SegmentArtifactKind.GRAMMAR_REVIEW,
    SegmentReview,
    GrammarNotesArtifact,
)
CONTEXT_STAGE = SegmentStage(
    ComponentKind.ANNOTATE_SEGMENT_CONTEXT,
    ComponentKind.REVIEW_SEGMENT_CONTEXT,
    SegmentArtifactKind.CONTEXT_NOTES,
    SegmentArtifactKind.CONTEXT_REVIEW,
    ContextReviewArtifact,
    ContextNotesArtifact,
    # Context artifacts are written by editor skills that hash raw file bytes; status does not recompute them.
    tracks_staleness=False,
)
SEGMENT_STAGES = (TOKENIZATION_STAGE, GLOSS_STAGE, GRAMMAR_STAGE, CONTEXT_STAGE)

SEGMENT_SUBJOBS: tuple[ComponentKind, ...] = tuple(
    component for stage in SEGMENT_STAGES for component in (stage.draft, stage.review)
)

_BY_DRAFT = {stage.draft: stage for stage in SEGMENT_STAGES}
_BY_REVIEW = {stage.review: stage for stage in SEGMENT_STAGES}


def segment_is_complete(
    artifacts: ArtifactStore,
    document_id: DocumentId,
    segment_id: SegmentId,
) -> bool:
    return not pending_segment_subjobs(artifacts, document_id, segment_id)


def pending_segment_subjobs(
    artifacts: ArtifactStore,
    document_id: DocumentId,
    segment_id: SegmentId,
) -> tuple[ComponentKind, ...]:
    return tuple(
        component
        for component in SEGMENT_SUBJOBS
        if component_unit_status(artifacts, document_id, segment_id, component)
        != UnitStatus.COMPLETE
    )


def component_artifact_ref(
    document_id: DocumentId,
    segment_id: SegmentId,
    component: ComponentKind,
) -> SegmentRef | None:
    if stage := _BY_DRAFT.get(component):
        return SegmentRef(stage.draft_kind, document_id, segment_id)
    if stage := _BY_REVIEW.get(component):
        return SegmentRef(stage.review_kind, document_id, segment_id)
    return None


def component_unit_status(
    artifacts: ArtifactStore,
    document_id: DocumentId,
    segment_id: SegmentId,
    component: ComponentKind,
) -> UnitStatus:
    if stage := _BY_DRAFT.get(component):
        draft_ref = SegmentRef(stage.draft_kind, document_id, segment_id)
        if not artifacts.exists(draft_ref):
            return UnitStatus.PENDING
        if not stage.tracks_staleness:
            return UnitStatus.COMPLETE
        stored = artifacts.read(draft_ref, stage.draft_model).input_hash
        return UnitStatus.COMPLETE if stored == _draft_input_hash(artifacts, document_id, segment_id, stage) else UnitStatus.STALE
    if stage := _BY_REVIEW.get(component):
        draft_ref = SegmentRef(stage.draft_kind, document_id, segment_id)
        if not artifacts.exists(draft_ref):
            return UnitStatus.PENDING
        review = read_review_component(artifacts, document_id, segment_id, component)
        if review is None:
            return UnitStatus.PENDING
        if stage.tracks_staleness and review.input_hash != _json_hash(artifacts.read(draft_ref, stage.draft_model)):
            return UnitStatus.STALE
        if review.status == ReviewStatus.APPROVED:
            return UnitStatus.COMPLETE
        return UnitStatus.BLOCKED
    return UnitStatus.PENDING


def _json_hash(artifact: SegmentArtifact) -> ContentHash:
    return sha256_text(artifact.model_dump_json(by_alias=True))


def _draft_input_hash(
    artifacts: ArtifactStore,
    document_id: DocumentId,
    segment_id: SegmentId,
    stage: SegmentStage,
) -> ContentHash | None:
    """Recompute the hash the draft job would use; `None` when its input is missing (always stale)."""
    if stage is TOKENIZATION_STAGE:
        input_ref = SegmentRef(SegmentArtifactKind.INPUT, document_id, segment_id)
        if not artifacts.exists(input_ref):
            return None
        return sha256_text(artifacts.read(input_ref, SegmentInput).segment_text)
    review_ref = SegmentRef(TOKENIZATION_STAGE.review_kind, document_id, segment_id)
    if not artifacts.exists(review_ref):
        return None
    return _json_hash(artifacts.read(review_ref, TOKENIZATION_STAGE.review_model))


def read_review_component(
    artifacts: ArtifactStore,
    document_id: DocumentId,
    segment_id: SegmentId,
    component: ComponentKind,
) -> SegmentReview | None:
    stage = _BY_REVIEW.get(component)
    if stage is None:
        return None
    review_ref = SegmentRef(stage.review_kind, document_id, segment_id)
    if not artifacts.exists(review_ref):
        return None
    return artifacts.read(review_ref, stage.review_model)

