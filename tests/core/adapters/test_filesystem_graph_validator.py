import uuid
from pathlib import Path

from wenyan.core.adapters.filesystem_graph_validator import FilesystemGraphValidator
from wenyan.core.ports.artifact_ref import ParagraphArtifactKind, ParagraphRef, SegmentArtifactKind, SegmentRef
from wenyan.jobs.context import JobOptions
from wenyan.jobs.review_segment_tokenization import run_review_segment_tokenization
from wenyan.jobs.split_segments import run_split_segments
from wenyan.jobs.tokenize_segment import run_tokenize_segment
from wenyan_models.artifacts.segment import SegmentInput, TokenizationArtifact
from wenyan_models.domain.targets import SingleSegment
from jobs.test_segment_review_invalidation import _prepare_segment


def test_validate_document_reports_stale_invalid_and_temp_files(tmp_workspace: Path) -> None:
    ctx, doc_id, segment_id_value = _prepare_segment(tmp_workspace)
    target = SingleSegment(segment_id=segment_id_value)
    run_tokenize_segment(ctx, doc_id, target, JobOptions())
    run_review_segment_tokenization(ctx, doc_id, target, JobOptions())
    validator = FilesystemGraphValidator(ctx.artifacts, ctx.repo_root)
    assert validator.validate_document(doc_id).ok

    ref = SegmentRef(SegmentArtifactKind.TOKENIZATION, doc_id, segment_id_value)
    tokenization = ctx.artifacts.read(ref, TokenizationArtifact)
    ctx.artifacts.write(ref, tokenization.model_copy(update={"tokens": tokenization.tokens[:-1]}), dry_run=False)
    codes = {issue.code for issue in validator.validate_segment(doc_id, segment_id_value).issues}
    assert codes == {"stale", "token-coverage"}

    path = ctx.repo_root / ref.relative_path
    path.write_text("{", encoding="utf-8")
    path.with_name("x.json.tmp").write_text("", encoding="utf-8")
    codes = {issue.code for issue in validator.validate_document(doc_id).issues}
    assert codes == {"invalid-artifact", "temp-file"}


def test_split_mints_fresh_segment_ids_and_validator_flags_reused_ones(tmp_workspace: Path) -> None:
    ctx, doc_id, segment_id_value = _prepare_segment(tmp_workspace)
    input_ref = SegmentRef(SegmentArtifactKind.INPUT, doc_id, segment_id_value)
    segment_input = ctx.artifacts.read(input_ref, SegmentInput)
    redraft = run_split_segments(ctx, doc_id, segment_input.paragraph_id, JobOptions(force=True)).artifact  # type: ignore[union-attr]
    assert segment_id_value not in {segment.id for segment in redraft.segments}

    other_paragraph = str(uuid.uuid4())
    ctx.artifacts.write(input_ref, segment_input.model_copy(update={"paragraph_id": other_paragraph}), dry_run=False)
    validator = FilesystemGraphValidator(ctx.artifacts, ctx.repo_root)
    ctx.artifacts.write(
        ParagraphRef(ParagraphArtifactKind.DRAFT, doc_id, segment_input.paragraph_id),
        redraft.model_copy(update={"segments": (redraft.segments[0].model_copy(update={"id": segment_id_value}),)}),
        dry_run=False,
    )
    codes = {issue.code for issue in validator.validate_document(doc_id).issues}
    assert "duplicate-id" in codes
