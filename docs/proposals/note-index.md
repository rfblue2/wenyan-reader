# Proposal: Note Index

**Status:** proposed. Today grammar and context notes are drafted one segment at a time with no view of earlier notes. Backlog: F11.

Explain each grammar construction or background fact once per book, where it first occurs. Readers are assumed to read in order.

## Why

An audit of sunzi-bingfa found 65% of its grammar notes (617 of 954) only repeated an earlier one; 凡 alone had 23 notes. Of 520 context notes, 10 were full repeats. Removing them afterwards took one agent per chapter.

## Design

- **Construction key.** Each grammar note names the constructions it explains (`凡-general-rule`, `者-nominalizer`). Different functions of one character get different keys.
- **Index.** One line per key: trigger characters, first location, short explanation. Derived from approved notes in document order, like the glossary draft; never edited by hand.
- **Filtered prompt.** The draft and review prompts get only the lines whose trigger characters occur in the segment, plus the few keys with no trigger, as gloss candidates are filtered today. For sunzi-bingfa the median is 19 matching lines of 178.
- **Rules.** The drafter skips an explained construction unless this sentence needs help: an ambiguity, a hard parse, an unusual sense, a disputed reading. The reviewer sees the same lines and rejects plain repeats. A new key means a new explanation.
- **Context notes.** Same idea by topic (person, text, event, term), matched on the segment text and the commentators' examples. Lower value: few full repeats, and trigger matching is weaker. No embedding search.

## Ordering

A segment must see every earlier segment's approved notes, so grammar is drafted in document order, as glosses are. Redrafting an early segment can move a first occurrence; `validate-artifacts` should report a key with no remaining explanation.

## Seed data

From the sunzi-bingfa audit: [constructions](note-index/constructions.tsv) and [topics](note-index/topics.tsv). The constructions are general enough to share across books as a key list; whether a new book should assume them explained is an open question.
