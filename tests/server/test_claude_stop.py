"""Outside Claude mode, "stop Claude" once became an offer to close the whole Claude app."""

import pytest

from ultron.server import claude_mode as cm


@pytest.fixture(autouse=True)
def idle(monkeypatch):
    for name, value in {"on": False, "busy": False, "pending": None, "lent": 0.0, "proc": None}.items():
        monkeypatch.setattr(cm._State, name, value)


@pytest.mark.parametrize("said", ["stop Claude", "Cancel Claude.", "kill claude", "What is Claude doing?", "is Claude done"])
def test_nothing_to_stop_is_said_plainly(said):
    assert cm.handle(said).startswith("Claude has no task running")


@pytest.mark.parametrize("said", ["close Claude", "stop the music", "stop the job", "open Chrome"])
def test_other_requests_pass_through(said):
    assert cm.handle(said) is None


def test_a_running_task_is_stopped(monkeypatch):
    monkeypatch.setattr(cm._State, "busy", True)
    monkeypatch.setattr(cm._State, "task", "a sheet")
    monkeypatch.setattr(cm._State, "cancelled", False)
    assert "a sheet" in cm.handle("What is Claude doing?")
    assert cm.handle("stop Claude") == "Cancelling Claude's task." and cm._State.cancelled
