from pathlib import Path
from typing import Protocol

from pydantic import BaseModel


class LLMParseError(RuntimeError):
    pass


class LLMResponsePending(Exception):
    """The agent provider wrote a request; the job can finish once its response file exists."""

    def __init__(self, request_path: Path) -> None:
        super().__init__(str(request_path))
        self.request_path = request_path


class StructuredPrompt(Protocol):
    @property
    def template_name(self) -> str: ...

    def render(self) -> str: ...

    def context_value(self, key: str) -> str: ...


class LLMClient(Protocol):
    def complete_model[T: BaseModel](
        self,
        prompt: StructuredPrompt,
        model: type[T],
    ) -> T: ...
