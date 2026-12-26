"""The list on the page follows earlier talks, and shows nothing that is private, dangerous or half a sentence."""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from ultron import context_memory, suggest

NOW = datetime(2026, 12, 27, 9, 30)


@pytest.fixture
def day(tmp_path, monkeypatch):
    monkeypatch.setenv("ULTRON_CONTEXT_DIR", str(tmp_path))
    monkeypatch.setattr(context_memory, "keeps_talks", lambda: True)

    def write(name, *said):
        (tmp_path / context_memory.TALKS).mkdir(exist_ok=True)
        (tmp_path / context_memory.TALKS / f"{name}.md").write_text("# A day\n" + "".join(f"\n{t} You: {s}\nLostvayne: An answer.\n" for t, s in said), encoding="utf-8")

    return write


def texts():
    return [i["text"] for i in suggest.suggestions(NOW)]


def test_without_talks_it_offers_our_own(day):
    assert texts() == list(suggest.OURS[:4]) and all(i["why"] == "" for i in suggest.suggestions(NOW))


def test_it_goes_on_with_the_last_topic(day):
    day("2026-12-26", ("20:10", "Hey Lostvayne, search GitHub for voice activity detection."))
    first = suggest.suggestions(NOW)[0]
    assert first == {"text": "Tell me more about voice activity detection", "why": "yesterday"}
    day("2026-12-27", ("09:25", "how does a heat pump work"))
    assert suggest.suggestions(NOW)[0] == {"text": "Tell me more about heat pump", "why": "just now"}
    assert "Search GitHub for voice activity detection" in texts(), "and the one before is still offered"


def test_what_is_asked_often_or_at_this_hour_comes_first(day):
    for d in (20, 22, 24):
        day(f"2026-12-{d}", ("09:20", "What are my reminders today?"), ("22:00", f"Who painted picture number {d}?"))
    day("2026-12-26", ("23:00", "Explain photosynthesis to me"))
    s = suggest.suggestions(NOW)
    assert s[1]["text"] == "What are my reminders today?" and s[1]["why"] == "you ask this often" and len(s) == 4
    assert len({i["text"] for i in s}) == 4


@pytest.mark.parametrize(
    "said",
    ["Delete the old backup folder", "What does that mean?", "Send an email to Riya now", "What is my bank balance today?", "Yes, go ahead", "What time is it now?", "the setup now sir Lost", "Open https://example.com please",
     "Search for the password of the router", "Open", "What is on 1234567 street"],
)  # fmt: skip
def test_some_things_are_never_offered(day, said):
    day("2026-12-26", ("09:20", said))
    assert texts() == [*texts()] and not any(i["why"] for i in suggest.suggestions(NOW))


def test_forgotten_or_not_kept_talks_are_gone(day, monkeypatch, tmp_path):
    day("2026-12-26", ("20:10", "Search GitHub for voice activity detection"))
    monkeypatch.setattr(context_memory, "keeps_talks", lambda: False)
    assert not any(i["why"] for i in suggest.suggestions(NOW))
    monkeypatch.setattr(context_memory, "keeps_talks", lambda: True)
    (tmp_path / context_memory.TALKS / "2026-12-26.md").unlink()
    (tmp_path / context_memory.TALKS / "notes of mine.md").write_text("09:00 You: Search GitHub for secret things\n", encoding="utf-8")
    assert not any(i["why"] for i in suggest.suggestions(NOW)) and json.dumps(suggest.suggestions(NOW))
