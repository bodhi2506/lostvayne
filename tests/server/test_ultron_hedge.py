"""When the first model stalls or fails, a second one is asked and only one is heard."""

import json
import time
from contextlib import contextmanager

import pytest

from ultron.server import ultron_brain as b


def _line(text):
    return "data: " + json.dumps({"choices": [{"delta": {"content": text}}]})


@pytest.fixture()
def models(monkeypatch):
    plans, asked = {}, []

    class Reply:
        def __init__(self, plan):
            self.plan = plan

        def raise_for_status(self):
            if self.plan == "fail":
                raise RuntimeError("503")

        def iter_lines(self):
            delay, words = self.plan
            time.sleep(delay)
            yield from map(_line, words)
            yield "data: [DONE]"

    class Http:
        @contextmanager
        def stream(self, _method, _url, json, timeout):
            asked.append(json["model"])
            yield Reply(plans["hedge" if json["model"] == "hedge" else "main"])

    monkeypatch.setattr(b, "_HTTP", Http())
    monkeypatch.setattr(b, "HEDGE_MODEL", "hedge")
    monkeypatch.setattr(b, "HEDGE_S", 0.1)
    return plans, asked


def _said():
    return "".join(d["content"] for d in b._first_to_answer({"model": "main"}))


def test_fast_model_is_used_alone(models):
    plans, asked = models
    plans.update(main=(0, ["a", "b"]), hedge=(0, ["x"]))
    assert _said() == "ab" and asked == ["main"]


def test_stalled_model_loses(models):
    plans, asked = models
    plans.update(main=(0.6, ["slow"]), hedge=(0, ["x", "y"]))
    started = time.time()
    assert _said() == "xy" and time.time() - started < 0.5


def test_failed_model_is_replaced_at_once(models):
    plans, _ = models
    plans.update(main="fail", hedge=(0, ["x"]))
    assert _said() == "x"


def test_both_failing_raises(models):
    plans, _ = models
    plans.update(main="fail", hedge="fail")
    with pytest.raises(RuntimeError):
        _said()
