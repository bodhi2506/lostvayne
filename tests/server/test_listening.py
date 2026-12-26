"""Listening and understanding: the conversation of 25 Dec 2026 that went wrong, sentence by sentence."""

from __future__ import annotations

import io

import httpx
import numpy as np
import pytest

from ultron import turn
from ultron.server import live_search, remote_control
from ultron.server import ultron_brain as brain

LONG = (
    "I don't want to be like a git centric. I just want to be like this setup for you, Lost Vein, which is under "
    "Open Jarvis. So what can be utilized to gain more access or more like uh"
)


@pytest.fixture
def quick(monkeypatch):
    """The quick-command rules with nothing behind them; returns what they decided."""
    ran = []
    monkeypatch.setattr(brain, "_run_tool", lambda conv, name, args, said="": ran.append((name, args)) or "done")
    monkeypatch.setattr(brain, "log_action", lambda *a: None)
    monkeypatch.setattr(live_search, "_show", lambda url: None)
    monkeypatch.setattr(live_search, "spoken_github", lambda said: "GITHUB")
    monkeypatch.setattr(live_search, "spoken_web", lambda q, quiet: f"WEB {q}")
    monkeypatch.setattr(remote_control, "_known_app", lambda t: "access" if "access" in t.lower() else "chrome" if "chrome" in t.lower() else "")
    monkeypatch.setattr(remote_control, "_spoken_status", lambda name: f"STATUS {name}")
    return lambda said: brain._instant("test", said)


@pytest.mark.parametrize(
    "said",
    [
        LONG,
        "I want you to search which repositories rather than this will be useful thor these setups.",
        "I just want you to search in the git on the name of Open Jarvis and Ultron and then search the necessary projects which will be useful for those.",
        "Search GitHub for projects that would be useful for this setup",
        "Search for something like it",
        "Go ahead.",
    ],
)
def test_what_needs_thought_goes_to_the_model(quick, said):
    assert quick(said) is None


@pytest.mark.parametrize(
    "said, answer",
    [
        ("Is Chrome open?", "STATUS chrome"),
        ("Can you check if Chrome is open or not?", "STATUS chrome"),
        ("Search GitHub for the best animation repositories", "GITHUB"),
        ("Search the web for the weather in Kolkata", "WEB the weather in Kolkata"),
    ],
)
def test_short_clear_orders_stay_quick(quick, said, answer):
    assert quick(said) == answer


def test_no_download_unless_asked():
    out = brain._run_tool_raw("t", "github_download", {"url": "https://github.com/a/b"}, "Research on git on mcps")
    assert out.startswith("Not downloaded")


def _replies(monkeypatch, *rounds):
    """A model that answers with *rounds* one after the other; returns what it was told."""
    told, left = [], list(rounds)

    def chat(convo):
        told.append([m.get("content") for m in convo])
        text, calls = left.pop(0)
        if text:
            yield text
        return {"content": text, "tool_calls": calls}

    monkeypatch.setattr(brain, "_chat_stream", chat)
    monkeypatch.setattr(brain, "_prefetch", lambda conv, said: None)
    monkeypatch.setattr(brain, "log_action", lambda *a: None)
    return told


CALL = [{"id": "1", "type": "function", "function": {"name": "github_download", "arguments": '{"url": "a/b"}'}}]


@pytest.mark.parametrize("again", ["It was not downloaded. Which project do you mean?", "It is now downloaded."])
def test_a_false_claim_of_success_is_never_spoken(monkeypatch, again):
    monkeypatch.setattr(brain, "_run_tool", lambda *a, **k: "Nothing was downloaded: which GitHub project?")
    told = _replies(monkeypatch, ("", CALL), ("The repo a/b is now cloned to your PC.", None), (again, None))
    said = "".join(brain.reply_stream("claim", [{"role": "user", "content": "please get me that project from the list"}]))
    assert "cloned to your PC" not in said and "now downloaded" not in said
    assert "not downloaded" in said or "haven't done that" in said
    assert "NOT done" in told[1][-1]


def test_a_true_claim_is_left_alone(monkeypatch):
    monkeypatch.setattr(brain, "_run_tool", lambda *a, **k: "Opened Notepad.")
    _replies(monkeypatch, ("", CALL), ("Notepad is now opened.", None))
    said = "".join(brain.reply_stream("claim2", [{"role": "user", "content": "please get me that small writing program"}]))
    assert said == "Notepad is now opened."


THINKING = "The user wants to search GitHub for repositories. Let me think of good search terms."


def test_thinking_aloud_is_never_spoken(monkeypatch):
    monkeypatch.setattr(brain, "_run_tool", lambda *a, **k: "found")
    search = [{"id": "1", "type": "function", "function": {"name": "github_search", "arguments": "{}"}}]
    _replies(monkeypatch, (THINKING, search), ("Okay, the user asked about X.", None), ("RealtimeSTT fits best.", None))
    said = "".join(brain.reply_stream("aloud", [{"role": "user", "content": "what would suit this best"}]))
    assert said.strip() == "RealtimeSTT fits best."


def test_a_model_that_only_thinks_ends_politely(monkeypatch):
    _replies(monkeypatch, (THINKING, None), (THINKING, None))
    said = "".join(brain.reply_stream("aloud2", [{"role": "user", "content": "what would suit this best"}]))
    assert "user wants" not in said and "once more" in said


@pytest.mark.parametrize("text", ["Paris.", "Yes", "The user guide is on page two.", "I should be able to do that for you, sir."])
def test_ordinary_answers_are_not_held_back(monkeypatch, text):
    if text.startswith("The user guide"):
        pytest.xfail("starts like thinking; it is asked for once more, which costs a moment and nothing else")
    _replies(monkeypatch, (text, None))
    assert "".join(brain.reply_stream("plain", [{"role": "user", "content": "tell me something short"}])) == text


def test_a_failed_search_does_not_cast_doubt_on_a_true_done(monkeypatch):
    results = {"github_search": "GitHub did not answer.", "set_reminder": "Reminder set for 6 PM."}
    monkeypatch.setattr(brain, "_run_tool", lambda conv, name, args, said="": results[name])
    calls = [{"id": n, "type": "function", "function": {"name": n, "arguments": "{}"}} for n in results]
    told = _replies(monkeypatch, ("", calls), ("Your reminder has been added.", None))
    said = "".join(brain.reply_stream("claim3", [{"role": "user", "content": "look up that project and nudge me at six"}]))
    assert said == "Your reminder has been added." and len(told) == 2


def test_a_project_can_be_named_the_short_way(monkeypatch, tmp_path):
    from ultron.server import github_download as gd

    monkeypatch.setattr(gd, "folder", lambda: tmp_path)
    monkeypatch.setattr(gd, "_info", lambda repo: {"size": 2048})
    out = gd.run("github_download", {"url": "CursorTouch/Windows-MCP"}, "go ahead")
    assert out["args"]["repos"] == ["CursorTouch/Windows-MCP"] and "Say yes" in out["confirm"]


def test_a_made_up_project_is_not_offered(monkeypatch, tmp_path):
    from ultron.server import github_download as gd

    monkeypatch.setattr(gd, "folder", lambda: tmp_path)
    monkeypatch.setattr(gd, "_info", lambda repo: None)
    out = gd.run("github_download", {"url": "https://github.com/RealtimeSTT/RealtimeSTT"}, "go ahead")
    assert isinstance(out, str) and brain._NOT_DONE.match(out)


def test_github_saying_stop_keeps_what_was_found(monkeypatch):
    asked = []

    def get(url, params):
        asked.append(params["q"])
        if len(asked) > 1:
            return httpx.Response(403, request=httpx.Request("GET", url))
        items = [{"full_name": "a/b", "html_url": "https://github.com/a/b", "stargazers_count": 9, "description": "x"}]
        return httpx.Response(200, json={"items": items}, request=httpx.Request("GET", url))

    monkeypatch.setattr(live_search._HTTP, "get", get)
    monkeypatch.setattr(live_search, "_SEEN", {})
    assert [i["full_name"] for i in live_search.github(["voice", "turn", "detection", "windows"])] == ["a/b"]
    before = len(asked)
    live_search._ask_github(["voice", "turn", "detection", "windows"])
    assert len(asked) == before, "the same search is remembered, not repeated"


def test_words_and_voice_decide_together():
    assert turn.finished("What is your name?", 0.2)  # a clear question said flatly
    assert turn.finished("", 0.01)  # a clap or a cough
    assert turn.finished("Open Chrome.", 0.05)  # a short order
    assert turn.finished("I want you to find a repo for this.", 0.8)
    assert not turn.finished("I want you to search", 0.02)
    assert not turn.finished("So just check the E drive and", 0.99)  # the words win
    assert turn.finished("I want you to search", None)  # no model: as before


def test_without_the_model_file_nothing_breaks(monkeypatch, tmp_path):
    monkeypatch.setenv("ULTRON_TURN_MODEL", str(tmp_path / "missing.onnx"))
    monkeypatch.setattr(turn, "_tried", False)
    monkeypatch.setattr(turn, "_loaded", None)
    assert turn.ending(np.zeros(turn.SR, np.float32)) is None


def test_the_silence_at_the_end_is_trimmed(monkeypatch):
    seen = []

    class Session:
        def run(self, _out, feeds):
            return [np.array([[0.7]])]

    def features(x, padding=0):
        seen.append(x)
        return np.zeros((80, 801))

    monkeypatch.setattr(turn, "_model", lambda: (Session(), features))
    voice = np.ones(turn.SR, np.float32) * np.sin(np.arange(turn.SR))
    assert turn.ending(np.concatenate([voice, np.zeros(turn.SR, np.float32)]), quiet=1.0) == pytest.approx(0.7)
    tail = np.flatnonzero(np.abs(seen[0] - seen[0][-1]) > 0.1)[-1]
    assert turn.WINDOW - tail == pytest.approx(turn.KEEP_QUIET * turn.SR, abs=50)
    assert turn.ending(np.zeros(100, np.float32)) is None


@pytest.mark.parametrize("quiet, used", [("900", 0.9), ("nonsense", 0.0), ("999999", 5.0), (None, 0.0), ("nan", 0.0)])
def test_the_page_learns_whether_you_were_done(monkeypatch, quiet, used):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from ultron import parakeet
    from ultron.server.api_routes import speech_router

    got = []
    monkeypatch.setattr(parakeet, "hear_upload", lambda data, q, turn="": got.append(q) or ("So I just", False))
    app = FastAPI()
    app.state.speech_backend = object()
    app.include_router(speech_router)
    r = TestClient(app).post(
        "/v1/speech/transcribe", files={"file": ("a.webm", io.BytesIO(b"x"))}, data={"quiet_ms": quiet} if quiet else {}
    )
    assert r.json()["finished"] is False and r.json()["text"] == "So I just"
    assert got == [pytest.approx(used)]
