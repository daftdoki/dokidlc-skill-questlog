# Explore stage

Read this at explore, before your first message to the creator, and
again at choose workflow. If `quest ID` printed an `overlay:` line,
read that file next; it adds to this one and wins where they differ.

Explore widens and grills an idea before it has a kind, so the creator
can choose its workflow, or drop it, with the options and their cost in
view; what the work must achieve belongs to goal. It reads `quest.md`,
the code, iirc, and the creator. It ends when `quest ID next` enters
choose workflow.

## What the stage produces

`idea.md`, beside `quest.md`. `quest ID explore` writes its skeleton
the first time and never again, so a deferred idea resumes from its
Open list. The sections, in order:

- `## Why`: the problem and who has it, in the creator's words.
- `## Breadth`: the seven areas from `interview.md`, one `- [ ]` item
  each.
- `## Open`: the questions not yet answered, as `- [ ]` items, most
  important first.
- `## Options`: one line per way to do it, with why it stays or falls.
- `## Case against`: the strongest reason not to do it.
- `## Questions and answers`: each answer as it arrives, `Q: ... A:
  ...`, with `(pushback)` where the creator disagreed.
- `## Verdict`: your recommendation, a workflow or `abandon`, with its
  reason.

The Description in `quest.md` holds the creator's first words, and it
stays as `quest new` wrote it. `quest` refuses a changed Description at
the next verb.

## Steps

1. Read the Description in `quest.md`, then the code and iirc pages it
   touches. Done when you can name what exists today.
2. Interview the creator as `interview.md`, section Explore, says.
   Record each answer in `idea.md` in the same turn, and tick each
   Breadth or Open item it settles, with an indented `Evidence:` line
   that opens with one word or phrase:
   - `answered`: the creator answered it.
   - `assumed:` and the assumption: you answered it with the
     recommendation, and the gate shows it.
   - `out of scope`: the creator put it aside.
   - `dropped`: a later answer made it moot.
   Done when every Breadth item is ticked.
3. Dispatch `questlog:review-idea` once, with the paths to `idea.md` and
   `quest.md`. Write its report into `idea-review.md` under `## Pass 1,
   DATE`, then add each of its questions to `## Open` and its case
   against to `## Case against`. Done when `idea-review.md` has the
   pass.
4. Take the new Open items to the creator, and tick each one. Write the
   Verdict. Done when every item is ticked with Evidence.
5. Run `quest ID next`. It refuses and names each item still open, or
   the missing pass; `--confirmed` does not pass it. Done when the
   quest is at choose workflow.

## Choose workflow

Choose workflow is the creator's gate. The state line shows what to put
to the creator and a table of answers: task, prototype, chore, and quest
with what each costs in documents, gates, and typical days, then defer,
abandon, and explore. In one message:

1. Show the Why, the Case against, every `assumed:` Evidence line, and
   the Verdict. When the Verdict is `abandon`, lead with it and its
   decisive reason.
2. Ask the creator's appetite: how much time is this idea worth?
3. Paste the table and ask which one.

Run the command for the answer on their word. `start` gives the idea its
kind and enters the workflow's first state, and draft goal reads
`idea.md` beside `quest.md`. `defer` parks it to resume at explore.
`abandon` takes the creator's reason and keeps `idea.md` in
`abandoned/`. `explore` returns to step 2 with the Open list as it
stands.

## Review

The cold read is `questlog:review-idea`, and its record is
`idea-review.md`. It is one pass with no verdict and no tiers: it reads
`idea.md` cold and returns the questions nobody asked that would change
the workflow, and the strongest case against the idea. Its questions
join the Open list, and the creator answers them before the gate. The
review loop does not run here.
