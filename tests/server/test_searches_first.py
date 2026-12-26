"""A web search before the answer costs seconds: only for what may have changed."""

import pytest

from ultron.server import ultron_brain as brain


@pytest.fixture
def searched(monkeypatch):
    done = []
    monkeypatch.setattr(brain, "_run_tool", lambda conv, name, args, said="": done.append(name) or "found")
    return done


@pytest.mark.parametrize(
    "said",
    ["How many legs does a spider have?", "Where is Peru?", "Who is Albert Einstein?", "How much water should I drink?", "What is the temperature of the sun?", "Why is the sea salty?",
     "How many days has a leap year?", "What is the result of 12 times 12?", "Who wrote Hamlet?", "When is it better to use a list?", "What does opportunity cost mean?",
     "What is a heart rate monitor?", "Tell me one fact about the moon", "How do I share a folder?"],
)  # fmt: skip
def test_what_never_changes_is_answered_at_once(searched, said):
    assert brain._prefetch("t", said) is None and searched == []


@pytest.mark.parametrize(
    "said",
    ["Who won the match yesterday?", "What is the latest news?", "How much does an iPhone 17 cost?", "How much is a kilo of gold?", "Who is the prime minister of the UK?", "Who's the CEO of Google?",
     "What is the exchange rate of the euro?", "When is Diwali?", "How many people live in India?", "What is the score of the India game?", "Bitcoin price", "Who is India's cricket captain?",
     "What happened in Kolkata today?", "Tell me the election results", "population of Japan"],
)  # fmt: skip
def test_what_may_have_changed_is_looked_up(searched, said):
    assert brain._prefetch("t", said) == "found" and searched == ["web_search"]


def test_the_weather_has_its_own_source(searched):
    brain._prefetch("t", "What is the weather in London tomorrow?")
    assert searched == ["get_weather"]
