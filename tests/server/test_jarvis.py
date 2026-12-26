"""Fast answers, hand-over of tasks, progress updates, hands-free activation."""

import sys
import time

import numpy as np
import pytest

if sys.platform != "win32":
    pytest.skip("Windows only", allow_module_level=True)

from ultron import ultron_desktop as d
from ultron.server import assistant_tools as at
from ultron.server import claude_mode as cm
from ultron.server import task_handoff as th
from ultron.server import ultron_brain as b


@pytest.fixture(autouse=True)
def quiet(monkeypatch, tmp_path):
    monkeypatch.setattr(b, "log_action", lambda *a: None)
    monkeypatch.setattr(cm, "log_action", lambda *a: None)
    monkeypatch.setattr(cm, "_State", type("S", (cm._State,), {}))
    monkeypatch.setattr(cm, "_load", lambda: {"allowed": [str(tmp_path)], "current": str(tmp_path)})
    monkeypatch.setenv("ULTRON_CALL_ME", "")
    at.pop_events()


# -- yes


class Mod:
    def __init__(self, seconds):
        self.seconds = seconds

    def execute(self, action, args):
        time.sleep(self.seconds)
        return "Opened it."


def test_yes_is_never_met_with_silence():
    draft = {"action": "x", "args": {}}
    assert b._do_now("c", Mod(0), draft) == "Opened it."
    t = time.time()
    assert b._do_now("c", Mod(0.8), draft, patience=0.2) == "On it, sir."
    assert time.time() - t < 0.5
    time.sleep(1)
    assert [e["text"] for e in at.pop_events()] == ["Opened it."]


@pytest.mark.parametrize("said", ["Yes.", "Yes, go ahead.", "no", "Okay", "Cancel.", "yes sir"])
def test_short_answers_are_acted_on_at_once(said):
    assert d._QUICK.match(said)


@pytest.mark.parametrize("said", ["Yes but wait for me", "No idea", "Open it in Chrome", "okay what is the time", "Lost vein"])
def test_longer_sentences_are_heard_to_the_end(said):
    assert not d._QUICK.match(said)


def test_when_an_answer_is_awaited():
    assert d._ASKED.search("I'd like to open github.com. Say yes to open it, or cancel.")
    assert d._ASKED.search("Which would you prefer?")
    assert not d._ASKED.search("Chrome is open, sir.")


# -- claps


def clap(at_s, total=1.4, strength=0.5):
    rng = np.random.default_rng(1)
    x = rng.normal(0, 0.002, int(total * d.SR))
    for t in at_s:
        n = int(0.05 * d.SR)
        i = int(t * d.SR)
        x[i : i + n] += strength * rng.normal(0, 0.5, n) * np.exp(-np.arange(n) / (0.008 * d.SR))
    return (x.clip(-1, 1) * 32767).astype(np.int16)


def test_two_claps_wake_it_but_not_one_or_three():
    assert d.double_clap(clap([0.2, 0.6]))
    assert d.double_clap(clap([0.1, 0.35], strength=0.5))
    assert not d.double_clap(clap([0.3]))
    assert not d.double_clap(clap([0.1, 0.4, 0.7]))
    assert not d.double_clap(clap([]))


# -- handing work to Claude


def test_a_task_is_announced_then_started_after_yes(monkeypatch, tmp_path):
    started = []
    monkeypatch.setattr(cm, "_start", lambda task: started.append(task) or "On it, sir.")
    b._run_tool_raw("t", "do_task", {"task": "make a landing page for my bakery"}, "make me a landing page")
    draft = b._DRAFTS.pop("t")
    assert tmp_path.name in draft["say"] and "landing page for my bakery" in draft["say"] and not started
    assert b._approved("t", draft, "Yes. Yes, proceed.") == "On it, sir."
    assert started == ["make a landing page for my bakery"]


def test_no_task_without_an_approved_folder(monkeypatch):
    monkeypatch.setattr(cm, "_load", lambda: {"allowed": [], "current": ""})
    assert "No folder" in th.run("do_task", {"task": "build a small game"}, "")


def test_claudes_question_goes_back_to_claude(monkeypatch, tmp_path):
    said, tasks = [], []
    monkeypatch.setattr(cm, "_say", said.append)
    monkeypatch.setattr(cm, "_run", lambda task, folder: "Claude is done. Blue or green? I would pick blue. Shall I?")
    cm._work("x", tmp_path)
    monkeypatch.setattr(cm, "_start", lambda task: tasks.append(task) or "ok")
    assert cm.handle("blue") == "ok" and tasks == ["blue"]
    assert cm.handle("what is the weather") is None  # and then Lostvayne is back


def test_progress_is_spoken_in_claudes_words(monkeypatch):
    said = []
    monkeypatch.setattr(cm, "_say", said.append)
    u = cm._Updates()
    tool = {"type": "tool_use", "name": "Read", "input": {"file_path": "a/b.py"}}
    talk = {"type": "text", "text": "The page has **no** menu yet, so I'm adding one."}
    u.see({"message": {"content": [talk, tool]}})
    assert not said  # too soon after the start
    u.last -= 60
    u.see({"message": {"content": [talk]}})
    assert not said  # could be the final answer
    u.see({"message": {"content": [tool]}})
    assert said == ["The page has no menu yet, so I'm adding one."]
    u.over.set()


def test_only_checked_skills_can_be_read(monkeypatch, tmp_path):
    lib = tmp_path / "lib"
    good, bad = tmp_path / "repos" / "good", tmp_path / "repos" / "bad"
    for p in (lib / ".claude-plugin", good, bad):
        p.mkdir(parents=True)
    (lib / ".claude-plugin" / "plugin.json").write_text("{}")
    (lib / "catalogue.tsv").write_text(f"good\tdoes good\t{good.as_posix()}/SKILL.md\n")
    monkeypatch.setenv("ULTRON_SKILLS_DIR", str(lib))
    work = tmp_path / "work"
    work.mkdir()
    assert cm.decide("Read", {"file_path": str(good / "SKILL.md")}, work)[0]
    assert cm.decide("Read", {"file_path": str(good / "refs" / "a.md")}, work)[0]
    assert not cm.decide("Read", {"file_path": str(bad / "SKILL.md")}, work)[0]
    assert not cm.decide("Read", {"file_path": str(good / ".." / "bad" / "SKILL.md")}, work)[0]
    assert not cm.decide("Write", {"file_path": str(good / "SKILL.md")}, work)[0]


def test_switching_to_an_approved_folder_by_name(monkeypatch, tmp_path):
    for name in ("OpenJarvis", "Lostvayne-work", "secret-stuff"):
        (tmp_path / name).mkdir()
    ok = [str(tmp_path / "OpenJarvis"), str(tmp_path / "Lostvayne-work")]
    monkeypatch.setattr(cm, "_load", lambda: {"allowed": ok, "current": ok[0]})
    monkeypatch.setattr(cm, "_candidates", lambda: [p for p in tmp_path.iterdir()])
    monkeypatch.setattr(cm, "_choose", lambda name: f"CHOSE {cm.find_folder(name).name}")
    monkeypatch.setattr(cm, "_start", lambda task: f"TASK {task}")
    assert cm.handle("Claude mode, work in Lostvayne work") == "CHOSE Lostvayne-work"
    assert cm.handle("switch to OpenJarvis.") == "CHOSE OpenJarvis"
    assert cm.handle("work on the login page bug").startswith("TASK")
    assert cm.handle("work in secret stuff today").startswith("TASK")  # not approved: never entered silently


def test_the_old_name_is_never_said():
    from ultron.ultron_voice import spoken

    for text in ("Open http://localhost:5173/ultron now", "I am Ultron.", "It is in E:/Projects/OpenUltron", "Lostvayne online."):
        assert "ltron" not in spoken(text) and "Lost Vein" in spoken(text)


def test_the_filmed_dragon_is_used_for_every_mood():
    from ultron import orb_dragon
    from ultron.orb_window import label

    for mood in orb_dragon.MOODS:
        assert orb_dragon.icon(mood, 64).size == (64, 64)
    assert label(150, 30).shape == (30, 150, 4)
