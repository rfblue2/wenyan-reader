"""The global common word list: senses every document may reuse and never marks as new."""

import unicodedata
from pathlib import Path

from wenyan_models.artifacts.common_words import CommonWordList
from wenyan_models.artifacts.segment import GlossEntry


def common_words_path(repo_root: Path) -> Path:
    return repo_root / "sources" / "common-words.json"


def load_common_words(repo_root: Path) -> CommonWordList:
    path = common_words_path(repo_root)
    if not path.exists():
        return CommonWordList()
    return CommonWordList.model_validate_json(path.read_text(encoding="utf-8"))


def common_senses(words: CommonWordList) -> tuple[GlossEntry, ...]:
    return tuple(sense for word in words.words for sense in word.senses)


def sense_key(entry: GlossEntry) -> tuple[str, str]:
    """Surface plus toned pinyin: two glosses with the same key are the same reading of the same word."""
    pinyin = unicodedata.normalize("NFC", entry.pinyin).lower().replace(" ", "")
    return entry.surface, pinyin


def common_gloss_ids(words: CommonWordList, glosses: tuple[GlossEntry, ...]) -> frozenset[str]:
    """Ids among `glosses` that are a common-word reading, so packaging never lists them as new."""
    keys = {sense_key(sense) for sense in common_senses(words)}
    return frozenset(entry.id for entry in glosses if sense_key(entry) in keys)
