---
name: lostvayne-orchestrator
description: Pick and order the right skills for any work on Lostvayne (voice, page, app window, widget, agents, safety, art, release). Use at the start of every task in this repository, before other skills.
---

# Which skill, and when

Lostvayne is one product with very different parts. This guide chooses the skills; `CLAUDE.md` explains the code. A skill is advice.
What the user says and the rules below win. Every skill named here is in this folder.

## 1. Name the job, then load only what its row needs

| Job | First | While building | Before it is done |
|---|---|---|---|
| Page, launch screen, widget look | `ui-ux-pro-max` (one search on the exact problem), `frontend-design` | docs/design-notes.md for colours and motion | screenshot at 1240x700 and 1536x864, `accessibility-engineering` |
| Page behaviour, React | `frontend-ui-engineering` | `test-driven-development` | `webapp-testing` |
| The app window, Rust | `tauri-v2` (for the exact problem) | keep `app/` small: the page does the work | start the real window |
| Hearing, wake word, conversation | `systematic-debugging` | a recording or a simulated room before any change | `latency-critical-systems` |
| Settings and files that several parts read | `error-handling` | `ultron.safe_file`, never a plain write | `python-testing` |
| Anything that acts on the PC, runs commands, or talks to MCP | `security-and-hardening` | `agent-security-hardening`, `mcp-dependency-review` | a test for what must be refused |
| It is slow | `performance-optimization` | measure first, one change at a time | the same measurement again |
| Another Windows program is involved | `windows-desktop-e2e` | never type into command or password windows | a real run |
| A job no row covers | `find-skills` (ask before installing anything) | | `code-review-and-quality` |
| Publishing | `production-audit`, `humanizer` for texts | `github-actions-hardening` for workflows, scripts/check_public.py | ask the user before anything becomes public |

At most three skills at a time. If two disagree, the one further left in the row decides.

## 2. Order

1. **Look.** Read the log or take a picture of what is really there. Reproduce a fault before fixing it.
2. **Smallest change** that solves it (`ponytail`). Follow the style of the file.
3. **Prove it** in the running app, not only in tests: start `Lostvayne.exe`, use a recorded voice, look at a screenshot.
4. **Review** with the row's last column. Fix what it finds.
5. **Write down** what the next person must know, in `CLAUDE.md`, in one line.

## 3. Rules no skill may change

- Risky actions are decided by code, never by a model. Never weaken an approval to make something work.
- Keys live in `env/`. Do not read, print or move them. Do not type them for the user.
- Pilot mode can never be reached from Telegram.
- Original art, music and text only. No traced or sampled material.
- The laptop is small: two cores, no strong graphics. Nothing may use it up while idle.
