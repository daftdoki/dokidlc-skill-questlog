# Evaluate goal

Read this when the quest reaches evaluate goal, and again at release.
If `quest ID` or `quest
ID start` printed an `overlay:` line, read that file next; it adds to
this one and wins where they differ. The Review section at the end is
the completion criterion for evaluate goal; read it before you present,
and run its loop before you ask the creator whether the goal is met.

Evaluate goal checks the result against Done when, the documentation,
and the tree; fixing a step belongs to implement, reached on the
creator's word. It reads `quest.md`, the goal or the brief, the
checklist, and the commits. It ends when every Done when item is ticked
with its evidence and the creator accepts.

## What the stage produces

The creator reads the result against the quest's Done when and says
whether the goal is met. You present the result, answer questions, and
fix what the creator finds. The creator's `quest ID accept` enters
release when the document has items under `## Release`, and completes
the quest when it has none.

## Presenting the result

Before the review loop, tick each Done when item in `quest.md` and write
an indented `Evidence:` line under it: the file that exists, the command
and its output, the test that passes, the number that was measured.
`accept` refuses an unticked item and a tick with no evidence. An item
that is not met stays unticked, and the creator changes the list with
`accept --confirmed` or the work goes on. Present the result as the
items with their evidence; an item met differently than planned points
at the Deviations from plan. Beside it, the `done when:` and `checklist:`
lines `quest ID` prints: every item and every step ticked, none changed.

For a task there is no loop and no record: its state line says what to
show the creator, and `quest ID accept` closes it from implement or from
evaluate goal. For a prototype, show the `## Learned` paragraph beside
the commits; `accept` refuses without it.

Answer each question with the evidence, and where a question finds a
gap, fix it, commit, and show the fix.

## Release

An item the creator drops is written under Deviations from plan, and
`quest ID next --confirmed` runs on their word.

## Review

The loop, the tiers, the session's steps, the dispatch list, the
reviewer rules, and the record template are in `review-loop.md`, read
before this section. The reviewer is `questlog:review-result` and the
record is `result-review.md`. Evaluate goal runs the long loop and is a
creator gate: run the loop before you ask the creator whether the goal
is met, and put open Clarifications beside that question.

Dispatch adds: the file `document:` names is the stage file, `plan.md`
or a chore's `brief.md`, and the prompt names `quest.md` for the Done
when checklist, the root
of the code repository, and the commit range, from the earliest commit
newer than the `implement` entry's time in the `history` list of
`quest.md` to HEAD, found with `git log --since=TIME` on the working
branch. The reviewer reads the Done when, the Deviations from plan, the record,
and the commits, and runs what can be run.

Rubric for evaluate goal.

1. Blocking. Every Done when item is ticked, and its Evidence line shows
   it met. Fail: a tick whose evidence names a test that does not exist.
2. Blocking. The presentation covers every Done when item. Fail: an item
   the presentation skips.
3. Clarification. No deviation hides an unmet item. Fail: a Deviation
   that narrows a Done when item without saying the item is not met.
4. Clarification. The documentation the work changed reads as current
   and is about the product, not the process: the README says what it
   does, how to install and start it, and where the rest is; a fact is
   stated once. Fail: a README section that narrates the quest.
5. Clarification. The working tree is clean and the branch is where the
   plan said it would be. Fail: uncommitted files under `docs/`.

The record adds two lines under `Document:`:

```
Code: /path/to/repository
Commits: OLDEST^..NEWEST
```

OLDEST is the earliest commit `--since` returned, or `none` when it
returned nothing; NEWEST is the sha HEAD resolved to when the pass was
recorded. A diff pass's Scope line reads `diff from HASH1, commits
NEWEST..HEAD-NOW`.
