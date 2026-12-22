from pathlib import Path

from wenyan.bootstrap import build_job_context
from wenyan.core.ports.artifact_ref import SegmentArtifactKind, SegmentRef
from wenyan.core.notes.construction_index import explained_constructions
from wenyan.jobs.annotate_segment_context import run_annotate_segment_context
from wenyan.jobs.annotate_segment_grammar import run_annotate_segment_grammar
from wenyan.jobs.context import JobOptions
from wenyan.jobs.ingest_document import run_ingest_document
from wenyan.jobs.review_segment_context import run_review_segment_context
from wenyan.jobs.review_segment_grammar import run_review_segment_grammar
from wenyan.jobs.review_segment_tokenization import run_review_segment_tokenization
from wenyan.jobs.split_paragraphs import run_split_paragraphs
from wenyan.jobs.split_segments import run_split_segments
from wenyan.jobs.tokenize_segment import run_tokenize_segment
from wenyan_models.artifacts.segment import GrammarNotesArtifact, SegmentReview
from wenyan_models.domain.enums import ReviewStatus
from wenyan_models.domain.results import JobFailure, Promoted, Skipped, outcome_exit_code
from wenyan_models.domain.targets import SingleSegment
from conftest import install_sunzi_chapter_proposal


def _prepare_segment_with_approved_tokenization(tmp_workspace: Path) -> tuple[object, object]:
    ctx = build_job_context(tmp_workspace)
    source_dir = tmp_workspace / "sources" / "documents" / "sunzi-bingfa"
    doc_id = run_ingest_document(ctx, source_dir, JobOptions()).artifact  # type: ignore[union-attr]
    chapter_proposal = install_sunzi_chapter_proposal(ctx, doc_id)
    chapter_id_value = chapter_proposal.chapters[0].id
    paragraphs = run_split_paragraphs(ctx, doc_id, chapter_id_value, JobOptions()).artifact  # type: ignore[union-attr]
    first_paragraph_id = paragraphs.paragraphs[0].id
    draft = run_split_segments(ctx, doc_id, first_paragraph_id, JobOptions()).artifact  # type: ignore[union-attr]
    first_segment_id = draft.segments[0].id
    run_tokenize_segment(ctx, doc_id, SingleSegment(segment_id=first_segment_id), JobOptions())
    run_review_segment_tokenization(ctx, doc_id, SingleSegment(segment_id=first_segment_id), JobOptions())
    return ctx, (doc_id, first_segment_id)


def test_annotate_segment_grammar_requires_approved_tokenization_review(tmp_workspace: Path) -> None:
    ctx = build_job_context(tmp_workspace)
    source_dir = tmp_workspace / "sources" / "documents" / "sunzi-bingfa"
    doc_id = run_ingest_document(ctx, source_dir, JobOptions()).artifact  # type: ignore[union-attr]
    chapter_proposal = install_sunzi_chapter_proposal(ctx, doc_id)
    chapter_id_value = chapter_proposal.chapters[0].id
    paragraphs = run_split_paragraphs(ctx, doc_id, chapter_id_value, JobOptions()).artifact  # type: ignore[union-attr]
    first_paragraph_id = paragraphs.paragraphs[0].id
    draft = run_split_segments(ctx, doc_id, first_paragraph_id, JobOptions()).artifact  # type: ignore[union-attr]
    first_segment_id = draft.segments[0].id
    run_tokenize_segment(ctx, doc_id, SingleSegment(segment_id=first_segment_id), JobOptions())

    outcome = run_annotate_segment_grammar(
        ctx,
        doc_id,
        SingleSegment(segment_id=first_segment_id),
        JobOptions(),
    )
    assert isinstance(outcome, JobFailure)
    assert outcome.code == "missing-input"


def test_annotate_segment_grammar_writes_artifact(tmp_workspace: Path) -> None:
    ctx, (doc_id, segment_id_value) = _prepare_segment_with_approved_tokenization(tmp_workspace)

    outcome = run_annotate_segment_grammar(
        ctx,
        doc_id,
        SingleSegment(segment_id=segment_id_value),
        JobOptions(),
    )
    assert outcome_exit_code(outcome) == 0
    assert isinstance(outcome, Promoted)
    grammar_ref = SegmentRef(SegmentArtifactKind.GRAMMAR_NOTES, doc_id, segment_id_value)
    assert ctx.artifacts.exists(grammar_ref)
    grammar = ctx.artifacts.read(grammar_ref, GrammarNotesArtifact)
    assert all(note.anchor_token_ids for note in grammar.grammar_notes)


def test_annotate_segment_grammar_skips_current_artifact(tmp_workspace: Path) -> None:
    ctx, (doc_id, segment_id_value) = _prepare_segment_with_approved_tokenization(tmp_workspace)
    run_annotate_segment_grammar(ctx, doc_id, SingleSegment(segment_id=segment_id_value), JobOptions())

    outcome = run_annotate_segment_grammar(
        ctx,
        doc_id,
        SingleSegment(segment_id=segment_id_value),
        JobOptions(),
    )
    assert isinstance(outcome, Skipped)


def test_later_segment_does_not_repeat_an_approved_construction(tmp_workspace: Path) -> None:
    ctx = build_job_context(tmp_workspace)
    source_dir = tmp_workspace / "sources" / "documents" / "sunzi-bingfa"
    doc_id = run_ingest_document(ctx, source_dir, JobOptions()).artifact  # type: ignore[union-attr]
    chapter_id_value = install_sunzi_chapter_proposal(ctx, doc_id).chapters[0].id
    paragraphs = run_split_paragraphs(ctx, doc_id, chapter_id_value, JobOptions()).artifact  # type: ignore[union-attr]
    drafts = [run_split_segments(ctx, doc_id, p.id, JobOptions()).artifact for p in paragraphs.paragraphs]  # type: ignore[union-attr]
    first, second = [s.id for draft in drafts for s in draft.segments if "之" in s.text][:2]

    def draft_notes(segment: object) -> GrammarNotesArtifact:
        target = SingleSegment(segment_id=segment)  # type: ignore[arg-type]
        run_tokenize_segment(ctx, doc_id, target, JobOptions())
        run_review_segment_tokenization(ctx, doc_id, target, JobOptions())
        return run_annotate_segment_grammar(ctx, doc_id, target, JobOptions(force=True)).artifact  # type: ignore[union-attr]

    def explained(*, approved_only: bool) -> dict[str, str]:
        return explained_constructions(ctx.artifacts, doc_id, second, "之", approved_only=approved_only)

    assert draft_notes(first).grammar_notes[0].constructions == ("之-modifier",)
    assert explained(approved_only=True) == {}
    assert list(explained(approved_only=False)) == ["之-modifier"]
    assert draft_notes(second).grammar_notes
    run_review_segment_grammar(ctx, doc_id, SingleSegment(segment_id=first), JobOptions())
    assert draft_notes(second).grammar_notes == ()
    assert draft_notes(first).grammar_notes


def test_review_segment_grammar_approves(tmp_workspace: Path) -> None:
    ctx, (doc_id, segment_id_value) = _prepare_segment_with_approved_tokenization(tmp_workspace)
    run_annotate_segment_grammar(ctx, doc_id, SingleSegment(segment_id=segment_id_value), JobOptions())

    outcome = run_review_segment_grammar(ctx, doc_id, SingleSegment(segment_id=segment_id_value), JobOptions())
    assert outcome_exit_code(outcome) == 0
    assert isinstance(outcome, Promoted)
    review = ctx.artifacts.read(
        SegmentRef(SegmentArtifactKind.GRAMMAR_REVIEW, doc_id, segment_id_value),
        SegmentReview,
    )
    assert review.status == ReviewStatus.APPROVED


def test_review_segment_grammar_rejects(tmp_workspace: Path, monkeypatch) -> None:
    from wenyan.core.adapters import mock_llm_client

    original = mock_llm_client.MockLLMClient._grammar_review

    def reject_review(self, prompt, model):  # type: ignore[no-untyped-def]
        result = original(self, prompt, model)
        return result.model_copy(update={"status": ReviewStatus.REJECTED})

    monkeypatch.setattr(mock_llm_client.MockLLMClient, "_grammar_review", reject_review)

    ctx, (doc_id, segment_id_value) = _prepare_segment_with_approved_tokenization(tmp_workspace)
    run_annotate_segment_grammar(ctx, doc_id, SingleSegment(segment_id=segment_id_value), JobOptions())

    outcome = run_review_segment_grammar(ctx, doc_id, SingleSegment(segment_id=segment_id_value), JobOptions())
    assert isinstance(outcome, JobFailure)
    assert outcome.code == "review-rejected"


def test_annotate_segment_context_is_skill_driven_stub(tmp_workspace: Path) -> None:
    ctx, (doc_id, segment_id_value) = _prepare_segment_with_approved_tokenization(tmp_workspace)

    outcome = run_annotate_segment_context(
        ctx,
        doc_id,
        SingleSegment(segment_id=segment_id_value),
        JobOptions(),
    )
    assert isinstance(outcome, JobFailure)
    assert outcome.code == "not-implemented"
    assert "drafting-context-notes" in outcome.message


def test_review_segment_context_is_skill_driven_stub(tmp_workspace: Path) -> None:
    ctx, (doc_id, segment_id_value) = _prepare_segment_with_approved_tokenization(tmp_workspace)

    outcome = run_review_segment_context(ctx, doc_id, SingleSegment(segment_id=segment_id_value), JobOptions())
    assert isinstance(outcome, JobFailure)
    assert outcome.code == "not-implemented"
    assert "reviewing-context-notes" in outcome.message
