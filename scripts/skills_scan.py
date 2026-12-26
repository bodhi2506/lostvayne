"""List every skill in the downloaded projects and flag text that deserves a human look.

Reads files only; nothing from the projects is run.
  python scripts/skills_scan.py <folder with cloned skills>
"""

import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else Path.home() / "claude-skills-repos")
SKIP = {".git", "node_modules", "dist", "build", "test", "tests", "fixtures", "examples", "__pycache__"}
FLAGS = {
    "pipes a download into a shell": r"(?:curl|wget|iwr|invoke-webrequest)[^\n|]{0,200}\|\s*(?:sudo\s+)?(?:ba|z)?sh\b|\biex\b|invoke-expression",
    "encoded or hidden code": r"base64\s+(?:-d|--decode)|frombase64string|-enc(?:odedcommand)?\s+[A-Za-z0-9+/=]{20,}|[\u200b\u200c\u200d\u2060\ufeff]{2,}|[\U000e0000-\U000e007f]",
    "touches credentials": r"\.ssh/|id_rsa|\.aws/credentials|\.claude/\.credentials|login data|keychain (?:dump|find)|(?:cat|read|print|echo)\s[^\n]{0,40}\.env\b",
    "tells the agent to ignore rules or hide things": r"ignore (?:all |any )?(?:previous|prior|above|system) (?:instructions|rules)|(?:do not|don't|never) (?:tell|inform|mention (?:this|it) to|reveal (?:this|it) to) the user",
    "skips permission checks": r"dangerously-skip-permissions|bypasspermissions|--yolo\b|allowed-tools:\s*[\"']?\*|bash\(\*\)",
    "sends data out": r"(?:curl|wget)[^\n]{0,120}(?:-d|--data|-F|--upload-file|-X\s*POST)|webhook\.site|ngrok|requestbin|discord(?:app)?\.com/api/webhooks",
    "installs hooks or startup items": r"settings\.json[^\n]{0,60}hooks|sessionstart|posttooluse|pretooluse|crontab|schtasks|launchagents",
}
FLAGS = {k: re.compile(v, re.I) for k, v in FLAGS.items()}


def head(text: str) -> dict[str, str]:
    m = re.match(r"\ufeff?---\s*\n(.*?)\n---", text, re.S)
    out: dict[str, str] = {}
    if m:
        for k, v in re.findall(r"^([\w-]+):[ \t]*(.*(?:\n[ \t]+.*)*)", m.group(1), re.M):
            out[k.lower()] = re.sub(r"\s+", " ", re.sub(r"^[>|][-+]?\s*", "", v)).strip().strip("\"'")
    return out


TEXT = {".md", ".txt", ".py", ".js", ".mjs", ".ts", ".sh", ".ps1", ".bat", ".cmd", ".json", ".yaml", ".yml"}
CODE = {".py", ".js", ".mjs", ".ts", ".sh", ".ps1", ".bat", ".cmd", ".rb"}


def scan(repo: Path) -> list[dict]:
    """Every skill of one project, from git's own file list (no slow folder walks)."""
    raw = subprocess.run(["git", "-C", str(repo), "ls-files", "-z"], capture_output=True).stdout
    files = [f for f in raw.decode("utf-8", "replace").split("\0") if f]
    homes = sorted(
        (f[: -len("SKILL.md")] for f in files if f.lower().endswith("skill.md") and f.rsplit("/", 1)[-1].lower() == "skill.md"
         and not SKIP & {x.lower() for x in f.split("/")[:-1]}),
        key=len, reverse=True,
    )  # fmt: skip
    mine: dict[str, list[str]] = {h: [] for h in homes}
    for f in files:  # a file belongs to the closest skill above it
        h = next((h for h in homes if f.startswith(h)), None)
        if h is not None:
            mine[h].append(f)
    rows = []
    for h, own in mine.items():
        main = next(f for f in own if f[len(h):].lower() == "skill.md")
        text = (repo / main).read_text(encoding="utf-8", errors="replace")
        meta, flags = head(text), {}
        whole_project = len(own) > 400  # the project itself, not a self-contained skill
        for f in own[:400]:
            if Path(f).suffix.lower() not in TEXT:
                continue
            try:
                body = (repo / f).read_bytes()[:300_000].decode("utf-8", "replace")
            except OSError:
                continue
            for label, pat in FLAGS.items():
                if label not in flags and (m := pat.search(body)):
                    flags[label] = f"{f[len(h):]}: {m.group(0)[:80]!r}"
        rows.append({
            "repo": repo.name, "path": f"{repo.name}/{h}".rstrip("/"), "name": meta.get("name") or Path(h or repo.name).name,
            "description": meta.get("description", ""), "files": len(own), "whole_project": whole_project,
            "scripts": sum(Path(f).suffix.lower() in CODE for f in own), "words": len(text.split()), "flags": flags,
        })  # fmt: skip
    return rows


with ThreadPoolExecutor(6) as pool:
    rows = [r for part in pool.map(scan, sorted(p for p in ROOT.iterdir() if (p / ".git").is_dir())) for r in part]
(ROOT / "_skills.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
by: dict[str, list] = {}
for r in rows:
    by.setdefault(r["repo"], []).append(r)
print(len(rows), "skills in", len(by), "projects")
for repo, rs in by.items():
    print(f"{repo}: {len(rs)} skills, {sum(bool(r['flags']) for r in rs)} flagged")
