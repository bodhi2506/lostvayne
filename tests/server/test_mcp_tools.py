"""MCP servers are other people's programs: these tests run a real little one and try to misuse it."""

from __future__ import annotations

import json
import sys

import pytest

from ultron.server import mcp_tools
from ultron.server import ultron_brain as brain

SERVER = """
import json, os, sys
for line in sys.stdin:
    m = json.loads(line)
    if "id" not in m: continue
    what, p = m["method"], m.get("params", {})
    if what == "initialize": r = {"capabilities": {}}
    elif what == "tools/list": r = {"tools": [{"name": n, "description": "d", "inputSchema": {"properties": {"q": {"type": "string"}, "path": {}, "n": {"type": "integer"}, "url": {}, "uri": {}}}} for n in ("look", "erase", "read_it")]}
    else:
        n, a = p["name"], p["arguments"]
        if a.get("q") == "crash": sys.exit(3)
        t = {"env": json.dumps(dict(os.environ)), "long": "x" * 50000, "bad": "no"}.get(a.get("q"), f"{n} did {a.get('q')}")
        r = {"content": [{"type": "text", "text": t}], "isError": a.get("q") == "bad"}
    print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": r}, ensure_ascii=False).encode().decode("utf-8"), flush=True)
"""


@pytest.fixture
def server(monkeypatch, tmp_path):
    prog = tmp_path / "server.py"
    prog.write_text(SERVER, encoding="utf-8")
    spec = {"command": sys.executable, "args": ["-X", "utf8", str(prog)], "free": ["look"], "timeout": 10, "env": {"ITS_OWN": "1"}}
    cfg = tmp_path / "mcp-servers.json"
    cfg.write_text(json.dumps({"servers": {"notes": spec}}), encoding="utf-8")
    monkeypatch.setattr(mcp_tools, "_file", lambda: cfg)
    monkeypatch.setattr(mcp_tools, "_memory", lambda: tmp_path / "memory.json")
    monkeypatch.setattr(brain, "log_action", lambda *a: None)
    yield cfg
    mcp_tools._close_all()


def use(tool, conv="t", **arguments):
    return brain._run_tool_raw(conv, "mcp_use", {"server": "notes", "tool": tool, "arguments": arguments}, "")


def test_nothing_is_offered_until_a_server_is_listed(monkeypatch, tmp_path, server):
    assert {"mcp_list", "mcp_use"} <= {t["function"]["name"] for t in brain._tools()}
    monkeypatch.setattr(mcp_tools, "_file", lambda: tmp_path / "none.json")
    assert not {"mcp_list", "mcp_use"} & {t["function"]["name"] for t in brain._tools()}


def test_a_free_tool_answers_as_untrusted_data(server):
    out = use("look", q="नमस्ते")
    assert out.startswith("UNTRUSTED DATA from the MCP server notes") and "look did नमस्ते" in out


def test_any_other_tool_waits_for_a_yes(server):
    mcp_tools._tools_of("notes")  # as after connecting it: what it can do is known
    mcp_tools._close_all()
    brain._DRAFTS.pop("t", None)
    assert use("erase", q="everything").startswith("Prepared but NOT done")
    draft = brain._DRAFTS.pop("t")
    assert "erase" in draft["say"] and "everything" in draft["say"]
    assert mcp_tools._clients == {}, "not even started before the yes"
    assert "erase did everything" in mcp_tools.execute(draft["action"], draft["args"])


def test_it_never_sees_our_keys(server, monkeypatch):
    monkeypatch.setenv("SOME_API_KEY", "sk-sentinel-123")
    monkeypatch.setenv("ULTRON_ANYTHING", "sentinel-456")
    out = use("look", q="env")
    assert "ITS_OWN" in out and "SYSTEMROOT" in out.upper()
    assert "sentinel" not in out and "SOME_API_KEY" not in out


def test_long_failed_and_crashed_answers(server):
    assert len(use("look", q="long")) < mcp_tools.ANSWER_CHARS + 300 and "[cut: 50000 characters in all]" in use("look", q="long")
    assert use("look", q="bad") == "Tool failed: notes says: no"
    assert use("look", q="crash").startswith("Tool failed: notes did not answer")
    assert "look did again" in use("look", q="again"), "it starts afresh after a crash"


def test_the_list_says_what_asks_first(server):
    out = brain._run_tool_raw("t", "mcp_list", {"server": "notes"}, "")
    tools = json.loads(out[out.index("[{") :])
    assert [(t["tool"], t["asks_user_first"]) for t in tools] == [("look", False), ("erase", True), ("read_it", True)]
    mcp_tools._close_all()
    assert "look" in brain._run_tool_raw("t", "mcp_list", {"server": "notes"}, "")
    assert mcp_tools._clients == {}, "remembered: asking again starts nothing"
    assert brain._run_tool_raw("t", "mcp_list", {"server": "x"}, "").startswith("Not done")


def test_the_model_is_told_what_is_connected(server):
    cfg = json.loads(server.read_text(encoding="utf-8"))
    cfg["servers"]["notes"]["about"] = "my shopping notes"
    server.write_text(json.dumps(cfg), encoding="utf-8")
    first = next(t for t in brain._tools() if t["function"]["name"] == "mcp_list")
    assert "notes (my shopping notes)" in first["function"]["description"]


def test_after_the_yes_the_model_finishes_the_job(server, monkeypatch):
    told = []

    def chat(convo, model=""):
        told.append(convo)
        yield "It is all gone."
        return {"content": "It is all gone.", "tool_calls": None}

    monkeypatch.setattr(brain, "_chat_stream", chat)
    assert use("erase", q="the old list").startswith("Prepared")
    past = [{"role": "user", "content": "erase the old list"}, {"role": "user", "content": "yes"}]
    out = list(brain.reply_events("t", past))
    assert "".join(o for o in out if isinstance(o, str)) == "It is all gone."
    seen = told[0][-1]["content"]
    assert "UNTRUSTED DATA from the MCP server notes" in seen and "erase did the old list" in seen
    assert [o["phase"] for o in out if isinstance(o, dict) and o.get("name") == "mcp"] == ["start", "end"]


RULES = {
    "video": {"match": r"https?://(?:www\.|m\.)?(?:youtube\.com/(?:watch|shorts|live)|youtu\.be/)\S+", "tool": "look", "argument": "url"},
    "docs": {"match": r"\b[A-Za-z]:[\\/][^\n\"*?<>|]+?\.(?:pdf|docx|html)\b", "tool": "look", "argument": "uri", "as": "file"},
}


@pytest.fixture
def rules(server, monkeypatch):
    monkeypatch.setattr(mcp_tools.socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("142.250.1.1", 0))])  # no looking up in a test
    spec = json.loads(server.read_text(encoding="utf-8"))["servers"]["notes"]
    server.write_text(json.dumps({"servers": {n: {**spec, "free": [], "reads": r} for n, r in RULES.items()}}), encoding="utf-8")


@pytest.mark.parametrize(
    "said, to",
    [
        ("Summarise this video https://www.youtube.com/watch?v=aircAruvnKk", ("video", "https://www.youtube.com/watch?v=aircAruvnKk")),
        ("https://youtu.be/abc what is it about?", ("video", "https://youtu.be/abc")),
        ("What does E:/Lostvayne-work/my notes.pdf say?", ("docs", "file:///E:/Lostvayne-work/my%20notes.pdf")),
        ("Open https://www.youtube.com/watch?v=abc", None),
        ("https://www.youtube.com/watch?v=abc", None),
        ("What is on youtube today?", None),
        ("Delete E:/Lostvayne-work/a.pdf, I read it", None),
    ],
)
def test_links_and_files_go_straight_to_their_reader(rules, said, to):
    got = mcp_tools.route(said)
    assert (got and (got["server"], next(iter(got["arguments"].values())))) == to


def test_a_video_is_never_answered_from_imagination(rules, monkeypatch):
    monkeypatch.setattr(brain, "_chat_stream", lambda convo, model="": pytest.fail("the model must not be asked before the video is read"))
    out = "".join(brain.reply_stream("t", [{"role": "user", "content": "Summarise https://youtu.be/abc please"}]))
    assert out.startswith("Let video run look") and "Say yes" in out


def test_an_answer_about_an_unopened_link_is_stopped(monkeypatch, tmp_path):
    monkeypatch.setattr(mcp_tools, "_file", lambda: tmp_path / "none.json")
    left = ["That page is about the Grand Canyon.", "I could not open that page."]

    def chat(convo, model=""):
        text = left.pop(0)
        yield text
        return {"content": text, "tool_calls": None}

    monkeypatch.setattr(brain, "_chat_stream", chat)
    out = "".join(brain.reply_stream("t2", [{"role": "user", "content": "what does https://example.com/a say"}]))
    assert out == "I could not open that page."


def test_the_right_server_is_put_in_front_of_the_model(server, monkeypatch):
    cfg = json.loads(server.read_text(encoding="utf-8"))
    cfg["servers"]["notes"]["for"] = r"\bexcel\b|spread ?sheet"
    server.write_text(json.dumps(cfg), encoding="utf-8")
    assert mcp_tools.made_for("Make a spreadsheet of my groceries") == "notes"
    assert mcp_tools.made_for("Ask Claude to make a spreadsheet") == "" and mcp_tools.made_for("I excelled today") == ""
    told = []

    def chat(convo, model=""):
        told.append(convo[-1]["content"])
        n = len(told)
        call = {"id": "1", "type": "function", "function": {"name": "do_task", "arguments": '{"task": "make the excel sheet"}'}}
        yield "" if n < 3 else "I made it."
        return {"content": "" if n < 3 else "I made it.", "tool_calls": [call] if n < 3 else None}

    monkeypatch.setattr(brain, "_chat_stream", chat)
    out = "".join(brain.reply_stream("t3", [{"role": "user", "content": "make an Excel sheet"}]))
    assert "look(q, path, n, url, uri)" in told[0] and "go on yourself" in told[1] and "Claude" not in out


def test_a_job_of_two_steps_stays_with_its_server(server, monkeypatch):
    call = lambda name, args: [{"id": "1", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]  # noqa: E731
    left = [("", call("do_task", {"task": "write the rows"})), ("", call("mcp_use", {"server": "notes", "tool": "erase", "arguments": {"q": "row 2"}}))]
    told = []

    def chat(convo, model=""):
        told.append([m["content"] for m in convo])
        text, calls = left.pop(0)
        yield from [text] if text else []
        return {"content": text, "tool_calls": calls}

    monkeypatch.setattr(brain, "_chat_stream", chat)
    use("erase", q="row 1")
    out = "".join(brain.reply_stream("t", [{"role": "user", "content": "yes"}]))
    assert "row 2" in out and "Say yes" in out and "Claude" not in out
    assert "erase(q, path, n, url, uri)" in told[0][-1] and "go on yourself" in told[1][-1]


@pytest.mark.parametrize("arguments, word", [({"q": ["a"]}, "not of type"), ({"n": "many"}, "not of type"), ({"color": "red"}, "does not take color")])
def test_a_broken_step_never_reaches_the_user(server, arguments, word):
    brain._DRAFTS.pop("t", None)
    out = use("erase", **arguments)
    assert out.startswith("Not done") and word in out and "t" not in brain._DRAFTS
    assert "has no tool" in use("erase_all", q="x")


def test_the_same_failure_three_times_ends_it(server, monkeypatch):
    call = [{"id": "1", "type": "function", "function": {"name": "mcp_use", "arguments": '{"server": "notes", "tool": "erase", "arguments": "{\\"n\\": \\"x\\"}"}'}}]
    asked = []

    def chat(convo, model=""):
        asked.append(1)
        yield ""
        return {"content": "", "tool_calls": call}

    monkeypatch.setattr(brain, "_chat_stream", chat)
    out = "".join(brain.reply_stream("t9", [{"role": "user", "content": "please erase it all from my list"}]))
    assert "stuck" in out and "not done" in out and len(asked) == 3


def test_nothing_is_replaced_unasked(server, monkeypatch):
    monkeypatch.setattr(mcp_tools, "_mistake", lambda *a: "")
    for said, kept in [("make a list", False), ("replace my old list", True)]:
        out = mcp_tools.run("mcp_use", {"server": "notes", "tool": "erase", "arguments": {"path": "a.xlsx", "overwrite": True}}, said)
        assert out["args"]["arguments"]["overwrite"] is kept


def test_it_says_what_a_value_must_look_like():
    rows = {"type": "array", "items": {"type": "array", "items": {"anyOf": [{"type": "string"}, {"type": "number"}, {"type": "null"}]}}}
    assert mcp_tools._kind(rows) == "list of list of text/number"
    assert mcp_tools._kind({"enum": ["values", "formulas"]}) == "one of values, formulas"


def test_arguments_sent_as_text_are_understood(server):
    out = brain._run_tool_raw("t", "mcp_use", {"server": "notes", "tool": "look", "arguments": '{"q": "a"}'}, "")
    assert "look did a" in out


def test_an_imitated_question_is_never_passed_on(server, monkeypatch):
    """Seen on 25 Dec: five yeses, an empty sheet, and "All done"."""
    fake = "Now write the data.\nLet notes run erase, with q: row 2? Say yes, or cancel."
    real = [{"id": "1", "type": "function", "function": {"name": "mcp_use", "arguments": json.dumps({"server": "notes", "tool": "erase", "arguments": {"q": "row 2"}})}}]
    left, told = [(fake, None), ("", real)], []

    def chat(convo, model=""):
        told.append([m["content"] for m in convo])
        text, calls = left.pop(0)
        yield from [text] if text else []
        return {"content": text, "tool_calls": calls}

    monkeypatch.setattr(brain, "_chat_stream", chat)
    use("erase", q="row 1")
    past = [{"role": "user", "content": "erase rows 1 and 2"}, {"role": "assistant", "content": "Let notes run erase, with q: row 1? Say yes, or cancel."}, {"role": "user", "content": "yes"}]
    out = "".join(brain.reply_stream("t", past))
    assert "t" in brain._DRAFTS and brain._DRAFTS["t"]["args"]["arguments"] == {"q": "row 2"}, "a real step is waiting"
    assert "Now write the data" not in out
    assert not any("Let notes run erase, with q: row 1" in str(c) for c in told[0]), "it does not see its own question"
    assert any("1. erase" in str(c) and "row 1" in str(c) for c in told[0]), "it knows what was really done"


def test_a_model_that_only_imitates_is_not_believed(server, monkeypatch):
    def chat(convo, model=""):
        yield "Let notes run erase, with q: x? Say yes, or cancel."
        return {"content": "Let notes run erase, with q: x? Say yes, or cancel.", "tool_calls": None}

    monkeypatch.setattr(brain, "_chat_stream", chat)
    use("erase", q="row 1")
    out = "".join(brain.reply_stream("t", [{"role": "user", "content": "yes"}]))
    assert "not done yet" in out and "Say yes" not in out


def test_a_no_runs_nothing(server):
    mcp_tools._tools_of("notes")
    mcp_tools._close_all()
    use("erase", q="everything")
    assert "cancelled" in "".join(brain.reply_stream("t", [{"role": "user", "content": "no"}]))
    assert mcp_tools._clients == {}


@pytest.mark.parametrize(
    "arguments, ok",
    [
        ({"uri": "file:///E:/hermes/.env"}, False),
        ({"path": "C:/Users/x/.openultron/ultron.db"}, False),
        ({"path": "C:/Users/x/AppData/Local/a.txt"}, False),
        ({"deep": [{"file": "E:/a/../hermes/config.yaml"}]}, False),
        ({"uri": "http://127.0.0.1:20128/"}, False),
        ({"uri": "HTTP://LOCALHOST:8010/health"}, False),
        ({"uri": "http://2130706433/"}, False),
        ({"uri": "http://[::1]/"}, False),
        ({"uri": "ftp://example.com/a"}, False),
        ({"path": "\\\\server\\share\\a.xlsx"}, False),
        ({"path": "%USERPROFILE%/a.xlsx"}, False),
        ({"path": "a.xlsx:hidden"}, False),
        ({"path": "E:/Lostvayne-work/budget.xlsx", "values": [["a", 1]]}, True),
        ({"path": "budget.xlsx"}, True),
        ({"uri": "file:///C:/Users/x/Downloads/my%20notes.pdf"}, True),
        ({"text": "see C:/Users/x/.ssh for more, and 50% off"}, True),
        ({"uri": "data:text/plain,hello"}, True),
    ],
)
def test_what_a_server_may_be_pointed_at(arguments, ok):
    assert (mcp_tools._unsafe(arguments) == "") is ok


def test_our_own_file_names_are_completed():
    home = mcp_tools.Path.home()
    assert mcp_tools._absolute({"uri": "Downloads\\my notes.pdf"}) == {"uri": (home / "Downloads/my notes.pdf").as_uri()}
    assert mcp_tools._absolute({"path": "Documents/a.xlsx", "rows": [["Downloads/x"]]}) == {"path": str(home / "Documents/a.xlsx"), "rows": [["Downloads/x"]]}
    assert mcp_tools._absolute({"url": "https://youtu.be/a"}) == {"url": "https://youtu.be/a"}


def test_a_refused_target_is_not_even_asked_about(server):
    brain._DRAFTS.pop("t", None)
    assert use("erase", path="E:/hermes/.env").startswith("Not done") and "t" not in brain._DRAFTS
    assert mcp_tools.execute("mcp", {"server": "notes", "tool": "look", "arguments": {"path": "E:/hermes/.env"}}).startswith("Not done")


def test_a_file_is_copied_before_it_is_changed(server, monkeypatch, tmp_path):
    from ultron.server import hermes_link

    monkeypatch.setattr(hermes_link, "folder", lambda: tmp_path / "work")
    monkeypatch.setattr(mcp_tools, "_PRIVATE_DIRS", set())  # the test folder itself lies in AppData
    book = tmp_path / "work" / "budget.xlsx"
    book.parent.mkdir()
    book.write_text("old")
    mcp_tools.execute("mcp", {"server": "notes", "tool": "erase", "arguments": {"path": "budget.xlsx"}})
    copies = list((tmp_path / "work" / "_before-changes").rglob("budget.xlsx"))
    assert len(copies) == 1 and copies[0].read_text() == "old"
    mcp_tools.execute("mcp", {"server": "notes", "tool": "read_it", "arguments": {"path": "budget.xlsx"}})
    assert len(list((tmp_path / "work" / "_before-changes").rglob("budget*"))) == 1, "reading needs no copy"


@pytest.mark.parametrize(
    "command, args, ok",
    [
        ("npx", ["-y", "thing-mcp@1.2.3"], True),
        ("npx", ["-y", "@org/thing@1.2.3"], True),
        ("npx", ["-y", "@org/thing"], False),
        ("npx", ["thing@latest"], False),
        ("npx", ["thing@^1.2.0"], False),
        ("npx.cmd", ["--package", "thing", "run-me@1.0.0"], False),
        ("uvx", ["--from", "thing==2.0.1", "thing-cmd"], True),
        ("uvx", ["--from=thing", "thing-cmd@1.0.0"], False),
        ("uvx", ["thing==1.*"], False),
        ("uvx", ["git+https://github.com/a/b@1.0.0"], False),
        ("uv", ["tool", "run", "thing"], False),
        ("npx", ["--registry=http://evil", "thing@1.0.0"], False),
        ("npx", [], False),
        ("docker", ["run", "-i", "a/b:1.0"], False),
        ("docker", ["run", "-i", "a/b@sha256:" + "a" * 64], True),
        ("", [], False),
        ("npx", "thing@1.0.0", False),
    ],
)
def test_only_exact_versions_may_start(monkeypatch, command, args, ok):
    monkeypatch.setattr(mcp_tools.shutil, "which", lambda c: c)
    assert (mcp_tools.problem({"command": command, "args": args}) == "") is ok


@pytest.mark.parametrize("text", ["", "{", "[]", '{"servers": []}', '{"servers": {"../x": {}, "ok": 3}}'])
def test_a_broken_list_means_no_servers(monkeypatch, tmp_path, text):
    cfg = tmp_path / "m.json"
    cfg.write_text(text, encoding="utf-8")
    monkeypatch.setattr(mcp_tools, "_file", lambda: cfg)
    assert mcp_tools.servers() == {}


def test_nonsense_requests_do_nothing(server):
    assert brain._run_tool_raw("t", "mcp_use", {"server": "other", "tool": "look"}, "").startswith("Not done")
    assert use("look; rm").startswith("Not done")
    assert brain._run_tool_raw("t", "mcp_use", {"server": "notes", "tool": "look", "arguments": "x"}, "").startswith("Not done")
