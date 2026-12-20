from wenyan.core.gloss.common_words import common_gloss_ids, common_senses, load_common_words
from wenyan.core.gloss.glossary_draft import load_glossary_draft
from wenyan.core.package.build import build_document_package
from wenyan.core.package.collect import collect_ready_paragraphs
from wenyan.core.package.input_hash import package_input_hash
from wenyan.core.package.promote import plan_content_writes, promote_content_writes
from wenyan.core.package.validate import validate_document_package
from wenyan.core.ports.artifact_ref import DocumentArtifactKind, DocumentRef
from wenyan.jobs.context import JobContext, JobOptions
from wenyan_models.artifacts.normalized import NormalizedDocument
from wenyan_models.artifacts.package import PackageValidationArtifact
from wenyan_models.domain.enums import ValidationStatus
from wenyan_models.domain.ids import DocumentId
from wenyan_models.domain.results import JobFailure, JobOutcome, Promoted, Skipped
from wenyan_models.reader.document import GlossIndex


def run_package_document(
    ctx: JobContext,
    document_id: DocumentId,
    options: JobOptions,
) -> JobOutcome[PackageValidationArtifact]:
    normalized_ref = DocumentRef(DocumentArtifactKind.NORMALIZED_DOCUMENT, document_id)
    if not ctx.artifacts.exists(normalized_ref):
        return JobFailure(code="missing-input", message="normalized document is missing")
    normalized = ctx.artifacts.read(normalized_ref, NormalizedDocument)

    ready_paragraphs = collect_ready_paragraphs(ctx.artifacts, document_id)
    if not ready_paragraphs:
        return JobFailure(
            code="nothing-to-package",
            message="no paragraphs with passed assembly validation",
        )

    glossary = load_glossary_draft(ctx.artifacts, document_id)
    common_words = load_common_words(ctx.repo_root)
    input_hash = package_input_hash(
        normalized_hash=normalized.normalized_hash,
        glossary=glossary,
        paragraphs={
            item.paragraph_id: (item.assembly_input_hash, item.ordinal, item.chapter_paragraph_count)
            for item in ready_paragraphs
        },
        common_words=common_words,
    )

    validation_ref = DocumentRef(DocumentArtifactKind.PACKAGE_VALIDATION, document_id)
    if ctx.artifacts.exists(validation_ref) and not options.force:
        existing = ctx.artifacts.read(validation_ref, PackageValidationArtifact)
        if existing.input_hash == input_hash and existing.status == ValidationStatus.PASSED:
            return Skipped(reason="document package is current")

    glosses = {entry.id: entry for entry in glossary.glosses}
    for sense in common_senses(common_words):
        glosses.setdefault(sense.id, sense)
    gloss_index = GlossIndex(glosses=tuple(glosses.values()))
    manifest, chapter_packages, paragraph_packages = build_document_package(
        document_id,
        normalized.title,
        ready_paragraphs,
        common_gloss_ids(common_words, gloss_index.glosses),
    )
    validation = validate_document_package(
        manifest=manifest,
        gloss_index=gloss_index,
        chapter_packages=chapter_packages,
        paragraph_packages=paragraph_packages,
        input_hash=input_hash,
        paragraphs_packaged=len(ready_paragraphs),
    )
    if validation.status == ValidationStatus.FAILED:
        if not options.dry_run:
            ctx.artifacts.write(validation_ref, validation, dry_run=False)
        return JobFailure(
            code="validation-failed",
            message="document package validation failed",
        )

    if options.dry_run:
        return Promoted(artifact=validation)

    content_writes = plan_content_writes(
        ctx.repo_root,
        document_id,
        manifest,
        gloss_index,
        chapter_packages,
        paragraph_packages,
        common_words,
    )
    promote_content_writes(content_writes, dry_run=False)
    ctx.artifacts.write(validation_ref, validation, dry_run=False)
    return Promoted(artifact=validation)
