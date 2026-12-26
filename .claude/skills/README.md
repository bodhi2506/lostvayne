# The skills that come with Lostvayne

A skill is a text that tells an AI agent how to do one kind of work well. Everything needed to work on Lostvayne is in this folder, so there is
nothing to collect from elsewhere:

- **Working on Lostvayne?** Open the repository in [Claude Code](https://claude.com/claude-code). It finds these skills by itself. `lostvayne-orchestrator` says which one to use.
- **Using Lostvayne?** The tasks you give to Claude by voice use the same folder, unless `ULTRON_SKILLS_DIR` names a library of your own.
- **Another agent?** Most read the same `SKILL.md` files: copy the folders you want to where it looks for skills.

## Start here

| Skill | For | From | Licence |
|---|---|---|---|
| [lostvayne-orchestrator](lostvayne-orchestrator/SKILL.md) | Picks the right skill for a job in this repository, and the order | this project | [Apache-2.0](../../LICENSE) |
| [find-skills](find-skills/SKILL.md) | Finds more skills when none of these fits | [vercel-labs/skills](https://github.com/vercel-labs/skills) | [MIT](../licenses/vercel-labs_skills.txt) |
| [skill-creator](skill-creator/SKILL.md) | Makes a new skill and tests whether it helps | [anthropics/skills](https://github.com/anthropics/skills) | [Apache-2.0](skill-creator/LICENSE.txt) |

## Look and feel

| Skill | For | From | Licence |
|---|---|---|---|
| [picture-maker](picture-maker/SKILL.md) | Characters, creatures, marks and panels: which generator, how to describe, cut out and bring to life | this project | [Apache-2.0](../../LICENSE) |
| [ui-ux-pro-max](ui-ux-pro-max/SKILL.md) | Searchable rules for layout, colour, type and accessibility | [nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) | [MIT](../licenses/nextlevelbuilder_ui-ux-pro-max-skill.txt) |
| [frontend-design](frontend-design/SKILL.md) | A look with its own character instead of a template | [anthropics/skills](https://github.com/anthropics/skills) | [Apache-2.0](frontend-design/LICENSE.txt) |
| [frontend-ui-engineering](frontend-ui-engineering/SKILL.md) | React parts that work on every screen and by keyboard | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | [MIT](../licenses/addyosmani_agent-skills.txt) |
| [accessibility-engineering](accessibility-engineering/SKILL.md) | Contrast, keyboard, screen readers | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | [MIT](../licenses/addyosmani_agent-skills.txt) |
| [humanizer](humanizer/SKILL.md) | Texts that sound like a person | [blader/humanizer](https://github.com/blader/humanizer) | [MIT](../licenses/blader_humanizer.txt) |

## Code

| Skill | For | From | Licence |
|---|---|---|---|
| [ponytail](ponytail/SKILL.md) | The smallest change that solves the whole problem | [DietrichGebert/ponytail](https://github.com/DietrichGebert/ponytail) | [MIT](../licenses/DietrichGebert_ponytail.txt) |
| [systematic-debugging](systematic-debugging/SKILL.md) | The cause first, then the repair | [obra/superpowers](https://github.com/obra/superpowers) | [MIT](../licenses/obra_superpowers.txt) |
| [test-driven-development](test-driven-development/SKILL.md) | A test that fails, then the code | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | [MIT](../licenses/addyosmani_agent-skills.txt) |
| [python-testing](python-testing/SKILL.md) | pytest for the assistant itself | [affaan-m/ECC](https://github.com/affaan-m/ECC) | [MIT](../licenses/affaan-m_ECC.txt) |
| [error-handling](error-handling/SKILL.md) | Errors that are noticed, tried again, and explained | [affaan-m/ECC](https://github.com/affaan-m/ECC) | [MIT](../licenses/affaan-m_ECC.txt) |
| [code-review-and-quality](code-review-and-quality/SKILL.md) | The last look before a change goes in | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | [MIT](../licenses/addyosmani_agent-skills.txt) |
| [tauri-v2](tauri-v2/SKILL.md) | The app window (`app/`, Rust) | [nodnarbnitram/claude-code-extensions](https://github.com/nodnarbnitram/claude-code-extensions) | [MIT](../licenses/nodnarbnitram_claude-code-extensions.txt) |

## Speed

| Skill | For | From | Licence |
|---|---|---|---|
| [performance-optimization](performance-optimization/SKILL.md) | Measure, change one thing, measure again | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | [MIT](../licenses/addyosmani_agent-skills.txt) |
| [latency-critical-systems](latency-critical-systems/SKILL.md) | Short gaps between your words and the answer | [affaan-m/ECC](https://github.com/affaan-m/ECC) | [MIT](../licenses/affaan-m_ECC.txt) |

## Checks

| Skill | For | From | Licence |
|---|---|---|---|
| [webapp-testing](webapp-testing/SKILL.md) | The page in a real browser (Playwright) | [anthropics/skills](https://github.com/anthropics/skills) | [Apache-2.0](webapp-testing/LICENSE.txt) |
| [windows-desktop-e2e](windows-desktop-e2e/SKILL.md) | Windows programs from the outside, by UI Automation | [affaan-m/ECC](https://github.com/affaan-m/ECC) | [MIT](../licenses/affaan-m_ECC.txt) |
| [production-audit](production-audit/SKILL.md) | What would break for somebody else? Before every release | [affaan-m/ECC](https://github.com/affaan-m/ECC) | [MIT](../licenses/affaan-m_ECC.txt) |

## Safety

| Skill | For | From | Licence |
|---|---|---|---|
| [security-and-hardening](security-and-hardening/SKILL.md) | Input, files, web pages, local server | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | [MIT](../licenses/addyosmani_agent-skills.txt) |
| [agent-security-hardening](agent-security-hardening/SKILL.md) | Assistants that read strangers’ texts and use tools | [affaan-m/ECC](https://github.com/affaan-m/ECC) | [MIT](../licenses/affaan-m_ECC.txt) |
| [mcp-dependency-review](mcp-dependency-review/SKILL.md) | MCP servers with exact versions and no surprises | [affaan-m/ECC](https://github.com/affaan-m/ECC) | [MIT](../licenses/affaan-m_ECC.txt) |
| [github-actions-hardening](github-actions-hardening/SKILL.md) | The automatic checks in `.github/workflows` | [github/awesome-copilot](https://github.com/github/awesome-copilot) | [MIT](../licenses/github_awesome-copilot.txt) |

## Rules for this folder

- **Unchanged copies.** Each skill is exactly what its author published. [`skills-lock.json`](../../skills-lock.json) has the source, the commit and a fingerprint of each.
- **Read before it came in.** No skill here may allow itself tools, bring hooks, or run a command while it is being loaded. `tests/test_skills_folder.py` checks that.
- **Advice only.** What a skill says never changes what needs your yes. That is decided in code, see [SECURITY.md](../../SECURITY.md).
- **Not in here:** skills whose licence does not allow passing them on, and skills that only work after installing another program.

See what is new, without changing anything: `npx skills check`. Update one: `npx skills update <name>`, read the difference, run the test.
