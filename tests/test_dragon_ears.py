"""The floating dragon once answered its own voice, on and on, after two claps (26 Dec 2026)."""

from __future__ import annotations

import time
from types import SimpleNamespace

import numpy as np
import pytest

from ultron import ultron_desktop as d


@pytest.fixture
def ears(monkeypatch):
    monkeypatch.setattr(d, "Learner", lambda: SimpleNamespace(process=lambda t: (t, ""), fixes={}))
    mouth = SimpleNamespace(voiced="", recent="", last_spoke=time.time(), stops=0, said=[], speaking=False, drop=lambda: None)
    mouth.stop = lambda: setattr(mouth, "stops", mouth.stops + 1)
    mouth.say = mouth.said.append
    e = d.Ears(SimpleNamespace(s={}, mouth=mouth, conversing=True, brain=SimpleNamespace(busy=False, asked=""), holding=False, held=("", 0.0), set_state=lambda s: None))
    e.spoke = lambda text: (setattr(mouth, "voiced", text), setattr(mouth, "recent", text))
    return e


@pytest.mark.parametrize(
    "said, heard",
    [
        ("Yes, Bobby?", "Yes."),
        ("Yes, Bobby?", "Yes, voting."),
        ("Yes, Chrome is open.", "Yes, Chrome is open"),
        ("I'm here, Bobby. What would you like me to do?", "what would you like me to do"),
        ("One moment, sir.", "One moment."),
    ],
)
def test_it_does_not_answer_its_own_voice(ears, said, heard):
    ears.spoke(said)
    assert not ears._meant(heard)


@pytest.mark.parametrize("heard", ["Yeah.", "Okay, thank you.", "Oh my god.", "Thank you.", "Bye", "Hmm", "Hello."])
def test_small_talk_is_not_a_question(ears, heard):
    ears.spoke("It is evening in London.")
    assert not ears._meant(heard)


def test_a_yes_counts_only_after_a_yes_or_no_question(ears):
    for asked, counts in [
        ("Shall I close one of them?", True),
        ("Download it into E? That is at most 5 megabytes. Say yes to start, or cancel.", True),
        ("Yes, Bobby?", False),
        ("I'm here. What would you like me to do?", False),
        ("Chrome is open.", False),
    ]:
        ears.spoke(asked)
        assert ears._awaited() is counts, asked
    ears.spoke("Shall I close it?")
    ears.app.mouth.last_spoke = time.time() - 100
    assert not ears._awaited()


def test_an_echo_never_approves_anything(ears):
    ears.spoke("Shall I close one of them?")
    assert ears._quick_answer("Yes.") and not ears._quick_answer("Shall I")
    ears.spoke("Delete three files? Say yes to delete them, or cancel.")
    assert not ears._quick_answer("Yes.") and not ears._quick_answer("yes cancel")
    assert ears._meant("Yes."), "a moment later, without the echo, a yes is a yes"


@pytest.mark.parametrize("heard", ["What is the time in London?", "Open Chrome", "and what about tomorrow"])
def test_real_questions_are_heard(ears, heard):
    ears.spoke("It is ten past two, sir.")
    assert ears._meant(heard) and ears._begins(heard)


@pytest.mark.parametrize("heard", ["Stop.", "stop stop", "bas", "Quiet", "trains are stop Bobby", "Enough!", "chup"])
def test_stop_is_understood_even_over_its_voice(ears, heard):
    ears.spoke("Shops are closing, and the trains are still running.")
    assert ears._says_stop(heard)


def test_its_own_stop_is_not_yours(ears):
    ears.spoke("Say stop when you have heard enough.")
    assert not ears._says_stop("you have heard enough")
    assert not ears._says_stop("Shops are closing")


def test_stop_ends_the_conversation(ears):
    ears.spoke("Shall I close it?")
    ears._end("you said stop")
    assert ears.app.mouth.stops == 1 and not ears.app.conversing and not ears._awaited()


def test_nothing_answers_a_question_that_was_not_said_yet(ears):
    ears.spoke("Shall I close one of them?")
    ears.app.mouth.speaking = True
    assert not ears._awaited()
    ears.app.mouth.speaking, ears.app.brain.busy = False, True
    assert not ears._awaited()


@pytest.mark.parametrize("said", ["Wait a sec.", "wait", "Hold on a minute", "One second please", "Okay, wait a second, Bobby.", "hang on", "Just a moment.",
                                  "give me a minute", "ek minute", "ruko zara", "I'm talking to someone else", "Not you."])  # fmt: skip
def test_wait_a_sec_is_understood(ears, said):
    assert ears._says_hold(said)


@pytest.mark.parametrize("said", ["One moment, sir.", "Wait for the download and then open it", "How many seconds are in a day", "One second is how many milliseconds",
                                  "What is the minute hand", "Tell me about waiting"])  # fmt: skip
def test_ordinary_sentences_do_not_put_it_on_hold(ears, said):
    assert not ears._says_hold(said)


def test_on_hold_and_back(ears, monkeypatch):
    asked = []
    monkeypatch.setattr(ears, "_dispatch", lambda text, keep=False: asked.append(text))
    ears.app.brain.busy, ears.app.brain.asked = True, "Tell me a story"
    ears._hold()
    assert ears.app.holding and not ears.app.conversing and ears.app.mouth.stops == 1
    ears._back()
    assert asked == ["Tell me a story"] and not ears.app.holding and "back" in ears.app.mouth.said[0]
    ears.app.brain.busy = False
    ears._hold()
    ears._back()
    assert len(asked) == 1 and "listening" in ears.app.mouth.said[-1], "nothing was interrupted, so nothing is repeated"
    assert d._BACK.match("I'm back.") and d._BACK.match("Okay, you can continue now") and not d._BACK.match("He came back yesterday")


def test_a_tap_is_not_a_clap():
    def two(strength):
        x = np.random.default_rng(1).normal(0, 0.002, d.SR)
        for at in (0.2, 0.6):
            i, n = int(at * d.SR), int(0.03 * d.SR)
            x[i : i + n] += np.random.default_rng(2).normal(0, strength, n) * np.exp(-np.arange(n) / (0.006 * d.SR))
        return (np.clip(x, -1, 1) * 32767).astype(np.int16)

    assert d.double_clap(two(0.8)) and not d.double_clap(two(0.08))


def test_the_silence_after_a_sentence_is_cut():
    a, sr = d._trimmed(np.concatenate([np.ones(1000), np.zeros(9000)]).astype(np.float32), 1000)
    assert sr == 1000 and 1100 <= len(a) <= 1250
    assert len(d._trimmed(np.zeros(500, np.float32), 1000)[0]) == 500
