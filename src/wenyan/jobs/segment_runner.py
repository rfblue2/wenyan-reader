from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from pydantic import BaseModel

from wenyan.core.ports.artifact_ref import (
    ParagraphArtifactKind,
    ParagraphRef,
    SegmentArtifactKind,
    SegmentRef,
)
from wenyan.core.run.segment_pipeline import SegmentStage
from wenyan.jobs.context import JobContext, JobOptions, complete_or_pending
from wenyan_models.artifacts.paragraph import ParagraphDraft
from wenyan_models.artifacts.segment import (
    SEGMENT_METADATA_FIELDS,
    ReviewVerdict,
    SegmentArtifact,
    SegmentReview,
    TokenizationArtifact,
    unstamped,
)
from wenyan_models.domain.enums import ReviewStatus
from wenyan_models.domain.ids import ContentHash, DocumentId, SegmentId, segment_id
from wenyan_models.domain.results import AWAITING_AGENT, JobFailure, JobOutcome, Promoted, Skipped
from wenyan_models.domain.targets import ParagraphBatch, SegmentTarget, SingleSegment

type SegmentJob[T] = Callable[[JobContext, DocumentId, SegmentTarget, JobOptions], JobOutcome[T]]


@dataclass(frozen=True)
class Prepared:
    input_hash: ContentHash
    context: dict[str, str]


type Prepare = Callable[[JobContext, DocumentId, SegmentId], JobFailure | Prepared]


class SegmentJobSpec[T](Protocol):
    @property
    def empty_message(self) -> str: ...

    @property
    def skip_reason(self) -> str: ...

    def run_one(
        self,
        ctx: JobContext,
        document_id: DocumentId,
        segment_id_value: SegmentId,
        options: JobOptions,
    ) -> JobOutcome[T]: ...


@dataclass(frozen=True, kw_only=True)
class SegmentAnnotateJobSpec[R: BaseModel, T: SegmentArtifact]:
    """`response_model` is what the LLM returns; `post_process` turns it into the artifact (then stamped)."""

    stage: SegmentStage
    prompt_name: str
    response_model: type[R]
    output_model: type[T]
    prepare: Prepare
    post_process: Callable[[R, JobContext, DocumentId, SegmentId], T | JobFailure]
    empty_message: str
    skip_reason: str

    def run_one(
        self,
        ctx: JobContext,
        document_id: DocumentId,
        segment_id_value: SegmentId,
        options: JobOptions,
    ) -> JobOutcome[T]:
        prepared = self.prepare(ctx, document_id, segment_id_value)
        if isinstance(prepared, JobFailure):
            return prepared
        ref = SegmentRef(self.stage.draft_kind, document_id, segment_id_value)
        if _is_current(ctx, ref, self.output_model, prepared.input_hash, options):
            return Skipped(reason=self.skip_reason)
        response = complete_or_pending(
            ctx,
            ctx.prompts.build_prompt(self.prompt_name, prepared.context | {"segment_id": str(segment_id_value)}),
            self.response_model,
        )
        if isinstance(response, JobFailure):
            return response
        processed = self.post_process(response, ctx, document_id, segment_id_value)
        if isinstance(processed, JobFailure):
            return processed
        artifact = _stamp(ctx, processed, prepared, segment_id_value)
        if options.dry_run:
            return Promoted(artifact=artifact)
        review_ref = SegmentRef(self.stage.review_kind, document_id, segment_id_value)
        if ctx.artifacts.exists(review_ref):
            ctx.artifacts.delete(review_ref)
        ctx.artifacts.write(ref, artifact, dry_run=False)
        return Promoted(artifact=artifact)


@dataclass(frozen=True, kw_only=True)
class SegmentReviewJobSpec:
    stage: SegmentStage
    prompt_name: str
    prepare: Prepare
    post_write: Callable[[JobContext, DocumentId, SegmentId], None] | None = None
    empty_message: str
    skip_reason: str
    reject_message: str

    def run_one(
        self,
        ctx: JobContext,
        document_id: DocumentId,
        segment_id_value: SegmentId,
        options: JobOptions,
    ) -> JobOutcome[SegmentReview]:
        prepared = self.prepare(ctx, document_id, segment_id_value)
        if isinstance(prepared, JobFailure):
            return prepared
        ref = SegmentRef(self.stage.review_kind, document_id, segment_id_value)
        if _is_current(ctx, ref, self.stage.review_model, prepared.input_hash, options):
            if ctx.artifacts.read(ref, self.stage.review_model).status == ReviewStatus.REJECTED:
                return JobFailure(code="review-rejected", message=self.reject_message)
            return Skipped(reason=self.skip_reason)
        verdict = complete_or_pending(ctx, ctx.prompts.build_prompt(self.prompt_name, prepared.context | {"segment_id": str(segment_id_value)}), ReviewVerdict)
        if isinstance(verdict, JobFailure):
            return verdict
        review = _stamp(
            ctx,
            self.stage.review_model.model_validate(
                unstamped(segment_id_value) | verdict.model_dump(by_alias=True),
            ),
            prepared,
            segment_id_value,
        )
        if options.dry_run:
            return Promoted(artifact=review)
        ctx.artifacts.write(ref, review, dry_run=False)
        if review.status == ReviewStatus.REJECTED:
            return JobFailure(code="review-rejected", message=self.reject_message)
        if self.post_write is not None:
            self.post_write(ctx, document_id, segment_id_value)
        return Promoted(artifact=review)


def run_segment_job[T](
    ctx: JobContext,
    document_id: DocumentId,
    target: SegmentTarget,
    options: JobOptions,
    spec: SegmentJobSpec[T],
) -> JobOutcome[T]:
    segment_ids = _resolve_segment_ids(ctx, document_id, target)
    if not segment_ids:
        return JobFailure(code="missing-segment", message=spec.empty_message)
    last: T | None = None
    awaiting: list[str] = []
    for segment_id_value in segment_ids:
        outcome = spec.run_one(ctx, document_id, segment_id_value, options)
        match outcome:
            case JobFailure(code=code, message=message) if code == AWAITING_AGENT:
                awaiting.append(message)
            case JobFailure():
                return outcome
            case Skipped():
                continue
            case Promoted(artifact=artifact):
                last = artifact
    if awaiting:
        # Keep going past waiting segments so one batch emits every request it can.
        return JobFailure(code=AWAITING_AGENT, message="\n".join(awaiting))
    if last is None:
        return Skipped(reason=spec.skip_reason)
    return Promoted(artifact=last)


def load_approved_tokenization_review(
    ctx: JobContext,
    document_id: DocumentId,
    segment_id_value: SegmentId,
    *,
    missing_review_message: str,
    blocked_message: str,
) -> JobFailure | tuple[TokenizationArtifact, SegmentReview]:
    tokenization_ref = SegmentRef(SegmentArtifactKind.TOKENIZATION, document_id, segment_id_value)
    if not ctx.artifacts.exists(tokenization_ref):
        return JobFailure(code="missing-input", message="tokenization artifact is missing")
    tokenization = ctx.artifacts.read(tokenization_ref, TokenizationArtifact)
    review_ref = SegmentRef(SegmentArtifactKind.TOKENIZATION_REVIEW, document_id, segment_id_value)
    if not ctx.artifacts.exists(review_ref):
        return JobFailure(code="missing-input", message=missing_review_message)
    review = ctx.artifacts.read(review_ref, SegmentReview)
    if review.status != ReviewStatus.APPROVED:
        return JobFailure(code="blocked-upstream", message=blocked_message)
    return tokenization, review


def _resolve_segment_ids(
    ctx: JobContext,
    document_id: DocumentId,
    target: SegmentTarget,
) -> list[SegmentId]:
    match target:
        case SingleSegment(segment_id=segment_id_value):
            return [segment_id_value]
        case ParagraphBatch(paragraph_id=paragraph_id_value):
            draft_ref = ParagraphRef(ParagraphArtifactKind.DRAFT, document_id, paragraph_id_value)
            if not ctx.artifacts.exists(draft_ref):
                return []
            draft = ctx.artifacts.read(draft_ref, ParagraphDraft)
            return [segment_id(str(segment.id)) for segment in draft.segments]


def _is_current[T: SegmentArtifact](
    ctx: JobContext,
    ref: SegmentRef,
    model: type[T],
    input_hash: ContentHash,
    options: JobOptions,
) -> bool:
    if options.force or not ctx.artifacts.exists(ref):
        return False
    return ctx.artifacts.read(ref, model).input_hash == input_hash


def _stamp[T: SegmentArtifact](ctx: JobContext, artifact: T, prepared: Prepared, segment_id_value: SegmentId) -> T:
    return stamp_segment_metadata(
        artifact,
        segment_id_value=segment_id_value,
        input_hash=prepared.input_hash,
        model=ctx.config.models.active_model,
    )


def stamp_segment_metadata[T: SegmentArtifact](
    artifact: T,
    *,
    segment_id_value: SegmentId,
    input_hash: ContentHash,
    model: str,
) -> T:
    return artifact.model_copy(
        update={
            "segment_id": segment_id_value,
            "input_hash": input_hash,
            "model": model,
            "attempts": 1,
        },
    )


def content_json(artifact: SegmentArtifact) -> str:
    """Artifact JSON for a prompt, without the stamped metadata the model must not echo."""
    return artifact.model_dump_json(by_alias=True, exclude=set(SEGMENT_METADATA_FIELDS))
