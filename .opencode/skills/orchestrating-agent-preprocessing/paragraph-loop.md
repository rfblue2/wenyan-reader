# The paragraph loop

The cheapest reliable way found to run [the skill](SKILL.md): one paragraph at a time, one subagent at a time, two agents per paragraph. In sanguo-yanyi chapter 3 about one paragraph in three had a rejection, and nearly all were fixed in one round. An agent uses 120–200k tokens whether the paragraph has 7 segments or 13.

Paragraph 1 of a chapter is its heading. Chapter and paragraph numbers below are ordinals.

## Helper

`scripts/agent_preprocessing/paragraph.py` wraps the CLI calls (run it without arguments for usage). Define this first, in every new shell; a variable does not work in zsh:

```shell
P() { uv run python scripts/agent_preprocessing/paragraph.py "$@"; }
```

| Command | Use |
|---|---|
| `P next <slug> <ch> <p>` | Promote written answers and list the waiting requests. rc=3 waiting, rc=0 paragraph assembled, rc=1 a review was rejected or a context review is missing |
| `P words <slug> <ch> <p>` | Tokens per segment; words in `[ ]` have no gloss yet |
| `P show <slug> <ch> <p>` | Read the drafted glosses, notes and excerpts (glosses and grammar appear after `P next`) |
| `P find <slug> <text>` | How earlier segments split and glossed an expression, and the notes that mention it, in book order; `""` prints every note |
| `P answer … <seg> <template>`, `P redo … <seg> <template> <file>` | Fix a rejected answer by hand |
| `P unpark <slug> <ch> <p> [seg …]` | Release parked glosses |
| `P ship <slug> "<message>"` | Package, validate, commit only this document's artifacts, push |

`run` can take minutes; allow 5–10 minutes before calling it stuck.

## Rhythm

Two kinds of agent alternate, so that nobody reviews their own work. Each spans two paragraphs, which saves the cost of starting two more agents.

1. **Agent X, "draft N":** judge any fix left from paragraph N−1; review N's tokenizations; draft all of N's glosses, grammar and context notes.
2. You: `P next` (promotes the drafts), `P show` (read them: you catch what reviewers miss), `P next` on N+1 (issues its `segment` split request).
3. **Agent Y, "review N, split N+1":** review all of N's glosses, then grammar, then context; split and tokenize N+1.
4. You: apply any rejected fix yourself (below), then back to 1 with N+1. Ship N once `P next` prints rc=0.

Do not run `next` on a paragraph while an agent is drafting it: it promotes half-finished work. Reading is fine.

Ship every finished paragraph, so the editor can read it and nothing is lost. `ship` also commits the next paragraph's half-finished job files; that is harmless.

### After a rejection

The reviewer's report gives the exact fix. Apply it yourself and let the *next* agent judge it as its step 0.

- Gloss, grammar or tokens: `P answer … > copy.json`, edit the copy, `P redo … copy.json`. Keep every required field: a grammar note without a key has `"constructions": []`.
- Context note: edit the text in `context-notes.json`. The old `context-review.json` is then stale and the next agent overwrites it.
- After two rejections of the same thing, stop and ask the editor.

### Parking

An approved new gloss becomes a candidate for later segments, and a second gloss with the same sense is rejected as a duplicate. So when two segments of one paragraph need the same **new** sense, the drafter answers the first and parks the later one in `.wenyan/parked/<slug>_c<ch>p<p>s<seg>.json`, with the identical gloss text (create the folder if it is missing). Two tokens of *one* segment may share a new sense: give both the identical text and the code merges them. Once the first is approved, the reviewer runs `P unpark`, and the code merges the two. If a parked segment builds on another parked one, unpark them in order by segment number. Leave a parked segment's grammar review unanswered until it is unparked; the request is then reissued under a new key. Never redraft the glosses of a shipped segment: later segments reuse them.

### Interruptions

After a usage limit, resume the same agent with a message ("continue; your written answers are saved") rather than starting a new one. Answers are on disk, so if the agent is gone, `P next` shows what is left. Never run `agent-requests --clear` or `--forget` across segments while an agent is working.

## Standing rules for every prompt

Paste these into each prompt; agents start cold.

- Answers: one JSON object valid against the request's `schema`, written to `responsePath` as soon as it is done. Every required field present.
- Allowed commands: `P next`, `show`, `words`, `find` and `unpark`, and `validate-artifacts`. Never `agent-requests --clear`. Do not edit `sources/`, `docs/`, `web/`, `scripts/`.
- Scratch scripts run with `uv run python`, never bare `python3`. Scratch files only in an own new folder under `.wenyan/tools/work/`; delete just that folder. If access is refused, stop and say so.
- Report suspected source misprints with what the other editions have; do not annotate around them.

### Glosses

- Reuse a candidate when meaning **and** grammatical use fit. Make a new one if its wording or word class would mislead here.
- Mainland pinyin. Check rare senses in moedict.tw or zdic, sending only the word.
- Name the words you think are hard, with the sense to check. It costs one line and prevents rejections.

### Grammar

- Each construction is explained once per book, whatever key it got then. Search earlier notes with `P find`, including passing mentions; do not rename an old key.
- A note that only helps with this sentence may stay without a key. Few notes; an empty list is fine.
- The most useful notes say who the unstated subject or object is. Check that claim, and that each anchor is the right occurrence of a repeated character.
- Two honest readings: give both and favor the better one.
- Notes must agree with the segment's glosses, word class included.

### Context

- At most one note per segment, about 60 words, only where the reader needs history. Most segments get `[]`.
- No repeats of earlier notes. No spoilers, in the note **or its excerpts**: tell the agent what the following paragraphs narrate so it knows what to hold back. Put a note on the segment where its event is complete, not on the first mention.
- Every claim has an excerpt that says it and itself names the person, ruler or period. Check by script that the excerpt is on the cited page, and by reading that it is not cut so as to change its meaning.
- Do not credit one source with what only another says. "Neither passage says …" is fine if the passages were read.
- Primary texts on Wikisource (plain Chinese characters in the URL; follow redirects) or reference sites such as ChinaKnowledge.de. No blogs or unreferenced encyclopedia claims.

### Tokens

- Single characters by default; longer tokens only for names, titles, numbers, dictionary idioms and fixed compounds. Look up with `P find` how a recurring expression was split and do the same; list such expressions in the prompt.

## Prompt outlines

Fill in the request keys from `P next`. Use `model: "opus"`.

**X, draft N**

> You are an expert in Classical Chinese. `<slug>` chapter C. Requests are in `.wenyan/agent-requests/<key>.request.json`. *[standing rules]*
> STEP 0 (only after a rejection): independent review of `<key>`; what was rejected and what changed. Then `P next <slug> C N-1` until rc=0.
> STEP 1: independent, strict review of the tokenizations of paragraph N, made by someone else: `<keys>`. Approve only if the checklist is fully met; do not reject a fair choice. If you reject one, leave that segment alone and report the exact fix.
> STEP 2: run `P next <slug> C N` and draft every `segment-gloss` and `segment-grammar` it lists, in segment order (`<n id, …>`). *[gloss, grammar rules; hard words; constructions likely to need help; parking]*
> Context: follow `drafting-context-notes` for each segment. *[context rules; the one or two best candidates; what comes next and must not be given away]*
> Do not run `next` again after drafting. Report: verdicts; answers written and parked; new keys; note topics; anything unresolved.

**Y, review N, split N+1**

> *[same opening]* JOB A, independent and strict review of paragraph N, segments `<n id, …>`.
> A1: gloss reviews `<keys>`, then grammar reviews `<keys>`, leaving parked segments for A3. *[points you doubt; are the keys `<new keys>` really new to the book?]* If you reject, give the exact wording. Do not reject a fair choice among accepted ones.
> A2: follow `reviewing-context-notes` for all segments, writing each `context-review.json`. Judge by the skill's checklist and no stricter.
> A3: run `P next` and answer reviews until it lists none; then `P unpark`, and repeat until rc=0. Do not unpark a segment that builds on a rejected gloss.
> JOB B, paragraph N+1: answer split request `<key>` (joined segments must reproduce the paragraph exactly; one sentence or sense unit each; speech stays with the words that introduce it; poems by couplet). Run `P next`, answer the tokenization requests *[token rules; recurring expressions]*, check by script that they cover every non-punctuation character in order, run `P next` once more and leave the tokenization reviews unanswered.
> Report: rejections with exact fixes, or "all approved"; last rc; doubts; segment ids; suspected misprints.

## Before a new chapter

Correct the source first: fixing it after annotation means patching and re-reviewing every affected segment.

1. Get the chapter from at least two other editions and compare:
   `uv run --with opencc-python-reimplemented python scripts/agent_preprocessing/diff_editions.py <slug> <ch> <file> …`
2. Fix clear misprints only: a reading that makes no sense and that the other editions do not share. Leave variant characters and readings on which editions honestly differ. Read the chapter once too; editions copied from each other share errors.
3. `uv run python scripts/agent_preprocessing/fix_source.py <slug> <ch> 'old=new' …` (`--dry-run` first).
4. Log each fix in the document's `corrections.md`, update the provenance in `document.yaml`, and commit `sources/documents/<slug>` and `preprocess/documents/<id>` by explicit path.

## Web access

Four sites cover nearly everything: `zh.wikisource.org` (primary texts, comparison editions), `www.moedict.tw` and `www.zdic.net` (senses, readings), `www.chinaknowledge.de` (offices, institutions). Web search is not needed. If a note needs a source elsewhere, leave the note out or ask the editor.

Beyond those: `github.com` to push, `raw.githubusercontent.com` for a whole-book comparison edition, and `pypi.org` with `files.pythonhosted.org` the first time `uv` installs `opencc`.

## Sharing the checkout

Other sessions may be working in this checkout on another document or on the web app. Tell them you are there. Commit by explicit path only, never `git add -A`, stash or switch branches; fetch before pushing; do not rewrite shared files (`content/index.json`, `common-words.json`, `sources/registry.yaml`) without telling them.
