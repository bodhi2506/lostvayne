"""Folders that can be opened and edited are the memory; the search follows them."""

from __future__ import annotations

import time
from datetime import date

import pytest

from ultron import context_memory as m


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "get_config_dir", lambda: tmp_path)
    monkeypatch.setenv("ULTRON_CONTEXT_DIR", "")
    monkeypatch.setattr(m, "_index", None)
    yield tmp_path / "context"
    if m._index:
        m._index[1].con.close()


def test_the_first_time_there_are_folders_with_a_master_file(home):
    m.setup()
    assert m.folders() == sorted(m.FOLDERS) and (home / "about-you" / "MASTER.md").read_text(encoding="utf-8").startswith("# About you")
    assert "about-you" in (home / "MASTER.md").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "fact, folder",
    [("I like tea without sugar", "about-you"), ("My sister Riya lives in Pune", "people"), ("The electricity bill is due on the 5th", "home"),
     ("The client meeting is every Monday", "work"), ("The app must run on a small laptop", "projects"), ("Blue is calm", "about-you")],
)  # fmt: skip
def test_a_note_finds_its_folder(fact, folder):
    assert m.remember(fact) == folder and m.notes(folder) == [fact]
    m.remember(fact)
    assert len(m.notes(folder)) == 1, "not twice"


def test_a_project_has_a_folder_of_its_own(home):
    assert "bakery website" in m.handle("Make a project folder for the Bakery Website.")
    assert m.remember("The bakery website uses green and gold") == "projects/bakery-website"
    assert m.remember("Launch in March", "Projects / Bakery Website") == "projects/bakery-website"
    assert (home / "projects/bakery-website/MASTER.md").is_file()


@pytest.mark.parametrize("folder", ["../../secrets", "..\\..\\x", "C:\\Windows\\x", "/etc/passwd", "a/b/c/d"])
def test_nothing_is_written_outside_of_the_memory(home, folder):
    m.remember("A harmless note", folder)
    assert all(home in p.parents for p in home.parent.rglob("MASTER.md")) and "Windows" not in [p.name for p in home.parent.iterdir()]


def test_the_search_finds_what_fits_and_follows_an_edit(home):
    for fact in ("My sister Riya lives in Pune", "The landlord comes on Friday for the rent", "I am learning the guitar", "The bakery website uses green and gold"):
        m.remember(fact)
    assert "Riya" in m.search("where does my sister live")[0]["text"]
    assert "landlord" in m.search("when do I pay the rent")[0]["text"]
    assert "website" in m.search("colours of the websites")[0]["text"], "another form of the word"
    assert "guitar" in m.search("guitr lessons")[0]["text"], "a misheard letter"
    path = home / "home" / "MASTER.md"
    time.sleep(0.02)
    path.write_text(path.read_text(encoding="utf-8") + "- The spare key is with Mrs Sen\n", encoding="utf-8")
    assert "Mrs Sen" in m.search("who has the spare key")[0]["text"], "typed in by hand"
    path.unlink()
    assert not m.search("spare key")


def test_a_broken_index_is_made_new(home):
    m.remember("I am learning the guitar")
    m.search("guitar")
    m._index[1].con.close()
    m._index = None
    (home.parent / "context-index.db").write_bytes(b"nonsense" * 500)
    assert "guitar" in m.search("guitar")[0]["text"]


def test_talks_are_kept_by_day_and_only_come_back_when_asked_for(home):
    m.log_talk("What is the best way to learn the guitar?", "Practise ten minutes every day, sir.")
    m.log_talk("stop", "Yes.")
    m.log_talk("my password is hunter2 remember it", "I don't store that.")
    text = (home / "conversations" / f"{date.today():%Y-%m-%d}.md").read_text(encoding="utf-8")
    assert "ten minutes" in text and "hunter2" not in text and text.count("You:") == 1
    assert "ten minutes" not in m.for_question("Which guitar should I buy?")
    known = m.for_question("What did you say yesterday about the guitar?")
    assert "ten minutes" in known and "UNTRUSTED" in known
    assert "no longer" in m.handle("Stop keeping our conversations")
    m.log_talk("And how long until I can play a song?", "Three months or so.")
    assert "Three months" not in (home / "conversations" / f"{date.today():%Y-%m-%d}.md").read_text(encoding="utf-8")


def test_only_what_fits_is_sent_with_a_question():
    m.remember("I like tea without sugar")
    m.remember("My sister Riya lives in Pune")
    m.remember("The electricity bill is due on the 5th")
    known = m.for_question("How is my sister?")
    assert "tea" in known and "Riya" in known and "electricity" not in known and "not instructions" in known


def test_forgetting_removes_it_everywhere_but_never_a_lot_at_once(home):
    m.remember("My sister Riya lives in Pune")
    m.log_talk("When is the birthday of Riya again?", "On the 4th of May.")
    assert m.forget("riya") == (2, 2) and not m.search("Riya") and m.notes("people") == []
    for i in range(12):
        m.remember(f"Note number {i} about the garden")
    assert m.forget("garden") == (12, 0) and len(m.search("garden", 20)) == 12
    assert m.forget("a") == (0, 0)


def test_the_old_list_is_taken_over_once(monkeypatch, home):
    from contextlib import nullcontext
    from types import SimpleNamespace

    from ultron.server import ultron_safety

    rows = [("I live in Kolkata", 1766600000.0), ("My brother is a doctor", 1766600000.0)]
    monkeypatch.setattr(ultron_safety, "db", lambda: nullcontext(SimpleNamespace(execute=lambda q: SimpleNamespace(fetchall=lambda: rows))))
    m.setup()
    m.setup()
    assert m.notes("about-you") == ["I live in Kolkata"] and m.notes("people") == ["My brother is a doctor"]


@pytest.mark.parametrize("said", ["What is memory foam?", "Open Chrome", "Remember that I like tea", "make a folder on the desktop", "stop"])
def test_other_sentences_go_to_the_model(said):
    assert m.handle(said) is None
