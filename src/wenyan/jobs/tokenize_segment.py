import uuid

from wenyan.core.hashing import sha256_text
from wenyan.core.ports.artifact_ref import SegmentArtifactKind, SegmentRef
from wenyan.core.run.segment_pipeline import TOKENIZATION_STAGE
from wenyan.core.spans import validate_tokens
from wenyan.jobs.context import JobContext, JobOptions
from wenyan.jobs.segment_runner import Prepared, SegmentAnnotateJobSpec, run_segment_job
from wenyan_models.artifacts.segment import SegmentInput, TokenItem, TokenizationArtifact, TokenizationResponse
from wenyan_models.text.tokenization import is_punctuation_only
from wenyan_models.domain.enums import ValidationStatus
from wenyan_models.domain.ids import DocumentId, SegmentId
from wenyan_models.domain.results import JobFailure, JobOutcome
from wenyan_models.domain.targets import SegmentTarget


def _prepare_tokenize(
    ctx: JobContext,
    document_id: DocumentId,
    segment_id_value: SegmentId,
) -> JobFailure | Prepared:
    input_ref = SegmentRef(SegmentArtifactKind.INPUT, document_id, segment_id_value)
    if not ctx.artifacts.exists(input_ref):
        return JobFailure(code="missing-input", message="segment input is missing")
    segment_input = ctx.artifacts.read(input_ref, SegmentInput)
    input_hash = sha256_text(segment_input.segment_text)
    context = {
        "segment_text": segment_input.segment_text,
        "segment_id": str(segment_id_value),
        "input_hash": str(input_hash),
    }
    return Prepared(input_hash, context)


def _post_process_tokenize(
    response: TokenizationResponse,
    ctx: JobContext,
    document_id: DocumentId,
    segment_id_value: SegmentId,
) -> TokenizationArtifact | JobFailure:
    text = ctx.artifacts.read(
        SegmentRef(SegmentArtifactKind.INPUT, document_id, segment_id_value),
        SegmentInput,
    ).segment_text
    tokens = place_surfaces(text, response.surfaces)
    if isinstance(tokens, str):
        return JobFailure(code="validation-failed", message=tokens)
    validation = validate_tokens(text, tokens)
    if validation.status == ValidationStatus.FAILED:
        return JobFailure(
            code="validation-failed",
            message="; ".join(check.message for check in validation.checks),
        )
    return TokenizationArtifact.model_validate(
        {
            "segmentId": segment_id_value,
            "model": "pending",
            "inputHash": "sha256:pending",
            "attempts": 1,
            "text": text,
            "tokens": tokens,
        },
    )


def place_surfaces(text: str, surfaces: tuple[str, ...]) -> tuple[TokenItem, ...] | str:
    """Find each surface in order from the previous token's end; punctuation-only surfaces are dropped.

    Returns the tokens with fresh ids, or an error message naming the first surface not found.
    """
    tokens: list[TokenItem] = []
    cursor = 0
    for surface in surfaces:
        if not surface or is_punctuation_only(surface):
            continue
        start = text.find(surface, cursor)
        if start == -1:
            return f"surface {surface!r} not found in text after offset {cursor}"
        cursor = start + len(surface)
        tokens.append(TokenItem(id=str(uuid.uuid4()), surface=surface, start=start, end=cursor))
    return tuple(tokens)


_TOKENIZE_SPEC = SegmentAnnotateJobSpec(
    stage=TOKENIZATION_STAGE,
    prompt_name="segment-tokenization",
    response_model=TokenizationResponse,
    output_model=TokenizationArtifact,
    prepare=_prepare_tokenize,
    post_process=_post_process_tokenize,
    empty_message="no segments to tokenize",
    skip_reason="all segments already tokenized",
)


def run_tokenize_segment(
    ctx: JobContext,
    document_id: DocumentId,
    target: SegmentTarget,
    options: JobOptions,
) -> JobOutcome[TokenizationArtifact]:
    return run_segment_job(ctx, document_id, target, options, _TOKENIZE_SPEC)
