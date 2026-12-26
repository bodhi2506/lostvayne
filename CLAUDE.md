# Lostvayne: notes for the next person or agent

Windows voice assistant, built on Open Ultron and OpenJarvis (CREDITS.md). The name is said "lost vein".
Code identifiers, URLs (`/ultron`) and the data folder keep the old name `ultron` on purpose, so that upstream changes can be merged.
Start with the skill `lostvayne-orchestrator`: it says which other skill fits which job. What is special about one PC is in
`CLAUDE.local.md` and `env/settings.env`; Git ignores both.

## Running
- `Lostvayne.exe` (or `Start Lostvayne.cmd`), `Stop Lostvayne.cmd`, `Add Lostvayne Keys.cmd`. The window opens after 30 to 40 s on a small laptop, everything after 55 s.
- Server on port 8010, which also serves the built page at `/lostvayne`; OmniRoute 20128, Ollama 11434. `ULTRON_DEV=1` brings Vite back (5173).
- Data, settings and logs: `~/.openultron` (`desktop.json`, `desktop.log`, `desktop-services.log`, `launch.json`, `modes.json`, `speech.json`).
- Keys: `env/cloud-keys.env` (`core/paths.py`, `keys_file`; without that file the old place in the data folder). Never print it. `env/settings.env` holds places and preferences.
- Python: `uv sync --extra server --extra desktop --extra voice --extra browser --extra speech --extra ultron-desktop`. Page: `npm run build`, `npm run build:launch`.
- App: `cargo build --release` in `app/`. The program only shows windows; it starts `pythonw -m ultron.ultron_desktop --app`.

## How it works
- `src/ultron/ultron_desktop.py`: tray app, wake word, listening loop, two claps, hotkeys (Ctrl+Alt+Space, Ctrl+Alt+M mute), speech queue.
- `src/ultron/launch.py`: the steps of a start, with times learned from the last one, written to `launch.json` for the window and the widget.
- `src/ultron/server/ultron_brain.py`: replies. Instant commands first, then cloud models with tools. Risky actions are
  drafts that run only after "yes"; slow ones answer "On it" and report later (`_do_now`).
- `src/ultron/server/claude_mode.py`: Claude tasks. `decide()` rules on every action: files only in the approved folder,
  each command shown in a pop-up and run only after a click, some commands never. `_Updates` speaks progress.
- `src/ultron/server/task_handoff.py`: tool `do_task`, hands work to Claude from normal conversation.
- `src/ultron/server/live_search.py`, `github_download.py`: visible Chrome search, GitHub search and downloads.
- `src/ultron/ultron_voice.py`: voice and its effect (`ULTRON_FX` 0.4 = soft, 1 = metallic).

## Private, local parts (26 Dec 2026, evening)
- `ultron_voice.PRIVATE` (U+2063) marks each sentence that must stay here (`private()`): `synth` then speaks offline, `for_cloud()` takes it out of the
  history (also `lib/privacy.ts`) and out of the kept talks. A new tool that reads the screen returns `{"final": ...}` and gets the mark by itself.
- `find_file.py`: read-only, own route `/v1/ultron/find`, asked by the page before the brain. No logging, no network import, one request with a number.
  Off by default (`findFiles`); the gate is `scripts/offline_check.py` with the Wi-Fi off (`--rehearse` with it on). Folder: `ULTRON_FIND_FOLDER`.
- `hold_keys.py`: Ctrl+Alt alone (polling, no keyboard hook; the right Alt never counts). `Ears._held` records, `_written` uses what was written down in pauses.
  With the page open the desktop app answers and the page is kept out (`/v1/ultron/hold`, `keep_page_out`). While muted only with `hold_only`.
- `circle.py` + `marks.py` + `screen_text.py`: outlines (`Trace.kind`), off by default (`circle` in desktop.json). Windows' text recognition through
  `read_screen.ps1` (stdin, nothing on the disk), questions to Ollama on this PC only (`_here`). `Circle.kept`: the marks, in memory. Never logged.
- Page: `Figure.tsx` + `lib/figure.ts` (one drawing warped in WebGL, marks of the battle form from `<sin>-marks.webp`), made by `scripts/make_figures.py`.
  Sloth, Lust, Gluttony and Pride are the other three dressed up (`scripts/dress_figures.py`: dyes, mask of the beast) until there is a real `assets/art/figures/<sin>.png`,
  which wins by itself: `scripts/draw_figures.py` (needs the user's key in `env/huggingface.env`, never print it), then CUTS and FIGURES. Our own designs, never the manga's characters.
- `suggest.py`: the list on the page, from the kept talks (`context/conversations`), without a model. Tests against the running app end up in these talks: take them out.
- `motion.py`: the spring and the precise clock (`fine`) for the notch, the sword and the marks; each has its own beat (`DragonWidget._beat`).
- `speaker.py`: the only place that opens or closes sound. PortAudio dies (0xc0000374) when two threads close the same stream; `sd.wait()` closes it too.
- `side_blade.py`: the sword beside the mouse (`blade`: keys, always, never).
- Speed: `voice_line.py` keeps the connection to the online voice open; `_first_try` answers plain questions without tools (`_is_plain`, the model hands over
  with LOOKUP); `_LIVE_Q` decides what is searched first. Free models are throttled after many test questions: measure old and new in turns, and few.
- `context_memory.py`: folders in `~/.openultron/context` are the memory, `context-index.db` is only built from them. Never in the repository.
- `notch.py`: the live notch (setting `pill`), in the widget's thread. `Ears._held`: hold to talk. `lib/pet.ts` + `Companion.tsx`: the mask above the sword
  (`step` moves, `draw` paints, shapes from `sins.json`). The user wants it small and fierce, never cute.
- `circle.point_at` + `marks.blade`: "Show me the ... button" (same switch as circle). The flight curve is from Clicky (MIT, see NOTICE).
- Launch: `Lostvayne.exe` plays song and voice, with `--open` (widget, tray) it goes straight to the page. The seals of the widget end with `launch.ready`,
  as the window does; "Lostvayne online" waits for the ears.
- `ULTRON_OFFLINE_VOICE`: folder of Kitten nano v0.8 (sherpa-onnx release `tts-models`, 31 MB); without it, or when it stays silent, Windows' own voice
  speaks offline. sherpa-onnx 2 ignores espeak data, so `_kitten` makes the phonemes with phonemizer and passes `phoneme_codepoints`. Only the server
  loads it (115 MB, about 7 s, `warm()`); the desktop app asks `/v1/ultron/speak` (`Mouth._from_server`). 0.7 s of work per second of speech.
- `tests/no_network.py`: `scripts/run_tests.py` sets `ULTRON_TEST_ALARM`; a test that needs the network says `@pytest.mark.allow_network`.

## Seven modes
- `src/ultron/modes.py` holds them (`modes.json` holds the changes). Said ("Pride mode"), clicked (`components/Lostvayne/Modes.tsx`) or chosen in the widget's menu.
- The user can make an eighth, stored under `own` with a name (`label`) and a seal. `_label` refuses names that mean something else. Windows refuses to swap
  `modes.json` while the widget reads it: `_patient` tries again, and `_load` never lets a change replace a file it could not read.
- Settings have three tabs. `frontend/src/lib/look.ts` + `components/Lostvayne/Look.tsx`: the world around the dragon (character, scene, night, storm, letters, sizes),
  kept in the page's own settings. The night colours the paintings once (`turnViolet`, `Stage.tsx`), the smoke (`uNight`) and the lightning.
- A mode adds its colour, and its manner and length to the system prompt. It never touches approvals. Only colour, length and manner can be changed, and they are checked (`_clean`).
- The page asks `/v1/ultron/events` every two seconds and follows a mode chosen elsewhere. The widget dyes its filmed red frames (`Film.wear`).

## Ears of the desktop app
- `src/ultron/open_ear.py`: one thread only reads the microphone and keeps 8 s, so nothing is lost while speech is written down (1 to 5 s). It notices two claps itself.
  Sound from while it talked is dropped when it is old: an echo must never approve anything.
- `is_voice` (Silero, 5 ms) comes before every writing down. The bar for "loud" may rise to 450 at most: the user calls it at 970 to 1600.
- "Two claps? ..." in `desktop.log` says why a pair was not taken. Limits `OTHERS` and `HISS` were set with 11 minutes of speech and music without a false alarm.

## Files that several programs read
- The page's server, the tray app and the widget read and write the same small files. Always `ultron.safe_file` (`read_json`, `write_json`): whole files only, patient with
  Windows, and "cannot read it now" is an error, never "empty". With a plain write, learned words could be lost.

## Look
- `docs/design-notes.md`: research, colours, motion, the Warden. Read it before changing the look.
- The creatures: `lib/mesh.ts` (building set), `lib/beasts.ts` (seven models on the same ring), `dragonOrb.ts` draws them (`wear(beast)`). After changing one run
  `scripts/make_marks.py` (ring marks for name and microphone) and `scripts/film_orb.py --beast <name>` (the widget; serve the page with vite, set `ULTRON_FILM_URL`).
- The user's own pictures: `server/own_pictures.py`, `lib/ownPictures.ts`, `Own.tsx`. They live in `<data folder>/pictures`, never in the project; `scripts/check_public.py`
  refuses any figure that is not one of ours. Do not add characters or logos that belong to others, not even as an example.
- `frontend/src/lib/dragonOrb.ts` (WebGL2 dragon), `storm.ts` (lightning and `burst`), `seals.ts`, `launchPage.ts`; page parts in `frontend/src/components/Lostvayne`.
- `scripts/film_orb.py` films the dragon into `src/ultron/orb_frames` for the widget (`orb_window.py`); run it after changing the model, one mood at a time.
- `scripts/paint_scene.py` paints the sky, ruins, ground and brush; `cut_art.py` cuts out the drawings; `make_launch_sound.py` composes the music; `readme_pictures.py` makes the README pictures.
- The name is Meliodas's sword, so the look has jobs, not decoration: the typing bar is the sword, tools split the dragon into four clones,
  `hard` thinking burns black, an interruption is a Full Counter. Original artwork only.
- The widget never takes the keyboard (`WS_EX_NOACTIVATE`) and uses about 1 % of a core when idle. Keep it so.

## Listening
- The page never stops recording: `finishUtterance` closes one recording and opens the next at once, `settle` joins the pieces
  (`frontend/src/lib/listening.ts`). Speaking on before an answer has begun takes the question back (`takeBack`) and adds to it.
- `src/ultron/turn.py`: is the speaker done? Words (`unfinished`) plus sound (Smart Turn). Judge it 0.2 s after the last word: after 0.9 s nearly twice as many pauses fool it.
- `src/ultron/parakeet.py`: speech to text. Pieces of one turn are heard again as a whole (`_Turn`); repeated hotwords are noise (`_BABBLE`); own words come from `speech_learn.py`.
- It must not answer itself: `_own_words`, `ECHO_S`, one answer at a time (`Brain.asked`). "Stop" works over its own voice (`_says_stop`).
- "Wait a sec" holds (`_hold`, `wantsHold`), "I'm back" goes on. Mute closes every microphone: `assistant_tools.mic_muted`, `/v1/ultron/mute`.
- `_NEEDS_THOUGHT`: requests with "this", "these", "setup" go to the model, never word for word into a search box.
- `_NOT_DONE`/`_CLAIMS_DONE` catch a false "it's downloaded"; `_THINKS_ALOUD` keeps a model's reasoning from being spoken.
- `desktop_control._hands_off`: no typing or clicking in command windows, Claude, or our own approval pop-ups, not even after a yes.

## MCP servers
- `src/ultron/server/mcp_tools.py`; the list is `mcp-servers.json` in the data folder. Every use asks unless the tool is listed under "free".
  Excel and documents must keep asking. Key files, private folders and this PC's own web pages are refused (`_unsafe`); files are copied to `_before-changes` before a change. No API keys are passed on.
- Free models can't be trusted with these, so code decides: "reads" and "for" rules pick the server, `_mistake` checks a step before
  the user is asked, `_STEP_ASKED` catches questions the model only imitates, `_JOBS` tells it what was really done.
  Arguments travel as JSON text: as an object Gemini leaves them empty.
- `python -m ultron.server.mcp_tools` checks the list; `--refresh` asks the servers again what they can do.

## Pilot mode
- `src/ultron/server/pilot_mode.py`: "Pilot mode. Open Calculator and add 12 and 30."
  Hooked in the reply route next to Claude mode, never in `reply_events`: Telegram uses that and must not move the mouse.
- Off until asked for, off again after 5 quiet minutes. Stops on Esc twice, a moved mouse, or when the listener goes away.
- Rules that do not depend on the model: no repeats unless asked (`_again`), nothing closed unless asked (`_not_asked`), no command,
  approval, banking or password windows (`_hands_off`), Enter asks where it would send. `ULTRON_PILOT_MODEL` picks the model.

## Hermes Agent
- `src/ultron/server/hermes_link.py`: "ask Hermes to ..." starts `hermes acp` from `ULTRON_HERMES_HOME`, working in `ULTRON_HERMES_FOLDER`. Old versions of
  files are copied to `_before-changes` first. Its own folder, this one, `ULTRON_KEEP_OUT` and key files are refused, also inside
  commands (`_OFF_LIMITS_CMD`: a refused edit once came back as `echo >>`). Commands and programs get a pop-up.
- `scripts/connect_hermes.py` sets it up (OmniRoute as its model, every command asks). Safe to run again.
- Hermes sends requests as escaped JSON and cuts long ones: `_readable()` decodes them and refuses what isn't whole.

## Skills
- `.claude/skills` comes with the repository (list, sources and rules in its README). `.claude` is also a Claude Code plugin folder: `claude_mode.skills_dir()` gives it to
  every task when there is no library in `ULTRON_SKILLS_DIR`. Add one with `npx skills add <owner/repo> --skill <name> --agent claude-code --copy`, read it, put its
  licence in `.claude/licenses`, list it in the README, run `tests/test_skills_folder.py`. Refused: `allowed-tools`, hooks, commands that run while loading.
- A bigger library of your own: `scripts/skills_scan.py` checks a folder of cloned skill projects, `scripts/skills_library.py` builds it
  together with our own two (`scripts/skills_own/skill-orchestrator` says which skill belongs to which job, `.claude/skills/picture-maker`). It takes hooks, permissions and advertising out.

## Before publishing
- `python scripts/check_public.py` (also the pre-push hook: `git config core.hooksPath .githooks`). Nothing personal in code, tests, notes or pictures.

## Tests
`python scripts/run_tests.py` (the assistant, about two minutes; GitHub runs it on Windows), `python -m ultron.ultron_desktop --check`, and in `frontend/`: `npx vitest run src/lib`.
