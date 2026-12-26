"""Finding a file by voice: read-only, one folder, one request at a time, and nothing leaves the PC."""

from __future__ import annotations

import asyncio
import builtins
import logging
import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from ultron import find_file as f



@pytest.fixture(autouse=True)
def work(tmp_path, monkeypatch, network_alarm):
    root = tmp_path / "work"
    for name in ("Budget_2026.xlsx", "holiday plan.docx", "letters/Letter to Riya v1.docx", "letters/Letter to Riya v2.docx", "papers/1611.09405.pdf",
                 "weekend-photos/Beach.jpg", "Electricity bill March.pdf", "cloud-keys.env", "passwords.txt", ".hidden plan.docx", "_before-changes/holiday plan.docx"):  # fmt: skip
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text("private words", encoding="utf-8")
    monkeypatch.setenv("ULTRON_FIND_FOLDER", str(root))
    return root


def names(a: f.Answer) -> list[str]:
    return [x["name"] for x in a.files]


@pytest.mark.parametrize(
    "said, name",
    [("Find the budget 2026 file.", "Budget_2026.xlsx"), ("Hey Lost Vein, where is my holiday plan document?", "holiday plan.docx"),
     ("find the file called budget twenty twenty six", "Budget_2026.xlsx"), ("Can you please find a PDF called electricity bill", "Electricity bill March.pdf"),
     ("look for the beach photo", "Beach.jpg"), ("find the holliday plan file", "holiday plan.docx")],
)  # fmt: skip
def test_a_clear_name_is_found_with_its_path(work, said, name):
    a = f.Desk().hear(said)
    assert (a.state, names(a)) == ("done", [name]) and a.heard == said.strip()
    assert Path(a.files[0]["path"]).is_relative_to(work.resolve())


def test_similar_names_are_asked_about_and_it_waits(work):
    d = f.Desk()
    a = d.hear("find the letter to Riya file")
    assert a.state == "clarifying" and names(a) == ["Letter to Riya v1.docx", "Letter to Riya v2.docx"] and a.wait == 60
    assert d.look().state == "clarifying"
    assert names(d.hear("the second one")) == ["Letter to Riya v2.docx"] and d.look().state == "done"
    for said, n in (("number one", 1), ("2", 2), ("version two", 2), ("the last one", 2), ("letter to Riya version one", 1)):
        d.hear("find the letter to Riya file")
        assert names(d.hear(said)) == [f"Letter to Riya v{n}.docx"], said
    first = d.hear("find the letter to Riya file").id
    assert names(d.pick(first, 2)) == ["Letter to Riya v2.docx"] and d.pick(first, 1).state == "idle"


def test_the_same_name_in_two_places_is_a_question_too(work):
    (work / "old").mkdir()
    (work / "old" / "holiday plan.docx").write_text("x")
    a = f.Desk().hear("find the holiday plan file")
    assert a.state == "clarifying" and {x["where"] for x in a.files} == {"", "old"}


@pytest.mark.parametrize("said", ["Find the file.", "find a file called", "find the file called um", "where is my file?", "find the file named the"])
def test_no_usable_name_means_please_again_never_a_guess(said):
    d = f.Desk()
    a = d.hear(said)
    assert a.state == "clarifying" and not a.files and "again" in a.message
    assert names(d.hear("Holiday plan")) == ["holiday plan.docx"]


def test_a_loose_match_is_only_a_question():
    d = f.Desk()
    a = d.hear("find the hoody clan file")
    assert a.state in ("clarifying", "done") and (a.state == "clarifying" or not a.files)
    a = d.hear("find the elastic city bell file")
    if a.files:
        assert a.state == "clarifying" and names(d.hear("yes")) == names(a)


def test_nothing_that_fits_is_said_plainly():
    a = f.Desk().hear("find the submarine manual file")
    assert a.state == "done" and a.files == [] and "no file" in a.message


@pytest.mark.parametrize("said", ["cancel", "Stop.", "never mind", "none of them", "no"])
def test_cancel_ends_it(said):
    d = f.Desk()
    d.hear("find the letter to Riya file")
    assert d.hear(said).state == "idle" and d.hear("the second one").state == "idle", "an answer to nothing"


def test_a_question_ends_by_itself_after_a_minute():
    now = [100.0]
    d = f.Desk(lambda: now[0])
    first = d.hear("find the letter to Riya file")
    now[0] += 59
    assert d.look().state == "clarifying"
    now[0] += 2
    assert d.look().state == "idle" and d.pick(first.id, 1).state == "idle" and d.hear("number one").state == "idle"


def test_three_answers_nobody_understands_end_it():
    d = f.Desk()
    d.hear("find the letter to Riya file")
    assert [d.hear(x).state for x in ("purple", "what is the weather", "hm")] == ["clarifying", "clarifying", "idle"]


@pytest.mark.parametrize("how", ["cancel", "another"])
def test_a_late_result_belongs_to_nobody(monkeypatch, how):
    d, started, go, got = f.Desk(), threading.Event(), threading.Event(), []
    real = f._names

    def slow(root, alive):
        if not started.is_set():
            started.set()
            go.wait(5)
        return real(root, alive)

    monkeypatch.setattr(f, "_names", slow)
    t = threading.Thread(target=lambda: got.append(d.hear("find the budget 2026 file")))
    t.start()
    assert started.wait(5) and d.look().state == "thinking"
    after = d.cancel() if how == "cancel" else d.hear("find the holiday plan file")
    go.set()
    t.join(5)
    assert got[0].state == "idle" and got[0].files == [] and d.look() == after


def test_cancel_does_not_wait_for_a_repeated_search(monkeypatch):
    d, started, go = f.Desk(), threading.Event(), threading.Event()
    d.hear("find the file")
    monkeypatch.setattr(f, "_names", lambda root, alive: started.set() or go.wait(5) or [])
    t = threading.Thread(target=d.hear, args=("holiday plan",))
    t.start()
    assert started.wait(5)
    at = time.monotonic()
    assert d.cancel().state == "idle" and time.monotonic() - at < 1
    go.set()
    t.join(5)
    assert d.look().state == "idle"


@pytest.mark.parametrize("name", ["../secret", "C:\\Windows\\win.ini", "/etc/passwd", "a/b", "file.txt:hidden", "back slash users", "x" * 81])
def test_a_place_instead_of_a_name_is_refused(name):
    with pytest.raises(f.Refused):
        f.run("find_file", {"name": name, "kind": ""})
    assert f.Desk().hear(f"find the file called {name}").state == "blocked"


@pytest.mark.parametrize("action, args", [("open_file", {"name": "a", "kind": ""}), ("delete", {}), ("find_file", {"name": "a"}), ("find_file", {"name": 3, "kind": ""}),
                                          ("find_file", {"name": "a", "kind": "exe"}), ("find_file", {"name": "a", "kind": "", "folder": "C:/"})])  # fmt: skip
def test_only_one_action_with_exact_details(action, args):
    with pytest.raises(f.Refused):
        f.run(action, args)


@pytest.mark.parametrize("said", ["find the cloud keys file", "find the passwords file", "find the hidden plan file"])
def test_key_files_and_hidden_ones_do_not_exist_for_it(said):
    assert not {"cloud-keys.env", "passwords.txt", ".hidden plan.docx"} & set(names(f.Desk().hear(said)))


@pytest.mark.skipif(sys.platform != "win32", reason="junctions are a Windows thing")
def test_a_link_out_of_the_folder_is_not_followed(work, tmp_path, monkeypatch):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "treasure map.pdf").write_text("x")
    import _winapi

    _winapi.CreateJunction(str(outside), str(work / "shortcut"))
    assert f.Desk().hear("find the treasure map file").files == []
    monkeypatch.setenv("ULTRON_FIND_FOLDER", str(work / "shortcut"))
    assert f.Desk().hear("find the treasure map file").state == "blocked"


def test_a_missing_folder_is_blocked(monkeypatch, tmp_path):
    monkeypatch.setenv("ULTRON_FIND_FOLDER", str(tmp_path / "nowhere"))
    assert f.Desk().hear("find the budget file").state == "blocked"


def test_nothing_is_opened_changed_or_logged(work, monkeypatch, caplog, capsys):
    before = {p: p.stat().st_mtime_ns for p in work.rglob("*")}

    def never(*a, **k):
        raise AssertionError("opened something")

    with monkeypatch.context() as mp:
        for where, what in ((builtins, "open"), (os, "startfile"), (subprocess, "Popen"), (Path, "open"), (Path, "read_text"), (Path, "read_bytes")):
            mp.setattr(where, what, never, raising=False)
        caplog.set_level(logging.DEBUG)
        d = f.Desk()
        for said in ("find the budget 2026 file", "find the letter to Riya file", "number one", "find the file", "cancel", "find the file called a/b"):
            d.hear(said)
    assert before == {p: p.stat().st_mtime_ns for p in work.rglob("*")}
    out = capsys.readouterr()
    assert caplog.text == "" and out.out == "" and out.err == ""


@pytest.mark.parametrize("said", ["What is the weather in London?", "Open Chrome", "find a good restaurant", "search for cats", "find the file online", "the second one",
                                  "remember that the file is late", "where is Paris"])  # fmt: skip
def test_other_sentences_are_left_alone(said):
    assert f.Desk().hear(said).state == "idle"


def test_a_name_cannot_disguise_itself(work):
    (work / "report\u202egpj.exe").write_text("x")
    a = f.Desk().hear("find the report file")
    assert all("\u202e" not in x["name"] + x["path"] for x in a.files)


# -- the alarm itself ----------------------------------------------------------------------------------------------------------


def _raw():
    with socket.socket() as s:
        s.connect(("127.0.0.1", 9))


def _httpx():
    import httpx

    httpx.get("http://127.0.0.1:20128/", timeout=1)


def _by_name():
    socket.create_connection(("example.invalid", 80), 1)


def _asyncio():
    asyncio.run(asyncio.wait_for(asyncio.open_connection("127.0.0.1", 9), 3))


def _udp():
    with socket.socket(type=socket.SOCK_DGRAM) as s:
        s.sendto(b"x", ("192.0.2.1", 53))


@pytest.mark.parametrize("attempt", [_raw, _httpx, _by_name, _asyncio, _udp])
def test_every_kind_of_call_sets_off_the_alarm(network_alarm, attempt):
    try:
        attempt()
    except BaseException:  # as code that swallows it would
        pass
    assert network_alarm.tried, "not noticed"
    network_alarm.tried.clear()


def test_a_server_of_the_test_itself_is_allowed(network_alarm):
    with socket.socket() as s, socket.socket() as c:
        s.bind(("127.0.0.1", 0))
        s.listen(1)
        c.connect(s.getsockname())
    asyncio.run(asyncio.sleep(0))
    assert network_alarm.tried == []
