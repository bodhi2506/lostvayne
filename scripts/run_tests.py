"""The tests of the assistant itself, as GitHub runs them:   python scripts/run_tests.py [-x and other pytest options]

The framework underneath has thousands of tests of its own in the other folders; these are the ones about Lostvayne.
"""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORDS = ("modes", "launch_and", "jarvis", "claude_mode", "claude_stop", "ultron", "listening", "open_ear", "mute", "hands_off", "pilot", "hearing", "ears",
         "speech_learn", "hermes_link", "remote_control", "transcript", "mcp_tools", "safe_file", "skills_folder", "context_memory", "private_voice", "find_file", "hold_to_talk", "test_circle", "test_notch", "hold_keys", "voice_line", "searches_first", "fast_lane", "side_blade", "test_speaker", "test_suggest", "switch_off", "own_pictures")  # fmt: skip
FILES = sorted(str(p.relative_to(ROOT)) for d in ("tests", "tests/server") for p in (ROOT / d).glob("test_*.py") if any(w in p.name for w in WORDS))

if __name__ == "__main__":
    print(len(FILES), "files")
    sys.exit(subprocess.call([sys.executable, "-m", "pytest", "-q", *FILES, *sys.argv[1:]], cwd=ROOT, env={**os.environ, "ULTRON_TEST_ALARM": "1"}))  # see tests/no_network.py
