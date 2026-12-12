import json
from pathlib import Path

import pytest
from pydantic import BaseModel

from wenyan.core.adapters.agent_llm_client import AgentLLMClient, clear_pending, forget_responses, pending_requests
from wenyan.core.ports.llm_client import LLMResponsePending


class _Answer(BaseModel):
    answer: str


class _Prompt:
    template_name = "segment-gloss"

    def render(self) -> str:
        return "gloss this"

    def context_value(self, key: str) -> str:
        if key == "segment_id":
            return "seg-1"
        raise ValueError(key)


def test_request_then_response_then_rejection(tmp_path: Path) -> None:
    client = AgentLLMClient(tmp_path)
    with pytest.raises(LLMResponsePending) as pending:
        client.complete_model(_Prompt(), _Answer)
    request = json.loads(pending.value.request_path.read_text(encoding="utf-8"))
    assert request["segmentId"] == "seg-1"
    assert request["schema"]["required"] == ["answer"]
    assert [item["key"] for item in pending_requests(tmp_path)] == [request["key"]]

    response = Path(request["responsePath"])
    response.write_text('{"answer": "ok"}', encoding="utf-8")
    assert client.complete_model(_Prompt(), _Answer).answer == "ok"
    assert pending_requests(tmp_path) == []

    response.write_text('{"wrong": 1}', encoding="utf-8")
    with pytest.raises(LLMResponsePending) as retry:
        client.complete_model(_Prompt(), _Answer)
    assert json.loads(retry.value.request_path.read_text(encoding="utf-8"))["previousError"]
    assert not response.exists()


def test_clear_and_forget(tmp_path: Path) -> None:
    client = AgentLLMClient(tmp_path)
    with pytest.raises(LLMResponsePending):
        client.complete_model(_Prompt(), _Answer)
    assert clear_pending(tmp_path) == 1
    with pytest.raises(LLMResponsePending) as pending:
        client.complete_model(_Prompt(), _Answer)
    request = json.loads(pending.value.request_path.read_text(encoding="utf-8"))
    Path(request["responsePath"]).write_text('{"answer": "ok"}', encoding="utf-8")
    assert forget_responses(tmp_path, "seg-1", "segment-tokenization") == 0
    assert forget_responses(tmp_path, "seg-1", "segment-gloss") == 1
    assert pending_requests(tmp_path)
