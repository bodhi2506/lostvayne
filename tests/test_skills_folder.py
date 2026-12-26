"""The skills in the repository: complete, licensed, listed, and nothing in them that acts by itself."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / ".claude" / "skills"
LOCK = json.loads((ROOT / "skills-lock.json").read_text(encoding="utf-8"))["skills"]
SKILLS = sorted(p.parent for p in FOLDER.glob("*/SKILL.md"))


def _head(skill: Path) -> str:
    text = (skill / "SKILL.md").read_text(encoding="utf-8")
    assert text.startswith("---"), skill.name
    return text.split("---", 2)[1]


def test_every_folder_is_a_skill_with_a_source():
    folders = {p.name for p in FOLDER.iterdir() if p.is_dir()}
    assert folders == {s.name for s in SKILLS} == set(LOCK) | {"lostvayne-orchestrator", "picture-maker"}


@pytest.mark.parametrize("skill", SKILLS, ids=lambda p: p.name)
def test_a_skill_is_only_advice(skill):
    head = _head(skill)
    assert re.search(rf"^name: *[\"']?{re.escape(skill.name)}[\"']?\s*$", head, re.M) and re.search(r"^description:", head, re.M)
    assert not re.search(r"^(allowed-tools|hooks)\s*:", head, re.M), "may not allow itself anything"
    assert not re.search(r"(^|\s)!`[^`]+`", (skill / "SKILL.md").read_text(encoding="utf-8")), "may not run a command while it is loaded"
    assert not list(skill.rglob("hooks.json")) and not list(skill.rglob(".mcp.json"))


@pytest.mark.parametrize("name", sorted(LOCK))
def test_a_licence_comes_with_it(name):
    own = FOLDER / name / "LICENSE.txt"
    licence = own if own.is_file() else ROOT / ".claude" / "licenses" / (LOCK[name]["source"].replace("/", "_") + ".txt")
    assert re.search(r"MIT License|Apache License", licence.read_text(encoding="utf-8")[:400])


def test_the_list_names_all_of_them_and_every_link_leads_somewhere():
    text = (FOLDER / "README.md").read_text(encoding="utf-8")
    for s in SKILLS:
        assert f"[{s.name}]({s.name}/SKILL.md)" in text
    for link in re.findall(r"\]\((?!https?:)([^)#]+)\)", text):
        assert (FOLDER / link).exists(), link


def test_the_orchestrator_only_names_what_is_there():
    text = (FOLDER / "lostvayne-orchestrator" / "SKILL.md").read_text(encoding="utf-8")
    table = text.split("## 1.", 1)[1].split("## 2.", 1)[0]
    named = set(re.findall(r"`([a-z0-9]+(?:-[a-z0-9]+)+|ponytail|humanizer)`", table))
    assert named and named <= {s.name for s in SKILLS}


def test_lostvayne_uses_them_when_you_have_no_library(monkeypatch, tmp_path):
    from ultron.server import claude_mode

    monkeypatch.setenv("ULTRON_SKILLS_DIR", "")
    monkeypatch.setattr(claude_mode.Path, "home", lambda: tmp_path)
    assert claude_mode.skills_dir() == ROOT / ".claude"
    cmd = claude_mode.command("claude", None)
    assert cmd[cmd.index("--plugin-dir") + 1] == str(ROOT / ".claude")
    ok, _ = claude_mode.decide("Read", {"file_path": str(FOLDER / "ponytail" / "SKILL.md")}, tmp_path)
    assert ok and not claude_mode.decide("Read", {"file_path": str(ROOT / "src" / "ultron" / "modes.py")}, tmp_path)[0]
    assert not claude_mode.decide("Write", {"file_path": str(FOLDER / "ponytail" / "SKILL.md")}, tmp_path)[0]
    mine = tmp_path / "mine"
    (mine / ".claude-plugin").mkdir(parents=True)
    (mine / ".claude-plugin" / "plugin.json").write_text("{}")
    monkeypatch.setenv("ULTRON_SKILLS_DIR", str(mine))
    assert claude_mode.skills_dir() == mine
