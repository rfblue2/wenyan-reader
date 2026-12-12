# Jobs and LLM

> **Architecture** — how jobs execute and call models today. Behavior contracts: [CLI](../spec/cli.md), [Artifacts](../spec/artifacts.md).
>
> Planned: [Job execution](../proposals/job-execution.md) (context, concurrency, metadata, failures) · [Model routing](../proposals/model-routing.md) · [LLM output correctness](../proposals/llm-output-correctness.md) · [Artifact graph integrity](../proposals/artifact-graph-integrity.md).

## Job shape

Each command has a module in `src/wenyan/jobs/` with one entrypoint:

```python
def run_<command>(ctx: JobContext, <ids>, options: JobOptions) -> JobOutcome[T]
```

- `JobContext` (frozen dataclass): `repo_root`, `config`, and the ports. Built by `bootstrap.build_job_context()`.
- `JobOptions`: `force`, `dry_run`.
- `JobOutcome[T] = Promoted[T] | Skipped | JobFailure`. Expected failures are returned, not raised.

## Segment jobs

The six LLM segment jobs share `jobs/segment_runner.py`. A job is a spec plus a `prepare` function:

| Spec | Fields |
|---|---|
| `SegmentAnnotateJobSpec` | prompt name, output model, optional `post_process` (punctuation drop, gloss dedup, note normalization) |
| `SegmentReviewJobSpec` | prompt name, reject message, optional `post_write` (glossary merge) |

Runner steps:

1. `prepare` loads upstream artifacts, checks prerequisites (`blocked-upstream`), and returns the input hash and prompt context.
2. Return `Skipped` if the existing artifact has the same `inputHash` and not `--force`.
3. Render the prompt and call `ctx.llm.complete_model(prompt, OutputModel)`.
4. Stamp `segmentId`, `inputHash`, `model`, `attempts=1` (overwriting model-echoed values); post-process.
5. Unless `--dry-run`: annotate jobs delete the paired review, then write. Review jobs write, then return `JobFailure("review-rejected")` if rejected, else run `post_write`.

The runner resolves `--paragraph` to the draft's segment ids and runs them in order, stopping at the first failure.

`jobs/run_preprocess.py` chains components using the fixed order in `core/run/segment_pipeline.py` and the work queue in `core/run/work_queue.py`.

## Writes

`FilesystemArtifactStore` resolves an `ArtifactRef` to a path, writes `<name>.tmp`, and `os.replace`s it. `write_batch` writes all temps before renaming.

## Prompts

Templates live in `prompts/<name>.md` with `{{placeholder}}` slots filled from the prepare context (JSON-serialized artifacts, segment text, ids, input hash). `PromptLoader` renders them into a `StructuredPrompt`.

## LLM clients

| Provider | Client | Endpoint | Default model (`config/preprocessing.yaml`) |
|---|---|---|---|
| `mock` (default) | `MockLLMClient` | fixtures in `tests/fixtures/llm/`, dispatched by template name | — |
| `anthropic` | `AnthropicLLMClient` | `https://api.anthropic.com/v1/messages` | `claude-opus-4-8` |
| `minimax` | `MiniMaxLLMClient` (subclass) | `https://api.minimax.io/anthropic` | `MiniMax-M2.5-highspeed` |
| `agent` | `AgentLLMClient` | request/response files in `.wenyan/agent-requests/` | `claude-opus-5-5` (stamped only) |

One provider and model serve every job, drafts and reviews alike ([Model routing proposal](../proposals/model-routing.md)). `.env.example` suggests MiniMax for development and Anthropic for higher-quality runs.

Request: raw httpx, `max_tokens: 8192`, timeout 120 s (connect 30 s), no temperature.

### Structured output

Forced tool use, one path for both providers: the request carries one `submit` tool whose `input_schema` is the response model's JSON Schema, with `tool_choice` forcing it. `parse_tool_input` validates the tool input with Pydantic (`extra="forbid"`); a missing call or invalid input raises `LLMParseError`.

A job's response model can differ from its artifact: `tokenize-segment` gets `TokenizationResponse` (surfaces in order) and code computes offsets, mints token ids, and drops punctuation; `gloss-segment` gets `GlossResponse` (per token, `reuseGlossId` or an inline `newGloss`) and code mints gloss ids and builds `GlossesArtifact`, rejecting missing/duplicate token decisions and unknown reuse ids. Grammar gets `GrammarNotesResponse` and every review gets `ReviewVerdict` (`status`, `findings`). Prompts show upstream artifacts without stamped metadata (`segmentId`, `model`, `inputHash`, `attempts`); the runner stamps those. Only the paragraph-level jobs still echo metadata ([LLM output correctness proposal](../proposals/llm-output-correctness.md)).

### Agent provider

For running the pipeline from an orchestrating agent instead of an API ([orchestrating-agent-preprocessing](../../.opencode/skills/orchestrating-agent-preprocessing/SKILL.md)). Each call is keyed by the first 16 hex of sha256 over template, rendered prompt, and schema. If `<key>.response.json` exists and validates, it is returned. Otherwise the client writes `<key>.request.json` (`template`, `segmentId`/`paragraphId`/`chapterId` when in the prompt context, `responsePath`, `previousError`, `system`, `prompt`, `schema`) and raises `LLMResponsePending`; jobs turn that into an `awaiting-agent` failure (exit 3). An invalid response is renamed `<key>.rejected.json` and its error goes into the new request. Unchanged inputs give the same key, so answered work survives restarts.

### Retries

Up to `retry.maxAttempts` (3) with linear backoff (`backoffSeconds × attempt`: 2 s, 4 s) on HTTP 429/5xx, transport errors, and `LLMParseError` (same prompt re-sent). Other 4xx raise immediately. Jobs do not catch final errors, so the CLI exits with a traceback.

## Testing

- `tmp_workspace` (in `tests/conftest.py`) copies `sources/`, `prompts/`, `tests/fixtures/`, and config into a temp repo, forces `provider: mock`, and clears provider env vars.
- `build_job_context(tmp_workspace)` gives jobs a real filesystem store and the mock client.
- CLI tests use Typer's `CliRunner`. No test calls a live LLM.
