from pydantic import BaseModel, Field

from wenyan_models.artifacts.segment import GlossEntry
from wenyan_models.base import DEFAULT_ARTIFACT_CONFIG
from wenyan_models.domain.ids import ChapterIdField, DocumentIdField, ParagraphIdField


class ChapterNavItem(BaseModel):
    model_config = DEFAULT_ARTIFACT_CONFIG

    id: ChapterIdField
    title: str
    path: str


class DocumentManifest(BaseModel):
    model_config = DEFAULT_ARTIFACT_CONFIG

    schema_version: int = Field(default=1, alias="schemaVersion")
    id: DocumentIdField
    title: str
    gloss_index_path: str = Field(default="glosses/index.json", alias="glossIndexPath")
    chapters: tuple[ChapterNavItem, ...]


class ParagraphNavItem(BaseModel):
    model_config = DEFAULT_ARTIFACT_CONFIG

    id: ParagraphIdField
    ordinal: int
    """1-based position of the paragraph in its chapter's source, counting paragraphs not packaged."""
    path: str


class ChapterPackage(BaseModel):
    model_config = DEFAULT_ARTIFACT_CONFIG

    id: ChapterIdField
    title: str
    paragraph_count: int = Field(alias="paragraphCount")
    """Paragraphs in the chapter's source, including those not packaged yet."""
    paragraphs: tuple[ParagraphNavItem, ...]


class GlossIndex(BaseModel):
    model_config = DEFAULT_ARTIFACT_CONFIG

    glosses: tuple[GlossEntry, ...] = ()


class LibraryItem(BaseModel):
    model_config = DEFAULT_ARTIFACT_CONFIG

    id: DocumentIdField
    title: str
    path: str


class LibraryIndex(BaseModel):
    """`content/index.json`: every packaged document, for the reader's library view."""

    model_config = DEFAULT_ARTIFACT_CONFIG

    documents: tuple[LibraryItem, ...] = ()
    common_words_path: str = Field(default="common-words.json", alias="commonWordsPath")
