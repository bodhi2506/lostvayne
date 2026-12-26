"""Files that several parts of Lostvayne read and write at once are never half, never lost, and never taken for empty."""

from __future__ import annotations

import json
import threading
import time

import pytest

from ultron import safe_file
from ultron.safe_file import read_json, write_json


def test_missing_and_broken_are_none_but_locked_is_an_error(tmp_path, monkeypatch):
    f = tmp_path / "a.json"
    assert read_json(f) is None
    f.write_text("{half", encoding="utf-8")
    assert read_json(f) is None
    f.write_text("[1]", encoding="utf-8")
    assert read_json(f) is None
    write_json(f, {"name": "Lostvayne ভালো"})
    assert read_json(f) == {"name": "Lostvayne ভালো"} and [p.name for p in tmp_path.iterdir()] == ["a.json"]
    monkeypatch.setattr(safe_file.time, "sleep", lambda s: None)
    monkeypatch.setattr(type(f), "read_text", lambda *a, **k: (_ for _ in ()).throw(PermissionError("busy")))
    with pytest.raises(PermissionError):
        read_json(f)


def test_two_writers_and_a_reader(tmp_path):
    f, done, seen = tmp_path / "a.json", threading.Event(), []
    write_json(f, {"n": 0, "long": "x" * 60000})

    def reader():
        while not done.is_set():
            d = read_json(f)
            seen.append(d is not None and len(d["long"]) == 60000)
            time.sleep(0.002)

    def writer(k):
        for i in range(25):
            write_json(f, {"n": k * 100 + i, "long": "x" * 60000})

    look, write = threading.Thread(target=reader), [threading.Thread(target=writer, args=(k,)) for k in (1, 2)]
    [t.start() for t in (look, *write)]
    [t.join() for t in write]
    done.set()
    look.join()
    assert seen and all(seen), "a reader saw half a file"
    assert [p.name for p in tmp_path.iterdir()] == ["a.json"]


def test_a_failed_write_leaves_the_old_file(tmp_path):
    f = tmp_path / "a.json"
    write_json(f, {"n": 1})
    with pytest.raises(TypeError):
        write_json(f, {"n": object()})
    assert read_json(f) == {"n": 1} and [p.name for p in tmp_path.iterdir()] == ["a.json"]


def test_learned_words_survive_a_file_that_cannot_be_read(tmp_path, monkeypatch):
    """This used to empty the list, and the next correction then saved the empty list."""
    from ultron import speech_learn

    path = tmp_path / "speech.json"
    write_json(path, {"fixes": {"lost pain": "Lostvayne"}, "words": ["Kolkata"]})
    ear = speech_learn.Learner(path)
    assert ear.fixes and ear.words == ["Kolkata"]
    ear._seen = -1.0
    monkeypatch.setattr(speech_learn, "read_json", lambda p: (_ for _ in ()).throw(PermissionError("busy")))
    ear._sync()
    assert ear.fixes == {"lost pain": "Lostvayne"} and ear._seen == -1.0  # it will look again
    monkeypatch.undo()
    path.write_text("{half", encoding="utf-8")
    ear._sync()
    assert ear.fixes == {"lost pain": "Lostvayne"} and ear.words == ["Kolkata"]
    ear._save()
    assert json.loads(path.read_text(encoding="utf-8"))["words"] == ["Kolkata"]
    path.unlink()
    ear._sync()
    assert ear.fixes == {} and ear.words == []  # removed on purpose
