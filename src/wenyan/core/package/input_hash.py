import json
from collections.abc import Mapping

from wenyan.core.hashing import sha256_text
from wenyan_models.artifacts.common_words import CommonWordList
from wenyan_models.artifacts.glossary import GlossaryDraft
from wenyan_models.domain.ids import ContentHash, ParagraphId


def package_input_hash(
    *,
    normalized_hash: ContentHash,
    glossary: GlossaryDraft,
    paragraphs: Mapping[ParagraphId, tuple[ContentHash, int, int]],
    common_words: CommonWordList,
) -> ContentHash:
    payload = {
        "normalizedHash": normalized_hash,
        "glossary": glossary.model_dump(by_alias=True),
        "paragraphs": dict(paragraphs),
        "commonWords": common_words.model_dump(by_alias=True),
    }
    return sha256_text(json.dumps(payload, sort_keys=True, ensure_ascii=False))
