import uuid

from wenyan.core.package.build import build_document_package
from wenyan.core.package.collect import ReadyParagraph
from wenyan_models.reader.paragraph import ParagraphPackage


def _paragraph(chapter_id: str, gloss_ids: list[str], stale_new: list[str]) -> ReadyParagraph:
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
