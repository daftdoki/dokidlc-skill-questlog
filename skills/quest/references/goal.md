# Goal stage

Read this at draft goal, before you write `goal.md`, and again at
review goal. If `quest ID` or `quest ID start` printed an `overlay:`
line, read that file next; it adds to this one and wins where they
differ. The Review section at the end is the completion criterion for
review goal; read it before you write, and run its loop once `quest ID
next` has entered review goal.

Draft goal states the outcome, the stories, and what done means; how
to build it belongs to design and plan. It reads `quest.md`, `idea.md`
when the idea was explored, iirc, and the creator. It ends when every question in the readiness table is
answered.

## What the stage produces

`goal.md` records what the creator wants and the interview that got
there. It has these parts, in this order: Background, Ready to start
when, and Questions and answers. The result is judged by one list, the Done when checklist in
`quest.md`: draft goal writes it there as `- [ ] N. text` items, from the
creator's first words and the interview, and the goal gate records the
items. An entry that began as an idea holds a placeholder Goal and an
empty Done when above the creator's Description: write both from the
Description and the interview, in the creator's words. When the idea
was explored, `quest ID` prints `idea: PATH`: draft from `idea.md` and
`quest.md` together, and ask only what `idea.md` leaves open.

## Interview

Interview the creator as `interview.md`, sections Rounds and Define,
says. The interview ends with the readiness table filled.

The readiness table, `## Ready to start when`, lists the questions the
goal must answer before work starts, and for each who answered it: the
creator, an assumption whose note states it and the recommended answer,
or nobody. Eight questions, in this order:

1. What should exist when this is done?
2. How will we know it works?
3. What is left out?
4. What has already been decided?
5. What can the repository not tell me?
6. What must research respect?
7. What is decided for design?
8. How should the build be broken up?

Questions 6 to 8 are read by research, design, and plan in place of the
rounds those stages once asked the creator. `quest ID next` refuses
while a question is answered by nobody; a goal written before the table
existed has none, and the script lets it pass.

```
## Ready to start when

| Question | Answered by | Note |
|---|---|---|
| What should exist when this is done? | creator | |
| What is left out? | assumption | eviction stays out; see Out of scope |
| What has already been decided? | nobody | |
```

## Writing

Record each answer under `## Questions and answers` as `Q: ... A:
...`, dated by round.

Background says what exists today and why the work is wanted, with the
files or sources that show it. A hypothesis the goal turns on has its
test and result here.

Each Done when item in `quest.md` can be judged true or false against
the finished work by someone who did not do it: a number, a file that
must exist, a command whose output must say a thing, a behaviour the
creator will watch for. A semicolon inside an item reads as a split when
a tracker converts; write it as ", and".

User stories belong here when they fit, in the creator's words. Write
none the creator did not give.

## Review

The loop, the tiers, the session's steps, the dispatch list, the
reviewer rules, and the record template are in `review-loop.md`, read
before this section. The reviewer is `questlog:review-goal` and the
record is `goal-review.md`. Review goal is a creator gate: open
Clarifications go to the creator as numbered questions beside the
accept question.

Rubric for goal. Each row is graded pass or fail; a failure is a
finding at the row's tier, and the fail beside each row is an example.

1. Blocking. Every answer under Questions and answers matches the
   creator's words. Fail: an answer recorded as "yes" where the creator
   wrote "your call".
2. Blocking. Every Done when item in `quest.md` is a `- [ ]` item that can
   be judged true or false against the finished work by someone who did
   not do it. Fail: "the viewer offer works well".
3. Clarification. The readiness table is present, and every question
   is answered by the creator or by an assumption whose note states it.
   Fail: a question answered by nobody, or by assumption with an empty
   note.
4. Clarification. Background names what exists and cites where a reader
   sees it. Fail: "the hook prompts on prose" with no transcript, file,
   or command named.
5. Clarification, belongs to plan. The goal names no file path, command,
   flag, or count, unless the Goal is itself technical and the creator
   gave the name. Fail: a goal for a viewer offer that names `open` and
   `xdg-open` and a launch flag.
6. Clarification. A hypothesis the goal turns on has its test and result
   in Background. Fail: "if Claude Code can put the marketplace name in
   the prefix" with no test run.
