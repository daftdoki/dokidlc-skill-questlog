# Measures for explore

Explore costs the creator's time before any work starts. These measures
say whether it pays: whether it stops weak ideas early, and whether the
questions it asks are the ones the work later needs. The script prints
the first two; take the rest by hand from the tracker, and compare an
explored idea with work that started without explore.

## Taken by the script

**Abandon rate.** `quest history` ends with one line:

```
explored ideas, last 10: S started, D deferred, A abandoned, E exploring
```

The ten are the entries with the latest `explore` rows in their
history. Each counts once, by where it went when it left the idea
states. An idea started and later abandoned counts as started. A high
abandoned count says explore stops ideas before they cost a goal, a
design, and a plan. A count of zero across many ideas says the gate
starts everything, and explore may be ceremony.

**Pushback.** `quest ID` prints `pushback: N` at explore and at choose
workflow. N is the number of answers in `idea.md` tagged `(pushback)`:
the creator disagreed with the agent's recommended answer. A high count
says the recommendations do not fit this creator; the explore rules in
`skills/quest/references/interview.md` are the place to change.

## Questions that surface after explore

Explore should find the questions that change the workflow. A question
that surfaces later is one it missed. Count three, per explored idea,
and compare each with the same count for work started without explore.

1. **Goal interview rounds.** In `goal.md` or `brief.md`, count the
   rounds under `## Questions and answers`. Explore should leave draft
   goal at most one round.
2. **Design-review Clarifications that explore did not ask.** In
   `design-review.md`, take each Clarification bullet, and search
   `idea.md` for the question it asks. Count those that `idea.md` does
   not hold. Each one is a question explore could have raised.
3. **Entries opened `--from` an explored idea.** Run `grep -l "^from:
   ID" docs/quests/*/*/quest.md` for each explored idea's id. An entry
   opened `--from` it means the work outgrew the workflow chosen at the
   gate.
