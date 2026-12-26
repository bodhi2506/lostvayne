"""Plain questions take the short way; anything with a tool, the user or today in it takes the long one."""

import pytest

from ultron.server import ultron_brain as brain


@pytest.mark.parametrize(
    "said, plain",
    [("How many legs does a spider have?", True), ("Why is the sky blue?", True), ("Tell me one fact about the moon", True), ("What is a good name for a black cat?", True), ("Who painted the Mona Lisa?", True),
     ("Explain photosynthesis in one sentence", True), ("What is on my calendar?", False), ("Open Chrome", False), ("What is the weather in London?", False), ("Who is the prime minister of India?", False),
     ("How do I turn up the volume?", False), ("What does this error mean?", False), ("What can you do for me?", False), ("Send an email to Riya", False), ("Is Chrome open?", False), ("Yes, go ahead", False),
     ("What is the latest news?", False), ("What is https://example.com about?", False), ("Remind me at five", False)],
)  # fmt: skip
def test_fast_lane_is_only_for_plain_questions(said, plain):
    assert brain._is_plain(said) is plain


@pytest.fixture
def model(monkeypatch):
    asked = []

    def answers(*pieces):
        def short(body):
            asked.append(body)
            for p in pieces:
                if isinstance(p, Exception):
                    raise p
                yield {"content": p}

        monkeypatch.setattr(brain, "_first_to_answer", short)

    def long(convo, name=""):
        asked.append("long")
        yield "The long way."
        return {"role": "assistant", "content": "The long way."}

    monkeypatch.setattr(brain, "_chat_stream", long)
    monkeypatch.setattr(brain, "_prefetch", lambda conv, said: None)
    answers.asked = asked
    return answers


def ask(said="How many legs does a spider have?"):
    return "".join(x for x in brain.reply_events("lane", [{"role": "user", "content": said}]) if isinstance(x, str)).strip()


def test_fast_lane_answers_without_tools(model):
    model("Eight", " legs", ", sir.")
    assert ask() == "Eight legs, sir." and "tools" not in model.asked[0] and len(model.asked) == 1
    assert len(model.asked[0]["messages"][0]["content"]) < 1600


@pytest.mark.parametrize("pieces", [("LOOK", "UP"), ("**LOOKUP**",), ("I should look for that, since the user", " asks."), (OSError("away"),), ("",), ("<tool_call>",)])
def test_fast_lane_hands_over_without_a_word(model, pieces):
    model(*pieces)
    assert ask() == "The long way." and model.asked[-1] == "long"


def test_fast_lane_never_starts_twice(model):
    model("A spider has eight legs, and ", OSError("cut"))
    with pytest.raises(OSError):
        ask()
    assert "long" not in model.asked, "half an answer is not followed by a second one"


def test_fast_lane_leaves_an_open_question_alone(model, monkeypatch):
    model("Nonsense.")
    monkeypatch.setitem(brain._DRAFTS, "lane", {"kind": "pc", "say": "Shall I?", "action": "x", "args": {}, "mod": "nowhere"})
    assert ask() == "The long way."


@pytest.mark.parametrize("said, thinking", [("I should look for cat naming ideas online, since the user is", True), ("The user wants a name", True), ("I need to give one fact.", True), ("I like the name Onyx.", False), ("A cookie remembers the user.", False)])
def test_spoken_thoughts_are_noticed(said, thinking):
    assert bool(brain._THINKS_ALOUD.match(said)) is thinking
