from collections import OrderedDict

from wenyan_models.domain.ids import ChapterId, DocumentId, ParagraphId
from wenyan_models.reader.document import (
    ChapterNavItem,
    ChapterPackage,
    DocumentManifest,
    ParagraphNavItem,
)
from wenyan_models.reader.paragraph import ParagraphPackage

from wenyan.core.package.collect import ReadyParagraph


def _chapter_manifest_path(chapter_id: ChapterId) -> str:
    return f"chapters/{chapter_id}/chapter.json"


def _paragraph_path(paragraph_id: ParagraphId) -> str:
    return f"paragraphs/{paragraph_id}.json"


def build_document_package(
    document_id: DocumentId,
    title: str,
    ready_paragraphs: tuple[ReadyParagraph, ...],
    known_gloss_ids: frozenset[str] = frozenset(),
) -> tuple[DocumentManifest, dict[ChapterId, ChapterPackage], dict[ParagraphId, ParagraphPackage]]:
    chapters: OrderedDict[ChapterId, list[ReadyParagraph]] = OrderedDict()
    for item in ready_paragraphs:
        chapters.setdefault(item.chapter_id, []).append(item)

    chapter_nav: list[ChapterNavItem] = []
    chapter_packages: dict[ChapterId, ChapterPackage] = {}
    paragraph_packages: dict[ParagraphId, ParagraphPackage] = {}

    for chapter_id, paragraph_items in chapters.items():
        chapter_title = paragraph_items[0].chapter_title
        paragraph_nav = tuple(
            ParagraphNavItem(id=item.paragraph_id, ordinal=item.ordinal, path=_paragraph_path(item.paragraph_id))
            for item in paragraph_items
        )
        chapter_packages[chapter_id] = ChapterPackage(
            id=chapter_id,
            title=chapter_title,
            paragraphCount=paragraph_items[0].chapter_paragraph_count,
            paragraphs=paragraph_nav,
        )
        chapter_nav.append(
            ChapterNavItem(
                id=chapter_id,
                title=chapter_title,
                path=_chapter_manifest_path(chapter_id),
            ),
        )
        for item in paragraph_items:
            paragraph_packages[item.paragraph_id] = item.package

    _mark_new_glosses_in_reading_order(paragraph_packages, known_gloss_ids)

    manifest = DocumentManifest(
        id=document_id,
        title=title,
        chapters=tuple(chapter_nav),
    )
    return manifest, chapter_packages, paragraph_packages


def _mark_new_glosses_in_reading_order(packages: dict[ParagraphId, ParagraphPackage], known: frozenset[str]) -> None:
    """A gloss is new in the first segment, in reading order, whose tokens use it, unless the reader already
    knows it (common words); processing order does not matter."""
    seen: set[str] = set(known)
    for paragraph_id, package in packages.items():
        segments = []
        for segment in package.segments:
            new_ids = tuple(dict.fromkeys(t.gloss_id for t in segment.tokens if t.gloss_id not in seen))
            seen.update(new_ids)
            segments.append(segment.model_copy(update={"new_gloss_ids": new_ids}))
        packages[paragraph_id] = package.model_copy(update={"segments": tuple(segments)})
