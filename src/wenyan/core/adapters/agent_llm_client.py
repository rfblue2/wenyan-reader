import hashlib
import json
from pathlib import Path

from pydantic import BaseModel, TypeAdapter, ValidationError

from wenyan.core.adapters.structured_output import SYSTEM_PROMPT, submit_tool
from wenyan.core.ports.llm_client import LLMClient, LLMResponsePending, StructuredPrompt

# Prompt context keys copied into the request so orchestrators can group work by unit.
_UNIT_KEYS = {"segment_id": "segmentId", "paragraph_id": "paragraphId", "chapter_id": "chapterId"}


class AgentLLMClient(LLMClient):
    """File-based provider for an orchestrating agent.

    Each call is keyed by template, rendered prompt, and schema. With no response on disk it writes
    `<key>.request.json` and raises `LLMResponsePending`; the agent writes `<key>.response.json` and
    reruns the job. An invalid response is renamed `<key>.rejected.json` and its error is put in a
    new request.
    """

    def __init__(self, root: Path) -> None:
        self._root = root

    def complete_model[T: BaseModel](self, prompt: StructuredPrompt, model: type[T]) -> T:
        schema = submit_tool(model)["input_schema"]
        rendered = prompt.render()
        digest = hashlib.sha256(json.dumps([prompt.template_name, rendered, schema]).encode()).hexdigest()
        key = digest[:16]
        request_path = self._root / f"{key}.request.json"
        response_path = self._root / f"{key}.response.json"
        error = None
        if response_path.is_file():
            try:
                return TypeAdapter(model).validate_json(response_path.read_text(encoding="utf-8"))
            except ValidationError as exc:
                error = str(exc)
                response_path.replace(self._root / f"{key}.rejected.json")
        self._root.mkdir(parents=True, exist_ok=True)
        request = {
            "key": key,
            "template": prompt.template_name,
            **{alias: _context_or_none(prompt, name) for name, alias in _UNIT_KEYS.items()},
            "responsePath": str(response_path),
            "previousError": error,
            "system": SYSTEM_PROMPT,
            "prompt": rendered,
            "schema": schema,
        }
        request_path.write_text(json.dumps(request, ensure_ascii=False, indent=2), encoding="utf-8")
        raise LLMResponsePending(request_path)


def _context_or_none(prompt: StructuredPrompt, key: str) -> str | None:
    try:
        return prompt.context_value(key)
    except ValueError:
        return None


def pending_requests(root: Path) -> list[dict[str, object]]:
    """Requests in `root` without a response, oldest first, without their prompt bodies."""
    pending = []
    for path in sorted(root.glob("*.request.json"), key=lambda item: item.stat().st_mtime):
        request = json.loads(path.read_text(encoding="utf-8"))
        if Path(str(request["responsePath"])).is_file():
            continue
        pending.append(
            {k: v for k, v in request.items() if k not in {"system", "prompt", "schema"}} | {"requestPath": str(path)}
        )
    return pending


def clear_pending(root: Path) -> int:
    """Delete unanswered requests; rerunning jobs regenerates the ones still needed."""
    pending = pending_requests(root)
    for request in pending:
        Path(str(request["requestPath"])).unlink()
    return len(pending)


def forget_responses(root: Path, segment_id: str, template: str) -> int:
    """Delete responses for one segment and template so a `--force` rerun asks again."""
    removed = 0
    for path in root.glob("*.request.json"):
        request = json.loads(path.read_text(encoding="utf-8"))
        response = Path(str(request["responsePath"]))
        if request["segmentId"] == segment_id and request["template"] == template and response.is_file():
            response.unlink()
            removed += 1
    return removed
