# What comes from where

Lostvayne stands on other people's work. This page says which part comes from which project, and what was added here.

## The two projects it is built from

| Project | Licence | What Lostvayne takes from it |
|---|---|---|
| **[OpenJarvis](https://github.com/open-jarvis/OpenJarvis)** by Hazy Research and the Scaling Intelligence Lab, Stanford | Apache-2.0 | The framework underneath: engines (Ollama, cloud), agents, tools and registries, memory and storage, skills, connectors, channels such as Telegram, the MCP client, the `ultron` command line and most of the test suite |
| **[Open Ultron](https://github.com/codeWithNitish01/OpenUltron)** by Nitish | Apache-2.0 | The voice assistant on top: tray app, wake word, the voice page, the OmniRoute engine with its local fallback, the assistant brain and its everyday tools (PC, reminders, calendar, mail drafts, Telegram remote) and the first Pilot mode |

Inside the code the package is still called `ultron`, as in those projects, so that improvements from upstream can be merged.

## What was added in Lostvayne

| Part | Where |
|---|---|
| Own Windows app with a launch screen that follows the real start | `app/`, `src/ultron/launch.py` |
| 3D dragon, lightning, network, seven seals, comic-style page | `frontend/src/lib/{dragonOrb,storm,seals}.ts`, `frontend/src/components/Lostvayne/` |
| Floating dragon in any size, with mute button | `src/ultron/orb_window.py`, `scripts/film_orb.py` |
| Hearing: Parakeet, sentences heard as a whole, own words, end of a sentence, "stop", "wait a sec", no answers to its own voice | `src/ultron/{parakeet,turn,ultron_desktop,speech_learn}.py`, `frontend/src/lib/listening.ts` |
| Claude mode and handing tasks to Claude Code, with a click for every command | `src/ultron/server/{claude_mode,task_handoff}.py` |
| Hermes Agent as a helper, in its own folder and with approvals | `src/ultron/server/hermes_link.py` |
| MCP servers with rules that do not depend on the model | `src/ultron/server/mcp_tools.py` |
| Pilot mode rewritten with safety rules | `src/ultron/server/pilot_mode.py` |
| Search in a visible Chrome, GitHub search and downloads | `src/ultron/server/{live_search,github_download}.py` |
| Launch music | `scripts/make_launch_sound.py` |

## Ideas

| Project | Licence | What we learned from it |
|---|---|---|
| [RealtimeSTT](https://github.com/KoljaB/RealtimeSTT) by Kolja Beigel | Apache-2.0 | At a pause, write down only the newest part of a long sentence and join it on (`join_tail` in `src/ultron/open_ear.py`, our own code) |
| [Clicky](https://github.com/farzaa/clicky) by Farza, and its closed successor HeyClicky | MIT (Clicky) | Hold a key to talk, a small status at the top edge, a pointer on the screen. Ctrl+Alt alone as the key to talk, a second pointer beside the mouse, and getting the connection ready early. The pointer's curve and spring are adapted from Clicky's code (see NOTICE); the rest is our own |
| [KittenTTS](https://github.com/KittenML/KittenTTS) by KittenML | Apache-2.0 | Not included: a small voice for this PC that you can add (`ULTRON_OFFLINE_VOICE`) |

## Skills for AI agents

`.claude/skills` holds unchanged copies from these projects. [The list](.claude/skills/README.md) says which skill comes from where,
`skills-lock.json` has the exact version, and `.claude/licenses` the licences.

| Project | Licence | Skills |
|---|---|---|
| [affaan-m/ECC](https://github.com/affaan-m/ECC) | MIT | 7: error handling, Python tests, short waiting times, safe agents, MCP review, Windows programs, release audit |
| [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | MIT | 6: page building, accessibility, tests first, speed, security, review |
| [anthropics/skills](https://github.com/anthropics/skills) | Apache-2.0 | 3: design, page tests, making skills |
| [obra/superpowers](https://github.com/obra/superpowers) | MIT | 1: systematic debugging |
| [nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) | MIT | 1: rules for interfaces |
| [vercel-labs/skills](https://github.com/vercel-labs/skills) | MIT | 1: finding skills |
| [github/awesome-copilot](https://github.com/github/awesome-copilot) | MIT | 1: safe GitHub workflows |
| [nodnarbnitram/claude-code-extensions](https://github.com/nodnarbnitram/claude-code-extensions) | MIT | 1: Tauri |
| [blader/humanizer](https://github.com/blader/humanizer) | MIT | 1: texts |
| [DietrichGebert/ponytail](https://github.com/DietrichGebert/ponytail) | MIT | 1: small changes |

## Programs and models it works with

They are installed separately and are not part of this repository.

| | Used for | Licence |
|---|---|---|
| [NVIDIA Parakeet TDT 0.6B v2](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v2) through [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) | hearing, offline | CC-BY-4.0, Apache-2.0 |
| [Smart Turn v3](https://huggingface.co/pipecat-ai/smart-turn-v3) by Pipecat | is the sentence finished? | BSD-2-Clause |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) | hearing, when Parakeet is not there | MIT |
| [OmniRoute](https://www.npmjs.com/package/omniroute) | free cloud models in a row | see its page |
| [Ollama](https://ollama.com) | local models | MIT |
| [edge-tts](https://github.com/rany2/edge-tts) | the voice | see its page |
| [Tauri](https://tauri.app) | the app window | MIT or Apache-2.0 |
| [Hermes Agent](https://github.com/NousResearch/hermes-agent), [Claude Code](https://claude.com/claude-code) | optional helpers for bigger jobs | see their pages |

## Art and music

The dragon, the sky, the seals and the music are made by code in this repository. The Warden of the Ring and the Warden of the Hammer (`assets/art`) are original
characters: the drawings were made with Canva's image generator from our own description and then cut out and coloured by `scripts/cut_art.py`.
The ideas behind it are in [docs/design-notes.md](docs/design-notes.md).

The Warden of the Staff was drawn with [Qwen-Image](https://huggingface.co/Qwen/Qwen-Image) (Apache-2.0), also from our own description.

The seven sins with their beasts, and the kind of weapon each one carries, are inspired by *The Seven Deadly Sins* (Nanatsu no Taizai) by Nakaba
Suzuki, published by Kodansha: Wrath by Meliodas in his Assault Mode, Envy by Diane, Greed by Ban, Sloth by King, Lust by Gowther, Gluttony by
Merlin, Pride by Escanor ([fan wiki](https://nanatsu-no-taizai.fandom.com/wiki/Characters)). Our figures and seals are drawings of our own and
show none of these characters.

The name and the theme are a tribute to *The Seven Deadly Sins* by Nakaba Suzuki. This is an unofficial fan project, not affiliated
with or endorsed by its rights holders, by Stanford University, or by the authors of the projects above.
