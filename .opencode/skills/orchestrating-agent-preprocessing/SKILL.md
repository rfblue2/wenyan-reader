---
name: orchestrating-agent-preprocessing
description: >-
  Run segment preprocessing with no API calls: the CLI's `agent` provider writes
  request files, and the orchestrating agent answers them by delegating to Opus
  subagents, then reruns the CLI. Resumable after a quota stop or a new session.
  Use when asked to preprocess paragraphs "with subagents", "on the subscription",
  "without API calls", or to resume such a run.
---

# Orchestrating Agent Preprocessing

The pipeline is unchanged; only the model is swapped. With `WENYAN_MODEL_PROVIDER=agent`, every LLM call writes `.wenyan/agent-requests/<key>.request.json` and the job exits **3** (`awaiting-agent`). A subagent writes the matching `<key>.response.json`; rerunning the same command picks it up, validates it, and promotes the artifact. Context notes have no LLM job: subagents write them directly with the context skills.

**For a long text, work as described in [The paragraph loop](paragraph-loop.md)**: one paragraph and one subagent at a time, with helper scripts, prompt outlines and the rules every prompt needs. Where it differs from the steps below, follow it. This page explains the mechanism and the general loop.

You (the orchestrator) run commands, dispatch subagents, and keep the loop moving. Do not answer requests yourself; subagents do the content work.

## State lives on disk

Nothing is kept in your context that a resume needs:

- Artifacts under `preprocess/` (each job skips when its output is current).
- Request and response files under `.wenyan/agent-requests/` (gitignored). Keys hash the prompt, so an unchanged input finds its old response after a restart.
- A response that fails validation is renamed `<key>.rejected.json`; the next run writes a new request with `previousError` filled in.

To resume, start at step 1. Delete responses only with `agent-requests --forget`.

## Setup

```shell
export WENYAN_MODEL_PROVIDER=agent    # prefix every wenyan command with this if exports don't persist
uv run wenyan preprocess status <slug> --chapter <n>
```

Pick the paragraphs to process (the user's ask, else the next incomplete ones in document order, a few at a time). `run --paragraph` splits paragraphs that have no `draft.json` yet.

## The loop

Repeat until every target segment is complete or blocked:

1. **Clear unanswered requests** (they are regenerated in step 2, and an old one may be stale):
   ```shell
   uv run wenyan preprocess agent-requests --clear
   ```
2. **Advance every target paragraph**, in document order:
   ```shell
   uv run wenyan preprocess run <slug> --paragraph <paragraph-id>
   ```
   This splits the paragraph if needed, runs every segment as far as it can, and assembles the paragraph once all segments are complete. Exit 0: paragraph assembled. Exit 3: requests are waiting. Exit 1: read the `<segment-id>: <message>` lines (rejected review, context stub, validation failure) and handle them below.
3. **List the work:**
   ```shell
   uv run wenyan preprocess agent-requests --json
   ```
4. **Dispatch subagents** (Agent tool, `model: "opus"`) with the prompt below. Starting an agent costs about 40k tokens however small the task, so give one agent all waiting reviews of the same kind (24 tokenization reviews cost about as much as 2). List the request paths, and tell it to judge each on its own and write each response as soon as it is judged, so an interruption loses nothing. Never let one agent both draft and review the same segment. **Grammar:** each construction is explained once per book, so work one paragraph at a time in document order: give one agent all of the paragraph's `segment-grammar` requests in order, and tell it to treat constructions it keyed in earlier answers as already explained. Finish that paragraph's grammar reviews before drafting the next one's grammar. Review grammar only once the segment's glosses are final: the request includes them. **Exception — glosses:** dispatch `segment-gloss` and `segment-gloss-review` only for the earliest segment in document order that has one. Approved glosses become candidates for later segments, so glossing in order keeps the glossary free of duplicate senses.
5. Wait for all subagents, then go back to step 1.

### Subagent prompt (requests)

> Read the request file `<requestPath>`. It has `system` (rules), `prompt` (the task), `schema` (JSON Schema of the answer), `responsePath`, and maybe `previousError` (why the last answer was rejected; fix that). Do the task as an expert in Classical Chinese. Write exactly one JSON object that validates against `schema` to `responsePath`, using the schema's camelCase property names, and nothing else to that file. For reviews, judge strictly and independently; approve only if the checklist in the prompt is fully met. Do not run wenyan CLI commands or edit any other file. Reply with one line saying what you wrote.

Do not tell review subagents what a draft subagent "intended"; each review is a fresh judgment.

For context notes, use one drafter and one reviewer per paragraph and list its segment ids, not one pair per segment.

## Handling exit 1

| Message | Action |
|---|---|
| Context stage not implemented (`run` stops at `annotate-segment-context`) | Dispatch one subagent: "Follow `.opencode/skills/drafting-context-notes/SKILL.md` for `<slug>` segment `<segment-id>`." When it finishes, dispatch a **different** subagent: "Follow `.opencode/skills/reviewing-context-notes/SKILL.md` for …". Then rerun `run --paragraph`. |
| Context review rejected (`run` stops at `review-segment-context` with a rejected `context-review.json`) | Dispatch a subagent to revise per the drafting skill's "Revising after a rejection" (fixes findings, deletes the review), then a fresh reviewer. |
| `review-rejected` | Read the `*-review.json` findings. Drop the cached draft answer, `agent-requests --forget <segment-id> --template <draft template>` (e.g. `segment-tokenization`), then rerun the draft with `--force` (e.g. `tokenize-segment --segment <id> --force`) and add the findings to that subagent's prompt. Then continue the loop. After two rejections of the same component, stop and report it to the user. |
| `validation-failed` | The answer broke a deterministic check (bad offsets, gloss coverage). `--forget` it as above, rerun the command, and give the subagent the message. |
| `blocked-upstream` | Fix the upstream component first. |

## Suspected source errors

If a subagent calls a character a miswriting, or a note has to explain one away, stop that paragraph and show the editor the reading, the received reading, and the edition. Do not annotate around it or save it for the final report.

### Correcting the source after annotation

Before annotation, use `scripts/agent_preprocessing/fix_source.py` ([Before a new chapter](paragraph-loop.md#before-a-new-chapter)).

After annotation, rerunning the pipeline would redraft the affected segments. Patch them by script instead and redo only the reviews. Do not use `run` on them until step 4 is done. Hash formulas: [Artifacts — Input hashes](../../../docs/spec/artifacts.md#input-hashes).

1. With the editor's approval (an editor may give it in advance for clear misprints: see the document's `corrections.md`), edit `source.txt` and run `ingest-document --force`.
2. Update the text and hashes in the chapter and paragraph proposals, paragraph `draft.json`, and segment `input.json`. If the length changed, shift the later offsets too.
3. Patch `tokenization.json`, `glosses.json`, the glossary draft, and any grammar or context note that mentions the old reading. Keep token ids. Check which other segments reuse a gloss before changing it. Delete `context-review.json` where the notes changed.
4. Redo tokenization reviews, then set the `inputHash` of glosses, grammar notes, and context notes to the new tokenization review.
5. Redo gloss, grammar, and context reviews, then `run --paragraph` to assemble.
6. Search the packaged content for the old reading; only quotes and notes about variants should remain.

## Finishing

`run --paragraph` assembles each paragraph once its segments are complete. After the batch:

```shell
uv run wenyan preprocess package-document <slug>
uv run wenyan preprocess validate-artifacts <slug>
```

Report: paragraphs packaged, segments blocked (with the review finding), and any rejected responses that kept failing.

## Changing code mid-run

Subagents run the CLI too. Make code changes in a separate worktree, or only while no subagent is running; a half-edited file breaks their commands. Prompt or schema changes alter request keys, so consume answered requests (step 2) before changing them.

## Quota and interruptions

If you or your subagents hit a usage limit, stop dispatching. Everything written so far is on disk. Tell the user to rerun this skill later; it resumes at step 1.

## Reference

- Pipeline and commands: [preprocessing-segments](../preprocessing-segments/SKILL.md), [CLI](../../../docs/spec/cli.md)
- Provider internals: [Jobs and LLM](../../../docs/architecture/jobs-and-llm.md)
