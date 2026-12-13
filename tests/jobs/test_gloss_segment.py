from pathlib import Path

from wenyan.bootstrap import build_job_context
from wenyan.core.ports.artifact_ref import (
    DocumentArtifactKind,
    DocumentRef,
    SegmentArtifactKind,
    SegmentRef,
)
from wenyan.jobs.context import JobOptions
from wenyan.jobs.gloss_segment import build_glosses, run_gloss_segment
from wenyan.jobs.ingest_document import run_ingest_document
from wenyan.jobs.review_segment_gloss import run_review_segment_gloss
from wenyan.jobs.review_segment_tokenization import run_review_segment_tokenization
from wenyan.jobs.split_paragraphs import run_split_paragraphs
from wenyan.jobs.split_segments import run_split_segments
from wenyan.jobs.tokenize_segment import run_tokenize_segment
from wenyan_models.artifacts.glossary import GlossaryDraft
from wenyan_models.domain.ids import segment_id
from wenyan_models.artifacts.segment import (
    GlossEntry,
    GlossResponse,
    GlossesArtifact,
    SegmentReview,
    TokenizationArtifact,
)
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


def test_gloss_segment_requires_approved_tokenization_review(tmp_workspace: Path) -> None:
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

    outcome = run_gloss_segment(
        ctx,
        doc_id,
        SingleSegment(segment_id=first_segment_id),
        JobOptions(),
    )
    assert isinstance(outcome, JobFailure)
    assert outcome.code == "missing-input"


def test_gloss_segment_writes_artifact(tmp_workspace: Path) -> None:
    ctx, (doc_id, segment_id_value) = _prepare_segment_with_approved_tokenization(tmp_workspace)

    outcome = run_gloss_segment(
        ctx,
        doc_id,
        SingleSegment(segment_id=segment_id_value),
        JobOptions(),
    )
    assert outcome_exit_code(outcome) == 0
    assert isinstance(outcome, Promoted)
    glosses_ref = SegmentRef(SegmentArtifactKind.GLOSSES, doc_id, segment_id_value)
    assert ctx.artifacts.exists(glosses_ref)
    glosses = ctx.artifacts.read(glosses_ref, GlossesArtifact)
    tokenization = ctx.artifacts.read(
        SegmentRef(SegmentArtifactKind.TOKENIZATION, doc_id, segment_id_value),
        TokenizationArtifact,
    )
    assert len(glosses.gloss_decisions) == len(tokenization.tokens)
    assert len(glosses.new_glosses) == len(glosses.new_gloss_ids)


def test_gloss_segment_skips_current_artifact(tmp_workspace: Path) -> None:
    ctx, (doc_id, segment_id_value) = _prepare_segment_with_approved_tokenization(tmp_workspace)
    run_gloss_segment(ctx, doc_id, SingleSegment(segment_id=segment_id_value), JobOptions())

    outcome = run_gloss_segment(
        ctx,
        doc_id,
        SingleSegment(segment_id=segment_id_value),
        JobOptions(),
    )
    assert isinstance(outcome, Skipped)


def test_review_segment_gloss_approves(tmp_workspace: Path) -> None:
    ctx, (doc_id, segment_id_value) = _prepare_segment_with_approved_tokenization(tmp_workspace)
    run_gloss_segment(ctx, doc_id, SingleSegment(segment_id=segment_id_value), JobOptions())

    outcome = run_review_segment_gloss(ctx, doc_id, SingleSegment(segment_id=segment_id_value), JobOptions())
    assert outcome_exit_code(outcome) == 0
    assert isinstance(outcome, Promoted)
    review_ref = SegmentRef(SegmentArtifactKind.GLOSS_REVIEW, doc_id, segment_id_value)
    review = ctx.artifacts.read(review_ref, SegmentReview)
    assert review.status == ReviewStatus.APPROVED


def test_review_segment_gloss_rejects(tmp_workspace: Path, monkeypatch) -> None:
    from wenyan.core.adapters import mock_llm_client

    original = mock_llm_client.MockLLMClient._gloss_review

    def reject_review(self, prompt, model):  # type: ignore[no-untyped-def]
        result = original(self, prompt, model)
        return result.model_copy(update={"status": ReviewStatus.REJECTED})

    monkeypatch.setattr(mock_llm_client.MockLLMClient, "_gloss_review", reject_review)

    ctx, (doc_id, segment_id_value) = _prepare_segment_with_approved_tokenization(tmp_workspace)
    run_gloss_segment(ctx, doc_id, SingleSegment(segment_id=segment_id_value), JobOptions())

    outcome = run_review_segment_gloss(ctx, doc_id, SingleSegment(segment_id=segment_id_value), JobOptions())
    assert isinstance(outcome, JobFailure)
    assert outcome.code == "review-rejected"
    review = ctx.artifacts.read(
        SegmentRef(SegmentArtifactKind.GLOSS_REVIEW, doc_id, segment_id_value),
        SegmentReview,
    )
    assert review.status == ReviewStatus.REJECTED


def test_review_segment_gloss_updates_glossary_draft(tmp_workspace: Path) -> None:
    ctx, (doc_id, segment_id_value) = _prepare_segment_with_approved_tokenization(tmp_workspace)
    run_gloss_segment(ctx, doc_id, SingleSegment(segment_id=segment_id_value), JobOptions())

    outcome = run_review_segment_gloss(ctx, doc_id, SingleSegment(segment_id=segment_id_value), JobOptions())
    assert outcome_exit_code(outcome) == 0

    draft = ctx.artifacts.read(
        DocumentRef(DocumentArtifactKind.GLOSSARY_DRAFT, doc_id), GlossaryDraft
    )
    glosses = ctx.artifacts.read(
        SegmentRef(SegmentArtifactKind.GLOSSES, doc_id, segment_id_value), GlossesArtifact
    )
    assert len(draft.glosses) == len(glosses.new_glosses)
    assert {entry.id for entry in draft.glosses} == set(glosses.new_gloss_ids)


def test_build_glosses_mints_linked_ids_and_rejects_bad_responses() -> None:
    tokenization = TokenizationArtifact.model_validate(
        {
            "segmentId": "s1", "model": "m", "inputHash": "sha256:x", "attempts": 1, "text": "將將",
            "tokens": [
                {"id": "t1", "surface": "將", "start": 0, "end": 1},
                {"id": "t2", "surface": "將", "start": 1, "end": 2},
            ],
        },
    )
    candidates = (GlossEntry(id="g-old", surface="將", pinyin="jiāng", gloss="will"),)
    response = GlossResponse.model_validate(
        {
            "decisions": [
                {"tokenId": "t1", "reuseGlossId": "g-old"},
                {"tokenId": "t2", "newGloss": {"pinyin": "jiàng", "gloss": "general"}},
            ],
        },
    )
    built = build_glosses(response, tokenization, candidates, segment_id("s1"))
    assert isinstance(built, GlossesArtifact)
    assert built.gloss_decisions[0].gloss_id == "g-old"
    new_id = built.gloss_decisions[1].gloss_id
    assert built.new_gloss_ids == (new_id,)
    assert built.new_glosses[0].id == new_id

    missing = GlossResponse.model_validate({"decisions": [{"tokenId": "t1", "reuseGlossId": "g-old"}]})
    assert isinstance(build_glosses(missing, tokenization, candidates, segment_id("s1")), JobFailure)
    unknown = GlossResponse.model_validate(
        {"decisions": [{"tokenId": "t1", "reuseGlossId": "nope"}, {"tokenId": "t2", "reuseGlossId": "g-old"}]},
    )
    assert isinstance(build_glosses(unknown, tokenization, candidates, segment_id("s1")), JobFailure)
    fragment = GlossResponse.model_validate(
        {
            "decisions": [
                {"tokenId": "t1", "reuseGlossId": "g-old"},
                {"tokenId": "t2", "newGloss": {"pinyin": "jiàng", "gloss": "the general is…"}},
            ],
        },
    )
    assert isinstance(build_glosses(fragment, tokenization, candidates, segment_id("s1")), JobFailure)
