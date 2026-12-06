# Developing questlog

## Layout

```
.claude-plugin/plugin.json   manifest; no version field, the commit is the version
bin/quest                    the command; Python under uv run --script
skills/quest/SKILL.md        the agent's rules; short, and points at references/
skills/quest/references/     one file per working state, brief.md for a chore, interview.md: the interview rules, and review-loop.md: the loop every review state runs
agents/                      six stage reviewers, the review-idea cold read, and the fact finder, one markdown file each
hooks/hooks.json             PreToolUse guard and SessionStart doctor
scripts/guard.sh             POSIX shim: exits 0 unless the tracker is touched, 2 if uv is missing
scripts/guard.py             the checker: deny hand edits and writes into the tracker
tests/                       pytest; nothing needs Claude Code
```

## Run it from a checkout

```
claude --plugin-dir /path/to/dokidlc-skill-questlog
```

A checkout loaded this way overrides the installed plugin of the same name
for that session. After editing, `/reload-plugins`.

To run the command outside a session, set the project root explicitly:

```
CLAUDE_PROJECT_DIR=/path/to/repo bin/quest log
```

## Agents

An agent file's frontmatter sets its `model` and `effort`. Every agent
ships with `model: inherit` and no `effort`, so it follows the session.
To give one stage a stronger reviewer, set those two keys in that agent's
file and nothing else changes. Every reviewer also lists
`writing-for-agents:writing-for-agents` under `skills`, and a test
requires it. Plugin agents ignore `hooks`,
`mcpServers`, and `permissionMode`, and a test refuses them. The same
test parses each frontmatter block as YAML, because `claude plugin
validate` reports a malformed agent file as a warning and exits 0.

## Tests

```
uv run --quiet pytest
claude plugin validate .
```

CI runs both on ubuntu and macos.

## Hook contract

The guard reads PreToolUse JSON on stdin. It prints a `permissionDecision`
of `deny` for edits to `docs/quests/README.md` or any `quest.md` frontmatter
and for Bash that writes into the tracker by redirect or in-place tools.
Anything else prints nothing; no rule or hook guards a quest verb, and
`quest doctor --fix` drops the `ask` rules older plugins wrote. A hook that cannot
run exits 2 only when the action touched the tracker; Claude Code treats
other non-zero exits as allow, which is why the shim is POSIX sh.

## Format and compatibility

The quest log header records `questlog format N` and the plugin commit.
`FORMAT` in `bin/quest` is the version the code understands. A format 9
tracker is converted by `quest doctor --fix`. Formats 6 to 8 are refused
with a pointer to questlog `55dd1a2`, the last version that converted
them, and older ones with a pointer to the git tag `format-6`; newer
data is refused with exit 2. Bump `FORMAT` when an
older plugin would write the tracker wrongly, with a migration when
anything moves.

- Format 2 added the plan stage; the migration marks `plan_skipped` on
  work that had already reached implement.
- Format 3 changed the log from list lines to a table; rewriting the log
  is the migration.
- Format 4 renamed the state `done` to `completed` and every `STAGE_closed`
  key to `STAGE_accepted`. It is the first migration that rewrites whole
  frontmatter blocks, through `update_quest(..., replace=True)`.
- Format 5 renamed `implement_drafted` to `implement_built`. Implement's
  product is commits, so its ready stamp says the work was built, where a
  document stage still says drafted.
- Format 6 replaced the stage stamps with one flat machine: `state` holds
  a verb phrase from draft goal to evaluate goal, `history` lists every
  state entered or skipped with its time, and `resume` names where a
  deferred entry picks up. The migration builds the history from the
  format 5 stamps in machine order, not time order, because the format 2
  migration dated `plan_skipped` after `implement_built` on three pages.
- Format 7 moved every entry under the directory its state names:
  `active/` for the machine states, `backlog/`, `completed/`, and
  `abandoned/`. The page did not change; its place did. The verbs write
  `quest.md` first and move the directory second, so an interruption
  between the two leaves a page whose state names one directory while it
  sits in another; the doctor's placement row names such an entry and
  `--fix` moves it. The migration is that same move, run over the
  entries at the root of `docs/quests/`.
- Format 8 added the kinds `idea` and `task`, the chore's `brief.md`, and
  the `checklist` key. Nothing moved, so a format 7 tracker reads as is
  and the header is rewritten on the next write or at `doctor --fix`; the
  bump exists so an older plugin refuses the tracker instead of starting
  an idea as a quest or ignoring the checklist.
- Format 9 made the Done when in `quest.md` a checklist, recorded in the
  `done_when` key at the goal gate. A format 7 or 8 tracker is refused
  until `doctor --fix` runs `convert_tracker`. An idea's Goal text moves
  to its Description. A prose Done when splits at semicolons into items;
  a task's and an entry's past the goal gate are recorded, and an entry
  at release has its items ticked. A recorded `checklist` is rehashed,
  since a step's words no longer hold its number or its evidence.
- Format 10 added the idea states, explore and choose workflow, and the
  `description_hash` key. The conversion records the hash for each open
  entry with a Description, drops `interview:` past review goal, and
  turns an explore interview at the goal states into `define`. The
  format 6, 7, and 8 conversion code left with it; `55dd1a2` keeps it.

The format number is read from the log header, but what a format changes
lives in `quest.md` or in where it sits. `check_format` runs on every
verb but doctor and refuses a tracker it cannot use: a header above
`FORMAT`; a header below 6, or any page `predates_format_6` marks; a
header of 6 to 8; a header of 9; or any bucketed entry directly under
`docs/quests/` (`at_root`). The doctor reports the same cases as rows.
The format 9 row lists each open entry's conversion and carries
`convert_tracker`, which writes each `conversion` and then runs
`place_entries`, so root entries move in the same `--fix`. The
root-entry row carries `regenerate_tracker`. `misplaced` is the pure
question and `move_entry` the one move. The next format keeps that
shape: a predicate, a pure mapping, a doctor row that lists what `--fix`
will do and carries the repair, and nothing in the command path that
knows the old shape.
`tracker_gate` and `settings_gate` refuse a linked or unwritable target
before any verb writes; a new writer goes through one of them, and a
move goes through `safe_write_path` at both ends.

## Release

Commit to main, let CI pass, then change the `sha` for `questlog` in
`dokidlc-plugins/.claude-plugin/marketplace.json`. Consumers pick it up on
`/plugin marketplace update dokidlc`.
