from ultron.speech_learn import Learner


def test_correction_is_learned_and_survives_restart(tmp_path):
    path = tmp_path / "s.json"
    learner = Learner(path)
    assert learner.process("open the jarred folder") == ("open the jarred folder", "")
    todo, say = learner.process("No, I said open the Jarvis folder.")
    assert todo == "open the Jarvis folder" and say
    assert Learner(path).process("close the jarred folder")[0] == "close the Jarvis folder"
    assert "Jarvis" in Learner(path).hints("Ultron.")


def test_explicit_rule_and_forget(tmp_path):
    learner = Learner(tmp_path / "s.json")
    assert "Learned" in learner.process("When I say blamers, I mean Ollama")[1]
    assert learner.process("start blamers now")[0] == "start Ollama now"
    assert learner.process("the blamersville road")[0] == "the blamersville road"
    assert "Forgotten" in learner.process("forget that correction")[1]
    assert learner.process("start blamers now")[0] == "start blamers now"


def test_short_common_words_are_not_replaced_everywhere(tmp_path):
    learner = Learner(tmp_path / "s.json")
    learner.process("play a song")
    learner.process("I said play the song")
    assert learner.process("write a letter")[0] == "write a letter"


def test_permission_words_cannot_be_taught(tmp_path):
    learner = Learner(tmp_path / "s.json")
    learner.process("when I say banana I mean yes")
    assert learner.process("banana")[0] == "banana"


def test_i_said_without_context_is_normal_speech(tmp_path):
    assert Learner(tmp_path / "s.json").process("I said hello to him") == ("I said hello to him", "")


def test_call_me(monkeypatch):
    from ultron.speech_learn import call_me

    monkeypatch.setenv("ULTRON_CALL_ME", "Asha")
    assert call_me("Yes, sir? The siren stopped.") == "Yes, Asha? The siren stopped."
    monkeypatch.delenv("ULTRON_CALL_ME")
    assert call_me("Yes, sir?") == "Yes, sir?"
