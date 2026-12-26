# Working on Lostvayne

Thank you for wanting to. Small changes are the best ones: one problem, one pull request.

## Before you start

1. Install it as the [README](README.md#install) says, and add `--extra dev` to `uv sync`.
2. `git config core.hooksPath .githooks` looks for keys and private data before every push.
3. Working with an AI agent? Everything it needs is here: [`CLAUDE.md`](CLAUDE.md) explains the code, and
   [`.claude/skills`](.claude/skills/README.md) holds the skills. `lostvayne-orchestrator` picks the right one.

## While you work

- **What needs a yes is decided in code**, never by a model. Do not weaken that to make something work.
- **Settings are saved with `ultron.safe_file`**, because several programs read them at the same moment.
- **The look has rules**: [design notes](docs/design-notes.md). Original art, music and text only.
- **It must run on a small laptop**: two cores, no graphics card. Measure before and after.

## Before you send it

```powershell
uv run python scripts/run_tests.py       # the assistant, about two minutes
cd frontend; npx tsc --noEmit -p .; npx vitest run src/lib; cd ..
python scripts/check_public.py           # nothing private inside
```

Say what you changed and how you tried it in the running app. For anything that moves the mouse, runs commands or sends something, add a
test for what must be refused.

Found a security problem? Please do not open a public issue: see [SECURITY.md](SECURITY.md).
