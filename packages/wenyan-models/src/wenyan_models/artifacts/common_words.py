from pydantic import BaseModel

from wenyan_models.artifacts.segment import GlossEntry
from wenyan_models.base import DEFAULT_ARTIFACT_CONFIG


class CommonWord(BaseModel):
    """One character of the common word list, with the senses a learner should know before reading."""

    model_config = DEFAULT_ARTIFACT_CONFIG

    surface: str
    rank: int
    senses: tuple[GlossEntry, ...]


class CommonWordList(BaseModel):
    """`sources/common-words.json`, copied to `content/common-words.json`. Shared by every document."""

    model_config = DEFAULT_ARTIFACT_CONFIG

    words: tuple[CommonWord, ...] = ()
