# The tracker on disk

How questlog stores a quest, what the guard denies, and which subagents the plugin ships. The [README](../README.md) covers installing and using it.

```
docs/quests/
  README.md                          the quest log, generated
  guidance/                          optional; your project's own rules per state
    research.md  design.md
  active/                            every quest at a machine state, draft goal through release
    2609051012-k3-discover-the-bridge/
      quest.md                       metadata, history, and the goal, owned by the verbs
      goal.md  research.md  design.md  plan.md      a quest's documents, written by the agent, read by you
      brief.md                       a chore's one document: the goal and the steps
      goal-review.md  design-review.md ...          one review record per review state, pass by pass
      result-review.md               evaluate goal's record
  backlog/                           opened or deferred, not started
  completed/                         finished; quest history lists them
  abandoned/                         dropped, with a reason in quest.md
    2609042210-7q-a-second-bridge/
```

A verb that changes the state moves the directory: `start` from
`backlog/` to `active/`, `defer` back, the last `next`, or `accept` at
evaluate goal when the document has no Release items, to `completed/`,
`abandon` to `abandoned/`. Each of the four directories appears the first
time something lands in it. `ls docs/quests/active` is the shortest
answer to "what is going on".

Before the agent works a state it reads the plugin's reference for it,
one of the files under the skill's `references/`: one per working
state, including explore, and one for a chore's brief, each with the
document's sections and a review rubric. `interview.md` beside them
holds the interview rules that explore, draft goal, and the brief
share, and `review-loop.md` holds the loop every review state runs.
`quest ID` prints the path. A file at `docs/quests/guidance/STAGE.md`
adds your project's rules; the agent reads it after the plugin's file,
and it wins where they differ. `quest doctor` checks that the directory
holds only files named after a reference.

Each stage file is reviewed before you see it. The agent dispatches a
fresh-context reviewer, records the findings by tier in the review record
beside the file, and fixes them. A document gets one full pass against
the stage's rubric and at most one diff pass over the fixes; the
questions a reviewer raised that only you can answer come to you at the
gate. Commits get passes until one converges or three are spent. The
record shows you what was found and fixed, and a later session picks
the loop up from the last pass.

`quest.md` is frontmatter and a short body:

```
---
id: 2609051012-k3
title: Discover the bridge over mDNS
kind: quest                # or chore, task, idea
interview: define          # a quest's goal interview, set at start; the conversion to format 10 drops it past review goal
description_hash: 3b1f0c9a7d2e   # the first 12 hex digits of the SHA-256 of the Description, written by new; a change stops next, accept, and skip
prototype: true            # a task started with --prototype; evaluate goal needs a ## Learned paragraph below
from: 2609042210-7q        # the entry this one cites, written by new --from
commits: 3f2a9c81d0e5c7a4b8f19e2d6a3c5b7e9f1d2a4c..b41e0d27a9c3f5e8d1b2c4a6e9f3d7b1c5a8e2f0  # a task written by record-task: the full shas of the commits that did the work
checklist:                 # the plan's or brief's steps as accepted, recorded on entering implement
- 3f2a9c81d0
done_when:                 # the Done when items as accepted, recorded at the goal gate; a task's at creation
- the bridge answers on the LAN
state: review plan         # a state name, explore or choose workflow for an idea, or backlog, completed, abandoned
resume: review plan        # only while deferred, explore for an idea; start or explore removes it
history:
- state: backlog
  at: '2026-09-05T10:12:00Z'
- state: draft goal
  at: '2026-09-05T10:20:00Z'
- state: research
  at: '2026-09-05T11:02:00Z'
  skipped: true
- state: review research
  at: '2026-09-05T11:02:00Z'
  skipped: true
- state: design
  at: '2026-09-05T11:02:00Z'
---
## Goal

What you want.

## Done when

- [x] 1. the bridge answers on the LAN
  Evidence: test_discovery passes at 4e1c2a9.

## Description

The creator's words, from new --description.
```

The Done when is a checklist of `- [ ] N. text` items, the one list a
result is judged by. An indented line opening `Evidence:`, and what
follows it to the next item, is the item's evidence; it and the tick
leave the item's words unchanged. The goal gate, by `accept` or `skip`,
records the items in `done_when:`, and from then a changed item stops
`next`, `accept`, and `skip` until the creator's `next --confirmed` or
`accept --confirmed` records the new list. At evaluate goal, `accept`
refuses an unticked item and a tick with no evidence. A task's one item
is its `--done-when` text or its title, recorded when it is written.

The Description holds the creator's words as `quest new` wrote them.
`description_hash:` records its hash, and from then an edit to the
Description stops `next`, `accept`, and `skip` until the creator's `next
--confirmed` or `accept --confirmed` records the new text. An entry with
no Description has no hash and no check.

An idea can be explored before its workflow is chosen. `quest ID
explore` moves it to the explore state and writes `idea.md` beside
`quest.md` the first time: the Why, the seven Breadth items, the Open
list, the Options, the Case against, the Questions and answers, and the
Verdict. The cold read writes `idea-review.md`. `quest ID next` out of
explore refuses while a Breadth or Open item is unticked or has no
Evidence line, or while `idea-review.md` has no `## Pass 1`. Choose
workflow is the creator's gate: `start` gives the kind, `defer` parks it
to resume at explore, `abandon` keeps `idea.md` in `abandoned/`, and
`explore` returns to explore. `quest history` adds one line counting how
the last ten explored ideas left the idea states.

An idea's body holds only its `## Description`, or nothing when the
creator gave no words. `start` with a kind writes a placeholder Goal
and an empty Done when above the Description, for draft goal to fill;
for a task, the title is the one item. Once the workflow is chosen, the
entry's Description follows its Done when. `record-task` writes a
task straight to completed, with implement, evaluate goal, and
completed in its history and the range in `commits:`.

An idea is a captured title with one history entry; `quest ID start
--task`, `--chore`, or `--quest` gives it a workflow and writes the kind's skips
into the history. A task skips every state but implement and evaluate
goal and has no document. A chore skips research, design, and plan and
writes `brief.md`. The implementer ticks the `- [ ]` items under `##
Steps` in `plan.md` or `brief.md`; `quest ID next` out of implement
compares them with `checklist` and refuses an unticked or reworded step.
`quest ID next` out of draft goal refuses while a question in the
`## Ready to start when` table of `goal.md` or `brief.md` is answered
by nobody. The body of `quest.md` may
carry `## Learned`, the paragraph a prototype writes before it is
accepted and `new --from` copies into the next entry.

Every state the quest entered or skipped is one history entry with its
time; an abandoned entry carries the reason as its note. The quest log is
a heading, a comment naming the format and the plugin version, and a
table with one row per open entry: id, kind, state, title. `quest log`
prints the same table aligned for the terminal. Completed and abandoned
entries are not listed there, so the log stays small however long the
project runs; `quest history` reads them from the directories on demand.

**What is guarded.** The log and every `quest.md` frontmatter block are
written only by the verbs, so the log always matches the directories and
a time is never typed by hand. A `PreToolUse` hook on the Edit, Write,
and Bash tools enforces the first three rows. No permission rule guards
a quest verb; the creator verbs are the skill's rule, and the agent runs
one only on your word:

| Trigger | Result |
|---|---|
| Edit or Write to `docs/quests/README.md` | denied |
| Edit or Write that touches a `quest.md` frontmatter block | denied; the body below it is fine |
| Bash that redirects into `docs/quests`, or runs `sed -i`, `tee`, `cp`, `mv`, `dd`, or an inline script (`python3 -c`, `sh -c`) that names a file there | denied; the redirect's target is what counts, so `2>/dev/null` beside a tracker path passes |
| Bash that runs a quest verb | allowed; `quest ID next` refuses at the three creator gates, and the creator verbs are run only when you ask |
| Anything else, including the agent writing a stage file | allowed |

A `SessionStart` hook runs `quest doctor --brief`, one line telling the
agent how many entries are open, that the tracker needs migrating, or
that the log was written by a newer plugin. A project initialized by an
older plugin still carries `ask` rules for the verbs; `quest doctor`
reports them as stale and `quest doctor --fix` drops them. If `uv`
is missing, guarded actions are refused rather than allowed, and
everything else proceeds.

The guard is for habit, not for an adversary. A command that reaches the
tracker without naming it, through an encoded payload, a variable, or a
script body on stdin, gets through; `quest doctor` is the check behind
it. A path to the script, such as `bin/quest ID next`, does not match the
rules; the skill always says `quest`. The script refuses a symlink at
`docs`, `docs/quests`, or anything inside it, at `.claude` or its
settings file, and a `CLAUDE.md` link that leaves the project or names a
file the script manages, before it reads or writes anything, so a cloned
repository cannot point those at another file.

## The stage contract

One row per state: the job, what the stage reads, what it writes, what
ends it, and who leaves it. The Job cell condenses the job paragraph
each reference carries after its reading instruction. Reads is what
the stage takes in. Exit is the stage's own completion criterion: the
script checks the readiness table, the ticks, and the record's
verdict, and the session and the reviewer judge the rest.

| State | Job | Reads | Writes | Exit | Gate |
|---|---|---|---|---|---|
| explore | widen and grill an idea before it has a kind; what the work must achieve belongs to goal | `quest.md`, the code, iirc, the creator | `idea.md`, `idea-review.md` | every Breadth and Open item ticked with Evidence, and the cold read's pass recorded | agent |
| choose workflow | the creator picks a workflow, defers, abandons, or explores more | `idea.md`, the workflow table | nothing; the verb the creator names | the creator's word | creator: `start`, `defer`, `abandon`, or `explore` |
| draft goal | the outcome, the stories, what done means; how to build it belongs to design and plan | `quest.md`, `idea.md` when explored, iirc, the creator | `goal.md`, or `brief.md` for a chore, with the readiness table | every readiness question answered | agent |
| review goal | grade the goal | the goal, the rubric | `goal-review.md` or `brief-review.md` | one pass, Blocking fixed, Clarifications as questions | creator: `accept` |
| research | open the design space; the decision belongs to design | goal, related quests, iirc, the web | `research.md` | every design question has its options or is deferred | agent |
| review research | grade the research | the research, the rubric, the code | `research-review.md` | one pass, Blocking fixed, Clarifications answered and recorded | agent |
| design | decide with reasons, the document a reader opens later; the build order belongs to plan, the code to implement | goal, research, the code, `decision` iirc pages | `design.md` | no decision an implementer would need is open | agent |
| review design | grade the design against the code | the design, the rubric, the code | `design-review.md` | one pass, Blocking fixed, Clarifications as questions | creator: `accept` |
| plan | order the build, a failing test per step; decisions belong to design | design, the code | `plan.md` with a Steps checklist | every Done when item has a step and every step names its files and test | agent |
| review plan | grade the plan against the design and the code | the plan, the rubric, the design, the code | `plan-review.md` | one pass, Blocking fixed, Clarifications answered and recorded; checklist hashes recorded | agent |
| implement | work the checklist; what to build belongs to the plan or the brief | the checklist, the code | commits, ticks, deviations | every box ticked, suite passing | agent |
| review implementation | commits against steps | the checklist, the commits, the suite | `implement-review.md` | the loop converges or three passes are spent | agent |
| evaluate goal | the result against Done when, the docs, the tree; fixing belongs to implement | `quest.md`, the goal or brief, the checklist, the commits | `result-review.md`, the Done when items ticked with evidence | every item ticked with evidence, and the creator accepts; accept enters release when the document has Release items, else completes | creator: `accept` |
| release | do what publishes or reaches other people, on the creator's accept; skipped when the document has no Release items | the items under `## Release` in `plan.md` or `brief.md` | ticks | every Release item ticked | agent |

## Migrating from an older format

The quest log's header names its format. This plugin writes format 10.
A format 9 tracker is refused by every verb until `quest doctor --fix`
converts its open entries: each entry with a Description and no hash
gets `description_hash:`, an entry past review goal loses `interview:`,
and an explore interview at draft goal or review goal becomes `define`.
Plain `quest doctor` lists each entry's change first. Completed and
abandoned entries are left as they are. A format 6, 7, or 8 tracker is
refused with a pointer to questlog `55dd1a2`, the last version that
converted those formats; run that version's `quest doctor --fix` first.
A tracker older than format 6 is refused with a pointer to the git tag
`format-6` on this repository.

An entry left at the root of `docs/quests/`, outside every bucket, is
refused by every verb until `quest doctor --fix` moves it into the
directory its state names.

## What the agent dispatches

The plugin ships eight subagents, named `questlog:NAME` once it is
enabled. Six are reviewers, `review-goal` through `review-plan`,
`review-implement`, and `review-result`, one per review state and one for
evaluate goal; each reads `references/review-loop.md` and then its
stage's Review section, and reports.
`review-idea` reads an explored idea cold, once, and returns the
questions nobody asked and the case against; it runs no loop.
The eighth, `fact-finder`, answers a factual question from the code, the
docs, iirc, or the web, so the agent asks you only what you alone know.
Each agent's model and effort are set in its own file under `agents/`;
all inherit the session's until you change one.

