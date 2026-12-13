import json
import uuid

from wenyan.core.gloss.common_words import common_senses, load_common_words
from wenyan.core.gloss.filter_candidates import filter_candidates_by_token_surfaces
from wenyan.core.gloss.glossary_draft import (
    load_candidate_glosses,
    normalize_gloss_reuse,
)
from wenyan.core.hashing import sha256_text
from wenyan.core.ports.artifact_ref import SegmentArtifactKind, SegmentRef
from wenyan.core.run.segment_pipeline import GLOSS_STAGE
from wenyan.jobs.context import JobContext, JobOptions
from wenyan.jobs.segment_runner import (
    Prepared,
    SegmentAnnotateJobSpec,
    load_approved_tokenization_review,
    run_segment_job,
)
from wenyan_models.artifacts.segment import (
    GlossDecision,
    GlossEntry,
    GlossesArtifact,
    GlossResponse,
    TokenizationArtifact,
)
from wenyan_models.domain.ids import DocumentId, SegmentId
from wenyan_models.domain.results import JobFailure, JobOutcome
from wenyan_models.domain.targets import SegmentTarget


def _prepare_gloss(
    ctx: JobContext,
    document_id: DocumentId,
    segment_id_value: SegmentId,
) -> JobFailure | Prepared:
    upstream = load_approved_tokenization_review(
        ctx,
        document_id,
        segment_id_value,
        missing_review_message="approved tokenization review is required before glossing",
        blocked_message="tokenization review must be approved before glossing",
    )
    if isinstance(upstream, JobFailure):
        return upstream
    tokenization, tokenization_review = upstream
    input_ref = SegmentRef(SegmentArtifactKind.INPUT, document_id, segment_id_value)
    if not ctx.artifacts.exists(input_ref):
        return JobFailure(code="missing-input", message="segment input is missing")
    input_hash = sha256_text(tokenization_review.model_dump_json(by_alias=True))
    all_candidates = candidate_glosses(ctx, document_id, segment_id_value)
    prompt_candidates = filter_candidates_by_token_surfaces(all_candidates, tokenization)
    context = {
        "segment_id": str(segment_id_value),
        "segment_text": tokenization.text,
        "input_hash": str(input_hash),
        "tokenization_json": tokenization.model_dump_json(by_alias=True),
        "candidate_glosses_json": json.dumps(
            [entry.model_dump(by_alias=True) for entry in prompt_candidates],
            ensure_ascii=False,
        ),
    }
    return Prepared(input_hash, context)


def _post_process_gloss(
    response: GlossResponse,
    ctx: JobContext,
    document_id: DocumentId,
    segment_id_value: SegmentId,
) -> GlossesArtifact | JobFailure:
    tokenization = ctx.artifacts.read(
        SegmentRef(SegmentArtifactKind.TOKENIZATION, document_id, segment_id_value),
        TokenizationArtifact,
    )
    all_candidates = candidate_glosses(ctx, document_id, segment_id_value)
    built = build_glosses(response, tokenization, all_candidates, segment_id_value)
    if isinstance(built, JobFailure):
        return built
    return normalize_gloss_reuse(built, tokenization, all_candidates)


def build_glosses(
    response: GlossResponse,
    tokenization: TokenizationArtifact,
    candidates: tuple[GlossEntry, ...],
    segment_id_value: SegmentId,
) -> GlossesArtifact | JobFailure:
    """Check one decision per token and known reuse ids; mint ids for new glosses. Metadata is stamped later."""
    by_token = {decision.token_id: decision for decision in response.decisions}
    token_ids = [token.id for token in tokenization.tokens]
    if len(by_token) != len(response.decisions) or set(by_token) != set(token_ids):
        return JobFailure(code="validation-failed", message="gloss response must have exactly one decision per token")
    candidate_ids = {entry.id for entry in candidates}
    unknown = [d.reuse_gloss_id for d in response.decisions if d.reuse_gloss_id and d.reuse_gloss_id not in candidate_ids]
    if unknown:
        return JobFailure(code="validation-failed", message=f"unknown reuse gloss ids: {', '.join(unknown)}")
    decisions: list[GlossDecision] = []
    new_glosses: list[GlossEntry] = []
    for token in tokenization.tokens:
        decision = by_token[token.id]
        if decision.reuse_gloss_id is not None:
            decisions.append(GlossDecision(tokenId=token.id, glossId=decision.reuse_gloss_id, decision="reuse-existing"))
            continue
        assert decision.new_gloss is not None
        if _is_fragment(decision.new_gloss.gloss):
            return JobFailure(
                code="validation-failed",
                message=f"gloss for {token.surface} is a sentence fragment: {decision.new_gloss.gloss!r}",
            )
        gloss_id = str(uuid.uuid4())
        new_glosses.append(
            GlossEntry(id=gloss_id, surface=token.surface, pinyin=decision.new_gloss.pinyin, gloss=decision.new_gloss.gloss)
        )
        decisions.append(GlossDecision(tokenId=token.id, glossId=gloss_id, decision="create-new"))
    return GlossesArtifact.model_validate(
        {
            "segmentId": segment_id_value,
            "model": "pending",
            "inputHash": "sha256:pending",
            "attempts": 1,
            "glossDecisions": decisions,
            "newGlossIds": [entry.id for entry in new_glosses],
            "newGlosses": new_glosses,
        },
    )


_GLOSS_SPEC = SegmentAnnotateJobSpec(
    stage=GLOSS_STAGE,
    prompt_name="segment-gloss",
    response_model=GlossResponse,
    output_model=GlossesArtifact,
    prepare=_prepare_gloss,
    post_process=_post_process_gloss,
    empty_message="no segments to gloss",
    skip_reason="all segments already glossed",
)


def run_gloss_segment(
    ctx: JobContext,
    document_id: DocumentId,
    target: SegmentTarget,
    options: JobOptions,
) -> JobOutcome[GlossesArtifact]:
    return run_segment_job(ctx, document_id, target, options, _GLOSS_SPEC)


def candidate_glosses(ctx: JobContext, document_id: DocumentId, segment_id_value: SegmentId) -> tuple[GlossEntry, ...]:
    """Common-word senses, then this document's glosses approved before the segment."""
    by_id = {entry.id: entry for entry in common_senses(load_common_words(ctx.repo_root))}
    for entry in load_candidate_glosses(ctx.artifacts, document_id, segment_id_value):
        by_id.setdefault(entry.id, entry)
    return tuple(by_id.values())


def _is_fragment(gloss: str) -> bool:
    """A gloss that trails off ("… is…") reads as a truncated definition."""
    return gloss.rstrip().endswith(("…", "...", "..."))
