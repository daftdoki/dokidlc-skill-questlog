---
name: quest
description: Track work as ideas, tasks, chores, and quests through one flat machine of states with three creator gates. Use when the creator asks to capture, explore, open, start, defer, accept, skip, rename, or abandon work, when a state's file is written and the quest should move, or when a session needs to know what is open or completed.
---

# Quest

Work lives under `docs/quests/STATE/`, one directory per quest or chore,
named `<id>-<slug>`, where STATE is `active`, `backlog`, `completed`, or
`abandoned`; the verbs move the directory when the state changes, so
`quest ID` is how you find one. `quest.md` holds the metadata, the
history, the Goal, and the Done when checklist that judges the result.
Stage files sit beside it. The quest
log at `docs/quests/README.md` is generated; the verbs are the only
writers of it, of any `quest.md` frontmatter, and of where a directory
sits. The command is `quest`, on PATH while this plugin is enabled. Read
tracker files with Read and write stage files with Write or Edit; Bash
that redirects into `docs/quests/` is denied.

Two command shapes. `quest log`, `quest history`, `quest new`, `quest
start-task`, `quest record-task`, `quest doctor`, and `quest init` stand
alone. Everything about one quest puts its id first: `quest ID`, `quest
ID start`, `quest ID next`, `quest ID accept`. Run `quest --help` for
the list; every verb prints one state line that says where the quest is
and what to do next, and that line is your next instruction.

## Who does what

You draft and run the states. The creator decides at three gates, and
at a fourth, choose workflow, for an idea that was explored.

Yours at any time: `quest log`, `quest history`, `quest ID`, `quest
doctor`. Yours once a state's work is done: `quest ID next`, which
leaves every state but the three gates. It refuses at a gate.

The creator's, run only when the creator asked for it in this
conversation and after you have shown the exact command: `quest new`,
`quest start-task`, `quest record-task`, `quest ID explore`, `quest ID
start`, `quest ID defer`, `quest ID accept`, `quest ID skip`, `quest ID
abandon`, `quest ID rename`, `quest init`. No permission rule prompts on them;
this rule is what keeps them the creator's. `quest ID next
--confirmed`, which leaves an agent gate whose loop stopped short or
records a Done when changed since the goal gate, and `quest ID accept
--confirmed`, which records such a change at a creator gate, are run on
the creator's word too.

## States

One machine, in order: draft goal, review goal, research, review
research, design, review design, plan, review plan, implement, review
implementation, evaluate goal, release, then completed. Backlog sits
before it and abandoned beside it. Research and design can be skipped,
and each takes its review with it; every review state can be skipped,
and skipping a creator gate is the creator accepting without a review;
draft goal, plan, implement, evaluate goal, and release cannot. Release
does the items under `## Release` in `plan.md` or `brief.md`, the work
that publishes or reaches other people. Accept at evaluate goal enters
release when the document has Release items, and completes the quest
when it has none.

An idea can pass two states before the machine, while it has no kind.
At explore you and the creator widen and grill it, recording into
`idea.md`. Choose workflow is a creator gate: the creator starts it as
a task, prototype, chore, or quest, or defers, abandons, or explores
more. `next` and `accept` refuse there; the creator's word names one of
those commands. Explore is optional: an idea can start straight from the
backlog.

An entry has one of four kinds, and the kind decides which states it
passes over. The skips are written into its history when its workflow is chosen.

| Kind | For | States | Document |
|---|---|---|---|
| idea | a captured description, no workflow chosen yet | explore and choose workflow when explored; otherwise it waits in the backlog | `idea.md` when explored |
| task | a change that fits one sentence and about three files | implement, evaluate goal | none; the commits are the record |
| chore | a Goal that fits two sentences and needs no design | draft goal, review goal, implement, review implementation, evaluate goal, release | `brief.md`: the goal and the steps |
| quest | anything else | all | `goal.md`, `research.md`, `design.md`, `plan.md` |

A chore's draft goal writes `brief.md` under `references/brief.md`, and
its review goal records into `brief-review.md`. A task has no reviewer
at any state. A chore opened before the brief existed keeps its recorded
skips and still writes `goal.md` and `plan.md`; `quest ID` names the
file either way.

| State | Writes | Reference | Reviewer | Record | Gate |
|---|---|---|---|---|---|
| explore | `idea.md` | `references/explore.md` | `questlog:review-idea`, one pass | `idea-review.md` | agent |
| choose workflow | | `references/explore.md` | | | creator |
| draft goal | `goal.md` | `references/goal.md` | | | agent |
| review goal | | `references/goal.md` | `questlog:review-goal` | `goal-review.md` | creator |
| research | `research.md` | `references/research.md` | | | agent |
| review research | | `references/research.md` | `questlog:review-research` | `research-review.md` | agent |
| design | `design.md` | `references/design.md` | | | agent |
| review design | | `references/design.md` | `questlog:review-design` | `design-review.md` | creator |
| plan | `plan.md` | `references/plan.md` | | | agent |
| review plan | | `references/plan.md` | `questlog:review-plan` | `plan-review.md` | agent |
| implement | commits, deviations in `plan.md` | `references/implement.md` | | | agent |
| review implementation | | `references/implement.md` | `questlog:review-implement` | `implement-review.md` | agent |
| evaluate goal | the result, each Done when item ticked with evidence | `references/review.md` | `questlog:review-result` | `result-review.md` | creator |
| release | the Release items, each ticked | `references/review.md` | | | agent |

`quest ID` and `quest ID start` print `guidance:` with the reference to
read first, `document:` with the absolute path of the file under
review, `gate:` with who leaves the state, `reviewer:` and `record:` in
a review state, `interview:`, `ready:`, and `idea:` at the goal states,
`pushback:` at the idea states,
`checklist:` from implement on, `release:` at release, and `overlay:` when the project has
`docs/quests/guidance/STAGE.md`, which is read second and wins where
they differ.

## The run

The creator accepts the goal, and you run: research, its review,
design, and you stop at review design. The creator accepts the design,
and you run: plan, its review, implement, its review, and you stop at
evaluate goal. For a chore, accepting the brief runs implement and its
review. A task runs implement and stops at evaluate goal. A quest with
research or design skipped runs the states that remain. The creator
accepts the result, and you run release when the document has Release
items; then the entry is completed. Between gates you do not ask the creator whether
to move on; the state line says `next` and you run it.

The run pauses for four things and nothing else. The script wakes the
creator with a desktop notification when a verb refuses and when the
run lands on a creator gate; for a pause only you see, a question or an
irreversible action, run `quest ID notify "TEXT"`. Each pause is put to
the creator with its evidence:

- A Blocking finding still open after the loop's last pass: the
  `last pass:` line.
- A Deviation that touches a Done when item: the Deviations from plan
  section.
- A question the stage files do not answer and only the creator can: the
  numbered question, with a recommended answer.
- An action outside the repository that cannot be undone: the command,
  shown and not run.

The creator's accept at evaluate goal authorizes the Release items as
written, so release runs without a pause. An item that needs more than
its words say goes to the creator.

## A state

1. Read the reference the state line names, and the overlay when there
   is one. Load the skill the `skill:` line names, or tell the creator
   it is missing; every stage file is read by an agent.
2. In a working state, write the file. Done when the file exists and
   says what the reference asks for.
3. Run `quest ID next`. The quest enters the review state and the state
   line names the reviewer and the record.
4. Run the loop in `references/review-loop.md`: the short loop at a
   document state, the long loop at a code state. Done when the loop
   ends; `quest ID` prints no `last pass:` line after a converged pass.
5. At an agent gate, run `quest ID next` and go to step 1 of the next
   state. At a creator gate, one message: the document's full path,
   with "open it in a Herdr pane, in the default viewer, or read on?",
   the open Clarifications as numbered questions, and the question the
   state line printed, in those words. The Herdr pane is offered when
   `HERDR_ENV=1` and opens through the `herdr-file-viewer` skill, given
   the path relative to the repository `quest` ran in; the default
   viewer is `open PATH` on macOS and `xdg-open PATH` on Linux. Wait.
6. On changes: revise, run the loop again, ask again. On "move on" or
   "the goal is met": show and run `quest ID accept`. The quest moves
   only then.

## Walk-throughs for creator verbs

When the creator gives a bare description to record, capture it: show
and run `quest new "Title" --description "..."`, with the creator's
words verbatim. That is an idea; ask nothing more.

When the creator asks for a change that fits one sentence, that request
is the ask for a task: show and run `quest start-task "Title"`, and the
state line it prints is the instruction. It ends on `quest ID accept`,
run on the creator's word that it is done, which closes the task from
implement; then commit the tracker once.

When the creator says work was already done outside questlog, record
it: show and run `quest record-task "Title" --commits A..B`.

When the creator asks to open work and knows its workflow, gather the
title, the Goal, and the Done when, then show and run `quest new "Title"
--task`, `--chore`, or `--quest`, with `--goal "..." --done-when "..."`.

When the creator says to start an idea whose description already names
the change and fits one sentence, ask nothing: say the workflow in one
line and run `quest ID start --task` on their word. Otherwise the idea's
state line prints the workflow table. Ask in one message: explore it
first, or which workflow from the table? Recommend from the description
and the code, so the common reply is "yes":

- explore, when the description leaves the why, the options, or the
  case against open;
- a task, when the change fits one sentence and about three files, with
  `--prototype` when it is a throwaway to learn from;
- a chore, when the Goal fits two sentences and needs no design;
- a quest otherwise.

When the creator says to explore an idea, show and run `quest ID
explore`; the state line is the instruction, and choose workflow ends
it.

Then show and run `quest ID start` with the flag the answer gives. An
entry that never started can be given another workflow the same way; one
that started resumes with plain `quest ID start`. Work that outgrows its
workflow, or a
prototype that taught what the real work is, gets a new entry: `quest
new "Title" --chore --from ID` or `--quest --from ID`, which cites the
earlier entry and copies its `## Learned` paragraph.

When the creator asks to rename an entry, show and run `quest ID rename
"Title"`. It lists the files that still cite the old directory name;
edit them only on the creator's word.

When the creator says to move on at a gate, name the state and
summarize in one line what they are accepting, then show and run
`quest ID accept`.

When the creator asks to park or defer work, show and run `quest ID
defer`. Nothing is lost; `quest ID start` resumes the entry at the state
it left.

When the creator abandons, take the reason in their words; the script
refuses an empty one.

## Rules

- A fact that the code, the docs, or iirc holds goes to
  `questlog:fact-finder`, and the creator is asked only what the creator
  alone knows.
- A numbered question carries a recommended answer, and a bare "yes"
  from the creator takes it. Word a yes-or-no question so that "yes" is
  the recommendation.
- If the project has the iirc plugin: `quest ID start` and `quest ID`
  name matching iirc pages; read them. Search iirc again at each
  state: the title before draft goal, each design question during
  research, `decision` pages before recommending in design, and each
  tool the plan touches. When `next` leaves research, design, or plan,
  the script prints the iirc prompt: write one page per finding you
  established on your own, citing the stage file with `--ref`, before
  you run the next state.
- When the creator is unsure of the workflow, recommend the smallest that
  fits: a task if the diff fits one sentence, a chore if the Goal fits
  two sentences and needs no design, a quest otherwise. Work that
  outgrows its workflow goes to the creator: a task that needs steps is a
  chore, a chore that needs a decision between alternatives is a quest.
- At implement, tick each step as its commit lands and leave its words
  as accepted; `quest ID next` refuses an unticked or changed checklist,
  and a ticked Release item.
- Picking an abandoned idea up again is a new quest with a new id.
- If `quest` refuses with "newer questlog", tell the creator to update
  the plugin. If `quest doctor` reports stale ask rules, an older
  plugin wrote them; `quest doctor --fix` drops them. If it refuses
  with "format 9", or with entries at the root of `docs/quests/`, run
  `quest doctor` to see the changes it proposes, and ask the creator
  before `quest doctor --fix`. If it refuses with "55dd1a2 first" or
  "format-6 first", the tracker is older: the creator runs that
  version's `quest doctor --fix` before this one can read it.
