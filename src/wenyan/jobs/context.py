from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from wenyan.core.ports.artifact_store import ArtifactStore
from wenyan.core.ports.llm_client import LLMClient, LLMResponsePending, StructuredPrompt
from wenyan.core.ports.normalized_text_store import NormalizedTextStore
from wenyan.core.ports.prompt_loader import PromptLoader
from wenyan.core.ports.source_registry import SourceRegistry
from wenyan_models.config import PreprocessingConfig
from wenyan_models.domain.results import AWAITING_AGENT, JobFailure


class JobOptions(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="forbid")

    force: bool = False
    dry_run: bool = False


@dataclass(frozen=True)
class JobContext:
    repo_root: Path
    config: PreprocessingConfig
    artifacts: ArtifactStore
    normalized_text: NormalizedTextStore
    registry: SourceRegistry
    llm: LLMClient
    prompts: PromptLoader


def complete_or_pending[T: BaseModel](ctx: JobContext, prompt: StructuredPrompt, model: type[T]) -> T | JobFailure:
    """Call the LLM; an agent request still waiting for its response becomes an `awaiting-agent` failure."""
    try:
        return ctx.llm.complete_model(prompt, model)
    except LLMResponsePending as exc:
        return JobFailure(code=AWAITING_AGENT, message=str(exc.request_path))
