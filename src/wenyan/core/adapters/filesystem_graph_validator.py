from pathlib import Path

from pydantic import BaseModel

from wenyan.core.adapters.filesystem_normalized_text_store import FilesystemNormalizedTextStore
from wenyan.core.ports.artifact_ref import (
    ArtifactRef,
    DocumentArtifactKind,
    DocumentRef,
    ParagraphArtifactKind,
    ParagraphRef,
    SegmentArtifactKind,
    SegmentRef,
)
from wenyan.core.ports.artifact_store import ArtifactStore
from wenyan.core.ports.graph_validator import GraphValidationReport, GraphValidator, ValidationIssue
from wenyan.core.run.segment_pipeline import SEGMENT_STAGES, SEGMENT_SUBJOBS, component_artifact_ref, component_unit_status
from wenyan.core.run.work_queue import iter_paragraphs
from wenyan.core.spans import validate_segment_texts, validate_tokens
from wenyan_models.artifacts.normalized import NormalizedDocument
from wenyan_models.artifacts.paragraph import ParagraphDraft
from wenyan_models.artifacts.segment import SegmentInput, TokenizationArtifact
from wenyan_models.artifacts.structure import ChapterProposalItem, ParagraphProposalItem
from wenyan_models.domain.enums import UnitStatus
from wenyan_models.domain.ids import ChapterId, DocumentId, ParagraphId, SegmentId

_SEGMENT_MODELS: dict[SegmentArtifactKind, type[BaseModel]] = {
    SegmentArtifactKind.INPUT: SegmentInput,
    **{stage.draft_kind: stage.draft_model for stage in SEGMENT_STAGES},
    **{stage.review_kind: stage.review_model for stage in SEGMENT_STAGES},
}


class FilesystemGraphValidator(GraphValidator):
    """Walks preprocess artifacts in scope: parse errors, stale components, broken spans and offsets, temp files."""

    def __init__(self, artifacts: ArtifactStore, repo_root: Path) -> None:
        self._artifacts = artifacts
        self._repo_root = repo_root
        self._normalized_text = FilesystemNormalizedTextStore(repo_root, artifacts)

    def validate_document(self, document_id: DocumentId) -> GraphValidationReport:
        issues = self._normalized_issues(document_id)
        if not issues:
            for chapter, paragraph in iter_paragraphs(self._artifacts, document_id):
                issues += self._paragraph_issues(document_id, chapter, paragraph)
        issues += self._temp_file_issues(document_id)
        return GraphValidationReport(issues=tuple(issues))

    def validate_chapter(self, document_id: DocumentId, chapter_id: ChapterId) -> GraphValidationReport:
        issues = self._normalized_issues(document_id)
        if not issues:
            for chapter, paragraph in iter_paragraphs(self._artifacts, document_id):
                if chapter.id == chapter_id:
                    issues += self._paragraph_issues(document_id, chapter, paragraph)
        return GraphValidationReport(issues=tuple(issues))

    def validate_paragraph(self, document_id: DocumentId, paragraph_id: ParagraphId) -> GraphValidationReport:
        issues = self._normalized_issues(document_id)
        if not issues:
            for chapter, paragraph in iter_paragraphs(self._artifacts, document_id):
                if paragraph.id == paragraph_id:
                    issues += self._paragraph_issues(document_id, chapter, paragraph)
        return GraphValidationReport(issues=tuple(issues))

    def validate_segment(self, document_id: DocumentId, segment_id: SegmentId) -> GraphValidationReport:
        issues = self._normalized_issues(document_id) or self._segment_issues(document_id, segment_id)
        return GraphValidationReport(issues=tuple(issues))

    def _normalized_issues(self, document_id: DocumentId) -> list[ValidationIssue]:
        ref = DocumentRef(DocumentArtifactKind.NORMALIZED_DOCUMENT, document_id)
        if not self._artifacts.exists(ref):
            return [ValidationIssue(code="missing-artifact", message="normalized document is missing", ref=ref)]
        normalized = self._artifacts.read(ref, NormalizedDocument)
        if not self._normalized_text.sidecar_exists(document_id):
            return [ValidationIssue(code="missing-artifact", message="normalized text sidecar is missing", ref=ref)]
        if not self._normalized_text.verify_hash(document_id, normalized.normalized_hash):
            return [
                ValidationIssue(code="hash-mismatch", message="normalized text hash does not match manifest", ref=ref)
            ]
        return []

    def _paragraph_issues(
        self,
        document_id: DocumentId,
        chapter: ChapterProposalItem,
        paragraph: ParagraphProposalItem,
    ) -> list[ValidationIssue]:
        ref = ParagraphRef(ParagraphArtifactKind.DRAFT, document_id, paragraph.id)
        if not self._artifacts.exists(ref):
            return []
        draft = self._read(ref, ParagraphDraft)
        if isinstance(draft, ValidationIssue):
            return [draft]
        issues: list[ValidationIssue] = []
        text = self._normalized_text.read_slice(
            document_id, chapter.start + paragraph.start, chapter.start + paragraph.end
        )
        for check in validate_segment_texts(text, [segment.text for segment in draft.segments]).checks:
            issues.append(ValidationIssue(code=check.code, message=check.message, ref=ref))
        for segment in draft.segments:
            input_ref = SegmentRef(SegmentArtifactKind.INPUT, document_id, segment.id)
            if not self._artifacts.exists(input_ref):
                issues.append(ValidationIssue(code="dangling-ref", message="draft segment has no input", ref=input_ref))
                continue
            segment_input = self._read(input_ref, SegmentInput)
            if isinstance(segment_input, ValidationIssue):
                issues.append(segment_input)
                continue
            if segment_input.paragraph_id != paragraph.id:
                issues.append(
                    ValidationIssue(
                        code="duplicate-id",
                        message=f"segment id is also used by paragraph {segment_input.paragraph_id}",
                        ref=input_ref,
                    ),
                )
                continue
            issues += self._segment_issues(document_id, segment.id)
        return issues

    def _segment_issues(self, document_id: DocumentId, segment_id: SegmentId) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        for kind, model in _SEGMENT_MODELS.items():
            ref = SegmentRef(kind, document_id, segment_id)
            if self._artifacts.exists(ref) and isinstance(parsed := self._read(ref, model), ValidationIssue):
                issues.append(parsed)
        if issues:
            return issues
        for component in SEGMENT_SUBJOBS:
            if component_unit_status(self._artifacts, document_id, segment_id, component) == UnitStatus.STALE:
                stale_ref = component_artifact_ref(document_id, segment_id, component)
                issues.append(ValidationIssue(code="stale", message=f"{component.value} is stale", ref=stale_ref))
        tokenization_ref = SegmentRef(SegmentArtifactKind.TOKENIZATION, document_id, segment_id)
        if self._artifacts.exists(tokenization_ref):
            tokenization = self._artifacts.read(tokenization_ref, TokenizationArtifact)
            for check in validate_tokens(tokenization.text, tokenization.tokens).checks:
                issues.append(ValidationIssue(code=check.code, message=check.message, ref=tokenization_ref))
        return issues

    def _temp_file_issues(self, document_id: DocumentId) -> list[ValidationIssue]:
        root = self._repo_root / DocumentRef(DocumentArtifactKind.NORMALIZED_DOCUMENT, document_id).relative_path.parent
        return [
            ValidationIssue(code="temp-file", message=f"leftover temp file {path.relative_to(self._repo_root)}")
            for path in sorted(root.rglob("*.tmp"))
        ]

    def _read[T: BaseModel](self, ref: ArtifactRef, model: type[T]) -> T | ValidationIssue:
        try:
            return self._artifacts.read(ref, model)
        except ValueError as exc:
            return ValidationIssue(code="invalid-artifact", message=str(exc).splitlines()[0], ref=ref)
