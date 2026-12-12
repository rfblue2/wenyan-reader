import json
from pathlib import Path

from wenyan.bootstrap import build_job_context
from wenyan.core.ports.artifact_ref import SegmentArtifactKind, SegmentRef
from wenyan.jobs.annotate_segment_grammar import run_annotate_segment_grammar
from wenyan.jobs.context import JobOptions
from wenyan.jobs.gloss_segment import run_gloss_segment
from wenyan.jobs.ingest_document import run_ingest_document
from wenyan.jobs.review_segment_gloss import run_review_segment_gloss
from wenyan.jobs.review_segment_grammar import run_review_segment_grammar
from wenyan.jobs.review_segment_tokenization import run_review_segment_tokenization
from wenyan.jobs.split_paragraphs import run_split_paragraphs
from wenyan.jobs.split_segments import run_split_segments
from wenyan.jobs.tokenize_segment import run_tokenize_segment
from wenyan.core.run.segment_pipeline import component_unit_status
from wenyan_models.artifacts.segment import SegmentInput, SegmentReview, TokenizationArtifact
from wenyan_models.domain.enums import ComponentKind, ReviewStatus, UnitStatus
from wenyan_models.domain.results import JobFailure, Promoted
from wenyan_models.domain.targets import SingleSegment
from conftest import install_sunzi_chapter_proposal


def _prepare_segment(tmp_workspace: Path) -> tuple[object, object, object]:
    ctx = build_job_context(tmp_workspace)
    source_dir = tmp_workspace / "sources" / "documents" / "sunzi-bingfa"
    doc_id = run_ingest_document(ctx, source_dir, JobOptions()).artifact  # type: ignore[union-attr]
    chapter_proposal = install_sunzi_chapter_proposal(ctx, doc_id)
    chapter_id_value = chapter_proposal.chapters[0].id
    paragraphs = run_split_paragraphs(ctx, doc_id, chapter_id_value, JobOptions()).artifact  # type: ignore[union-attr]
    first_paragraph_id = paragraphs.paragraphs[0].id
    draft = run_split_segments(ctx, doc_id, first_paragraph_id, JobOptions()).artifact  # type: ignore[union-attr]
    first_segment_id = draft.segments[0].id
    return ctx, doc_id, first_segment_id


def test_tokenize_segment_deletes_tokenization_review_on_rerun(tmp_workspace: Path) -> None:
    ctx, doc_id, segment_id_value = _prepare_segment(tmp_workspace)
    target = SingleSegment(segment_id=segment_id_value)
    run_tokenize_segment(ctx, doc_id, target, JobOptions())
    run_review_segment_tokenization(ctx, doc_id, SingleSegment(segment_id=segment_id_value), JobOptions())
    review_ref = SegmentRef(SegmentArtifactKind.TOKENIZATION_REVIEW, doc_id, segment_id_value)
    assert ctx.artifacts.exists(review_ref)

    outcome = run_tokenize_segment(ctx, doc_id, target, JobOptions(force=True))
    assert isinstance(outcome, Promoted)
    assert not ctx.artifacts.exists(review_ref)


def test_gloss_segment_deletes_gloss_review_on_rerun(tmp_workspace: Path) -> None:
    ctx, doc_id, segment_id_value = _prepare_segment(tmp_workspace)
    target = SingleSegment(segment_id=segment_id_value)
    run_tokenize_segment(ctx, doc_id, target, JobOptions())
    run_review_segment_tokenization(ctx, doc_id, SingleSegment(segment_id=segment_id_value), JobOptions())
    run_gloss_segment(ctx, doc_id, target, JobOptions())
    run_review_segment_gloss(ctx, doc_id, SingleSegment(segment_id=segment_id_value), JobOptions())
    review_ref = SegmentRef(SegmentArtifactKind.GLOSS_REVIEW, doc_id, segment_id_value)
    assert ctx.artifacts.exists(review_ref)

    outcome = run_gloss_segment(ctx, doc_id, target, JobOptions(force=True))
    assert isinstance(outcome, Promoted)
    assert not ctx.artifacts.exists(review_ref)


def test_annotate_segment_grammar_deletes_grammar_review_on_rerun(tmp_workspace: Path) -> None:
    ctx, doc_id, segment_id_value = _prepare_segment(tmp_workspace)
    target = SingleSegment(segment_id=segment_id_value)
    run_tokenize_segment(ctx, doc_id, target, JobOptions())
    run_review_segment_tokenization(ctx, doc_id, SingleSegment(segment_id=segment_id_value), JobOptions())
    run_annotate_segment_grammar(ctx, doc_id, target, JobOptions())
    run_review_segment_grammar(ctx, doc_id, SingleSegment(segment_id=segment_id_value), JobOptions())
    review_ref = SegmentRef(SegmentArtifactKind.GRAMMAR_REVIEW, doc_id, segment_id_value)
    assert ctx.artifacts.exists(review_ref)

    outcome = run_annotate_segment_grammar(ctx, doc_id, target, JobOptions(force=True))
    assert isinstance(outcome, Promoted)
    assert not ctx.artifacts.exists(review_ref)
    assert ctx.artifacts.exists(
        SegmentRef(SegmentArtifactKind.GRAMMAR_NOTES, doc_id, segment_id_value)
    )


def test_hand_edited_tokenization_makes_status_stale(tmp_workspace: Path) -> None:
    ctx, doc_id, segment_id_value = _prepare_segment(tmp_workspace)
    target = SingleSegment(segment_id=segment_id_value)
    run_tokenize_segment(ctx, doc_id, target, JobOptions())
    run_review_segment_tokenization(ctx, doc_id, target, JobOptions())
    review = ComponentKind.REVIEW_SEGMENT_TOKENIZATION
    assert component_unit_status(ctx.artifacts, doc_id, segment_id_value, review) == UnitStatus.COMPLETE

    ref = SegmentRef(SegmentArtifactKind.TOKENIZATION, doc_id, segment_id_value)
    tokenization = ctx.artifacts.read(ref, TokenizationArtifact)
    ctx.artifacts.write(ref, tokenization.model_copy(update={"tokens": tokenization.tokens[:-1]}), dry_run=False)
    assert component_unit_status(ctx.artifacts, doc_id, segment_id_value, review) == UnitStatus.STALE

    ctx.artifacts.write(ref, tokenization.model_copy(update={"input_hash": "sha256:old"}), dry_run=False)
    tokenize = ComponentKind.TOKENIZE_SEGMENT
    assert component_unit_status(ctx.artifacts, doc_id, segment_id_value, tokenize) == UnitStatus.STALE


def test_rerun_of_current_rejected_review_fails(tmp_workspace: Path) -> None:
    ctx, doc_id, segment_id_value = _prepare_segment(tmp_workspace)
    target = SingleSegment(segment_id=segment_id_value)
    run_tokenize_segment(ctx, doc_id, target, JobOptions())
    run_review_segment_tokenization(ctx, doc_id, target, JobOptions())
    ref = SegmentRef(SegmentArtifactKind.TOKENIZATION_REVIEW, doc_id, segment_id_value)
    review = ctx.artifacts.read(ref, SegmentReview)
    ctx.artifacts.write(ref, review.model_copy(update={"status": ReviewStatus.REJECTED}), dry_run=False)

    outcome = run_review_segment_tokenization(ctx, doc_id, target, JobOptions())
    assert isinstance(outcome, JobFailure)
    assert outcome.code == "review-rejected"


def test_agent_provider_waits_for_response_files(tmp_workspace: Path) -> None:
    from dataclasses import replace

    from wenyan.core.adapters.agent_llm_client import AgentLLMClient, pending_requests
    from wenyan_models.domain.results import outcome_exit_code

    ctx, doc_id, segment_id_value = _prepare_segment(tmp_workspace)
    root = tmp_workspace / "agent"
    agent_ctx = replace(ctx, llm=AgentLLMClient(root))
    target = SingleSegment(segment_id=segment_id_value)
    outcome = run_tokenize_segment(agent_ctx, doc_id, target, JobOptions())
    assert isinstance(outcome, JobFailure)
    assert outcome_exit_code(outcome) == 3

    [request] = pending_requests(root)
    mock = run_tokenize_segment(ctx, doc_id, target, JobOptions(dry_run=True))
    assert isinstance(mock, Promoted)
    surfaces = [token.surface for token in mock.artifact.tokens]
    Path(str(request["responsePath"])).write_text(json.dumps({"surfaces": surfaces}), encoding="utf-8")
    assert isinstance(run_tokenize_segment(agent_ctx, doc_id, target, JobOptions()), Promoted)


def test_place_surfaces_computes_offsets_and_skips_punctuation() -> None:
    from wenyan.jobs.tokenize_segment import place_surfaces

    tokens = place_surfaces("兵者，詭道也。", ("兵者", "，", "詭", "道", "也"))
    assert not isinstance(tokens, str)
    assert [(t.surface, t.start, t.end) for t in tokens] == [("兵者", 0, 2), ("詭", 3, 4), ("道", 4, 5), ("也", 5, 6)]
    assert isinstance(place_surfaces("兵者", ("者", "兵")), str)


def test_run_continues_past_waiting_components(tmp_workspace: Path) -> None:
    from dataclasses import replace

    from wenyan.core.adapters.agent_llm_client import AgentLLMClient, pending_requests
    from wenyan.jobs.run_preprocess import run_preprocess

    ctx, doc_id, segment_id_value = _prepare_segment(tmp_workspace)
    target = SingleSegment(segment_id=segment_id_value)
    run_tokenize_segment(ctx, doc_id, target, JobOptions())
    run_review_segment_tokenization(ctx, doc_id, target, JobOptions())
    root = tmp_workspace / "agent"
    agent_ctx = replace(ctx, llm=AgentLLMClient(root))
    outcome = run_preprocess(agent_ctx, doc_id, segment_id_value=segment_id_value, options=JobOptions())
    assert isinstance(outcome, JobFailure)
    assert sorted(str(r["template"]) for r in pending_requests(root)) == ["segment-gloss", "segment-grammar"]


def test_run_paragraph_advances_every_segment(tmp_workspace: Path) -> None:
    from dataclasses import replace

    from wenyan.core.adapters.agent_llm_client import AgentLLMClient, pending_requests
    from wenyan.jobs.run_preprocess import run_paragraph
    from wenyan_models.artifacts.paragraph import ParagraphDraft
    from wenyan.core.ports.artifact_ref import ParagraphArtifactKind, ParagraphRef

    ctx, doc_id, segment_id_value = _prepare_segment(tmp_workspace)
    segment_input = ctx.artifacts.read(SegmentRef(SegmentArtifactKind.INPUT, doc_id, segment_id_value), SegmentInput)
    paragraph_id_value = segment_input.paragraph_id
    draft = ctx.artifacts.read(ParagraphRef(ParagraphArtifactKind.DRAFT, doc_id, paragraph_id_value), ParagraphDraft)
    root = tmp_workspace / "agent"
    outcome = run_paragraph(replace(ctx, llm=AgentLLMClient(root)), doc_id, paragraph_id_value, JobOptions())
    assert isinstance(outcome, JobFailure)
    assert outcome.code == "awaiting-agent"
    assert len(pending_requests(root)) == len(draft.segments)
