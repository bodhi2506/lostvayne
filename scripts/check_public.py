"""Is everything that git would publish fit for the public?   python scripts/check_public.py

Looks at the files git tracks (or would add) for keys, tokens, mail addresses, private folders, databases and
recordings. Prints where, never what. Ends with 1 when something was found. Runs before every push and on GitHub.
"""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SECRET = {
    "API key": r"\b(?:nvapi-[\w-]{30,}|sk-(?:or-|ant-|proj-)?[\w-]{32,}|AIza[\w-]{35}|hf_[A-Za-z]{30,}|gsk_\w{40,}|xai-\w{40,}|csk-\w{30,})",
    "GitHub token": r"\b(?:gh[pousr]_\w{36,}|github_pat_\w{50,})",
    "AWS key": r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b",
    "Slack token": r"\bxox[abposr]-[\w-]{20,}",
    "Telegram token": r"\b\d{8,10}:AA[\w-]{33}\b",
    "private key": r"-----BEGIN (?:RSA |EC |OPENSSH |PGP )?PRIVATE KEY",
    "filled-in setting": r"(?m)^\s*(?:export )?[A-Z][A-Z0-9_]*(?:API_KEY|TOKEN|SECRET|PASSWORD)[ \t]*=[ \t]*[\"']?(?!\$|<|\{|your|xxx|test|dummy|fake|example|changeme|none|null|os\.|\.\.\.)[A-Za-z0-9_\-/+]{16,}",
    "mail address": r"\b[\w.+-]+@(?:gmail|outlook|hotmail|yahoo|proton|icloud)\.\w{2,}\b",
    "private folder": r"(?i)C:[\\/]+Users[\\/]+(?!x\b|me\b|you\b|<|user\b|test|name\b|tester\b|alice\b|bob\b|public\b|runner|example|default|%|\$|\{)[\w.-]+",
}
NEVER = re.compile(r"(?i)(?:^|/)(?:env/|\.env$|.*\.(?:db|db-wal|sqlite|m4a|pem|pfx|log)$|.*recording.*\.(?:wav|mp3)$|cloud-keys\.env$)")
FINE = {"env.example/cloud-keys.env"}
# Drawings of figures are ours and are named here one by one. Anything else in these folders is a picture somebody put there for themselves.
FIGURES = re.compile(r"^(?:assets/art/figures|frontend/public/scene/figures|src/ultron/server/static/scene/figures)/(.+)$")
OURS = re.compile(r"^(?:(?:wrath|envy|greed)\.png|README\.md|(?:wrath|envy|greed|sloth|lust|gluttony|pride)(?:-(?:eyes|bust|blade|marks))?\.webp)$")
KNOWN = ROOT / "scripts/check_public.allow"  # "path: kind", for made-up examples in tests
TEXT_LIMIT = 3_000_000


def files() -> list[str]:
    out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=ROOT, capture_output=True, check=True).stdout
    return sorted(f for f in out.decode("utf-8").split("\0") if f and (ROOT / f).is_file())


def main() -> int:
    allowed = set(KNOWN.read_text(encoding="utf-8").split("\n")) if KNOWN.is_file() else set()
    found, all_ = [], files()
    for f in all_:
        if NEVER.search(f) and f not in FINE:
            found.append(f"{f}: a private file")
            continue
        if (m := FIGURES.match(f)) and not OURS.match(m[1]):
            found.append(f"{f}: a picture that is not one of ours")
        path = ROOT / f
        if path.stat().st_size > 50_000_000:
            found.append(f"{f}: larger than 50 MB")
        if path.stat().st_size > TEXT_LIMIT:
            continue
        data = path.read_bytes()
        if b"\0" in data[:4096]:
            continue
        text = data.decode("utf-8", "replace")
        for kind, pattern in SECRET.items():
            m = re.search(pattern, text)
            if m and f"{f}: {kind}" not in allowed:
                found.append(f"{f}:{text.count(chr(10), 0, m.start()) + 1}: {kind}")
    for line in found:
        print(line)
    print(f"{len(all_)} files checked, {len(found)} problems")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
