"""Lets Lostvayne hand real work to Claude without the user entering Claude mode.

The user hears what will be done and where, and says yes before it starts. From
then on Claude mode's own rules apply (approved folder only, a click per command).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "do_task",
            "description": "Hand a real piece of work to Claude, which works on the user's PC: create or change files, "
            "documents, code, websites or designs, fix or analyse a project, organise a folder. Not for questions, web "
            "searches, opening apps or anything another tool does.",
            "parameters": {
                "type": "object",
                "properties": {
                    "task": {
                        "type": "string",
                        "description": "The complete task in the user's own terms, with every detail they gave",
                    }
                },
                "required": ["task"],
            },
        },
    }
]
NAMES = {t["function"]["name"] for t in TOOLS}


def run(name: str, args: dict[str, Any], said: str) -> Any:
    from ultron.server import claude_mode as cm

    task = re.sub(r"\s+", " ", str(args.get("task") or said)).strip()[:2000]
    if len(task.split()) < 3:
        return "Ask the user what exactly should be done."
    if cm._State.busy:
        return f"Claude is still busy with: {cm._State.task[:120]}. Tell the user it can start after that."
    current = cm._load()["current"]
    if not current or not cm.is_allowed(Path(current)):
        return "No folder is approved yet. Tell the user to say: Claude mode, work in, and the folder's name."
    return {
        "confirm": f"I can have Claude do this in the {Path(current).name} folder: {task[:220].rstrip('. ')}. "
        "Say yes to start, or cancel.",
        "action": "start",
        "args": {"task": task},
    }


def execute(action: str, args: dict[str, Any]) -> str:
    from ultron.server import claude_mode as cm

    with cm._lock:
        return cm._start(args["task"])
