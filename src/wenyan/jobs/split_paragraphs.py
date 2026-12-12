from wenyan.core.hashing import sha256_text
from wenyan.core.ports.artifact_ref import (
    ChapterArtifactKind,
    ChapterRef,
    DocumentArtifactKind,
    DocumentRef,
)
from wenyan.core.ports.artifact_store import ArtifactWrite
from wenyan.core.ports.prompt_context import PromptTextSlice
from wenyan.core.spans import validate_spans
from wenyan.jobs.context import JobContext, JobOptions, complete_or_pending
from wenyan_models.artifacts.structure import ChapterProposal, ParagraphProposal
from wenyan_models.domain.enums import ValidationStatus
from wenyan_models.domain.ids import ChapterId, DocumentId, paragraph_id
from wenyan_models.domain.results import JobFailure, JobOutcome, Promoted, Skipped
from wenyan_models.domain.spans import ParagraphSpan


def run_split_paragraphs(
    ctx: JobContext,
    document_id: DocumentId,
    chapter_id: ChapterId,
    options: JobOptions,
) -> JobOutcome[ParagraphProposal]:
    chapter_proposal = ctx.artifacts.read(
        DocumentRef(DocumentArtifactKind.CHAPTER_PROPOSAL, document_id),
        ChapterProposal,
    )
    chapter = next((item for item in chapter_proposal.chapters if item.id == chapter_id), None)
    if chapter is None:
        return JobFailure(code="missing-chapter", message="chapter not found in proposal")
    chapter_length = chapter.end - chapter.start
    proposal_ref = ChapterRef(ChapterArtifactKind.PARAGRAPH_PROPOSAL, document_id, chapter_id)
    chapter_text = ctx.normalized_text.read_slice(document_id, chapter.start, chapter.end)
    input_hash = sha256_text(chapter_text)
    if ctx.artifacts.exists(proposal_ref) and not options.force:
        existing = ctx.artifacts.read(proposal_ref, ParagraphProposal)
        if existing.input_hash == input_hash:
            return Skipped(reason="paragraph proposal is current")
    context: dict[str, str | PromptTextSlice] = {
        "chapter_text": PromptTextSlice(document_id, chapter.start, chapter.end),
        "document_id": str(document_id),
        "chapter_id": str(chapter_id),
        "input_hash": str(input_hash),
        "chapter_text_hash": str(input_hash),
    }
    prompt = ctx.prompts.build_prompt(
        "paragraph-structure",
        context,
        normalized_text=ctx.normalized_text,
    )
    proposal = complete_or_pending(ctx, prompt, ParagraphProposal)
    if isinstance(proposal, JobFailure):
        return proposal
    proposal = proposal.model_copy(
        update={
            "document_id": document_id,
            "chapter_id": chapter_id,
            "input_hash": input_hash,
            "chapter_text_hash": input_hash,
            "model": ctx.config.models.active_model,
            "attempts": 1,
        },
    )
    paragraph_spans = tuple(
        ParagraphSpan(id=paragraph_id(str(item.id)), start=item.start, end=item.end)
        for item in proposal.paragraphs
    )
    validation = validate_spans(chapter_length, paragraph_spans)
    if validation.status == ValidationStatus.FAILED:
        return JobFailure(code="validation", message="paragraph span validation failed")
    if options.dry_run:
        return Promoted(artifact=proposal)
    ctx.artifacts.write_batch(
        [
            ArtifactWrite(ref=proposal_ref, payload=proposal),
            ArtifactWrite(
                ref=ChapterRef(
                    ChapterArtifactKind.PARAGRAPH_PROPOSAL_VALIDATION, document_id, chapter_id
                ),
                payload=validation,
            ),
        ],
        dry_run=False,
    )
    return Promoted(artifact=proposal)
