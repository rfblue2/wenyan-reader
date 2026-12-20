import uuid

from wenyan.core.gloss.common_words import common_gloss_ids
from wenyan.core.package.build import build_document_package
from wenyan.core.package.collect import ReadyParagraph
from wenyan_models.artifacts.common_words import CommonWordList
from wenyan_models.artifacts.segment import GlossEntry
from wenyan_models.reader.paragraph import ParagraphPackage


def _paragraph(chapter_id: str, gloss_ids: list[str], stale_new: list[str], ordinal: int = 1, count: int = 1) -> ReadyParagraph:
    package = ParagraphPackage.model_validate(
        {
            "id": str(uuid.uuid4()),
            "segments": [
                {
                    "id": str(uuid.uuid4()),
                    "text": "x" * len(gloss_ids),
                    "newGlossIds": stale_new,
                    "tokens": [
                        {"id": f"t{i}", "surface": "x", "start": i, "end": i + 1, "glossId": gloss_id}
                        for i, gloss_id in enumerate(gloss_ids)
                    ],
                },
            ],
        },
    )
    return ReadyParagraph(
        chapter_id=chapter_id,  # type: ignore[arg-type]
        chapter_title="ch",
        paragraph_id=package.id,
        ordinal=ordinal,
        chapter_paragraph_count=count,
        package=package,
        assembly_input_hash="sha256:x",  # type: ignore[arg-type]
    )


def test_new_glosses_follow_reading_order_not_processing_order() -> None:
    chapter_id = str(uuid.uuid4())
    first = _paragraph(chapter_id, ["a", "b", "a"], stale_new=[])
    second = _paragraph(chapter_id, ["b", "c", "d"], stale_new=["d"])
    _, _, packages = build_document_package(str(uuid.uuid4()), "doc", (first, second))  # type: ignore[arg-type]
    assert packages[first.paragraph_id].segments[0].new_gloss_ids == ("a", "b")
    assert packages[second.paragraph_id].segments[0].new_gloss_ids == ("c", "d")


def test_common_word_readings_are_never_new() -> None:
    words = CommonWordList.model_validate(
        {"words": [{"surface": "之", "rank": 1, "senses": [{"id": "c1", "surface": "之", "pinyin": "zhī", "gloss": "of"}]}]},
    )
    glosses = (
        GlossEntry(id="d1", surface="之", pinyin="Zhī", gloss="possessive particle"),
        GlossEntry(id="d2", surface="將", pinyin="jiàng", gloss="general"),
    )
    known = common_gloss_ids(words, glosses)
    assert known == {"d1"}

    chapter_id = str(uuid.uuid4())
    paragraph = _paragraph(chapter_id, ["d1", "d2"], stale_new=[])
    _, _, packages = build_document_package(str(uuid.uuid4()), "doc", (paragraph,), known)  # type: ignore[arg-type]
    assert packages[paragraph.paragraph_id].segments[0].new_gloss_ids == ("d2",)


def test_chapter_keeps_source_numbering_across_gaps() -> None:
    chapter_id = str(uuid.uuid4())
    first = _paragraph(chapter_id, ["a"], stale_new=[], ordinal=1, count=3)
    third = _paragraph(chapter_id, ["b"], stale_new=[], ordinal=3, count=3)
    _, chapters, _ = build_document_package(str(uuid.uuid4()), "doc", (first, third))  # type: ignore[arg-type]
    chapter = chapters[chapter_id]  # type: ignore[index]
    assert chapter.paragraph_count == 3
    assert [p.ordinal for p in chapter.paragraphs] == [1, 3]
