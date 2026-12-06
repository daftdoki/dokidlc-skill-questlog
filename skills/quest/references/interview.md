# Interview

Read this when a state's reference sends you here: at explore, at
draft goal, and at a chore's draft goal. It holds how you ask the
creator questions. The reference that sent you holds what the answers
are for and where they go.

## Rounds

A round is one message to the creator.

- Number each question and give a recommended answer, drawn from the
  description, the code, and what the creator has said.
- Open the first round with the convention: a bare "yes" takes the
  recommendation. Word a yes-or-no question so that "yes" is the
  recommendation.
- Order the questions by how much the answer changes the work.
- A question whose answer depends on another in the same round waits
  for the next round.
- A fact that lives in the code, the docs, or iirc goes to
  `questlog:fact-finder`. Dispatch it in the background and send the
  round; the round does not wait for it. Ask the creator only what the
  creator alone knows.
- Record each answer as it arrives, in the creator's words where they
  gave them, and edit the section the answer changes in the same turn.

## Define

Define is for a creator who knows what they want. It runs at draft goal
for a quest and in a chore's brief.

A round holds at most five questions. The interview ends when every
question in the readiness table is answered by the creator, or after
two rounds with the open ones answered by assumption, each assumption
written in the table's note with the recommended answer.

## Explore

Explore is for an idea whose worth and workflow are not known yet. It
runs at the explore state and writes into `idea.md`; `explore.md` has
the state's steps and the file's sections.

**Teach, then ask.** Each message carries one thing the creator may not
know: an option, a prior-art example, a constraint the code holds, an
idea from another domain. Then at most three questions about it.
Dispatch fact-finders for prior art and code facts while the
conversation runs. Each piece of prior art found gets an iirc page cited
to its source.

**The seven breadth areas.** By the end, each area has been raised with
the creator, and its Breadth item is ticked:

1. the why: the problem, and who has it
2. why now: what changed, and what waiting costs
3. anti-goals: what this must not become
4. prior art: who solved this before, and how
5. what exists today: in this repository and around it
6. the options: at least two ways, one of them doing nothing
7. the case against: the strongest reason not to do it

**The Open list.** Every question raised and not yet answered is an
item under `## Open`. Re-rank the list after each round, the question
whose answer most changes the workflow first, and take the next round's
questions from the top.

**Pushback.** When the creator's answer disagrees with your
recommendation, write `(pushback)` at the end of that answer under
`## Questions and answers`. The count shows where your model of the
creator is wrong; it is a measure, so tag each disagreement and nothing
else.

**No round cap.** Explore ends by the stop rule, not by a count:

- every Breadth item and every Open item is ticked with an Evidence
  line, and
- the cold read has run once and its questions are on the Open list and
  ticked.

The creator can end it sooner by saying "enough". Then tick each item
still open with `Evidence: out of scope, the creator said enough on
DATE`.

**Recommend abandon.** When the exploring shows the idea is not worth
the work, say so. Write the recommendation under `## Verdict` as
`abandon`, with its decisive reason: the one fact that settles it, such
as "the bridge already does this" or "nobody restarts the service".
Explore is the cheapest place to stop an idea, and the creator decides
at the gate.
