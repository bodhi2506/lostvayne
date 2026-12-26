"""Set up an installed Hermes Agent to work with Lostvayne. Safe to run again.

  .venv/Scripts/python.exe scripts/connect_hermes.py

Uses Hermes's own "config set" command. No keys are needed or stored: Hermes uses
the same local model router as Lostvayne (OmniRoute, only reachable on this PC).
"""

import re
import subprocess
import sys

from ultron.server import claude_mode as cm
from ultron.server import hermes_link as h

SETTINGS = {
    # the thinking: Lostvayne's router and its free models
    "model.provider": "custom",
    "model.base_url": "http://127.0.0.1:20128/v1",
    "model.default": "ultron-free",
    "model.context_length": "131072",
    # the user decides: every command and script asks first
    "approvals.mode": "manual",
    "approvals.tools.terminal": "ask",
    "approvals.tools.execute_code": "ask",
    "approvals.timeout": "120",
    # nothing about its use is sent to its makers
    "telemetry.shared_metrics.enabled": "false",
    "telemetry.shared_metrics.send": "false",
}

# Key files stay unread: whatever Hermes reads goes to an online model.
UNREAD = ("cloud-keys", ".openultron", ".encryption-key", "credentials", ".env", ".omniroute")


def add_unread_rules() -> bool:
    """Written straight into config.yaml: "config set" splits names at the dots."""
    f = h.home() / "config.yaml"
    text = f.read_text(encoding="utf-8")
    m = re.search(r"^approvals:.*\n(?:(?:[ \t].*)?\n)*?(?P<pad>[ \t]+)tools:[ \t]*\n(?P<in>[ \t]+)\S", text, re.M)
    if not m:
        return False
    lines = [f'{m["in"]}"{tool}(path=*{name}*)": deny\n' for tool in ("read_file", "search_files") for name in UNREAD]
    new = "".join(line for line in lines if line not in text)
    at = m.start("in")
    if new:
        f.with_suffix(".yaml.before-lostvayne").write_text(text, encoding="utf-8")
        f.write_text(text[:at] + new + text[at:], encoding="utf-8")
    return True


def main() -> int:
    program = h.exe()
    if program is None:
        print("Hermes is not installed yet.")
        return 1
    work = h.folder()
    work.mkdir(exist_ok=True)
    bad = 0
    for key, value in SETTINGS.items():
        r = subprocess.run(
            [program, "config", "set", key, value], env=h._env(work), capture_output=True, encoding="utf-8",
            errors="replace", timeout=120,
        )  # fmt: skip
        print("ok    " if r.returncode == 0 else "FAILED", key, "=", value)
        if r.returncode:
            bad += 1
            print("      ", (r.stderr or r.stdout).strip()[-300:])
    done = add_unread_rules()
    bad += not done
    print("ok    " if done else "FAILED", "key files are never read")
    print("changes files in:", h.reach(), "| new files go to:", work, "(approved)" if cm.is_allowed(work) else "(NOT approved yet)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
