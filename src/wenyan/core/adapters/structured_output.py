from typing import Any

from pydantic import BaseModel, TypeAdapter, ValidationError

from wenyan.core.ports.llm_client import LLMParseError

SUBMIT_TOOL_NAME = "submit"

SYSTEM_PROMPT = """You are a preprocessing assistant for Classical Chinese texts.

Answer only by calling the `submit` tool once. Its input schema is the required output shape.

Rules:
- Use camelCase property names exactly as in the schema.
- Echo identifier and hash fields from the user message (PARAGRAPH_ID, INPUT_HASH, SEGMENT_ID, DOCUMENT_ID, CHAPTER_ID, and similar labels) into the matching properties.
- Set model to "pending" and attempts to 1 unless the user message specifies otherwise.
- Generate new UUID v4 strings for id fields you must create.
- Text spans must be exact substrings of the source text; do not normalize or rewrite characters.
- For tokenization artifacts, never create tokens for punctuation or whitespace; gloss only meaningful text. Prefer single-character tokens; use multi-character tokens only for names and fixed compounds.
- For review artifacts, status must be exactly "approved" or "rejected" as defined in the schema.
- Omit optional properties when empty rather than inventing placeholder content.
"""


def submit_tool(model: type[BaseModel]) -> dict[str, Any]:
    """Forced-tool definition whose input schema is `model` (camelCase aliases)."""
    return {
        "name": SUBMIT_TOOL_NAME,
        "description": "Submit the result.",
        "input_schema": model.model_json_schema(by_alias=True, mode="validation"),
    }


def parse_tool_input[T: BaseModel](content: list[Any], model: type[T]) -> T:
    """Validate the `submit` tool_use block from an Anthropic-style response `content`."""
    for block in content:
        if isinstance(block, dict) and block.get("type") == "tool_use" and block.get("name") == SUBMIT_TOOL_NAME:
            try:
                return TypeAdapter(model).validate_python(block.get("input"))
            except ValidationError as exc:
                raise LLMParseError(str(exc)) from exc
    raise LLMParseError("response has no submit tool call")
