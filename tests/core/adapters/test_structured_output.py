import pytest
from pydantic import BaseModel

from wenyan.core.adapters.structured_output import parse_tool_input, submit_tool
from wenyan.core.ports.llm_client import LLMParseError
from wenyan_models.artifacts.paragraph import ParagraphDraft


class _SampleModel(BaseModel):
    answer: str


def test_submit_tool_schema_uses_aliases() -> None:
    schema = submit_tool(ParagraphDraft)["input_schema"]
    assert "paragraphId" in schema["properties"]
    assert "paragraph_id" not in schema["properties"]


def test_parse_tool_input_validates_payload() -> None:
    content = [{"type": "text", "text": "hi"}, {"type": "tool_use", "name": "submit", "input": {"answer": "ok"}}]
    assert parse_tool_input(content, _SampleModel).answer == "ok"


@pytest.mark.parametrize(
    "content",
    [[{"type": "text", "text": '{"answer": "ok"}'}], [{"type": "tool_use", "name": "submit", "input": {}}]],
)
def test_parse_tool_input_rejects_missing_or_invalid_call(content: list[object]) -> None:
    with pytest.raises(LLMParseError):
        parse_tool_input(content, _SampleModel)
