"""Tests for bin/quest. No harness, no network."""

import importlib.util
import json
import random
import re
import subprocess
from datetime import UTC, datetime
from importlib.machinery import SourceFileLoader
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_loader = SourceFileLoader("quest", str(ROOT / "bin" / "quest"))
_spec = importlib.util.spec_from_loader("quest", _loader)
quest = importlib.util.module_from_spec(_spec)
_loader.exec_module(quest)

NOW = datetime(2026, 9, 4, 14, 32, tzinfo=UTC)
STAMP = "2026-09-04T00:00:00Z"
NAMES = [s.name for s in quest.STATES]
REAL_NOTIFY = quest.notify_desktop                                              # captured before the autouse fixture replaces it
OLD_CHORE_SKIPS = ("research", "review research", "design", "review design")   # a chore opened before the brief: it still plans


def test_alphabet_excludes_lookalikes():
    assert len(quest.ALPHABET) == 31
    for c in "01ilo":
        assert c not in quest.ALPHABET
    assert quest.ALPHABET == "".join(sorted(quest.ALPHABET))


def test_new_id_format_and_uniqueness():
    """A minute holds 31 * 31 = 961 suffixes. Fill it, then the next draw fails loudly."""
    rng = random.Random(1)
    seen = set()
    for _ in range(961):
        i = quest.new_id(seen, NOW, rng)
        assert quest.ID_RE.match(i), i
        assert i.startswith("2609041432-")
        assert i not in seen
        seen.add(i)
    with pytest.raises(SystemExit):
        quest.new_id(seen, NOW, rng)
    later = quest.new_id(seen, datetime(2026, 9, 4, 14, 33, tzinfo=UTC), rng)
    assert later.startswith("2609041433-")


def test_new_id_retries_on_collision():
    rng = random.Random(1)
    first = quest.new_id(set(), NOW, rng)
    second = quest.new_id({first}, NOW, random.Random(1))
    assert second != first


def test_slugify():
    assert quest.slugify("Evaluate memoryfields as the memory system!") == "evaluate-memoryfields-as-the-memory-syst"
    assert len(quest.slugify("x" * 100)) == 40
    assert quest.slugify("???") == "untitled"


def test_page_round_trip():
    fm = {"id": "2609041432-7k", "title": "T", "kind": "quest", "state": "backlog", "history": [{"state": "backlog", "at": "2026-09-04T14:32:00Z"}]}
    body = quest.quest_body("do the thing", [quest.Item("it works"), quest.Item("it ships", True, "commit abc")])
    text = quest.render_page(fm, body)
    assert "  at: '2026-09-04T14:32:00Z'" in text                 # the nested stamp is single-quoted like a top-level one
    assert quest.parse_page(text) == (fm, body)


def test_successor_skips_marked_states():
    quest_fm = {"history": [{"state": "backlog", "at": STAMP}]}
    assert quest.successor(quest_fm, "review goal") == "research"
    assert quest.successor(quest_fm, "evaluate goal") == "release"
    chore_fm = {"history": [{"state": "backlog", "at": STAMP}] + [{"state": n, "at": STAMP, "skipped": True} for n in OLD_CHORE_SKIPS]}
    assert quest.successor(chore_fm, "review goal") == "plan"
    assert quest.successor(chore_fm, "draft goal") == "review goal"
    assert quest.current(chore_fm["history"]) == "backlog"
    assert quest.current([]) == "backlog"


def _make(qdir, qid, title, kind="quest", state="backlog", history=None, bucket=None, **extra):
    """A page under the bucket its state names; `bucket=""` puts it at the root of docs/quests/, the format 6 shape."""
    if history is None:
        history = [quest.entry(STAMP, "backlog")] + ([quest.entry(STAMP, state)] if state != "backlog" else [])
    fm = {"id": qid, "title": title, "kind": kind, "state": state, **extra, "history": history}
    d = qdir / (quest.bucket(fm) if bucket is None else bucket) / f"{qid}-{quest.slugify(title)}"
    d.mkdir(parents=True)
    (d / "quest.md").write_text(quest.render_page(fm, quest.quest_body("g", [quest.Item("d")])))
    return d


def _at(qdir, qid):
    """The entry's directory now; the verbs move it."""
    return quest.resolve(qdir, qid)[0]


def test_log_excludes_terminal_and_sorts_newest_first(tmp_path):
    qdir = tmp_path / "docs" / "quests"
    _make(qdir, "2609011000-aa", "Old open")
    _make(qdir, "2609041432-bb", "New active", state="research")
    _make(qdir, "2609031200-cc", "Finished", state="completed")
    _make(qdir, "2609021200-dd", "Dropped", state="abandoned")
    _make(qdir, "2609021300-ee", "Parked", state="backlog", resume="review plan")
    lines = quest.log_lines(quest.load_quests(qdir))
    assert len(lines) == 3
    assert lines[0] == "| [2609041432-bb](active/2609041432-bb-new-active/) | quest | research | New active |"
    assert lines[1] == "| [2609021300-ee](backlog/2609021300-ee-parked/) | quest | backlog, resume at review plan | Parked |"
    assert lines[2] == "| [2609011000-aa](backlog/2609011000-aa-old-open/) | quest | backlog | Old open |"
    text = quest.render_log(quest.load_quests(qdir), "abc1234", NOW)
    assert text.startswith(f"# Quest log\n\n<!-- questlog format {quest.FORMAT}, written by questlog abc1234 on 2026-09-04 -->")
    assert "| Id | Kind | State | Title |" in text


def test_log_byte_bound_thirty_items(tmp_path):
    qdir = tmp_path / "docs" / "quests"
    for n in range(30):
        _make(qdir, f"2609041{n:03d}-aa", f"A realistic title of typical length number {n}", kind="chore" if n % 2 else "quest", state="review implementation" if n % 3 else "backlog")
    text = quest.render_log(quest.load_quests(qdir), "abc1234", NOW)
    assert len(text.encode()) < 5120, len(text.encode())


def test_resolve_prefix(tmp_path):
    qdir = tmp_path / "docs" / "quests"
    _make(qdir, "2609041432-bb", "One")
    _make(qdir, "2609041432-bc", "Two")
    d, fm = quest.resolve(qdir, "2609041432-bb")
    assert fm["title"] == "One"
    with pytest.raises(SystemExit):
        quest.resolve(qdir, "2609041432-b")
    with pytest.raises(SystemExit):
        quest.resolve(qdir, "nope")


def test_project_root_from_env_and_git(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    assert quest.project_root() == tmp_path.resolve()
    monkeypatch.delenv("CLAUDE_PROJECT_DIR")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    monkeypatch.chdir(tmp_path)
    assert quest.project_root() == tmp_path.resolve()


def test_project_root_fails_outside_git(tmp_path, monkeypatch):
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit):
        quest.project_root()


def test_new_log_show_end_to_end(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    quest.main(["new", "Build the thing", "--quest", "--goal", "a working thing", "--done-when", "it runs"])
    quest.main(["new", "Fix a typo", "--chore"])
    qdir = tmp_path / "docs" / "quests"
    dirs = [d for d in (qdir / "backlog").iterdir() if d.is_dir()]
    assert len(dirs) == 2 and sorted(p.name for p in qdir.iterdir()) == ["README.md", "backlog"]
    log = (qdir / "README.md").read_text()
    assert "| chore | backlog | Fix a typo |" in log
    assert "| quest | backlog | Build the thing |" in log
    assert "| Id | Kind | State | Title |" in log
    build = next(d for d in dirs if "build" in d.name)
    assert "a working thing" in (build / "quest.md").read_text()
    qid = _fm(build)["id"]
    capsys.readouterr()
    quest.main([qid])
    out = capsys.readouterr().out
    assert out.startswith(f"{qid} is in the backlog as a quest. Start it with: quest {qid} start\n")
    assert f"guidance: {REFERENCES / 'goal.md'}" in out and "reviewer:" not in out and "overlay:" not in out
    assert Path(out.split("guidance: ")[1].splitlines()[0]).is_file()
    quest.main([qid, "start"]); quest.main([qid, "show"])
    assert f"{qid} is at draft goal." in capsys.readouterr().out
    build = _at(qdir, qid)
    assert build.parent == qdir / "active"
    (build / "goal.md").write_text("# Goal\n"); quest.main([qid, "next"]); capsys.readouterr()
    quest.main([qid])
    out = capsys.readouterr().out
    assert "reviewer: questlog:review-goal" in out and "record: goal-review.md" in out
    overlay = qdir / "guidance" / "goal.md"
    overlay.parent.mkdir(); overlay.write_text("# Our goal rules\n")
    quest.main([qid])
    assert f"overlay: {overlay}" in capsys.readouterr().out
    quest.main([qid, "abandon", "done with it"]); capsys.readouterr()
    quest.main([qid])
    assert "guidance:" not in capsys.readouterr().out          # a finished entry


def _fresh(tmp_path, monkeypatch, title="Build", chore=False, brief=False):
    """A quest; with chore=True a chore opened before the brief, which skips research and design and still writes goal.md and plan.md;
    with brief=True a chore that writes brief.md."""
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    quest.main(["new", title, "--chore" if chore or brief else "--quest", "--done-when", "it works"])
    qdir = tmp_path / "docs" / "quests"
    d, fm = quest.load_quests(qdir)[0]
    if chore:
        page = d / "quest.md"
        fm, body = quest.parse_page(page.read_text())
        fm["history"] = [e for e in fm["history"] if e["state"] not in ("plan", "review plan")]
        page.write_text(quest.render_page(fm, body))
    return qdir, d, fm["id"]


def _fm(d):
    return quest.parse_page((d / "quest.md").read_text())[0]


def _tick_done_when(d):
    """Tick every Done when item in the entry's quest.md and write an Evidence line under it, as the agent does before the result gate."""
    page = d / "quest.md"
    fm, body = quest.parse_page(page.read_text())
    items = quest.checklist_items(body, quest.DONE_HEADING)
    for it in items:
        it.ticked, it.evidence = True, it.evidence or "the test suite passes"
    lines = quest.section_lines(body, quest.DONE_HEADING)
    if lines is not None:
        head, _, tail = body.partition(quest.DONE_HEADING + "\n")
        rest = tail[len("\n".join(lines)):]
        body = head + quest.DONE_HEADING + "\n\n" + quest.render_items(items) + ("\n" + rest.lstrip("\n") if rest.strip() else "")
    page.write_text(quest.render_page(fm, body))


def _go(d, qid, n=1):
    """Leave the current state n times with the verb its gate takes: accept at a creator gate, next elsewhere; the Done when is ticked before
    the result gate."""
    for _ in range(n):
        s = quest.state_of(_fm(d))
        if s and s.name == "evaluate goal":
            _tick_done_when(d)
        quest.main([qid, "accept" if s and s.creator else "next"])


@pytest.fixture(autouse=True)
def desktop_notifications(monkeypatch):
    """No test rings the creator's desktop; the notifier records its calls instead."""
    sent = []
    monkeypatch.setattr(quest, "notify_desktop", lambda title, text: sent.append((title, text)))
    return sent


@pytest.fixture(autouse=True)
def writing_plugin_present(tmp_path_factory, monkeypatch):
    """Every test sees the writing plugin installed and enabled at user scope, so the doctor row and the skill line hold on a host with no plugins, CI included."""
    home = tmp_path_factory.mktemp("claude-home")
    (home / "plugins").mkdir()
    (home / "plugins" / "installed_plugins.json").write_text(json.dumps({"version": 2, "plugins": {"writing-for-agents@dokidlc": [{"scope": "user"}]}}))
    (home / "settings.json").write_text(json.dumps({"enabledPlugins": {"writing-for-agents@dokidlc": True}}))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(home))
    return home


def _git_commit_all(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / ".claude").mkdir(exist_ok=True)
    if not (tmp_path / ".claude" / "settings.json").is_file():     # init may have written the ask rules already
        (tmp_path / ".claude" / "settings.json").write_text("{}")
    subprocess.run(["git", "-C", str(tmp_path), "add", "."], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "x"], check=True)


def test_full_quest_lifecycle(tmp_path, monkeypatch):
    qdir, d, qid = _fresh(tmp_path, monkeypatch)
    with pytest.raises(SystemExit):          # cannot move on before start
        quest.main([qid, "next"])
    quest.main([qid, "start"])
    d = _at(qdir, qid)
    assert _fm(d)["state"] == "draft goal" and d.parent == qdir / "active"
    with pytest.raises(SystemExit):          # goal.md must exist to leave draft goal
        quest.main([qid, "next"])
    files = {"research": "research.md", "design": "design.md", "plan": "plan.md"}
    (d / "goal.md").write_text("# Goal\n")
    for expected in NAMES[1 : NAMES.index("evaluate goal") + 1]:      # release follows only when the document has a Release section
        _go(d, qid)
        fm = _fm(d)
        assert fm["state"] == expected and fm["history"][-1]["state"] == expected
        if expected in files:
            (d / files[expected]).write_text(f"# {expected}\n")
    with pytest.raises(SystemExit):          # evaluate goal is a creator gate
        quest.main([qid, "next"])
    _tick_done_when(_at(qdir, qid)); quest.main([qid, "accept"])
    d = _at(qdir, qid)
    fm = _fm(d)
    assert d.parent == qdir / "completed"
    assert fm["state"] == "completed" and len(fm["history"]) == 14 and set(fm) == {"id", "title", "kind", "state", "history", "done_when"}
    assert qid not in (qdir / "README.md").read_text()
    with pytest.raises(SystemExit):          # terminal
        quest.main([qid, "start"])
    with pytest.raises(SystemExit):
        quest.main([qid, "next"])


def test_chore_lifecycle_and_log_stage(tmp_path, monkeypatch):
    qdir, d, qid = _fresh(tmp_path, monkeypatch, "Fix", chore=True)
    fm = _fm(d)
    assert [e["state"] for e in fm["history"] if e.get("skipped")] == list(OLD_CHORE_SKIPS)
    assert all(e["note"] == "chore" for e in fm["history"] if e.get("skipped"))
    quest.main([qid, "start"])
    d = _at(qdir, qid)
    assert "| chore | draft goal | Fix |" in (qdir / "README.md").read_text()
    (d / "goal.md").write_text("# Goal\n")
    quest.main([qid, "next"])
    with pytest.raises(SystemExit) as e:                          # review goal is a creator gate
        quest.main([qid, "next"])
    assert e.value.code == 1
    quest.main([qid, "accept"])
    assert _fm(d)["state"] == "plan"                              # research and design passed over
    assert "| chore | plan | Fix |" in (qdir / "README.md").read_text()
    (d / "plan.md").write_text("# Plan\n")
    _go(d, qid, 5)
    assert _fm(_at(qdir, qid))["state"] == "completed"


def test_skip_research_skips_its_review(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _fresh(tmp_path, monkeypatch)
    quest.main([qid, "start"]); d = _at(qdir, qid); (d / "goal.md").write_text("# Goal\n")
    quest.main([qid, "next"]); quest.main([qid, "accept"]); capsys.readouterr()
    assert _fm(d)["state"] == "research"
    quest.main([qid, "skip"])
    fm = _fm(d)
    assert fm["state"] == "design" and f"{qid} is at design." in capsys.readouterr().out
    assert [e["state"] for e in fm["history"] if e.get("skipped")] == ["research", "review research"]
    (d / "design.md").write_text("# Design\n"); quest.main([qid, "next"])
    quest.main([qid, "skip"])                                     # skipping a review state skips only itself
    assert _fm(d)["state"] == "plan"
    assert [e["state"] for e in _fm(d)["history"] if e.get("skipped")] == ["research", "review research", "review design"]


def test_skip_at_review_state(tmp_path, monkeypatch):
    qdir, d, qid = _fresh(tmp_path, monkeypatch)
    quest.main([qid, "start"]); d = _at(qdir, qid); (d / "goal.md").write_text("# Goal\n"); quest.main([qid, "next"])
    assert _fm(d)["state"] == "review goal"
    quest.main([qid, "skip"])
    fm = _fm(d)
    assert fm["state"] == "research" and fm["history"][-2] == {**fm["history"][-2], "state": "review goal", "skipped": True}


def test_skip_refuses_unskippable(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _fresh(tmp_path, monkeypatch, "Fix", chore=True)
    quest.main([qid, "start"]); d = _at(qdir, qid)
    for state, file in (("draft goal", "goal.md"), ("plan", "plan.md"), ("implement", None), ("evaluate goal", None)):
        while _fm(d)["state"] != state:
            quest.main([qid, "skip"] if quest.BY_NAME[_fm(d)["state"]].skippable else [qid, "next"])
        with pytest.raises(SystemExit):
            quest.main([qid, "skip"])
        assert f"{state} cannot be skipped" in capsys.readouterr().err
        if file:
            (d / file).write_text("x\n")
        _go(d, qid)
    assert _fm(_at(qdir, qid))["state"] == "completed"


def test_next_refuses_missing_file(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _fresh(tmp_path, monkeypatch)
    quest.main([qid, "start"]); d = _at(qdir, qid)
    for state, file in (("draft goal", "goal.md"), ("research", "research.md"), ("design", "design.md"), ("plan", "plan.md")):
        assert _fm(d)["state"] == state
        with pytest.raises(SystemExit):
            quest.main([qid, "next"])
        assert f"{file} does not exist yet" in capsys.readouterr().err
        (d / file).write_text("x\n")
        quest.main([qid, "next"]); _go(d, qid)
    assert _fm(d)["state"] == "implement"
    quest.main([qid, "next"])                                     # implement has no file check


def test_next_refuses_unconverged_verdict_until_confirmed(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _fresh(tmp_path, monkeypatch, "Fix", chore=True)
    quest.main([qid, "start"]); d = _at(qdir, qid); (d / "goal.md").write_text("# Goal\n"); quest.main([qid, "next"]); quest.main([qid, "accept"])
    (d / "plan.md").write_text("# Plan\n"); quest.main([qid, "next"]); capsys.readouterr()
    assert _fm(d)["state"] == "review plan"
    quest.main([qid, "next"])                                     # no record yet: nothing to confirm
    assert _fm(d)["state"] == "implement"
    quest.main([qid, "next"]); capsys.readouterr()
    (d / "implement-review.md").write_text("# Review record: implement\n\n## Pass 1\n\nVerdict: another pass\n")
    with pytest.raises(SystemExit) as e:
        quest.main([qid, "next"])
    err = capsys.readouterr().err
    assert e.value.code == 1 and "last verdict: another pass" in err and f"quest {qid} next --confirmed" in err
    assert "last pass: 0 blocking, 0 clarification, 0 fact" in err
    assert _fm(d)["state"] == "review implementation"
    quest.main([qid, "next", "--confirmed"])
    assert _fm(d)["state"] == "evaluate goal"
    (d / "result-review.md").write_text("# Review record: result\n\n## Pass 1\n\nVerdict: another pass\n"); capsys.readouterr()
    _tick_done_when(_at(qdir, qid)); quest.main([qid, "accept"])                                   # the creator's word is not gated on the verdict
    assert "last pass:" in capsys.readouterr().out
    assert _fm(_at(qdir, qid))["state"] == "completed"
    with pytest.raises(SystemExit) as e:
        quest.main([qid, "next", "--force"])
    assert e.value.code == 2


def test_next_writes_the_page_before_it_moves(tmp_path, monkeypatch):
    qdir, d, qid = _fresh(tmp_path, monkeypatch, "Fix", chore=True)
    quest.main([qid, "start"]); d = _at(qdir, qid); (d / "goal.md").write_text("# Goal\n"); quest.main([qid, "next"]); quest.main([qid, "accept"])
    (d / "plan.md").write_text("# Plan\n")
    for _ in range(4):
        quest.main([qid, "next"])
    assert _fm(d)["state"] == "evaluate goal"
    events = []
    real_write, real_move = quest.update_quest, quest.move_entry
    def writing(*a, **k):
        events.append("write")
        return real_write(*a, **k)
    def moving(*a, **k):
        events.append("move")
        return real_move(*a, **k)
    monkeypatch.setattr(quest, "update_quest", writing); monkeypatch.setattr(quest, "move_entry", moving)
    _tick_done_when(_at(qdir, qid)); quest.main([qid, "accept"])
    assert events == ["write", "move"]                           # the page is the truth and the directory follows it
    assert not d.exists()
    d = _at(qdir, qid)
    fm = _fm(d)
    assert d.parent == qdir / "completed" and fm["state"] == "completed" and fm["history"][-1]["state"] == "completed"


def test_abandon_requires_reason_and_keeps_files(tmp_path, monkeypatch):
    qdir, d, qid = _fresh(tmp_path, monkeypatch)
    with pytest.raises(SystemExit):
        quest.main([qid, "abandon", "   "])
    with pytest.raises(SystemExit):
        quest.main([qid, "abandon"])
    quest.main([qid, "abandon", "superseded by a better idea"])
    assert not d.exists()
    d = _at(qdir, qid)
    fm = _fm(d)
    assert fm["state"] == "abandoned" and fm["history"][-1]["note"] == "superseded by a better idea" and "resume" not in fm
    assert (d / "quest.md").is_file() and d.parent == qdir / "abandoned"
    assert qid not in (qdir / "README.md").read_text()
    with pytest.raises(SystemExit):
        quest.main([qid, "next"])
    with pytest.raises(SystemExit):
        quest.main([qid, "abandon", "again"])


def test_start_twice_fails(tmp_path, monkeypatch):
    qdir, d, qid = _fresh(tmp_path, monkeypatch)
    quest.main([qid, "start"])
    with pytest.raises(SystemExit):
        quest.main([qid, "start"])


def test_defer_returns_to_backlog_and_start_resumes(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _fresh(tmp_path, monkeypatch, "Park", chore=True)
    quest.main([qid, "start"]); d = _at(qdir, qid); (d / "goal.md").write_text("# Goal\n"); quest.main([qid, "next"]); quest.main([qid, "accept"])
    (d / "plan.md").write_text("# Plan\n"); quest.main([qid, "next"])
    assert _fm(d)["state"] == "review plan"
    capsys.readouterr()
    quest.main([qid, "defer"])
    assert f"{qid} is in the backlog, to resume at review plan. Start it with: quest {qid} start" in capsys.readouterr().out
    d = _at(qdir, qid)
    fm = _fm(d)
    assert d.parent == qdir / "backlog"
    assert fm["state"] == "backlog" and fm["resume"] == "review plan" and fm["history"][-1]["state"] == "backlog"
    assert "| chore | backlog, resume at review plan | Park |" in (qdir / "README.md").read_text()
    for argv in ([qid, "next"], [qid, "skip"], [qid, "defer"]):
        with pytest.raises(SystemExit):
            quest.main(argv)
    quest.main([qid, "start"])
    d = _at(qdir, qid)
    fm = _fm(d)
    assert d.parent == qdir / "active"
    assert fm["state"] == "review plan" and "resume" not in fm and fm["history"][-1]["state"] == "review plan"
    _make(qdir, "2609040000-zz", "Over", state="completed")
    with pytest.raises(SystemExit):                              # finished entries do not defer
        quest.main(["2609040000-zz", "defer"])


def test_say_lines():
    fm = {"id": "2609040000-aa", "kind": "quest", "state": "backlog", "history": [quest.entry(STAMP, "backlog")]}
    assert quest.say(fm) == "2609040000-aa is in the backlog as a quest. Start it with: quest 2609040000-aa start"
    assert quest.say({**fm, "resume": "review plan"}) == "2609040000-aa is in the backlog, to resume at review plan. Start it with: quest 2609040000-aa start"
    assert quest.say({**fm, "state": "completed"}) == "2609040000-aa is completed."
    assert quest.say({**fm, "state": "abandoned"}) == "2609040000-aa is abandoned."
    expected = {
        "draft goal": "Write goal.md, then run: quest 2609040000-aa next",
        "review goal": "Run the review-goal loop into goal-review.md, then ask the creator: move on to researching? On their word, run: quest 2609040000-aa accept",
        "research": "Write research.md, then run: quest 2609040000-aa next",
        "review research": "Run the review-research loop into research-review.md, then run: quest 2609040000-aa next",
        "design": "Write design.md, then run: quest 2609040000-aa next",
        "review design": "Run the review-design loop into design-review.md, then ask the creator: move on to planning? On their word, run: quest 2609040000-aa accept",
        "plan": "Write plan.md, then run: quest 2609040000-aa next",
        "review plan": "Run the review-plan loop into plan-review.md, then run: quest 2609040000-aa next",
        "implement": "Build in the order plan.md lists, then run: quest 2609040000-aa next",
        "review implementation": "Run the review-implement loop into implement-review.md, then run: quest 2609040000-aa next",
        "evaluate goal": "Tick each Done when item in quest.md with an indented Evidence: line under it, run the review-result loop into result-review.md, then ask the creator: is the goal met? On their word, run: quest 2609040000-aa accept",
    }
    for name, tail in expected.items():
        assert quest.say({**fm, "state": name}) == f"2609040000-aa is at {name}. {tail}", name
    chore = {**fm, "kind": "chore", "state": "review goal", "history": fm["history"] + [quest.entry(STAMP, n, skipped=True, note="chore") for n in OLD_CHORE_SKIPS]}
    assert "move on to planning? On their word" in quest.say(chore)


def test_unknown_command_and_verb_exit_2(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _fresh(tmp_path, monkeypatch)
    for argv in (["next", qid], ["draft", qid, "plan"], ["complete"], ["show", qid], ["start", qid]):
        with pytest.raises(SystemExit) as e:
            quest.main(argv)
        err = capsys.readouterr().err
        assert e.value.code == 2 and f"unknown command: {argv[0]}" in err and "quest ID next" in err, argv
    with pytest.raises(SystemExit) as e:
        quest.main([qid, "fly"])
    assert e.value.code == 2 and "unknown verb: fly" in capsys.readouterr().err
    with pytest.raises(SystemExit) as e:
        quest.main(["log", "extra"])
    assert e.value.code == 2
    quest.main(["--help"])
    out = capsys.readouterr().out
    assert "quest ID next [--confirmed]" in out and "States, in order: draft goal, review goal" in out and "evaluate goal" in out


def test_update_quest_none_deletes_the_key(tmp_path):
    d = _make(tmp_path / "docs" / "quests", "2609040000-aa", "Keys", resume="review plan", note=None)
    fm = quest.update_quest(d, {"resume": None, "missing": None, "state": "review plan"})
    assert "resume" not in fm and "missing" not in fm and fm["state"] == "review plan"
    assert "note" in fm                                          # a page value of None survives a merge


def test_init_is_idempotent_and_appends_paragraph(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    (tmp_path / "CLAUDE.md").write_text("# Me\n\nrules\n")
    quest.main(["init"])
    text = (tmp_path / "CLAUDE.md").read_text()
    assert text.startswith("# Me\n\nrules\n") and quest.CLAUDE_MD_MARK in text and "quest log" in text
    assert (tmp_path / "docs/quests/README.md").is_file()
    quest.main(["init"])
    assert (tmp_path / "CLAUDE.md").read_text().count(quest.CLAUDE_MD_MARK) == 1
    assert "nothing changed" in capsys.readouterr().out


def test_init_leaves_settings_alone_and_drops_stale_quest_rules(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    settings = tmp_path / ".claude" / "settings.json"
    settings.parent.mkdir()
    settings.write_text('{"enabledPlugins": {"questlog@dokidlc": true}, "permissions": {"allow": ["Bash(git status)"]}}')
    before = settings.read_bytes()
    quest.main(["init"])
    assert settings.read_bytes() == before and quest.ASK_RULES == ()
    assert "ask rule" not in capsys.readouterr().out
    quest.main(["init"])
    assert settings.read_bytes() == before and "already initialized; nothing changed" in capsys.readouterr().out
    # rules an older plugin wrote are stale; init drops them and keeps every other rule and key
    settings.write_text('{"permissions": {"ask": ["Bash(quest * start)", "Bash(quest next *)", "Bash(other *)"], "allow": ["Bash(git status)"]}}')
    quest.main(["init"])
    data = json.loads(settings.read_text())
    assert data["permissions"] == {"ask": ["Bash(other *)"], "allow": ["Bash(git status)"]}
    assert "2 stale ask rules dropped from .claude/settings.json" in capsys.readouterr().out
    # an unparsable file stops init before it touches anything
    fresh = tmp_path / "fresh"; (fresh / ".claude").mkdir(parents=True)
    (fresh / ".claude" / "settings.json").write_text("{")
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(fresh))
    with pytest.raises(SystemExit) as e:
        quest.main(["init"])
    assert e.value.code == 2 and ".claude/settings.json" in capsys.readouterr().err
    assert (fresh / ".claude" / "settings.json").read_text() == "{" and not (fresh / "docs").exists()
    # no settings file at all: init creates none
    bare = tmp_path / "bare"; bare.mkdir()
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(bare))
    quest.main(["init"])
    assert not (bare / ".claude" / "settings.json").exists() and (bare / "docs" / "quests" / "README.md").is_file()


def test_format_newer_refuses(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    quest.main(["init"])
    log = tmp_path / "docs/quests/README.md"
    log.write_text(log.read_text().replace(f"format {quest.FORMAT}", f"format {quest.FORMAT + 1}"))
    with pytest.raises(SystemExit) as e:
        quest.main(["log"])
    assert e.value.code == 2 and "newer questlog" in capsys.readouterr().err
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor"])
    assert e.value.code == 1 and f"format {quest.FORMAT + 1} is newer" in capsys.readouterr().out


def test_doctor_reports_and_fixes(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor"])
    assert e.value.code == 1 and "quest init" in capsys.readouterr().out
    quest.main(["init"]); quest.main(["new", "Thing"])
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor"])
    assert e.value.code == 1                      # not a git repo yet, so persistence fails
    assert "git repository" in capsys.readouterr().out
    _git_commit_all(tmp_path)
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor"])
    assert e.value.code == 0
    log = tmp_path / "docs/quests/README.md"
    log.write_text(log.read_text().replace("| [", "| x ["))
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor"])
    assert e.value.code == 1 and "matches the directories" in capsys.readouterr().out
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor", "--fix"])
    assert e.value.code == 0                      # a tracked file that is modified still counts as committed
    d = next(p for p in (tmp_path / "docs/quests/backlog").iterdir() if p.is_dir())
    good = (d / "quest.md").read_text()
    (d / "quest.md").write_text("---\nid: nope\n---\nbody\n")
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor"])
    assert e.value.code == 1 and "frontmatter invalid" in capsys.readouterr().out
    (d / "quest.md").write_text(good.replace("\nstate: backlog\n", "\nstate: plan\n"))
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor"])
    assert e.value.code == 1 and "state plan disagrees with its history (backlog)" in capsys.readouterr().out
    (d / "quest.md").write_text(good.replace("kind: idea", "kind: epic"))
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor"])
    assert e.value.code == 1 and "frontmatter invalid" in capsys.readouterr().out
    (d / "quest.md").write_text(good)
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor", "--brief"])
    assert e.value.code == 0 and "questlog: ok, 1 open" in capsys.readouterr().out


def test_doctor_brief(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    quest.main(["doctor", "--brief"])
    assert "no docs/quests/" in capsys.readouterr().out
    quest.main(["init"]); quest.main(["new", "Thing"]); capsys.readouterr()
    with pytest.raises(SystemExit):
        quest.main(["doctor", "--brief"])
    assert "git repository" in capsys.readouterr().out          # persistence problem named at session start
    _git_commit_all(tmp_path)
    with pytest.raises(SystemExit):
        quest.main(["doctor", "--brief"])
    assert "questlog: ok, 1 open" in capsys.readouterr().out


def test_iirc_hits_fail_open_and_parse(monkeypatch):
    monkeypatch.setattr(quest.shutil, "which", lambda name: None)
    assert quest.iirc_hits("anything") == []
    monkeypatch.setattr(quest.shutil, "which", lambda name: "/x/iirc" if name == "iirc" else None)
    class P: stdout = 'embedding failed: x\n[{"filename": "a.md", "summary": "A"}, {"filename": "b.md", "summary": "B"}]\n'
    monkeypatch.setattr(quest.subprocess, "run", lambda *a, **k: P())
    assert quest.iirc_hits("q") == ["`iirc read a.md` (A)", "`iirc read b.md` (B)"]


def test_next_prints_iirc_nudge_after_a_document_state(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _fresh(tmp_path, monkeypatch, "Fix", chore=True)
    quest.main([qid, "start"]); d = _at(qdir, qid); (d / "goal.md").write_text("# Goal\n"); quest.main([qid, "next"]); quest.main([qid, "accept"])
    (d / "plan.md").write_text("# Plan\n"); capsys.readouterr()
    monkeypatch.setattr(quest.shutil, "which", lambda name: "/x/iirc" if name == "iirc" else None)
    monkeypatch.setattr(quest, "iirc_hits", lambda q: [])
    quest.main([qid, "next"])
    out = capsys.readouterr().out
    assert "iirc: what did you learn while planning on your own?" in out and "`iirc write`" in out and f"--ref docs/quests/active/{d.name}/plan.md" in out
    quest.main([qid, "next"])
    assert "iirc:" not in capsys.readouterr().out            # implement gets no write prompt


def test_terminal_table_aligns():
    rows = [("2609041432-bb", "d", "quest", "research", "New active"), ("2609011000-aa", "d", "chore", "backlog", "Old")]
    out = quest.terminal_table(rows).splitlines()
    assert out[0].split() == ["Id", "Kind", "State", "Progress", "Title"]
    assert out[2].startswith("2609041432-bb  quest  research  New active")


def test_pipe_in_title_is_escaped_in_the_log(tmp_path):
    qdir = tmp_path / "docs" / "quests"
    _make(qdir, "2609041432-bb", "Fix a | b")
    line = quest.log_lines(quest.load_quests(qdir))[0]
    assert "Fix a \\| b |" in line and line.count("|") == 6


def test_symlinked_log_and_quest_are_refused(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    target = tmp_path / "victim.md"; target.write_text("precious\n")
    qdir = tmp_path / "docs" / "quests"; qdir.mkdir(parents=True)
    (qdir / "README.md").symlink_to(target)
    quest.main(["log"]); capsys.readouterr()          # reading never follows the link into a write
    assert target.read_text() == "precious\n"
    with pytest.raises(SystemExit):                    # writing refuses it
        quest.main(["new", "Anything"])
    assert target.read_text() == "precious\n"
    (qdir / "README.md").unlink()
    (qdir / "README.md").write_text("Not our file\n")
    quest.main(["log"])                                   # unrecognised file: left alone
    assert (qdir / "README.md").read_text() == "Not our file\n"
    real = _make(qdir, "2609041432-bb", "Real"); link = qdir / "backlog" / "2609041433-cc-link"; link.symlink_to(real)
    assert [fm["id"] for _, fm in quest.load_quests(qdir)] == ["2609041432-bb"]


def test_symlinked_settings_and_claude_md_are_refused(tmp_path, monkeypatch, capsys):
    # a cloned repository can carry a symlink at .claude, .claude/settings.json, or CLAUDE.md; init refuses each before writing anything
    outside = tmp_path / "outside"; outside.mkdir()
    victim = outside / "settings.json"; victim.write_text('{"theirs": true}')
    for name, link, target in (("settings.json", ".claude/settings.json", victim), (".claude", ".claude", outside), ("CLAUDE.md", "CLAUDE.md", outside / "CLAUDE.md")):
        repo = tmp_path / f"repo-{name}"
        (repo / ".claude").mkdir(parents=True) if link != ".claude" else repo.mkdir()
        (repo / link).symlink_to(target)
        monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(repo))
        with pytest.raises(SystemExit) as e:
            quest.main(["init"])
        assert e.value.code == 1 and "symlink" in capsys.readouterr().err, name
        assert not (repo / "docs").exists(), name
    assert victim.read_text() == '{"theirs": true}' and not (outside / "CLAUDE.md").exists() and sorted(p.name for p in outside.iterdir()) == ["settings.json"]


def test_multiline_title_is_one_log_line(tmp_path):
    qdir = tmp_path / "docs" / "quests"
    _make(qdir, "2609041432-bb", "First line\nsecond line")
    assert "\n" not in quest.log_lines(quest.load_quests(qdir))[0]


def _finished(at, state="completed"):
    return [quest.entry(STAMP, "backlog"), quest.entry(at, state)]


def test_history_lists_finished_newest_first_bounded(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    qdir = tmp_path / "docs" / "quests"
    _make(qdir, "2609011000-aa", "Open")
    _make(qdir, "2609011001-bb", "Active", state="design")
    # ids say cc is older than dd, but cc finished later; the finish time wins
    _make(qdir, "2609011002-cc", "Later finish", state="completed", history=_finished("2026-09-05T03:03:00Z"))
    _make(qdir, "2609011003-dd", "Earlier finish", kind="chore", state="completed", history=_finished("2026-09-05T03:00:00Z"))
    _make(qdir, "2609011004-ee", "Dropped", state="abandoned", history=_finished("2026-09-05T04:00:00Z", "abandoned"))
    rows = quest.history_rows(quest.load_quests(qdir))
    assert [r[0] for r in rows] == ["2609011002-cc", "2609011003-dd"]
    assert rows[0][4] == "2026-09-05" and rows[0][2] == "quest" and rows[1][2] == "chore"
    assert [r[0] for r in quest.history_rows(quest.load_quests(qdir), include_abandoned=True)] == ["2609011004-ee", "2609011002-cc", "2609011003-dd"]
    assert [r[0] for r in quest.history_rows(quest.load_quests(qdir), limit=1)] == ["2609011002-cc"]
    quest.main(["init"]); capsys.readouterr()
    quest.main(["history", "--limit", "1"])
    out = capsys.readouterr().out.splitlines()
    assert out[0].split() == ["Id", "Kind", "State", "Finished", "Title"]
    assert len(out) == 3 and out[2].split() == ["2609011002-cc", "quest", "completed", "2026-09-05", "Later", "finish"]
    quest.main(["history", "--all"])
    assert "Dropped" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        quest.main(["history", "--limit", "0"])
    assert "at least 1" in capsys.readouterr().err


def test_history_empty_and_log_unchanged(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    quest.main(["init"]); quest.main(["new", "Thing"]); capsys.readouterr()
    before = (tmp_path / "docs/quests/README.md").read_text()
    quest.main(["history"])
    assert capsys.readouterr().out.strip() == "Nothing completed."
    assert (tmp_path / "docs/quests/README.md").read_text() == before   # read only


def test_next_line_passes_over_skipped_research():
    fm = {"id": "2609040000-aa", "state": "review goal", "history": [quest.entry(STAMP, "research", skipped=True), quest.entry(STAMP, "review research", skipped=True)]}
    assert quest.successor(fm, "review goal") == "design"
    assert "move on to designing? On their word" in quest.say(fm)


def test_next_prints_state_line(tmp_path, capsys, monkeypatch):
    qdir, d, qid = _fresh(tmp_path, monkeypatch, "Fix", chore=True)
    quest.main([qid, "start"]); d = _at(qdir, qid); (d / "goal.md").write_text("# Goal\n"); capsys.readouterr()
    quest.main([qid, "next"])
    assert f"{qid} is at review goal. Run the review-goal loop into goal-review.md, then ask the creator: move on to planning? On their word, run: quest {qid} accept" in capsys.readouterr().out
    quest.main([qid, "accept"]); (d / "plan.md").write_text("# Plan\n"); quest.main([qid, "next"]); capsys.readouterr()
    quest.main([qid, "next"])
    assert "is at implement. Build in the order plan.md lists" in capsys.readouterr().out
    quest.main([qid, "next"]); quest.main([qid, "next"]); capsys.readouterr()
    _tick_done_when(_at(qdir, qid)); quest.main([qid, "accept"])
    assert f"{qid} is completed." in capsys.readouterr().out


def test_parse_page_normalizes_unquoted_stamps():
    """A hand-edited page may leave a stamp unquoted; YAML then yields a datetime or date. Every consumer must see the quoted form."""
    def page(line):
        return quest.parse_page(f"---\nid: x\n{line}\n---\nbody\n")[0]
    assert page("at: '2026-09-05T01:00:00Z'")["at"] == "2026-09-05T01:00:00Z"
    assert page("at: 2026-09-05T23:00:00Z")["at"] == "2026-09-05T23:00:00Z"
    assert page("at: 2026-09-06T01:00:00+02:00")["at"] == "2026-09-05T23:00:00Z"
    assert page("at: 2026-09-05T12:00:00")["at"] == "2026-09-05T12:00:00Z"
    assert page("at: 2026-09-04")["at"] == "2026-09-04T00:00:00Z"
    nested = page("history:\n- state: backlog\n  at: 2026-09-05T23:00:00Z")["history"]
    assert nested == [{"state": "backlog", "at": "2026-09-05T23:00:00Z"}]          # a nested unquoted stamp loads as a string too


def test_doctor_compares_the_marked_paragraph_with_the_template(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    (tmp_path / "CLAUDE.md").write_text("# Me\n\nrules\n")
    quest.main(["init"]); _git_commit_all(tmp_path); capsys.readouterr()
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor"])
    assert e.value.code == 0 and "FAIL" not in capsys.readouterr().out        # freshly written: matches
    text = (tmp_path / "CLAUDE.md").read_text()
    (tmp_path / "CLAUDE.md").write_text(text + "\n## After\n\nunrelated, must not count\n")
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor"])
    assert e.value.code == 0                                                   # the section ends at the next heading
    (tmp_path / "CLAUDE.md").write_text(text.replace("creator verb", "quest close"))
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor"])
    out = capsys.readouterr().out
    assert e.value.code == 1 and "FAIL CLAUDE.md quests paragraph matches" in out and "quest init` writes" in out
    assert quest.marked_section("no mark here\n") is None


def test_doctor_reports_stale_ask_rules(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    quest.main(["init"]); _git_commit_all(tmp_path); capsys.readouterr()
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor"])
    assert e.value.code == 0 and "ok   settings.json carries no quest ask rules" in capsys.readouterr().out
    settings = tmp_path / ".claude" / "settings.json"
    settings.write_text(json.dumps({"permissions": {"ask": ["Bash(quest * accept)", "Bash(other *)"]}}))
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor"])
    assert e.value.code == 1 and "FAIL settings.json carries no quest ask rules; stale: Bash(quest * accept)  (quest doctor --fix)" in capsys.readouterr().out
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor", "--fix"])
    assert e.value.code == 0 and json.loads(settings.read_text())["permissions"]["ask"] == ["Bash(other *)"]
    assert f"<!-- questlog format {quest.FORMAT}" in (tmp_path / "docs/quests/README.md").read_text()


def test_settings_shapes_are_refused_without_a_traceback(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    quest.main(["init"]); _git_commit_all(tmp_path); capsys.readouterr()
    settings = tmp_path / ".claude" / "settings.json"
    page = tmp_path / "CLAUDE.md"; page_text = page.read_text()
    for content, problem in (("{", "is not valid JSON"), ("null", "is not a JSON object"), ("[]", "is not a JSON object"),
                             ('{"permissions": null}', "permissions is not an object"), ('{"permissions": []}', "permissions is not an object"),
                             ('{"permissions": {"ask": null}}', "permissions.ask is not a list"), ('{"permissions": {"ask": "Bash(quest next *)"}}', "permissions.ask is not a list")):
        settings.write_text(content)
        with pytest.raises(SystemExit) as e:
            quest.main(["doctor", "--brief"])                 # runs at every session start; must never traceback
        out = capsys.readouterr().out
        assert e.value.code == 0 and problem in out and "fix it by hand" in out, content
        with pytest.raises(SystemExit) as e:
            quest.main(["doctor"])
        assert e.value.code == 1 and f"FAIL .claude/settings.json {problem}  (fix it by hand)" in capsys.readouterr().out, content
        with pytest.raises(SystemExit) as e:
            quest.main(["init"])
        assert e.value.code == 2 and problem in capsys.readouterr().err, content
        assert settings.read_text() == content and page.read_text() == page_text
    # .claude as a regular file, and settings.json as a directory
    settings.unlink(); settings.mkdir()
    with pytest.raises(SystemExit) as e:
        quest.main(["init"])
    assert e.value.code == 2 and "not a file" in capsys.readouterr().err
    settings.rmdir(); settings.parent.rmdir(); settings.parent.write_text("x")
    with pytest.raises(SystemExit) as e:
        quest.main(["init"])
    assert e.value.code == 2 and ".claude is not a directory" in capsys.readouterr().err


def test_init_refuses_settings_before_migrating(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    qdir = tmp_path / "docs" / "quests"
    d = _format_9(qdir)["early"]
    (tmp_path / ".claude").mkdir(); (tmp_path / ".claude" / "settings.json").write_text("{")
    page = (d / "quest.md").read_text()
    with pytest.raises(SystemExit) as e:
        quest.main(["init"])
    assert e.value.code == 2
    assert (d / "quest.md").read_text() == page and "format 9," in (qdir / "README.md").read_text()   # nothing written, nothing converted


def test_symlinked_settings_is_a_row_with_no_repair(tmp_path, monkeypatch, capsys):
    # doctor loads through the link, but the repair refuses it; the row must say so instead of advertising --fix
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    quest.main(["init"]); _git_commit_all(tmp_path); capsys.readouterr()
    settings = tmp_path / ".claude" / "settings.json"
    real = tmp_path / "real.json"; real.write_text('{"permissions": {"ask": ["Bash(quest * next)"]}}')
    settings.unlink(); settings.symlink_to(real)
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor", "--fix"])
    out = capsys.readouterr().out
    assert e.value.code == 1 and "; the file is a symlink  (fix them by hand)" in out
    assert real.read_text() == '{"permissions": {"ask": ["Bash(quest * next)"]}}'


def test_unreadable_files_are_rows_not_tracebacks(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    quest.main(["init"]); _git_commit_all(tmp_path); capsys.readouterr()
    log = tmp_path / "docs" / "quests" / "README.md"; page = tmp_path / "CLAUDE.md"; settings = tmp_path / ".claude" / "settings.json"
    good_log, good_page = log.read_bytes(), page.read_bytes()
    log.write_bytes(b"# Quest log\n\xff\n"); page.write_bytes(b"caf\xe9\n"); settings.chmod(0)
    try:
        with pytest.raises(SystemExit) as e:
            quest.main(["doctor", "--brief"])
        out = capsys.readouterr().out
        assert e.value.code == 0 and "README.md is not a quest log" in out and "CLAUDE.md is not UTF-8" in out and "settings.json cannot be read" in out
    finally:
        settings.chmod(0o644)
    log.write_bytes(good_log); page.write_bytes(good_page)
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor", "--brief"])
    assert e.value.code == 0 and "questlog: ok" in capsys.readouterr().out


def test_doctor_fix_runs_every_repair_and_leaves_a_foreign_or_newer_log_alone(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    qdir = tmp_path / "docs" / "quests"
    d = _make(qdir, "2609011001-cc", "Done one", kind="chore", state="completed")
    page = (d / "quest.md").read_text()
    # a foreign README: the tracker repair refuses, the settings repair still runs, the page is not touched
    (qdir / "README.md").write_text("hello\n")
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor", "--fix"])
    out = capsys.readouterr().out
    assert e.value.code == 1 and "FAIL docs/quests/README.md is not a quest log, or cannot be read  (fix it by hand)" in out
    assert (qdir / "README.md").read_text() == "hello\n" and (d / "quest.md").read_text() == page
    settings = tmp_path / ".claude" / "settings.json"
    assert not settings.exists() or "Bash(quest" not in settings.read_text()
    # a newer plugin's log: never downgraded
    _log_header(qdir, quest.FORMAT + 1)
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor", "--fix"])
    assert e.value.code == 1 and f"format {quest.FORMAT + 1}," in (qdir / "README.md").read_text() and (d / "quest.md").read_text() == page
    # a missing log is written by --fix
    (qdir / "README.md").unlink()
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor", "--fix"])
    assert f"<!-- questlog format {quest.FORMAT}" in (qdir / "README.md").read_text() and (d / "quest.md").read_text() == page


def test_linked_tracker_is_refused_before_any_migration(tmp_path, monkeypatch, capsys):
    # a clone can link docs/quests, or docs, outside the project; no verb may write pages there, read verbs included
    outside = tmp_path / "outside"; oq = outside / "docs" / "quests"
    d = _format_9(oq)["early"]
    page = (d / "quest.md").read_text()
    for link, target in (("docs/quests", oq), ("docs", outside / "docs")):
        repo = tmp_path / link.replace("/", "-"); (repo / "docs").mkdir(parents=True) if link != "docs" else repo.mkdir()
        (repo / link).symlink_to(target)
        monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(repo))
        for verb in (["log"], ["2609010003-cc"], ["init"]):
            with pytest.raises(SystemExit) as e:
                quest.main(verb)
            assert e.value.code != 0 and "symlink" in capsys.readouterr().err, (link, verb)
        for verb in (["doctor"], ["doctor", "--fix"], ["doctor", "--brief"]):     # doctor names the link as its one row; --fix runs nothing
            with pytest.raises(SystemExit) as e:
                quest.main(verb)
            assert f"{link} is a symlink" in capsys.readouterr().out, (link, verb)
            assert (d / "quest.md").read_text() == page and "format 9," in (oq / "README.md").read_text(), (link, verb)
    # a linked docs with no tracker behind it: new must not create one there
    empty = tmp_path / "empty"; empty.mkdir()
    repo = tmp_path / "repo-new"; repo.mkdir(); (repo / "docs").symlink_to(empty)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(repo))
    with pytest.raises(SystemExit) as e:
        quest.main(["new", "Hello"])
    assert e.value.code == 1 and "symlink" in capsys.readouterr().err and list(empty.iterdir()) == []
    for verb in (["doctor"], ["doctor", "--fix"], ["doctor", "--brief"]):
        with pytest.raises(SystemExit):
            quest.main(verb)
        assert "docs is a symlink" in capsys.readouterr().out, verb
    assert list(empty.iterdir()) == []


def test_init_refuses_a_claude_md_link_to_a_managed_or_non_file_target(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    (tmp_path / ".claude").mkdir(); (tmp_path / ".claude" / "settings.json").write_text("{}")
    (tmp_path / ".git").mkdir(); (tmp_path / ".git" / "config").write_text("[core]\n")
    (tmp_path / "docs" / "quests" / "x").mkdir(parents=True); (tmp_path / "docs" / "quests" / "x" / "quest.md").write_text("---\nid: x\n---\n")
    for target in (".claude/settings.json", ".claude", "missing.md", ".git/config", "docs/quests/x/quest.md", "Docs/quests/x/quest.md"):
        (tmp_path / "CLAUDE.md").symlink_to(target)
        with pytest.raises(SystemExit) as e:
            quest.main(["init"])
        assert e.value.code == 1 and "CLAUDE.md" in capsys.readouterr().err, target
        assert not (tmp_path / "docs" / "quests" / "README.md").exists() and (tmp_path / ".claude" / "settings.json").read_text() == "{}", target
        assert (tmp_path / "docs" / "quests" / "x" / "quest.md").read_text() == "---\nid: x\n---\n", target
        (tmp_path / "CLAUDE.md").unlink()


def test_init_accepts_claude_md_linked_inside_the_repo(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    (tmp_path / "AGENTS.md").write_text("# Me\n"); (tmp_path / "CLAUDE.md").symlink_to("AGENTS.md")
    quest.main(["init"]); _git_commit_all(tmp_path)
    assert quest.CLAUDE_MD_MARK in (tmp_path / "AGENTS.md").read_text()
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor"])
    assert e.value.code == 0


def test_init_keeps_settings_indent_and_final_newline(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    settings = tmp_path / ".claude" / "settings.json"; settings.parent.mkdir()
    settings.write_text('{\n    "enabledPlugins": {\n        "x@y": true\n    },\n    "permissions": {\n        "ask": [\n            "Bash(quest * next)"\n        ]\n    }\n}')
    quest.main(["init"])
    text = settings.read_text()
    assert text.startswith('{\n    "enabledPlugins": {\n        "x@y": true\n    },\n    "permissions"') and not text.endswith("\n")
    assert json.loads(text)["permissions"] == {"ask": []}


def test_init_keeps_non_ascii_settings(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    settings = tmp_path / ".claude" / "settings.json"; settings.parent.mkdir()
    settings.write_text('{\n    "hooks": {"command": "echo ✓ café"}\n}\n', encoding="utf-8")
    quest.main(["init"])
    text = settings.read_text(encoding="utf-8")
    assert "echo ✓ café" in text and "\\u" not in text and json.loads(text)["hooks"] == {"command": "echo ✓ café"}


REFERENCES = ROOT / "skills" / "quest" / "references"


def test_reference_files_exist_for_every_stage():
    for reference in {s.reference for s in quest.ALL_STATES}:
        text = (REFERENCES / reference).read_text()
        assert text.strip(), reference
        assert "\n## Review\n" in text, f"{reference} has no Review section"


def test_brief_reference_names_the_reviewer_and_its_own_record():
    text = (REFERENCES / quest.BRIEF).read_text()
    review = text[text.index("\n## Review\n"):]
    for word in ("review-loop.md", "questlog:review-goal", quest.BRIEF_RECORD, "- [ ]"):
        assert word in text if word == "- [ ]" else word in review, word


def test_references_open_with_their_job():
    """The paragraph before "What the stage produces" states the job, names the stage that owns the rest, and says what the stage reads and what ends it."""
    for reference in {s.reference for s in quest.ALL_STATES} | {quest.BRIEF}:
        text = (REFERENCES / reference).read_text()
        head = text[: text.index("\n## What the stage produces")]
        job = head.strip().split("\n\n")[-1]
        assert "belongs to" in job and "reads" in job and "ends when" in job, f"{reference} opens without its job: {job[:60]!r}"
    for reference in ("goal.md", "research.md", "design.md", "plan.md"):
        text = (REFERENCES / reference).read_text()
        review = text[text.index("\n## Review\n"):]
        assert "belongs to" in review, f"{reference} rubric has no boundary row"


def test_references_use_the_plain_names():
    """The readiness table and two section titles carry the names the creator chose on 2026-10-03; the old ones appear nowhere an agent reads."""
    for path in list(REFERENCES.glob("*.md")) + list((ROOT / "agents").glob("*.md")) + [ROOT / "skills" / "quest" / "SKILL.md"]:
        text = path.read_text()
        for old in ("Coverage", "Success looks like", "Where the work left", "| Clear |", "Partial |", "Missing |"):
            assert old not in text, f"{path.name} still says {old!r}"
        assert not re.search(r"\bDeviations\b(?! from plan)", text), f"{path.name} says Deviations without 'from plan'"
    goal = (REFERENCES / "goal.md").read_text(); brief = (REFERENCES / quest.BRIEF).read_text()
    assert goal.count("?") >= 8 and "## Ready to start when" in goal and "## Ready to start when" in brief
    assert "Are the steps clear?" in brief and "constraints research must respect" not in brief


def test_references_carry_the_release_section():
    """brief.md and plan.md show the Release section and fail a step that publishes; implement.md fails a commit that does a Release item."""
    for reference in (quest.BRIEF, "plan.md"):
        text = (REFERENCES / reference).read_text()
        review = text[text.index("\n## Review\n"):]
        assert "## Release" in text and "Release" in review, reference
    implement = (REFERENCES / "implement.md").read_text()
    assert "Release" in implement[implement.index("\n## Review\n"):]


def test_manifest_counts_the_states():
    words = {11: "eleven", 12: "twelve", 13: "thirteen"}
    description = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())["description"]
    assert f"{words[len(quest.STATES)]} states from {quest.STATES[0].name} to {quest.STATES[-1].name}" in description


def test_review_sections_state_the_stop_rule():
    """The loop, the tiers, and the caps live once, in review-loop.md; each stage's Review section points at it and keeps its own names."""
    loop = (REFERENCES / "review-loop.md").read_text().lower()
    for word in ("blocking", "clarification", "fact", "polish", "converged", "three", "fixes", "scope:", "diff from"):
        assert word in loop, f"review-loop.md lacks {word}"
    for s in quest.ALL_STATES:
        if not s.reviewer:
            continue
        text = (REFERENCES / s.reference).read_text()
        review = text[text.index("\n## Review\n"):]
        words = (f"questlog:{s.reviewer}", s.record) + (() if quest.is_idea_state(s.name) else ("review-loop.md",))   # the cold read runs no loop
        for word in words:
            assert word in review, f"{s.reference} Review section lacks {word}"
        assert "three passes" not in review.lower(), f"{s.reference} restates the cap"


def test_agents_exist_with_required_frontmatter():
    """`claude plugin validate` warns and exits 0 on a malformed agent file, so this parse is the syntax check."""
    import yaml
    names = [s.reviewer for s in quest.ALL_STATES if s.reviewer] + ["fact-finder"]
    assert "review-result" in names and "review-idea" in names and "review-review" not in names and len(names) == 8
    assert quest.BY_NAME["evaluate goal"].record == "result-review.md" and quest.BY_NAME["review goal"].record == "goal-review.md"
    for name in names:
        text = (ROOT / "agents" / f"{name}.md").read_text()
        assert text.startswith("---\n"), name
        fm = yaml.safe_load(text[4:text.index("\n---\n", 4)])
        assert fm["name"] == name and fm["description"] and fm["model"], name
        for banned in ("hooks", "mcpServers", "permissionMode"):
            assert banned not in fm, f"{name}: plugin agents ignore {banned}"
        if name != "fact-finder":
            assert quest.WRITING_SKILL in fm["skills"], f"{name}: every reviewer preloads the writing skill"
        if name not in ("fact-finder", "review-idea"):                           # the cold read has no tiers and no diff pass
            assert "Fact" in text and "diff from" in text and "review-loop.md" in text, f"{name}: the diff pass and the Fact tier"


def test_guidance_dir_is_not_a_quest(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _fresh(tmp_path, monkeypatch)
    (qdir / "guidance").mkdir(); (qdir / "guidance" / "design.md").write_text("# rules\n")
    _git_commit_all(tmp_path); capsys.readouterr()
    quest.main(["log"])
    assert "guidance" not in capsys.readouterr().out
    with pytest.raises(SystemExit):          # the fixture has no CLAUDE.md paragraph, so doctor fails on that row alone
        quest.main(["doctor"])
    out = capsys.readouterr().out
    assert "guidance/ has no quest.md" not in out and "ok   guidance/ holds only STAGE.md files" in out
    (qdir / "guidance" / "notes.txt").write_text("stray\n")
    with pytest.raises(SystemExit):
        quest.main(["doctor"])
    assert "FAIL guidance/ holds only STAGE.md files; stray: notes.txt" in capsys.readouterr().out


# --- state directories and format 6 to 7 -----------------------------------------


def _log_header(qdir, fmt):
    (qdir / "README.md").write_text(f"# Quest log\n\n<!-- questlog format {fmt}, written by questlog old on 2026-09-04 -->\n")


def test_verbs_move_the_directory(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _fresh(tmp_path, monkeypatch, "Move", chore=True)
    assert d.parent == qdir / "backlog"
    quest.main([qid, "start"])
    assert not d.exists() and _at(qdir, qid).parent == qdir / "active"
    quest.main([qid, "defer"])
    assert _at(qdir, qid).parent == qdir / "backlog" and not (qdir / "active" / d.name).exists()
    quest.main([qid, "start"]); d = _at(qdir, qid)
    assert d.parent == qdir / "active"
    (d / "goal.md").write_text("# Goal\n"); quest.main([qid, "next"]); quest.main([qid, "accept"])
    (d / "plan.md").write_text("# Plan\n")
    _go(d, qid, 4)
    assert _at(qdir, qid) == d                                   # a state change inside active/ moves nothing
    _tick_done_when(_at(qdir, qid)); quest.main([qid, "accept"])
    assert not d.exists() and _at(qdir, qid).parent == qdir / "completed"
    assert f"| [{qid}]" not in (qdir / "README.md").read_text()
    # a finished entry cannot be abandoned, so a second chore carries that leg
    quest.main(["new", "Drop", "--chore"]); other = quest.load_quests(qdir)[0][1]["id"] if quest.load_quests(qdir)[0][1]["id"] != qid else quest.load_quests(qdir)[1][1]["id"]
    quest.main([other, "start"]); capsys.readouterr()
    quest.main([other, "abandon", "not worth it"])
    assert f"Files stay in abandoned/{_at(qdir, other).name}/." in capsys.readouterr().out
    assert _at(qdir, other).parent == qdir / "abandoned" and not (qdir / "active" / _at(qdir, other).name).exists()
    assert sorted(p.name for p in qdir.iterdir()) == ["README.md", "abandoned", "active", "backlog", "completed"]


def test_root_entry_refused_until_doctor_fix(tmp_path, monkeypatch, capsys):
    """An entry dropped at the root of docs/quests/ under the current log: every verb refuses, and doctor --fix moves it to its bucket."""
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    qdir = tmp_path / "docs" / "quests"
    quest.main(["init"])
    c = _make(qdir, "2609011002-cc", "Late", state="backlog", bucket="")
    for argv in (["log"], ["2609011002-cc"], ["new", "x"]):
        with pytest.raises(SystemExit) as e:
            quest.main(argv)
        assert e.value.code == 2 and "1 entry sits at the root of docs/quests; run: quest doctor --fix" in capsys.readouterr().err, argv
    with pytest.raises(SystemExit):
        quest.main(["doctor"])
    out = capsys.readouterr().out
    assert f"FAIL 1 entry sits at the root of docs/quests under a format {quest.FORMAT} log  (quest doctor --fix)" in out
    assert "     2609011002-cc -> backlog/\n" in out and c.is_dir()                    # the report moved nothing
    with pytest.raises(SystemExit):
        quest.main(["doctor", "--fix"])
    assert not c.exists() and (qdir / "backlog" / c.name / "quest.md").is_file()
    # no header, an entry at the root: the same repair
    (qdir / "README.md").unlink()
    _make(qdir, "2609011003-dd", "Fresh", state="backlog", bucket="")
    with pytest.raises(SystemExit) as e:
        quest.main(["log"])
    assert e.value.code == 2 and "at the root" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        quest.main(["doctor", "--fix"])
    assert (qdir / "backlog" / "2609011003-dd-fresh" / "quest.md").is_file() and f"format {quest.FORMAT}" in (qdir / "README.md").read_text()


def test_format_below_6_points_at_tag(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    qdir = tmp_path / "docs" / "quests"
    old = qdir / "2609011000-aa-old"; old.mkdir(parents=True)
    page = "---\nid: 2609011000-aa\ntitle: Old\nkind: chore\nstate: backlog\ncreated: '2026-09-04T00:00:00Z'\n---\n## Goal\n\ng\n"
    (old / "quest.md").write_text(page)
    for header in (5, 3, None):
        if header is None:
            (qdir / "README.md").unlink()
        else:
            _log_header(qdir, header)
        with pytest.raises(SystemExit) as e:
            quest.main(["log"])
        err = capsys.readouterr().err
        assert e.value.code == 2 and "migrate with questlog format-6 first" in err, header
        assert (f"format {header}" if header else "format below 6") in err, header
        with pytest.raises(SystemExit):
            quest.main(["doctor", "--fix"])
        assert "FAIL 1 quest.md file predates format 6  (migrate with questlog format-6 first)" in capsys.readouterr().out, header
        assert (old / "quest.md").read_text() == page and old.parent == qdir, header   # never rewritten, never moved
    # the older marks are format cases too
    for marks in ("state: done\n", "plan_closed: x\n", "implement_drafted: x\n"):
        (old / "quest.md").write_text(page.replace("state: backlog\n", marks if "state" in marks else "state: backlog\n" + marks))
        with pytest.raises(SystemExit) as e:
            quest.main(["log"])
        assert e.value.code == 2 and "format-6" in capsys.readouterr().err, marks
    # a header below 6 with no pages at all is still refused by the header
    (old / "quest.md").unlink(); old.rmdir()
    _log_header(qdir, 4)
    with pytest.raises(SystemExit) as e:
        quest.main(["log"])
    assert e.value.code == 2 and "this tracker is format 4" in capsys.readouterr().err


def test_doctor_places_a_half_moved_entry(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    quest.main(["init"])
    qdir = tmp_path / "docs" / "quests"
    (tmp_path / "CLAUDE.md").write_text(quest.CLAUDE_MD_PARAGRAPH.lstrip("\n"))
    _git_commit_all(tmp_path)
    # the page says completed but the directory never moved: the verbs still find it, the doctor names it, --fix moves it
    half = _make(qdir, "2609011000-aa", "Half", state="completed", bucket="active")
    quest.main(["log"]); capsys.readouterr()
    quest.main(["2609011000-aa"])
    assert "2609011000-aa is completed." in capsys.readouterr().out
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor"])
    out = capsys.readouterr().out
    assert e.value.code == 1
    assert "FAIL every entry sits under the directory named for its state; misplaced: 2609011000-aa (active/ -> completed/)  (quest doctor --fix)" in out
    assert "ok   1 quest.md files valid" in out
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor", "--fix"])
    assert e.value.code == 0
    assert not half.exists() and (qdir / "completed" / half.name / "quest.md").is_file()
    # the same name already in the destination: --fix refuses and leaves both
    again = _make(qdir, "2609011000-aa", "Half", state="completed", bucket="active")
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor", "--fix"])
    out = capsys.readouterr()
    assert e.value.code == 1 and "misplaced: 2609011000-aa" in out.out and "refusing to move" in out.err and "completed/2609011000-aa-half exists" in out.err
    assert again.is_dir() and (qdir / "completed" / half.name).is_dir()
    again.joinpath("quest.md").unlink(); again.rmdir()
    # a page with a state the machine does not know has no bucket: the frontmatter row names it, the placement row does not
    odd = _make(qdir, "2609011001-bb", "Odd", state="paused", bucket="active")
    with pytest.raises(SystemExit):
        quest.main(["doctor"])
    out = capsys.readouterr().out
    assert f"FAIL active/{odd.name}/quest.md frontmatter invalid" in out and "ok   every entry sits under the directory named for its state" in out
    quest.main(["log"])                                           # the verbs work around it
    # the same page at the root is not a format case either
    odd.rename(qdir / odd.name)
    quest.main(["log"]); capsys.readouterr()
    with pytest.raises(SystemExit):
        quest.main(["doctor"])
    out = capsys.readouterr().out
    assert f"ok   quest log format {quest.FORMAT}" in out and f"FAIL {odd.name}/quest.md frontmatter invalid" in out


def test_bucket_dirs_are_not_entries(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _fresh(tmp_path, monkeypatch)
    for name in quest.BUCKETS:
        (qdir / name).mkdir(exist_ok=True)
    (qdir / "stray").mkdir(); (qdir / "active" / "2609019999-zz-stray").mkdir()
    (tmp_path / "CLAUDE.md").write_text(quest.CLAUDE_MD_PARAGRAPH.lstrip("\n"))
    _git_commit_all(tmp_path); capsys.readouterr()
    quest.main(["log"])
    out = capsys.readouterr().out
    assert qid in out and "stray" not in out
    with pytest.raises(SystemExit):
        quest.main(["doctor"])
    out = capsys.readouterr().out
    assert "FAIL stray/ has no quest.md" in out and "FAIL active/2609019999-zz-stray/ has no quest.md" in out
    assert "active/ has no quest.md" not in out and "backlog/ has no quest.md" not in out and "abandoned/ has no quest.md" not in out
    assert "ok   every entry sits under the directory named for its state" in out
    _make(qdir, "2609011000-aa", "Done", state="completed")
    _make(qdir, "2609011001-bb", "Dropped", state="abandoned")
    assert quest.existing_ids(qdir) == {qid, "2609011000-aa", "2609011001-bb", "2609019999-zz"}   # a directory name is taken, page or not


def test_stale_ask_rules_are_dropped(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    settings = tmp_path / ".claude" / "settings.json"; settings.parent.mkdir()
    settings.write_text('{"permissions": {"allow": ["Bash(git status)"], "ask": ["Bash(quest next *)", "Bash(quest start *)", "Bash(other *)", "Bash(quest new *)"]}}')
    quest.main(["init"]); _git_commit_all(tmp_path); capsys.readouterr()
    data = json.loads(settings.read_text())
    assert data["permissions"] == {"allow": ["Bash(git status)"], "ask": ["Bash(other *)"]}
    # a quest rule that appears later is stale too, and --fix drops it
    data["permissions"]["ask"].append("Bash(quest skip *)")
    settings.write_text(json.dumps(data))
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor"])
    assert e.value.code == 1 and "FAIL settings.json carries no quest ask rules; stale: Bash(quest skip *)  (quest doctor --fix)" in capsys.readouterr().out
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor", "--fix"])
    assert e.value.code == 0 and "Bash(quest skip *)" not in settings.read_text()


RECORD = """# Review record: plan

## Pass 1, 2026-09-19

Reviewer: questlog:review-plan
Scope: full, new run
Document: plan.md at aaaaaaa

Blocking
- step 1: wrong. Fixed.
- step 2: wrong. Fixed.
Clarification
- none
Fact
- was 3, is 4. Fixed.
Polish
- fixed on sight
Verdict: another pass
Fixes
- step 1. Also at: none. Check: true

## Pass 2, 2026-09-19

Reviewer: questlog:review-plan
Scope: diff from aaaaaaa
Document: plan.md at bbbbbbb

Blocking
- step 3: still wrong. Fixed.
Clarification
- step 4: which? Open.
- step 5: how? Fixed.
Fact
- none
Polish
- one line wrapped. Fixed.
Verdict: another pass
"""


def test_last_pass_line_names_answered_and_open_clarifications(tmp_path):
    review = quest.BY_NAME["review goal"]
    (tmp_path / "goal-review.md").write_text(RECORD.replace("- step 4: which? Open.", "- row 3, step 4: which? Open.").replace("- step 5: how? Fixed.", "- row 4, step 5: how? Answered: Background, 2026-09-29."))
    assert quest.last_pass_line(tmp_path, review) == "last pass: 1 blocking (fixed), 2 clarification (1 of 2 fixed) (1 for the creator), 0 fact"


def test_last_pass_counts_tiers_and_markers(tmp_path):
    (tmp_path / "plan-review.md").write_text(RECORD)
    assert quest.last_pass(tmp_path, "plan-review.md") == {"scope": "diff from aaaaaaa", "verdict": "another pass",
        "Blocking": (1, 1, 0), "Clarification": (2, 1, 1), "Fact": (0, 0, 0), "Polish": (1, 1, 0)}


def test_last_pass_reads_an_old_record(tmp_path):
    (tmp_path / "plan-review.md").write_text("# Review record: plan\n\n## Pass 1, 2026-09-05\n\nReviewer: questlog:review-plan\nDocument: plan.md at ccccccc\n\nBlocking\n- (none)\nClarification\n- a: b. Fixed: c.\nPolish\n- fixed on sight\nVerdict: another pass\n")
    assert quest.last_pass(tmp_path, "plan-review.md") == {"scope": "", "verdict": "another pass",
        "Blocking": (0, 0, 0), "Clarification": (1, 0, 0), "Fact": (0, 0, 0), "Polish": (1, 0, 0)}
    assert quest.last_pass(tmp_path, "goal-review.md") is None
    (tmp_path / "goal-review.md").write_text("# Review record: goal\n")
    assert quest.last_pass(tmp_path, "goal-review.md") is None


def test_last_pass_line_prints_only_when_not_converged(tmp_path):
    review = quest.BY_NAME["review plan"]
    assert quest.last_pass_line(tmp_path, review) is None                                    # no record
    (tmp_path / "plan-review.md").write_text(RECORD)
    assert quest.last_pass_line(tmp_path, review) == "last pass: 1 blocking (fixed), 2 clarification (1 of 2 fixed) (1 for the creator), 0 fact"
    assert quest.last_pass_line(tmp_path, quest.BY_NAME["plan"]) is None                    # a working state has no record
    (tmp_path / "plan-review.md").write_text(RECORD.replace("Verdict: another pass\n", "Verdict: converged\n"))
    assert quest.last_pass_line(tmp_path, review) is None                                    # a converged diff pass owes nothing
    (tmp_path / "plan-review.md").write_text(RECORD.replace("Verdict: another pass\n", "Verdict: converged\n").replace("Scope: diff from aaaaaaa", "Scope: full"))
    assert quest.last_pass_line(tmp_path, review) is None                                    # a converged full pass


def test_show_and_start_print_last_pass(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _fresh(tmp_path, monkeypatch, "Fix", chore=True)
    quest.main([qid, "start"]); d = _at(qdir, qid); (d / "goal.md").write_text("# Goal\n"); quest.main([qid, "next"]); quest.main([qid, "accept"])
    (d / "plan.md").write_text("# Plan\n"); quest.main([qid, "next"])
    (d / "plan-review.md").write_text(RECORD); capsys.readouterr()
    quest.main([qid])
    out = capsys.readouterr().out
    assert out.splitlines()[0] == f"{qid} is at review plan. Run the review-plan loop into plan-review.md, then run: quest {qid} next"
    assert out.splitlines()[1] == "last pass: 1 blocking (fixed), 2 clarification (1 of 2 fixed) (1 for the creator), 0 fact"
    quest.main([qid, "defer"]); capsys.readouterr()
    quest.main([qid, "start"])
    out = capsys.readouterr().out
    assert out.splitlines()[1] == "last pass: 1 blocking (fixed), 2 clarification (1 of 2 fixed) (1 for the creator), 0 fact"


def test_next_accepts_a_converged_diff_pass(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _fresh(tmp_path, monkeypatch, "Fix", chore=True)
    quest.main([qid, "start"]); d = _at(qdir, qid); (d / "goal.md").write_text("# Goal\n"); quest.main([qid, "next"]); quest.main([qid, "accept"])
    (d / "plan.md").write_text("# Plan\n"); quest.main([qid, "next"])
    (d / "plan-review.md").write_text(RECORD.replace("Verdict: another pass\n", "Verdict: converged\n")); capsys.readouterr()
    quest.main([qid, "next"])                                     # a converged diff pass owes nothing
    assert _fm(_at(qdir, qid))["state"] == "implement"


def test_next_refusal_without_a_pass_heading_prints_no_last_pass(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _fresh(tmp_path, monkeypatch, "Fix", chore=True)
    quest.main([qid, "start"]); d = _at(qdir, qid); (d / "goal.md").write_text("# Goal\n"); quest.main([qid, "next"]); quest.main([qid, "accept"])
    (d / "plan.md").write_text("# Plan\n"); quest.main([qid, "next"])
    (d / "plan-review.md").write_text("Verdict: another pass\n"); capsys.readouterr()
    with pytest.raises(SystemExit):
        quest.main([qid, "next"])
    err = capsys.readouterr().err
    assert "last verdict: another pass" in err and "None" not in err and "last pass:" not in err


def test_guidance_names_the_writing_skill(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _fresh(tmp_path, monkeypatch)
    quest.main([qid, "start"]); out = capsys.readouterr().out
    assert f"skill: {quest.WRITING_SKILL}" in out and "guidance:" in out
    d = _at(qdir, qid); (d / "goal.md").write_text("# Goal\n"); capsys.readouterr()
    quest.main([qid, "next"]); out = capsys.readouterr().out
    assert f"skill: {quest.WRITING_SKILL}" in out and "guidance:" in out and "reviewer: questlog:review-goal" in out
    quest.main([qid]); out = capsys.readouterr().out
    assert f"skill: {quest.WRITING_SKILL}" in out


def test_guidance_names_the_document(tmp_path, monkeypatch, capsys):
    """`document:` is the absolute path of the file under review: the stage file at a document state, plan.md from implement on."""
    qdir, d, qid = _fresh(tmp_path, monkeypatch, "Fix", chore=True)
    quest.main([qid]); assert f"document: {d / 'goal.md'}" in capsys.readouterr().out                        # backlog: the state start would enter
    quest.main([qid, "start"]); d = _at(qdir, qid); assert f"document: {d / 'goal.md'}" in capsys.readouterr().out
    (d / "goal.md").write_text("# Goal\n"); capsys.readouterr()
    quest.main([qid, "next"]); assert f"document: {d / 'goal.md'}" in capsys.readouterr().out               # review goal, on entry
    quest.main([qid]); assert f"document: {d / 'goal.md'}" in capsys.readouterr().out
    quest.main([qid, "defer"]); d = _at(qdir, qid); capsys.readouterr()
    quest.main([qid]); assert f"document: {d / 'goal.md'}" in capsys.readouterr().out                        # deferred: the resume state's file
    quest.main([qid, "start"]); d = _at(qdir, qid); assert f"document: {d / 'goal.md'}" in capsys.readouterr().out
    quest.main([qid, "accept"]); (d / "plan.md").write_text("# Plan\n"); quest.main([qid, "next"]); capsys.readouterr()
    quest.main([qid]); assert f"document: {d / 'plan.md'}" in capsys.readouterr().out                        # review plan
    quest.main([qid, "next"]); assert f"document: {d / 'plan.md'}" in capsys.readouterr().out               # implement
    quest.main([qid, "next"]); assert f"document: {d / 'plan.md'}" in capsys.readouterr().out               # review implementation
    quest.main([qid, "next"]); assert f"document: {d / 'plan.md'}" in capsys.readouterr().out               # evaluate goal


def test_guidance_warns_when_the_writing_skill_is_absent(tmp_path, monkeypatch, capsys, writing_plugin_present):
    qdir, d, qid = _fresh(tmp_path, monkeypatch)
    (writing_plugin_present / "plugins" / "installed_plugins.json").unlink()
    quest.main([qid]); out = capsys.readouterr().out
    assert f"skill: writing-for-agents is not installed; run: claude plugin install {quest.WRITING_PLUGIN}" in out
    (writing_plugin_present / "plugins" / "installed_plugins.json").write_text(json.dumps({"version": 2, "plugins": {quest.WRITING_PLUGIN: []}}))
    (tmp_path / ".claude").mkdir(exist_ok=True)
    (tmp_path / ".claude" / "settings.json").write_text(json.dumps({"enabledPlugins": {quest.WRITING_PLUGIN: False}}))
    quest.main([qid]); out = capsys.readouterr().out
    assert "skill: writing-for-agents is not enabled; set" in out and ".claude/settings.json" in out and quest.WRITING_SKILL not in out
    (tmp_path / ".claude" / "settings.local.json").write_text("{")                              # unreadable local scope is skipped; the project file decides
    quest.main([qid]); out = capsys.readouterr().out
    assert "is not enabled" in out
    (tmp_path / ".claude" / "settings.json").write_text("{}")                                    # no key at any project scope: the user file enables it
    quest.main([qid]); out = capsys.readouterr().out
    assert f"skill: {quest.WRITING_SKILL}" in out
    (writing_plugin_present / "settings.json").write_text("{}")                                  # no key at any scope: enabled by default
    quest.main([qid]); out = capsys.readouterr().out
    assert f"skill: {quest.WRITING_SKILL}" in out


def test_doctor_reports_the_writing_skill(tmp_path, monkeypatch, capsys, writing_plugin_present):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    quest.main(["init"]); quest.main(["new", "Thing"]); _git_commit_all(tmp_path); capsys.readouterr()
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor"])
    assert e.value.code == 0 and "ok   writing-for-agents is installed and enabled" in capsys.readouterr().out
    (writing_plugin_present / "plugins" / "installed_plugins.json").unlink()
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor"])
    out = capsys.readouterr().out
    assert e.value.code == 1 and f"FAIL writing-for-agents is installed and enabled  (claude plugin install {quest.WRITING_PLUGIN})" in out
    with pytest.raises(SystemExit):
        quest.main(["doctor", "--brief"])
    assert capsys.readouterr().out.startswith("questlog: writing-for-agents is installed and enabled (claude plugin install")


def test_accept_and_next_each_refuse_the_other_gate(tmp_path, monkeypatch, capsys):
    """`accept` leaves a creator gate and nothing else; `next` leaves an agent gate and nothing else; `gate:` names which."""
    qdir, d, qid = _fresh(tmp_path, monkeypatch, "Fix", chore=True)
    quest.main([qid, "start"]); d = _at(qdir, qid); capsys.readouterr()
    with pytest.raises(SystemExit) as e:                          # draft goal is the agent's
        quest.main([qid, "accept"])
    assert e.value.code == 1 and f"draft goal, the agent's gate; run: quest {qid} next" in capsys.readouterr().err
    (d / "goal.md").write_text("# Goal\n"); quest.main([qid, "next"])
    assert "gate: creator" in capsys.readouterr().out
    with pytest.raises(SystemExit) as e:                          # review goal is the creator's
        quest.main([qid, "next"])
    assert e.value.code == 1 and f"review goal, a creator gate; on the creator's word run: quest {qid} accept" in capsys.readouterr().err
    assert _fm(d)["state"] == "review goal"
    quest.main([qid, "accept"])
    assert "gate: agent" in capsys.readouterr().out and _fm(d)["state"] == "plan"
    assert [s.name for s in quest.STATES if s.creator] == ["review goal", "review design", "evaluate goal"]
    with pytest.raises(SystemExit) as e:
        quest.main([qid, "accept", "now"])
    assert e.value.code == 2


BRIEF_TEXT = """# Brief: fix

## Goal

One thing.

## Steps

- [ ] 1. Add the flag.
  Test: test_flag, in tests/test_x.py.

- [ ] 2. Document it
  in the README.

## Out of scope

- [ ] not a step
"""


def test_capture_is_an_idea_and_start_needs_a_shape(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    quest.main(["new", "Look at the cache"])
    qdir = tmp_path / "docs" / "quests"
    d, fm = quest.load_quests(qdir)[0]; qid = fm["id"]
    assert fm["kind"] == "idea" and [e["state"] for e in fm["history"]] == ["backlog"]
    assert "| idea | backlog | Look at the cache |" in (qdir / "README.md").read_text()
    out = capsys.readouterr().out
    assert f"{qid} is in the backlog as an idea. Explore it, or choose its workflow on the creator's word:\n  task " in out
    quest.main([qid]); assert "guidance:" not in capsys.readouterr().out          # no shape, so no state to guide
    with pytest.raises(SystemExit) as e:
        quest.main([qid, "start"])
    assert e.value.code == 1 and "is an idea; choose its workflow" in capsys.readouterr().err
    with pytest.raises(SystemExit) as e:
        quest.main([qid, "start", "--epic"])
    assert e.value.code == 2
    quest.main([qid, "start", "--chore"]); d = _at(qdir, qid); fm = _fm(d)
    assert fm["kind"] == "chore" and fm["state"] == "draft goal"
    assert [e["state"] for e in fm["history"] if e.get("skipped")] == list(quest.KIND_SKIPS["chore"]) and all(e["note"] == "chore" for e in fm["history"] if e.get("skipped"))
    with pytest.raises(SystemExit):                                               # a shape is given once
        quest.main(["new", "Both", "--task", "--chore"])


def test_start_reshapes_an_entry_that_never_started_and_no_other(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _fresh(tmp_path, monkeypatch, "Fix", chore=True)               # the pre-brief shape
    quest.main([qid, "start", "--chore"]); d = _at(qdir, qid); fm = _fm(d)
    assert [e["state"] for e in fm["history"] if e.get("skipped")] == list(quest.KIND_SKIPS["chore"]) and quest.is_brief(fm)
    quest.main([qid, "defer"]); capsys.readouterr()
    with pytest.raises(SystemExit) as e:
        quest.main([qid, "start", "--quest"])
    assert e.value.code == 1 and "has already started as a chore; start it without a workflow" in capsys.readouterr().err
    quest.main([qid, "start"])
    assert _fm(_at(qdir, qid))["state"] == "draft goal"


def test_task_runs_implement_then_evaluate_with_no_document_and_no_reviewer(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    quest.main(["new", "Fix the typo", "--task"])
    qdir = tmp_path / "docs" / "quests"
    qid = quest.load_quests(qdir)[0][1]["id"]; capsys.readouterr()
    quest.main([qid, "start"]); d = _at(qdir, qid)
    out = capsys.readouterr().out
    assert f"{qid} is at implement. Read the Goal in quest.md, or its Description. Write the failing test and run it alone, so it fails for the right reason" in out
    assert "run the project's checks and its code review skill when it has one" in out and f"--chore --from {qid}" in out
    assert "document:" not in out and "reviewer:" not in out and "gate: agent" in out
    assert "guidance:" not in out and "skill:" not in out                        # the state line is the whole instruction
    assert "Read the Goal in quest.md, or its Description" in out and f"and ask: is it done? On their word, run: quest {qid} accept" in out
    quest.main([qid, "next"])
    out = capsys.readouterr().out
    assert f"{qid} is at evaluate goal. Tick the Done when item in quest.md and write an indented Evidence: line under it. Show the creator the commits and the test that failed first and passes now, and ask: is it done?" in out
    assert "reviewer:" not in out and "record:" not in out and "gate: creator" in out and "guidance:" not in out and "skill:" not in out
    (d / "result-review.md").write_text("# Review record: result\n\n## Pass 1\n\nVerdict: another pass\n")
    quest.main([qid]); assert "last pass:" not in capsys.readouterr().out          # a task reads no record
    _tick_done_when(d); quest.main([qid, "accept"])
    fm = _fm(_at(qdir, qid))
    assert fm["state"] == "completed" and [e["state"] for e in fm["history"] if not e.get("skipped")] == ["backlog", "implement", "evaluate goal", "completed"]
    assert sorted(p.name for p in _at(qdir, qid).iterdir()) == ["quest.md", "result-review.md"]


def test_checklist_reads_the_steps_section_only():
    items = quest.checklist(BRIEF_TEXT)
    assert [done for done, _ in items] == [False, False] and len({h for _, h in items}) == 2
    ticked = quest.checklist(BRIEF_TEXT.replace("- [ ] 1.", "- [x] 1."))
    assert [done for done, _ in ticked] == [True, False] and [h for _, h in ticked] == [h for _, h in items]      # a tick moves no hash
    rewrapped = quest.checklist(BRIEF_TEXT.replace("Document it\n  in the README.", "Document it in\n  the README."))
    assert [h for _, h in rewrapped] == [h for _, h in items]                                                       # nor does a rewrap
    changed = quest.checklist(BRIEF_TEXT.replace("Add the flag", "Add two flags"))
    assert changed[0][1] != items[0][1] and changed[1][1] == items[1][1]
    assert quest.checklist("# Plan\n\n1. a step\n") == []


RELEASE_TEXT = BRIEF_TEXT.replace("## Out of scope", "## Release\n\n- [ ] 1. Pin the plugin in the marketplace.\n\n## Out of scope")


def test_checklist_reads_the_release_section_apart(tmp_path):
    steps = quest.checklist(RELEASE_TEXT)
    release = quest.checklist(RELEASE_TEXT, "## Release")
    assert quest.RELEASE_HEADING == "## Release" and len(steps) == 2 and len(release) == 1 and release[0][0] is False
    assert [h for _, h in steps] == [h for _, h in quest.checklist(BRIEF_TEXT)]     # the Release section moves no Steps hash
    fm = {"kind": "chore", "history": [quest.entry(STAMP, n, skipped=True) for n in quest.KIND_SKIPS["chore"]]}
    (tmp_path / "brief.md").write_text(RELEASE_TEXT)
    assert quest.release_items(tmp_path, fm) == release
    (tmp_path / "brief.md").write_text(BRIEF_TEXT)
    assert quest.release_items(tmp_path, fm) == [] and quest.release_items(tmp_path, {"kind": "task", "history": [quest.entry(STAMP, n, skipped=True) for n in quest.KIND_SKIPS["task"]]}) == []


def _brief_chore_at_implement(tmp_path, monkeypatch, text):
    """A chore with a brief of `text`, accepted, at implement."""
    qdir, d, qid = _fresh(tmp_path, monkeypatch, "Fix", brief=True)
    quest.main([qid, "start"]); d = _at(qdir, qid)
    (d / "brief.md").write_text(text); quest.main([qid, "next"]); quest.main([qid, "accept"])
    return qdir, d, qid


def _brief_chore_at_evaluate_goal(tmp_path, monkeypatch, capsys, text):
    """A chore with a brief of `text`, its Steps ticked, at evaluate goal."""
    qdir, d, qid = _brief_chore_at_implement(tmp_path, monkeypatch, text)
    (d / "brief.md").write_text(text.replace("- [ ] 1. Add", "- [x] 1. Add").replace("- [ ] 2.", "- [x] 2."))
    quest.main([qid, "next"]); quest.main([qid, "next"])
    assert _fm(d)["state"] == "evaluate goal"
    capsys.readouterr()
    return qdir, d, qid


def test_a_fenced_heading_is_not_a_section():
    fenced = "## Goal\n\nExample:\n\n```\n## Steps\n\n- [ ] 1. An example step.\n\n## Release\n\n- [ ] 1. An example item.\n```\n\n"
    text = RELEASE_TEXT.replace("## Goal\n\nOne thing.\n\n", fenced)
    assert quest.checklist(text) == quest.checklist(RELEASE_TEXT)
    assert quest.checklist(text, quest.RELEASE_HEADING) == quest.checklist(RELEASE_TEXT, quest.RELEASE_HEADING)
    assert "Pin the plugin" in quest.section(text, quest.RELEASE_HEADING)


def test_accept_prints_the_release_section(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _brief_chore_at_evaluate_goal(tmp_path, monkeypatch, capsys, RELEASE_TEXT)
    _tick_done_when(_at(qdir, qid)); quest.main([qid, "accept"])
    out = capsys.readouterr().out; d = _at(qdir, qid)
    assert _fm(d)["state"] == "release" and d.parent == qdir / "active"
    assert f"{qid} is at release. Do each item under ## Release in brief.md, tick it, then run: quest {qid} next" in out
    assert "- [ ] 1. Pin the plugin in the marketplace." in out and "release: 0 of 1 ticked" in out and "gate: agent" in out


def test_release_waits_for_every_item(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _brief_chore_at_evaluate_goal(tmp_path, monkeypatch, capsys, RELEASE_TEXT)
    _tick_done_when(_at(qdir, qid)); quest.main([qid, "accept"]); d = _at(qdir, qid); capsys.readouterr()
    with pytest.raises(SystemExit) as e:
        quest.main([qid, "next"])
    assert e.value.code == 1 and "release: 1 of 1 items unticked" in capsys.readouterr().err and _fm(d)["state"] == "release"
    (d / "brief.md").write_text((d / "brief.md").read_text().replace("- [ ] 1. Pin", "- [x] 1. Pin"))
    quest.main([qid]); assert "release: 1 of 1 ticked" in capsys.readouterr().out
    quest.main([qid, "next"])
    assert _fm(_at(qdir, qid))["state"] == "completed"
    qdir2, d2, qid2 = _brief_chore_at_evaluate_goal(tmp_path / "second", monkeypatch, capsys, RELEASE_TEXT)
    _tick_done_when(d2); quest.main([qid2, "accept"]); quest.main([qid2, "next", "--confirmed"])         # the creator drops an item
    assert _fm(_at(qdir2, qid2))["state"] == "completed"


def test_implement_refuses_a_ticked_release_item(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _brief_chore_at_implement(tmp_path, monkeypatch, RELEASE_TEXT)
    (d / "brief.md").write_text(RELEASE_TEXT.replace("- [ ] ", "- [x] "))
    capsys.readouterr()
    for rest in ([], ["--confirmed"]):                                            # the creator's word to go on does not pass a published item
        with pytest.raises(SystemExit) as e:
            quest.main([qid, "next", *rest])
        assert e.value.code == 1 and "release: an item is ticked during implement" in capsys.readouterr().err
    assert _fm(d)["state"] == "implement"


def test_show_at_release_prints_the_section_and_survives_a_missing_document(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _brief_chore_at_evaluate_goal(tmp_path, monkeypatch, capsys, RELEASE_TEXT)
    _tick_done_when(_at(qdir, qid)); quest.main([qid, "accept"]); d = _at(qdir, qid); capsys.readouterr()
    quest.main([qid])
    assert "- [ ] 1. Pin the plugin in the marketplace." in capsys.readouterr().out
    (d / "brief.md").unlink()
    quest.main([qid])
    assert "release: 0 of 0 ticked" in capsys.readouterr().out


def test_a_release_item_ticked_before_accept_is_refused_at_every_state(tmp_path, monkeypatch, capsys):
    tick = lambda d: (d / "brief.md").write_text((d / "brief.md").read_text().replace("- [ ] 1. Pin", "- [x] 1. Pin"))
    qdir, d, qid = _brief_chore_at_evaluate_goal(tmp_path, monkeypatch, capsys, RELEASE_TEXT)
    tick(d)
    with pytest.raises(SystemExit):                                               # at evaluate goal, accept refuses
        quest.main([qid, "accept"])
    assert "release: an item is ticked during evaluate goal" in capsys.readouterr().err and _fm(d)["state"] == "evaluate goal"
    qdir2, d2, qid2 = _brief_chore_at_implement(tmp_path / "second", monkeypatch, RELEASE_TEXT)
    (d2 / "brief.md").write_text(RELEASE_TEXT.replace("- [ ] 1. Add", "- [x] 1. Add").replace("- [ ] 2.", "- [x] 2."))
    quest.main([qid2, "next"]); tick(d2); capsys.readouterr()
    for rest in ([], ["--confirmed"]):                                            # at review implementation, next refuses
        with pytest.raises(SystemExit):
            quest.main([qid2, "next", *rest])
        assert "release: an item is ticked during review implementation" in capsys.readouterr().err
    assert _fm(d2)["state"] == "review implementation"


def test_next_at_release_refuses_without_the_document(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _brief_chore_at_evaluate_goal(tmp_path, monkeypatch, capsys, RELEASE_TEXT)
    _tick_done_when(_at(qdir, qid)); quest.main([qid, "accept"]); d = _at(qdir, qid); (d / "brief.md").unlink(); capsys.readouterr()
    with pytest.raises(SystemExit):
        quest.main([qid, "next"])
    assert "brief.md does not exist" in capsys.readouterr().err and _fm(d)["state"] == "release"


def test_entry_without_release_completes_on_accept(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _brief_chore_at_evaluate_goal(tmp_path, monkeypatch, capsys, BRIEF_TEXT)
    _tick_done_when(_at(qdir, qid)); quest.main([qid, "accept"])
    fm = _fm(_at(qdir, qid))
    assert fm["state"] == "completed"
    assert [(e["state"], e.get("note")) for e in fm["history"] if e.get("skipped")][-1] == ("release", "no Release items")


def test_release_applies_only_with_release_items_on_every_path(tmp_path, monkeypatch, capsys):
    """The rule lives on the state: any move past evaluate goal passes over an empty release. Skip at evaluate goal still refuses."""
    qdir, d, qid = _brief_chore_at_evaluate_goal(tmp_path, monkeypatch, capsys, BRIEF_TEXT)
    with pytest.raises(SystemExit):
        quest.main([qid, "skip"])
    assert "evaluate goal cannot be skipped" in capsys.readouterr().err
    quest.enter_next(tmp_path, d, _fm(d), quest.BY_NAME["evaluate goal"])
    fm = _fm(_at(qdir, qid))
    assert fm["state"] == "completed" and [(e["state"], e.get("note")) for e in fm["history"] if e.get("skipped")][-1] == ("release", "no Release items")


def test_release_section_of_prose_alone_completes_on_accept(tmp_path, monkeypatch, capsys):
    text = BRIEF_TEXT.replace("## Out of scope", "## Release\n\nNothing to publish.\n\n## Out of scope")
    qdir, d, qid = _brief_chore_at_evaluate_goal(tmp_path, monkeypatch, capsys, text)
    _tick_done_when(_at(qdir, qid)); quest.main([qid, "accept"])
    fm = _fm(_at(qdir, qid))
    assert fm["state"] == "completed" and [e.get("note") for e in fm["history"] if e["state"] == "release"] == ["no Release items"]


def test_task_completes_on_accept(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    quest.main(["new", "Fix the typo", "--task"])
    qdir = tmp_path / "docs" / "quests"
    qid = quest.load_quests(qdir)[0][1]["id"]
    quest.main([qid, "start"]); quest.main([qid, "next"]); _tick_done_when(_at(qdir, qid)); quest.main([qid, "accept"])
    fm = _fm(_at(qdir, qid))
    assert fm["state"] == "completed" and "release" in quest.KIND_SKIPS["task"]
    assert [e.get("note") for e in fm["history"] if e["state"] == "release"] == ["task"]      # skipped by its kind, once


def test_chore_writes_one_brief_and_ticks_its_checklist(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    quest.main(["new", "Fix", "--chore", "--done-when", "it works"])
    qdir = tmp_path / "docs" / "quests"
    qid = quest.load_quests(qdir)[0][1]["id"]; capsys.readouterr()
    quest.main([qid, "start"]); d = _at(qdir, qid)
    out = capsys.readouterr().out
    assert f"{qid} is at draft goal. Write brief.md, then run: quest {qid} next" in out
    assert f"guidance: {REFERENCES / 'brief.md'}" in out and f"document: {d / 'brief.md'}" in out
    (d / "goal.md").write_text("# Goal\n")
    with pytest.raises(SystemExit):                                               # the brief is the file, not goal.md
        quest.main([qid, "next"])
    assert "brief.md does not exist yet" in capsys.readouterr().err
    (d / "brief.md").write_text(BRIEF_TEXT); quest.main([qid, "next"])
    out = capsys.readouterr().out
    assert "Run the review-goal loop into brief-review.md" in out and "record: brief-review.md" in out and "reviewer: questlog:review-goal" in out
    assert f"guidance: {REFERENCES / 'brief.md'}" in out and "move on to implementing?" in out
    quest.main([qid, "accept"])
    out = capsys.readouterr().out; fm = _fm(d)
    assert fm["state"] == "implement" and len(fm["checklist"]) == 2
    assert f"{qid} is at implement. Build in the order brief.md lists" in out and f"document: {d / 'brief.md'}" in out and "checklist: 0 of 2 ticked" in out
    with pytest.raises(SystemExit) as e:                                          # nothing ticked
        quest.main([qid, "next"])
    err = capsys.readouterr().err
    assert e.value.code == 1 and "checklist: 2 of 2 steps unticked" in err and f"quest {qid} next --confirmed" in err
    (d / "brief.md").write_text(BRIEF_TEXT.replace("- [ ] 1.", "- [x] 1.").replace("- [ ] 2. Document it", "- [x] 2. Document all of it"))
    with pytest.raises(SystemExit):                                               # ticked, and one step reworded: 1 lost, 1 gained
        quest.main([qid, "next"])
    assert "checklist: 2 changed since accepted" in capsys.readouterr().err
    quest.main([qid]); assert "checklist: 2 of 2 ticked, 2 changed since accepted" in capsys.readouterr().out
    (d / "brief.md").write_text(BRIEF_TEXT.replace("- [ ] 1.", "- [x] 1.").replace("- [ ] 2.", "- [X] 2."))
    quest.main([qid, "next"])
    out = capsys.readouterr().out
    assert _fm(d)["state"] == "review implementation" and "checklist: 2 of 2 ticked" in out and "changed" not in out
    quest.main([qid, "next"]); _tick_done_when(_at(qdir, qid)); quest.main([qid, "accept"])
    fm = _fm(_at(qdir, qid))
    assert fm["state"] == "completed" and [e["state"] for e in fm["history"] if not e.get("skipped")] == ["backlog", "draft goal", "review goal", "implement", "review implementation", "evaluate goal", "completed"]


def test_checklist_is_recorded_from_the_plan_and_confirmed_passes_an_unticked_step(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _fresh(tmp_path, monkeypatch)
    quest.main([qid, "start"]); d = _at(qdir, qid)
    for name in ("goal.md", "research.md", "design.md"):
        (d / name).write_text("x\n"); quest.main([qid, "next"]); _go(d, qid)
    assert _fm(d)["state"] == "plan"
    (d / "plan.md").write_text(BRIEF_TEXT); quest.main([qid, "next"]); quest.main([qid, "next"])
    fm = _fm(d)
    assert fm["state"] == "implement" and len(fm["checklist"]) == 2
    with pytest.raises(SystemExit):
        quest.main([qid, "next"])
    quest.main([qid, "next", "--confirmed"])                                      # the creator's word on a step that cannot be done
    assert _fm(d)["state"] == "review implementation"
    # a plan with no checklist records none, and next asks for no ticks
    qdir2, d2, qid2 = _fresh(tmp_path / "second", monkeypatch, "Old", chore=True)
    quest.main([qid2, "start"]); d2 = _at(qdir2, qid2); (d2 / "goal.md").write_text("x\n"); quest.main([qid2, "next"]); quest.main([qid2, "accept"])
    (d2 / "plan.md").write_text("# Plan\n\n## Steps\n\n1. a step\n"); quest.main([qid2, "next"]); quest.main([qid2, "next"])
    assert _fm(d2)["state"] == "implement" and "checklist" not in _fm(d2)
    quest.main([qid2, "next"])
    assert _fm(d2)["state"] == "review implementation"


def test_skip_into_implement_records_the_checklist(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _fresh(tmp_path, monkeypatch, "Old", chore=True)
    quest.main([qid, "start"]); d = _at(qdir, qid); (d / "goal.md").write_text("x\n"); quest.main([qid, "next"]); quest.main([qid, "accept"])
    (d / "plan.md").write_text(BRIEF_TEXT); quest.main([qid, "next"]); quest.main([qid, "skip"])       # review plan skipped
    fm = _fm(d)
    assert fm["state"] == "implement" and len(fm["checklist"]) == 2
    capsys.readouterr()
    with pytest.raises(SystemExit):
        quest.main([qid, "next"])
    assert "checklist: 2 of 2 steps unticked" in capsys.readouterr().err


def test_doctor_asks_for_no_settings_file(tmp_path, monkeypatch, capsys):
    """init writes no settings, so the doctor's persistence rows name the tracker and CLAUDE.md only."""
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    quest.main(["init"])
    assert "settings.json" not in capsys.readouterr().out and not (tmp_path / ".claude").exists()
    subprocess.run(["git", "-C", str(tmp_path), "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "x"], check=True)
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor"])
    out = capsys.readouterr().out
    assert e.value.code == 0 and "settings.json is" not in out and "settings.json does" not in out and "ok   settings.json carries no quest ask rules" in out


GOAL_WITH_READINESS = """# Goal

## Ready to start when

| Question | Answered by | Note |
|---|---|---|
| What should exist when this is done? | creator | |
| How will we know it works? | creator | |
| What is left out? | assumption | eviction stays out |
| What has already been decided? | creator | |
| What can the repository not tell me? | {missing} | |

## How we will know it is done

- it runs
"""


def test_start_records_the_interview_depth_and_the_prototype(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    qdir = tmp_path / "docs" / "quests"
    quest.main(["new", "A"]); quest.main(["new", "B"]); quest.main(["new", "C"])
    ids = {fm["title"]: fm["id"] for _, fm in quest.load_quests(qdir)}
    capsys.readouterr()
    for argv in (["--explore"], ["--task", "--explore"], ["--quest", "--prototype"], ["--task", "--chore"], ["--define", "--explore", "--quest"]):
        with pytest.raises(SystemExit) as e:
            quest.main([ids["A"], "start", *argv])
        assert e.value.code == 2, argv
    quest.main([ids["A"], "start", "--quest"])
    assert _fm(_at(qdir, ids["A"]))["interview"] == "define" and "interview: define" in capsys.readouterr().out
    with pytest.raises(SystemExit) as e:                                         # exploring is the explore state now, not a goal interview
        quest.main([ids["B"], "start", "--quest", "--explore"])
    assert e.value.code == 2 and "--quest [--define], or nothing" in capsys.readouterr().err
    quest.main([ids["B"], "start", "--quest", "--define"])
    assert _fm(_at(qdir, ids["B"]))["interview"] == "define"
    quest.main([ids["C"], "start", "--task", "--prototype"])
    out = capsys.readouterr().out; fm = _fm(_at(qdir, ids["C"]))
    assert fm["prototype"] is True and "interview" not in fm
    assert f"{ids['C']} is at implement. Build the throwaway on a branch named after the id and leave it unmerged, and commit." in out
    assert f"under ## Learned in quest.md, one paragraph, tick the Done when item in quest.md and write an indented Evidence: line under it, which can name the paragraph, show the creator the commits, and ask: is it done? On their word, run: quest {ids['C']} accept" in out


def test_readiness_gates_next_out_of_draft_goal(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _fresh(tmp_path, monkeypatch)
    quest.main([qid, "start"]); d = _at(qdir, qid)
    (d / "goal.md").write_text(GOAL_WITH_READINESS.format(missing="nobody")); capsys.readouterr()
    quest.main([qid]); assert "ready: 3 by the creator, 1 assumed, 1 open" in capsys.readouterr().out
    with pytest.raises(SystemExit) as e:
        quest.main([qid, "next"])
    err = capsys.readouterr().err
    assert e.value.code == 1 and "ready to start when: 1 question answered by nobody: What can the repository not tell me?" in err and f"quest {qid} next --confirmed" in err
    (d / "goal.md").write_text(GOAL_WITH_READINESS.format(missing="assumption"))
    quest.main([qid, "next"])
    out = capsys.readouterr().out
    assert _fm(d)["state"] == "review goal" and "ready: 3 by the creator, 2 assumed, 0 open" in out
    assert quest.readiness("# Goal\n\nno table\n") is None and quest.readiness("## Ready to start when\n\n| a | b |\n|---|---|\n") == (0, 0, 0)
    # --confirmed passes a question answered by nobody on the creator's word; a goal without the table is not gated by the script
    qdir2, d2, qid2 = _fresh(tmp_path / "two", monkeypatch)
    quest.main([qid2, "start"]); d2 = _at(qdir2, qid2)
    (d2 / "goal.md").write_text(GOAL_WITH_READINESS.format(missing="nobody"))
    quest.main([qid2, "next", "--confirmed"]); assert _fm(d2)["state"] == "review goal"
    qdir3, d3, qid3 = _fresh(tmp_path / "three", monkeypatch)
    quest.main([qid3, "start"]); d3 = _at(qdir3, qid3); (d3 / "goal.md").write_text("# Goal\n")
    capsys.readouterr(); quest.main([qid3, "next"]); assert "ready:" not in capsys.readouterr().out and _fm(d3)["state"] == "review goal"


def test_prototype_needs_a_learned_paragraph_and_from_copies_it(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    qdir = tmp_path / "docs" / "quests"
    quest.main(["new", "Try the cache", "--task"])
    qid = quest.load_quests(qdir)[0][1]["id"]
    quest.main([qid, "start", "--task", "--prototype"]); d = _at(qdir, qid); quest.main([qid, "next"]); capsys.readouterr()
    assert "Write what was learned under ## Learned in quest.md" in quest.say(_fm(d))
    with pytest.raises(SystemExit) as e:
        quest.main([qid, "accept"])
    assert e.value.code == 1 and "is a prototype; write what was learned under ## Learned" in capsys.readouterr().err
    page = d / "quest.md"
    page.write_text(page.read_text().rstrip("\n") + "\n\n## Learned\n\nThe lookup is cheap; the cache buys nothing.\n")
    _tick_done_when(d); quest.main([qid, "accept"])
    assert _fm(_at(qdir, qid))["state"] == "completed"
    quest.main(["new", "Cache the lookup", "--chore", "--from", qid[:6]]); capsys.readouterr()
    nd, nfm = next((dd, f) for dd, f in quest.load_quests(qdir) if f["title"] == "Cache the lookup")
    body = (nd / "quest.md").read_text()
    assert nfm["from"] == qid and f"## From\n\n{qid}, Try the cache, task completed:\n\nThe lookup is cheap; the cache buys nothing." in body
    with pytest.raises(SystemExit):
        quest.main(["new", "Nope", "--from", "9999999999"])


def test_notify_prints_the_state_line_and_sends_once(tmp_path, monkeypatch, capsys, desktop_notifications):
    qdir, d, qid = _fresh(tmp_path, monkeypatch)
    quest.main([qid, "start"]); capsys.readouterr(); desktop_notifications.clear()
    quest.main([qid, "notify"])
    out = capsys.readouterr().out
    assert out.startswith(f"{qid} is at draft goal.") and desktop_notifications == [(f"quest {qid}", out.strip())]
    quest.main([qid, "notify", "paused: 1 blocking open"])
    assert capsys.readouterr().out == "paused: 1 blocking open\n" and desktop_notifications[-1] == (f"quest {qid}", "paused: 1 blocking open")


def test_the_desktop_notifier_picks_a_backend(monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(quest.sys, "platform", "darwin")
    monkeypatch.setattr(quest.shutil, "which", lambda name: "/usr/bin/osascript" if name == "osascript" else None)
    monkeypatch.setattr(quest.subprocess, "run", lambda cmd, **k: calls.append(cmd))
    REAL_NOTIFY("quest x", 'say "hi"')
    assert calls and calls[0][0] == "osascript" and "say 'hi'" in calls[0][2] and 'with title "quest x"' in calls[0][2]
    monkeypatch.setattr(quest.shutil, "which", lambda name: None)
    REAL_NOTIFY("quest x", "hi")
    assert capsys.readouterr().out.endswith("\a") and len(calls) == 1


def test_stops_and_gates_wake_the_creator(tmp_path, monkeypatch, capsys, desktop_notifications):
    qdir, d, qid = _fresh(tmp_path, monkeypatch)
    quest.main([qid, "start"]); d = _at(qdir, qid)
    (d / "goal.md").write_text(GOAL_WITH_READINESS.format(missing="nobody")); desktop_notifications.clear()
    with pytest.raises(SystemExit):
        quest.main([qid, "next"])                                              # a stop: one notification, the first line of the reason
    assert desktop_notifications == [(f"quest {qid}", "ready to start when: 1 question answered by nobody: What can the repository not tell me?")]
    (d / "goal.md").write_text(GOAL_WITH_READINESS.format(missing="creator")); desktop_notifications.clear()
    quest.main([qid, "next"])                                                  # draft goal to review goal is the agent's own move
    assert desktop_notifications == []
    quest.main([qid, "accept"]); (d / "research.md").write_text("x\n"); quest.main([qid, "next"]); quest.main([qid, "next"])
    (d / "design.md").write_text("x\n"); desktop_notifications.clear(); capsys.readouterr()
    quest.main([qid, "next"])                                                  # the run lands on review design, a creator gate
    assert len(desktop_notifications) == 1 and desktop_notifications[0][1].startswith(f"{qid} is at review design.")


def test_capture_keeps_the_creators_words(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    qdir = tmp_path / "docs" / "quests"
    quest.main(["new", "Look at the cache", "--description", "The cache misses on every restart; maybe warm it?"])
    d, fm = quest.load_quests(qdir)[0]
    body = (d / "quest.md").read_text().split("---", 2)[2]
    assert fm["kind"] == "idea"
    assert "## Description\n\nThe cache misses on every restart; maybe warm it?\n" in body
    assert "## Goal" not in body and "## Done when" not in body
    quest.main(["new", "Bare idea"])                                              # no words: an empty body, no placeholders
    d = next(p for p, f in quest.load_quests(qdir) if f["title"] == "Bare idea")
    assert "## Goal" not in (d / "quest.md").read_text() and "(how we will know)" not in (d / "quest.md").read_text()
    quest.main(["new", "Fix", "--chore", "--goal", "G", "--description", "why"])  # a shaped kind keeps Goal and Done when, Description after
    d = next(p for p, f in quest.load_quests(qdir) if f["title"] == "Fix")
    body = (d / "quest.md").read_text().split("---", 2)[2]
    assert body.index("## Goal") < body.index("## Done when") < body.index("## Description")
    with pytest.raises(SystemExit) as e:                                          # an idea keeps no Goal, so --goal needs a kind
        quest.main(["new", "Loose", "--goal", "G"])
    assert e.value.code == 2 and "--description" in capsys.readouterr().err
    quest.main(["new", "Warm idea", "--description", "warm it"])                  # shaping an idea gives it Goal and Done when to fill
    qid = next(f["id"] for p, f in quest.load_quests(qdir) if f["title"] == "Warm idea")
    quest.main([qid, "start", "--chore"])
    body = (_at(qdir, qid) / "quest.md").read_text().split("---", 2)[2]
    assert body.index("## Goal") < body.index("## Done when") < body.index("## Description") and "warm it" in body
    done = body.split("## Done when\n", 1)[1].split("## Description", 1)[0]
    assert done.strip() == "" and "(how we will know)" not in body                  # an empty list for draft goal to fill


def test_start_task_creates_and_starts_in_one_call(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    qdir = tmp_path / "docs" / "quests"
    quest.main(["start-task", "Fix the typo", "--goal", "The usage line spells verb right"])
    d, fm = quest.load_quests(qdir)[0]; qid = fm["id"]
    assert fm["kind"] == "task" and fm["state"] == "implement" and d.parent.name == "active"
    assert [e["state"] for e in fm["history"] if not e.get("skipped")] == ["backlog", "implement"]
    assert "## Goal\n\nThe usage line spells verb right\n" in (d / "quest.md").read_text()
    out = capsys.readouterr().out
    assert f"{qid} is at implement." in out and out.count(f"{qid} is ") == 1    # one state line, not new's and start's
    assert "| task | implement | Fix the typo |" in (qdir / "README.md").read_text()


def test_accept_at_task_implement_completes(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    qdir = tmp_path / "docs" / "quests"
    quest.main(["start-task", "Fix the typo"])
    qid = quest.load_quests(qdir)[0][1]["id"]
    out = capsys.readouterr().out
    assert f"and ask: is it done? On their word, run: quest {qid} accept" in out    # implement ends on the creator's word
    _tick_done_when(_at(qdir, qid)); quest.main([qid, "accept"])
    fm = _fm(_at(qdir, qid))
    assert fm["state"] == "completed"
    assert [e["state"] for e in fm["history"] if not e.get("skipped")] == ["backlog", "implement", "evaluate goal", "completed"]
    out = capsys.readouterr().out
    assert f"{qid} is completed." in out and "Commit the tracker, docs/quests, in one commit." in out
    assert qid not in (qdir / "README.md").read_text()
    quest.main([qid]); assert "Commit the tracker" not in capsys.readouterr().out   # shown once, when the task completes


def test_accept_at_prototype_implement_needs_learned(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    qdir = tmp_path / "docs" / "quests"
    quest.main(["new", "Try a cache", "--task"])
    qid = quest.load_quests(qdir)[0][1]["id"]
    quest.main([qid, "start", "--task", "--prototype"]); capsys.readouterr()
    with pytest.raises(SystemExit):
        quest.main([qid, "accept"])
    assert "write what was learned under ## Learned" in capsys.readouterr().err
    d = _at(qdir, qid); (d / "quest.md").write_text((d / "quest.md").read_text() + "\n## Learned\n\nWarm caches lie.\n")
    _tick_done_when(_at(qdir, qid)); quest.main([qid, "accept"])
    assert _fm(_at(qdir, qid))["state"] == "completed"


def _two_commits(tmp_path):
    run = lambda *a: subprocess.run(["git", "-C", str(tmp_path), "-c", "user.email=t@t", "-c", "user.name=t", *a], check=True, capture_output=True, text=True)
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    for n in ("a", "b"):
        (tmp_path / n).write_text(n); run("add", n); run("commit", "-qm", n)
    return run("rev-parse", "--short", "HEAD~1").stdout.strip(), run("rev-parse", "--short", "HEAD").stdout.strip()


def test_record_task_writes_a_completed_entry(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    a, b = _two_commits(tmp_path)
    qdir = tmp_path / "docs" / "quests"
    quest.main(["record-task", "Fixed the typo", "--commits", f"{a}..{b}", "--goal", "The usage line spells verb right"])
    d, fm = quest.load_quests(qdir)[0]
    full = lambda r: subprocess.run(["git", "-C", str(tmp_path), "rev-parse", r], capture_output=True, text=True).stdout.strip()
    assert d.parent.name == "completed" and fm["kind"] == "task" and fm["commits"] == f"{full(a)}..{full(b)}"   # the shas, not what was typed
    assert f"- [x] 1. Fixed the typo\n  Evidence: commits {full(a)}..{full(b)}\n" in (d / "quest.md").read_text() and fm["done_when"] == ["Fixed the typo"]
    assert [e["state"] for e in fm["history"] if not e.get("skipped")] == ["backlog", "implement", "evaluate goal", "completed"]
    assert "## Goal\n\nThe usage line spells verb right\n" in (d / "quest.md").read_text()
    assert "Commit the tracker" in capsys.readouterr().out


def test_record_task_refuses_a_bad_range(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    a, _ = _two_commits(tmp_path)
    for bad in (f"{a}..nosuchref", "nosuchref", f"{a}"):
        with pytest.raises(SystemExit) as e:
            quest.main(["record-task", "Fixed", "--commits", bad])
        assert e.value.code == 2 and "A..B" in capsys.readouterr().err
    assert not (tmp_path / "docs" / "quests" / "completed").exists()


def test_evidence_line_leaves_the_item_words():
    plain = "## Done when\n\n- [ ] 1. start-task works.\n"
    ticked = "## Done when\n\n- [x] 1. start-task works.\n  Evidence: test_x passes,\n  at commit abc123.\n"
    renumbered = "## Done when\n\n- [ ] 7. start-task\n  works.\n"
    changed = "## Done when\n\n- [ ] 1. start-task fails.\n"
    items = lambda t: quest.checklist_items(t, "## Done when")
    assert items(plain)[0].words == items(ticked)[0].words == items(renumbered)[0].words == "start-task works."
    assert items(ticked)[0].evidence == "test_x passes, at commit abc123." and items(plain)[0].evidence is None   # a wrapped evidence line stays evidence
    assert items(ticked)[0].number == 1 and items(renumbered)[0].number == 7
    h = lambda t: quest.checklist(t, "## Done when")[0][1]
    assert h(plain) == h(ticked) == h(renumbered) != h(changed)


def test_new_splits_done_when_into_items(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    qdir = tmp_path / "docs" / "quests"
    body = lambda title: (next(d for d, f in quest.load_quests(qdir) if f["title"] == title) / "quest.md").read_text()
    quest.main(["new", "Fix", "--chore", "--done-when", "the guard denies it; the test passes"])
    assert "## Done when\n\n- [ ] 1. the guard denies it\n- [ ] 2. the test passes\n" in body("Fix")
    quest.main(["new", "Big", "--quest"])                                          # no words: an empty section for draft goal
    assert "## Done when\n\n" in body("Big") and "- [ ]" not in body("Big") and "(how we will know)" not in body("Big")
    quest.main(["new", "Typo", "--task", "--done-when", "the line reads verb; nothing else moves"])   # a task keeps one item, as given
    assert "- [ ] 1. the line reads verb; nothing else moves\n" in body("Typo")
    assert next(f for _, f in quest.load_quests(qdir) if f["title"] == "Fix").get("done_when") is None   # a chore waits for its goal gate


def test_task_records_its_one_item(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    qdir = tmp_path / "docs" / "quests"
    fm = lambda title: next(f for _, f in quest.load_quests(qdir) if f["title"] == title)
    quest.main(["start-task", "Fix the typo"])
    assert fm("Fix the typo")["done_when"] == ["Fix the typo"]
    quest.main(["start-task", "Fix the usage", "--done-when", "The usage line spells verb right"])
    assert fm("Fix the usage")["done_when"] == ["The usage line spells verb right"]
    quest.main(["new", "Warm the cache", "--description", "it is slow"])
    qid = fm("Warm the cache")["id"]
    quest.main([qid, "start", "--task"])
    assert fm("Warm the cache")["done_when"] == ["Warm the cache"]
    assert "- [ ] 1. Warm the cache\n" in (_at(qdir, qid) / "quest.md").read_text()


def _quest_at_review_goal(tmp_path, monkeypatch, done_when=("it works",)):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    quest.main(["new", "Build", "--quest", *(["--done-when", "; ".join(done_when)] if done_when else [])])
    qdir = tmp_path / "docs" / "quests"
    qid = quest.load_quests(qdir)[0][1]["id"]
    quest.main([qid, "start"]); d = _at(qdir, qid)
    (d / "goal.md").write_text("# Goal\n"); quest.main([qid, "next"])
    return qdir, qid


def test_goal_gate_records_done_when(tmp_path, monkeypatch, capsys):
    qdir, qid = _quest_at_review_goal(tmp_path / "a", monkeypatch, ("it works", "it ships"))
    quest.main([qid, "accept"])
    assert _fm(_at(qdir, qid))["done_when"] == ["it works", "it ships"]
    qdir, qid = _quest_at_review_goal(tmp_path / "b", monkeypatch)
    quest.main([qid, "skip"])                                                      # the creator accepting without review records too
    assert _fm(_at(qdir, qid))["done_when"] == ["it works"]
    qdir, qid = _quest_at_review_goal(tmp_path / "c", monkeypatch, None)
    capsys.readouterr()
    for verb in ("accept", "skip"):
        with pytest.raises(SystemExit):
            quest.main([qid, verb])
        assert "lists no Done when items" in capsys.readouterr().err
    assert _fm(_at(qdir, qid))["state"] == "review goal"


def test_changed_item_stops_until_confirmed(tmp_path, monkeypatch, capsys):
    qdir, qid = _quest_at_review_goal(tmp_path, monkeypatch, ("it works", "it ships"))
    quest.main([qid, "accept"]); d = _at(qdir, qid)
    page = d / "quest.md"
    page.write_text(page.read_text().replace("2. it ships", "2. it ships today"))
    (d / "research.md").write_text("# r\n"); capsys.readouterr()
    with pytest.raises(SystemExit):
        quest.main([qid, "next"])
    err = capsys.readouterr().err
    assert "was:\n  1. it works\n  2. it ships\nnow:\n  1. it works\n  2. it ships today" in err
    assert "Deviations from plan in goal.md" in err and f"quest {qid} next --confirmed" in err
    quest.main([qid, "next", "--confirmed"])
    out = capsys.readouterr().out
    assert "records the changed items" in out and "2. it ships today" in out
    fm = _fm(_at(qdir, qid))
    assert fm["done_when"] == ["it works", "it ships today"] and fm["state"] == "review research"
    d = _at(qdir, qid); (d / "design.md").write_text("# d\n")
    quest.main([qid, "next"]); quest.main([qid, "next"])                           # research review, then design, to the creator gate
    assert _fm(_at(qdir, qid))["state"] == "review design"
    page = _at(qdir, qid) / "quest.md"
    page.write_text(page.read_text().replace("1. it works", "1. it works well")); capsys.readouterr()
    for verb in ("accept", "skip"):
        with pytest.raises(SystemExit):
            quest.main([qid, verb])
        assert f"quest {qid} accept --confirmed" in capsys.readouterr().err
    quest.main([qid, "accept", "--confirmed"])
    assert _fm(_at(qdir, qid))["done_when"] == ["it works well", "it ships today"]


def test_result_gate_needs_ticks_and_evidence(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    qdir = tmp_path / "docs" / "quests"
    quest.main(["start-task", "Fix the typo"])
    qid = quest.load_quests(qdir)[0][1]["id"]; page = _at(qdir, qid) / "quest.md"; capsys.readouterr()
    with pytest.raises(SystemExit):                                               # a task's accept from implement takes the result gate
        quest.main([qid, "accept"])
    assert "done when: item 1 unticked" in capsys.readouterr().err
    page.write_text(page.read_text().replace("- [ ] 1. Fix the typo", "- [x] 1. Fix the typo"))
    with pytest.raises(SystemExit):
        quest.main([qid, "accept"])
    assert "done when: item 1 has no Evidence line" in capsys.readouterr().err
    assert _fm(_at(qdir, qid))["state"] == "implement"
    with pytest.raises(SystemExit):                                               # --confirmed does not pass the result gate
        quest.main([qid, "accept", "--confirmed"])
    page.write_text(page.read_text().replace("- [x] 1. Fix the typo\n", "- [x] 1. Fix the typo\n  Evidence: test_usage passes at abc123\n"))
    quest.main([qid, "accept"])
    assert _fm(_at(qdir, qid))["state"] == "completed"


def test_log_shows_progress(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    qdir = tmp_path / "docs" / "quests"
    qdir_, d, qid = _brief_chore_at_implement(tmp_path, monkeypatch, BRIEF_TEXT)   # first: _fresh reads the first entry
    quest.main(["start-task", "Fix the typo"])
    quest.main(["new", "Idea"])
    page = d / "brief.md"; page.write_text(page.read_text().replace("- [ ] 1.", "- [x] 1.", 1)); capsys.readouterr()
    quest.main(["log"])
    out = capsys.readouterr().out.splitlines()
    row = lambda title: next(l for l in out if l.rstrip().endswith(title))
    assert "done when 0/1" in row("Fix the typo") and "steps" not in row("Fix the typo")
    assert "steps 1/" in row("Fix") and ", done when 0/1" in row("Fix")
    assert "steps" not in row("Idea") and "done when" not in row("Idea")
    assert "Progress" not in (qdir / "README.md").read_text()                     # a tick rewrites no log, so the generated log carries none
    quest.main([qid]); assert "done when: 0 of 1 ticked" in capsys.readouterr().out


def test_skip_at_an_agent_gate_names_next_confirmed(tmp_path, monkeypatch, capsys):
    qdir, qid = _quest_at_review_goal(tmp_path, monkeypatch, ("a", "b"))
    quest.main([qid, "accept"])                                                   # now at research, an agent gate
    page = _at(qdir, qid) / "quest.md"; page.write_text(page.read_text().replace("2. b", "2. b changed")); capsys.readouterr()
    with pytest.raises(SystemExit):
        quest.main([qid, "skip"])
    assert f"quest {qid} next --confirmed" in capsys.readouterr().err
    with pytest.raises(SystemExit):                                               # accept at an agent gate refuses before it records anything
        quest.main([qid, "accept", "--confirmed"])
    assert "agent's gate" in capsys.readouterr().err and _fm(_at(qdir, qid))["done_when"] == ["a", "b"]


# --- workflow wording, rename, and the directory-name row -----------------------------------------

def test_no_printed_text_says_shape():
    """The workflow choice is called a workflow wherever the script prints: the usage text and every die and say string."""
    src = (ROOT / "bin" / "quest").read_text()
    printed = [quest.USAGE] + re.findall(r'(?:die|stop|print)\(\s*f?"([^"]*)"', src) + re.findall(r'return f?"([^"]*)"', src)
    hits = [s for s in printed if re.search(r"shap", s, re.I)]
    assert not hits, hits


def test_no_doc_says_shape_for_the_workflow():
    allowed = {("skills/quest/SKILL.md", "Two command shapes"), ("skills/quest/references/design.md", "shapes the design")}
    hits = []
    for path in [*(ROOT / "skills").rglob("*.md"), *(ROOT / "agents").glob("*.md"), *(ROOT / "docs").rglob("*.md"), ROOT / "README.md"]:
        rel = str(path.relative_to(ROOT))
        for n, line in enumerate(path.read_text().splitlines(), 1):
            if re.search(r"shap", line, re.I) and not any(rel == f and w in line for f, w in allowed):
                hits.append(f"{rel}:{n}: {line.strip()}")
    assert not hits, "\n".join(hits)


def test_rename_moves_the_directory_and_doctor_reports_ok(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    quest.main(["init"]); quest.main(["new", "Old name", "--quest", "--done-when", "it works"])
    qdir = tmp_path / "docs" / "quests"
    d, fm = quest.load_quests(qdir)[0]; qid = fm["id"]
    quest.main([qid, "start"]); d = _at(qdir, qid)
    _git_commit_all(tmp_path); capsys.readouterr()
    quest.main([qid, "rename", "A better name"])
    out = capsys.readouterr().out
    d2 = _at(qdir, qid)
    assert d2 == qdir / "active" / f"{qid}-a-better-name" and not d.exists()
    assert _fm(d2)["title"] == "A better name" and f"{qid} is at draft goal." in out
    assert "A better name" in (qdir / "README.md").read_text()
    _git_commit_all(tmp_path)
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor"])
    assert e.value.code == 0, capsys.readouterr().out


def test_rename_refuses_an_empty_title_and_an_existing_target(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    quest.main(["new", "First"]); quest.main(["new", "Second"])
    qdir = tmp_path / "docs" / "quests"
    first = next(fm["id"] for _, fm in quest.load_quests(qdir) if fm["title"] == "First")
    for bad in ([], ["  "]):
        with pytest.raises(SystemExit) as e:
            quest.main([first, "rename", *bad])
        assert e.value.code == 2
    (qdir / "backlog" / f"{first}-taken").mkdir()
    with pytest.raises(SystemExit) as e:
        quest.main([first, "rename", "Taken"])
    assert e.value.code == 1 and "exists" in capsys.readouterr().err
    assert _fm(_at(qdir, first))["title"] == "First"


def test_rename_prints_files_that_cite_the_old_name(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    quest.main(["new", "Cited idea"])
    qdir = tmp_path / "docs" / "quests"
    d, fm = quest.load_quests(qdir)[0]; qid = fm["id"]
    (tmp_path / "notes.md").write_text(f"see docs/quests/backlog/{d.name}/quest.md\n")
    (d / "extra.md").write_text(f"{d.name} cites itself\n")
    _git_commit_all(tmp_path); capsys.readouterr()
    quest.main([qid, "rename", "New words"])
    out = capsys.readouterr().out
    cites = out.split("still cites the old name:")[1]
    assert "notes.md" in cites and "extra.md" not in cites and "README.md" not in cites


def test_rename_with_the_same_slug_changes_only_the_title(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    quest.main(["new", "Fix the cache"])
    qdir = tmp_path / "docs" / "quests"
    d, fm = quest.load_quests(qdir)[0]; qid = fm["id"]
    quest.main([qid, "rename", "Fix the cache!"])
    assert _at(qdir, qid) == d and _fm(d)["title"] == "Fix the cache!"


def test_doctor_reports_a_hand_renamed_directory(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    quest.main(["init"]); quest.main(["new", "Proper title"])
    qdir = tmp_path / "docs" / "quests"
    d, fm = quest.load_quests(qdir)[0]; qid = fm["id"]
    d.rename(d.parent / f"{qid}-hand-made")
    _git_commit_all(tmp_path); capsys.readouterr()
    with pytest.raises(SystemExit) as e:
        quest.main(["doctor"])
    out = capsys.readouterr().out
    assert e.value.code == 1 and "FAIL every directory name matches its title" in out
    assert f'quest {qid} rename "Proper title"' in out


# --- format 10: the Description hash ------------------------------------------------------------------

def _described(tmp_path, monkeypatch, words="the creator's own words"):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    quest.main(["new", "Build", "--quest", "--done-when", "it works", "--description", words])
    qdir = tmp_path / "docs" / "quests"
    d, fm = quest.load_quests(qdir)[0]
    return qdir, d, fm["id"]


def _edit_description(d, old, new):
    page = d / "quest.md"
    page.write_text(page.read_text().replace(old, new))


def test_new_records_the_description_hash(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _described(tmp_path, monkeypatch)
    body = quest.parse_page((d / "quest.md").read_text())[1]
    stored = _fm(d)["description_hash"]
    assert stored == quest.description_hash(body) and re.fullmatch(r"[0-9a-f]{12}", stored)
    assert quest.description_hash(body.replace("own words", "words")) != stored


def test_an_edited_description_stops_next_accept_and_skip(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _described(tmp_path, monkeypatch)
    quest.main([qid, "start"]); d = _at(qdir, qid)
    (d / "goal.md").write_text("# Goal\n")
    _edit_description(d, "own words", "agent's words")
    capsys.readouterr()
    with pytest.raises(SystemExit) as e:
        quest.main([qid, "next"])
    err = capsys.readouterr().err
    assert e.value.code == 1 and "the creator's words in quest.md changed" in err and "creator's agent's words" in err
    assert f"quest {qid} next --confirmed" in err
    _edit_description(d, "agent's words", "own words")
    quest.main([qid, "next"]); d = _at(qdir, qid)
    _edit_description(d, "own words", "agent's words"); capsys.readouterr()
    with pytest.raises(SystemExit) as e:
        quest.main([qid, "accept"])
    assert e.value.code == 1 and f"quest {qid} accept --confirmed" in capsys.readouterr().err
    _edit_description(d, "agent's words", "own words")
    quest.main([qid, "accept"]); d = _at(qdir, qid)
    assert _fm(d)["state"] == "research"
    _edit_description(d, "own words", "agent's words"); capsys.readouterr()
    with pytest.raises(SystemExit) as e:
        quest.main([qid, "skip"])
    assert e.value.code == 1 and "changed" in capsys.readouterr().err and _fm(d)["state"] == "research"


def test_confirmed_records_the_new_description_hash(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _described(tmp_path, monkeypatch)
    quest.main([qid, "start"]); d = _at(qdir, qid)
    (d / "goal.md").write_text("# Goal\n")
    _edit_description(d, "own words", "agent's words")
    quest.main([qid, "next", "--confirmed"]); d = _at(qdir, qid)
    body = quest.parse_page((d / "quest.md").read_text())[1]
    assert _fm(d)["state"] == "review goal" and _fm(d)["description_hash"] == quest.description_hash(body)
    _edit_description(d, "agent's words", "third words")
    quest.main([qid, "accept", "--confirmed"]); d = _at(qdir, qid)
    body = quest.parse_page((d / "quest.md").read_text())[1]
    assert _fm(d)["state"] == "research" and _fm(d)["description_hash"] == quest.description_hash(body)


def test_an_entry_without_a_description_has_no_check(tmp_path, monkeypatch, capsys):
    qdir, d, qid = _fresh(tmp_path, monkeypatch)
    assert "description_hash" not in _fm(d)
    quest.main([qid, "start"]); d = _at(qdir, qid)
    (d / "goal.md").write_text("# Goal\n")
    page = d / "quest.md"; page.write_text(page.read_text() + "\n## Description\n\nadded later\n")
    quest.main([qid, "next"])
    assert _fm(_at(qdir, qid))["state"] == "review goal"


def _format_9(qdir):
    """A format 9 tracker: no Description hashes, `interview:` on an entry past review goal, and an explore interview at the goal states."""
    gate = [quest.entry(STAMP, "backlog"), quest.entry(STAMP, "draft goal"), quest.entry(STAMP, "review goal")]
    made = {
        "idea": _make(qdir, "2609010001-aa", "Idea", kind="idea", state="backlog"),
        "past": _make(qdir, "2609010002-bb", "Past", state="plan", history=gate + [quest.entry(STAMP, "plan")], interview="define"),
        "early": _make(qdir, "2609010003-cc", "Early", state="draft goal", interview="explore"),
        "review": _make(qdir, "2609010004-dd", "Review", state="review goal", history=gate, interview="explore"),
        "done": _make(qdir, "2609010005-ee", "Done", state="completed", interview="define"),
    }
    p = made["idea"] / "quest.md"; fm, _ = quest.parse_page(p.read_text())
    p.write_text(quest.render_page(fm, "## Description\n\nthe creator's own words\n"))
    _log_header(qdir, 9)
    return made


def test_doctor_fix_converts_format_9_to_10(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    qdir = tmp_path / "docs" / "quests"
    made = _format_9(qdir)
    done = (made["done"] / "quest.md").read_text()
    with pytest.raises(SystemExit):
        quest.main(["doctor"])
    out = capsys.readouterr().out
    assert "FAIL tracker is format 9; 4 entries convert to format 10  (quest doctor --fix)" in out
    with pytest.raises(SystemExit):
        quest.main(["doctor", "--fix"])
    assert f"<!-- questlog format {quest.FORMAT}" in (qdir / "README.md").read_text()
    idea = _fm(made["idea"])
    assert idea["description_hash"] == quest.description_hash("## Description\n\nthe creator's own words\n")
    assert "interview" not in _fm(made["past"]) and "description_hash" not in _fm(made["past"])
    assert _fm(made["early"])["interview"] == "define" and _fm(made["review"])["interview"] == "define"
    assert (made["done"] / "quest.md").read_text() == done


def test_format_9_is_refused_until_doctor_fix(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    qdir = tmp_path / "docs" / "quests"
    _format_9(qdir)
    for argv in (["log"], ["2609010003-cc"], ["new", "x"], ["history"]):
        with pytest.raises(SystemExit) as e:
            quest.main(argv)
        assert e.value.code == 2 and "this tracker is format 9; run: quest doctor --fix" in capsys.readouterr().err, argv


def test_format_8_is_refused_with_the_55dd1a2_message(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    qdir = tmp_path / "docs" / "quests"
    d = _make(qdir, "2609010001-aa", "Old", state="plan")
    page = (d / "quest.md").read_text()
    for fmt in (6, 7, 8):
        _log_header(qdir, fmt)
        with pytest.raises(SystemExit) as e:
            quest.main(["log"])
        assert e.value.code == 2 and f"this tracker is format {fmt}; convert with questlog 55dd1a2 first" in capsys.readouterr().err
        with pytest.raises(SystemExit):
            quest.main(["doctor", "--fix"])
        assert f"FAIL tracker is format {fmt}  (convert with questlog 55dd1a2 first)" in capsys.readouterr().out
        assert f"format {fmt}," in (qdir / "README.md").read_text() and (d / "quest.md").read_text() == page


# --- the idea states: explore and choose workflow -----------------------------------------------------

EXPLORED = """# Idea: Look at the cache

## Why

The cache misses on every restart.

## Breadth

- [x] 1. the why
  Evidence: answered
- [x] 2. why now
  Evidence: assumed: the restart count grows
- [x] 3. anti-goals
  Evidence: answered
- [x] 4. prior art
  Evidence: out of scope
- [x] 5. what exists today
  Evidence: answered
- [x] 6. the options
  Evidence: answered
- [x] 7. the case against
  Evidence: answered

## Open

- [x] 1. Who restarts it?
  Evidence: dropped

## Verdict

Start it as a chore.
"""


def _idea(tmp_path, monkeypatch, title="Look at the cache"):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    quest.main(["new", title, "--description", "the creator's words"])
    qdir = tmp_path / "docs" / "quests"
    qid = next(fm["id"] for _, fm in quest.load_quests(qdir) if fm["title"] == title)
    return qdir, qid


def _at_choose(tmp_path, monkeypatch, capsys, title="Look at the cache"):
    qdir, qid = _idea(tmp_path, monkeypatch, title)
    quest.main([qid, "explore"]); d = _at(qdir, qid)
    (d / "idea.md").write_text(EXPLORED)
    (d / "idea-review.md").write_text("# Review record: idea\n\n## Pass 1, 2026-12-06\n\n1. Who pays for the cache?\n")
    quest.main([qid, "next"]); capsys.readouterr()
    return qdir, qid


def test_explore_moves_a_backlog_idea_and_writes_the_skeleton(tmp_path, monkeypatch, capsys):
    qdir, qid = _idea(tmp_path, monkeypatch); capsys.readouterr()
    quest.main([qid, "explore"])
    out = capsys.readouterr().out
    d = _at(qdir, qid); fm = _fm(d)
    assert d.parent == qdir / "active" and fm["state"] == "explore" and fm["kind"] == "idea"
    assert [e["state"] for e in fm["history"]] == ["backlog", "explore"]
    text = (d / "idea.md").read_text()
    assert text.startswith("# Idea: Look at the cache\n\n## Why\n")
    for heading in ("## Breadth", "## Open", "## Options", "## Case against", "## Questions and answers", "## Verdict"):
        assert f"\n{heading}\n" in text, heading
    assert [it.text for it in quest.checklist_items(text, "## Breadth")] == ["the why", "why now", "anti-goals", "prior art", "what exists today", "the options", "the case against"]
    assert f"{qid} is at explore." in out and f"guidance: {REFERENCES / 'explore.md'}" in out and f"document: {d / 'idea.md'}" in out
    assert "reviewer: questlog:review-idea" in out and "record: idea-review.md" in out and "gate: agent" in out


def test_explore_after_defer_keeps_idea_md(tmp_path, monkeypatch, capsys):
    qdir, qid = _idea(tmp_path, monkeypatch)
    quest.main([qid, "explore"]); d = _at(qdir, qid)
    (d / "idea.md").write_text("# Idea: mine\n\nkept\n")
    quest.main([qid, "defer"]); capsys.readouterr()
    quest.main([qid, "explore"]); d = _at(qdir, qid)
    assert (d / "idea.md").read_text() == "# Idea: mine\n\nkept\n" and _fm(d)["state"] == "explore" and "resume" not in _fm(d)


def test_explore_from_choose_workflow_returns_to_explore(tmp_path, monkeypatch, capsys):
    qdir, qid = _at_choose(tmp_path, monkeypatch, capsys)
    quest.main([qid, "explore"]); d = _at(qdir, qid)
    assert _fm(d)["state"] == "explore" and (d / "idea.md").read_text() == EXPLORED


def test_explore_refuses_a_shaped_entry_and_an_idea_in_the_machine(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    qdir = tmp_path / "docs" / "quests"
    for flag in ("--task", "--chore", "--quest"):
        quest.main(["new", f"Shaped {flag}", flag])
    quest.main(["new", "Started idea"])
    started = next(fm["id"] for _, fm in quest.load_quests(qdir) if fm["title"] == "Started idea")
    quest.main([started, "start", "--quest"])
    capsys.readouterr()
    for _, fm in quest.load_quests(qdir):
        with pytest.raises(SystemExit) as e:
            quest.main([fm["id"], "explore"])
        assert e.value.code == 1 and "explore takes an idea" in capsys.readouterr().err, fm["title"]
        assert not (quest.resolve(qdir, fm["id"])[0] / "idea.md").exists()


def test_next_at_explore_names_each_unticked_or_unevidenced_item(tmp_path, monkeypatch, capsys):
    qdir, qid = _idea(tmp_path, monkeypatch)
    quest.main([qid, "explore"]); d = _at(qdir, qid)
    text = (d / "idea.md").read_text().replace("## Open\n", "## Open\n\n- [x] 1. Who restarts it?\n")
    (d / "idea.md").write_text(text); capsys.readouterr()
    with pytest.raises(SystemExit) as e:
        quest.main([qid, "next"])
    err = capsys.readouterr().err
    assert e.value.code == 1 and "Breadth 1. the why: unticked" in err and "Breadth 7. the case against: unticked" in err
    assert "Open 1. Who restarts it?: no Evidence line" in err and _fm(d)["state"] == "explore"


def test_next_at_explore_needs_pass_1_and_ignores_confirmed(tmp_path, monkeypatch, capsys):
    qdir, qid = _idea(tmp_path, monkeypatch)
    quest.main([qid, "explore"]); d = _at(qdir, qid)
    (d / "idea.md").write_text(EXPLORED); capsys.readouterr()
    for argv in ([qid, "next"], [qid, "next", "--confirmed"]):
        with pytest.raises(SystemExit) as e:
            quest.main(argv)
        assert e.value.code == 1 and "idea-review.md has no ## Pass 1" in capsys.readouterr().err, argv
    (d / "idea.md").write_text(EXPLORED.replace("- [x] 1. the why\n  Evidence: answered\n", "- [ ] 1. the why\n"))
    (d / "idea-review.md").write_text("## Pass 1, 2026-12-06\n")
    with pytest.raises(SystemExit):
        quest.main([qid, "next", "--confirmed"])
    assert "Breadth 1. the why: unticked" in capsys.readouterr().err and _fm(d)["state"] == "explore"


def test_next_at_explore_enters_choose_workflow_when_all_pass(tmp_path, monkeypatch, capsys):
    qdir, qid = _at_choose(tmp_path, monkeypatch, capsys)
    d = _at(qdir, qid)
    assert _fm(d)["state"] == "choose workflow" and d.parent == qdir / "active"


def test_show_at_explore_prints_no_last_pass_line(tmp_path, monkeypatch, capsys):
    qdir, qid = _idea(tmp_path, monkeypatch)
    quest.main([qid, "explore"]); d = _at(qdir, qid)
    (d / "idea-review.md").write_text("# Review record: idea\n\n## Pass 1, 2026-12-06\n\nBlocking\n- one\nVerdict: another pass\n"); capsys.readouterr()
    quest.main([qid])
    assert "last pass:" not in capsys.readouterr().out


def test_choose_workflow_refuses_next_accept_and_skip(tmp_path, monkeypatch, capsys):
    qdir, qid = _at_choose(tmp_path, monkeypatch, capsys)
    for verb in ("next", "accept"):
        with pytest.raises(SystemExit) as e:
            quest.main([qid, verb])
        err = capsys.readouterr().err
        assert e.value.code == 1 and "choose workflow is the creator's" in err and "start, defer, abandon, or explore" in err, verb
    with pytest.raises(SystemExit) as e:
        quest.main([qid, "skip"])
    assert e.value.code == 1 and "cannot be skipped" in capsys.readouterr().err
    assert _fm(_at(qdir, qid))["state"] == "choose workflow"


def test_start_from_choose_workflow_keeps_the_idea_rows(tmp_path, monkeypatch, capsys):
    qdir, qid = _at_choose(tmp_path, monkeypatch, capsys)
    quest.main([qid, "start", "--quest"]); d = _at(qdir, qid); fm = _fm(d)
    assert fm["kind"] == "quest" and fm["state"] == "draft goal" and fm["interview"] == "define"
    assert [e["state"] for e in fm["history"]] == ["backlog", "explore", "choose workflow", "draft goal"]
    assert "## Description\n\nthe creator's words" in (d / "quest.md").read_text() and (d / "idea.md").read_text() == EXPLORED
    other, tid = _at_choose(tmp_path, monkeypatch, capsys, "Fix the typo")
    quest.main([tid, "start", "--task"]); fm = _fm(_at(qdir, tid))
    assert fm["kind"] == "task" and fm["state"] == "implement"
    assert [e["state"] for e in fm["history"] if not e.get("skipped")] == ["backlog", "explore", "choose workflow", "implement"]


def test_defer_from_an_idea_state_resumes_at_explore(tmp_path, monkeypatch, capsys):
    qdir, qid = _at_choose(tmp_path, monkeypatch, capsys)
    quest.main([qid, "defer"])
    fm = _fm(_at(qdir, qid))
    assert fm["state"] == "backlog" and fm["resume"] == "explore"
    assert f"{qid} is in the backlog, to resume at explore. Resume it with: quest {qid} explore" in capsys.readouterr().out


def test_abandon_at_choose_workflow_keeps_idea_md(tmp_path, monkeypatch, capsys):
    qdir, qid = _at_choose(tmp_path, monkeypatch, capsys)
    quest.main([qid, "abandon", "the restarts are rare"]); d = _at(qdir, qid)
    assert d.parent == qdir / "abandoned" and (d / "idea.md").read_text() == EXPLORED
    assert _fm(d)["history"][-1]["note"] == "the restarts are rare"


def test_start_refuses_a_deferred_idea_and_names_explore(tmp_path, monkeypatch, capsys):
    qdir, qid = _idea(tmp_path, monkeypatch)
    quest.main([qid, "explore"]); quest.main([qid, "defer"]); capsys.readouterr()
    for flags in ([], ["--quest"]):
        with pytest.raises(SystemExit) as e:
            quest.main([qid, "start", *flags])
        assert e.value.code == 1 and f"resume it with: quest {qid} explore" in capsys.readouterr().err, flags


def test_gate_line_lists_seven_answers_with_their_cost(tmp_path, monkeypatch, capsys):
    qdir, qid = _at_choose(tmp_path, monkeypatch, capsys)
    quest.main([qid])
    out = capsys.readouterr().out
    line = out.splitlines()[0]
    assert line.startswith(f"{qid} is at choose workflow. Show the creator idea.md's Why, Case against, the assumed: Evidence lines, and Verdict")
    rows = out.splitlines()[1:8]
    assert [r.split()[0] for r in rows] == ["task", "prototype", "chore", "quest", "defer", "abandon", "explore"]
    expect = {"task": ("no document, 1 gate", f"quest {qid} start --task"), "prototype": ("no document, 1 gate", f"quest {qid} start --task --prototype"),
              "chore": ("1 document, 2 gates", f"quest {qid} start --chore"), "quest": ("4 documents, 3 gates", f"quest {qid} start --quest"),
              "defer": ("back to the backlog", f"quest {qid} defer"), "abandon": ("with the reason", f'quest {qid} abandon "reason"'),
              "explore": ("more questions first", f"quest {qid} explore")}
    for r in rows:
        cost, command = expect[r.split()[0]]
        assert cost in r and r.rstrip().endswith(command), r
    assert all("no history yet" in r for r in rows[:4])


def test_workflow_median_needs_three_completed_entries(tmp_path):
    qdir = tmp_path / "docs" / "quests"
    def done(qid, days):
        start = datetime(2026, 9, 1, tzinfo=UTC)
        end = start.replace(day=1 + days)
        history = [quest.entry("2026-08-01T00:00:00Z", "backlog"), quest.entry(quest.now_iso(start), "draft goal"), quest.entry(quest.now_iso(end), "completed")]
        _make(qdir, qid, f"Chore {qid}", kind="chore", state="completed", history=history)
    done("2609010001-aa", 1); done("2609010002-bb", 3)
    rows = {r[0]: r for r in quest.workflow_rows(qdir)}
    assert rows["chore"][2] == "no history yet"
    done("2609010003-cc", 2)
    rows = {r[0]: r for r in quest.workflow_rows(qdir)}
    assert rows["chore"][2] == "median 2.0 days (n=3)" and rows["quest"][2] == "no history yet"


def test_backlog_idea_prints_the_workflow_table(tmp_path, monkeypatch, capsys):
    qdir, qid = _idea(tmp_path, monkeypatch); capsys.readouterr()
    quest.main([qid])
    out = capsys.readouterr().out
    assert out.startswith(f"{qid} is in the backlog as an idea. Explore it, or choose its workflow on the creator's word:\n")
    names = [r.split()[0] for r in out.splitlines()[1:7]]
    assert names == ["task", "prototype", "chore", "quest", "abandon", "explore"] and f"quest {qid} defer" not in out


def test_choose_workflow_notifies_with_the_state_line_only(tmp_path, monkeypatch, capsys, desktop_notifications):
    qdir, qid = _at_choose(tmp_path, monkeypatch, capsys)
    title, text = desktop_notifications[-1]
    assert title == f"quest {qid}" and text.startswith(f"{qid} is at choose workflow.") and "\n" not in text and "start --task" not in text


def test_explore_and_interview_references_allow_recommending_abandon():
    for name in ("explore.md", "interview.md"):
        text = (REFERENCES / name).read_text()
        assert "abandon" in text and "decisive reason" in text, name


# --- guidance lines and the history line ----------------------------------------------------------------

def test_pushback_counts_tags_at_explore(tmp_path, monkeypatch, capsys):
    qdir, qid = _idea(tmp_path, monkeypatch)
    quest.main([qid, "explore"]); d = _at(qdir, qid)
    text = (d / "idea.md").read_text().replace("## Questions and answers\n", "## Questions and answers\n\nQ: a? A: no (pushback)\nQ: b? A: yes\nQ: c? A: other (pushback)\n")
    (d / "idea.md").write_text(text.replace("## Why\n", "## Why\n\nnot a (pushback) here\n")); capsys.readouterr()
    quest.main([qid])
    assert "\npushback: 2\n" in capsys.readouterr().out
    qdir, cid = _at_choose(tmp_path / "other", monkeypatch, capsys)
    quest.main([cid])
    assert "\npushback: 0\n" in capsys.readouterr().out


def test_guidance_names_idea_md_at_draft_goal_only_when_it_exists(tmp_path, monkeypatch, capsys):
    qdir, qid = _at_choose(tmp_path, monkeypatch, capsys)
    quest.main([qid, "start", "--quest"]); d = _at(qdir, qid)
    assert f"idea: {d / 'idea.md'}" in capsys.readouterr().out
    (d / "goal.md").write_text("# Goal\n"); quest.main([qid, "next"]); capsys.readouterr()
    quest.main([qid])
    assert f"idea: {d / 'idea.md'}" in capsys.readouterr().out
    quest.main(["new", "Plain", "--quest"])
    pid = next(fm["id"] for _, fm in quest.load_quests(qdir) if fm["title"] == "Plain")
    quest.main([pid, "start"]); capsys.readouterr()
    quest.main([pid])
    assert "idea:" not in capsys.readouterr().out


def test_history_counts_the_last_ten_explored_ideas(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    quest.main(["new", "Never explored"]); capsys.readouterr()
    quest.main(["history"])
    assert "explored ideas" not in capsys.readouterr().out
    qdir, a = _at_choose(tmp_path, monkeypatch, capsys, "Started then dropped")
    quest.main([a, "start", "--chore"]); quest.main([a, "abandon", "changed my mind"])
    _, b = _at_choose(tmp_path, monkeypatch, capsys, "Dropped at the gate")
    quest.main([b, "abandon", "not worth it"])
    _, c = _at_choose(tmp_path, monkeypatch, capsys, "Parked")
    quest.main([c, "defer"])
    _, e = _idea(tmp_path, monkeypatch, "Still going")
    quest.main([e, "explore"]); capsys.readouterr()
    quest.main(["history"])
    assert "explored ideas, last 10: 1 started, 1 deferred, 1 abandoned, 1 exploring" in capsys.readouterr().out
    quest.main(["history", "--all", "--limit", "1"])
    assert "explored ideas, last 10: 1 started, 1 deferred, 1 abandoned, 1 exploring" in capsys.readouterr().out


# --- docs -------------------------------------------------------------------------------------------------

def test_goal_brief_and_explore_name_the_interview_reference():
    """The interview rules live once, in interview.md; goal, brief, and explore point at it."""
    assert (REFERENCES / "interview.md").is_file()
    for name in ("goal.md", quest.BRIEF, "explore.md"):
        assert "interview.md" in (REFERENCES / name).read_text(), name
    goal = (REFERENCES / "goal.md").read_text()
    assert "Options seen" not in goal and "interview: explore" not in goal and "idea.md" in goal


def test_measures_doc_exists_and_readme_links_it():
    text = (ROOT / "docs" / "measures.md").read_text()
    for word in ("abandon", "pushback", "--from", "Clarification", "rounds"):
        assert word in text, word
    assert "docs/measures.md" in (ROOT / "README.md").read_text()
