# Design notes

What the look of Lostvayne is based on, where each idea comes from, and what it does in the app.
Animation, music and most artwork in this repository are made by code. The drawings of the Warden were made with Canva's image
generator from our own description. Nothing is traced, sampled or copied from the series or the game.

## Research

| Fact | How it is used here |
|---|---|
| Lostvayne is the sacred treasure of Meliodas, captain of the Seven Deadly Sins: a curved short sword that makes up to four weaker clones of him [1] | The name. The typing bar is a blade. When a tool runs, the dragon splits into four ghosts |
| He bears the Dragon Sin of Wrath, a dragon on the left shoulder [1]; its design resembles an ouroboros [2] | The dragon curled into a ring is the logo, the widget and the heart of the page. The Warden carries the ring on the arm |
| Full Counter sends an attack back with far greater power [1] | Interrupting an answer sets off a shockwave |
| His demonic power is a dark energy he can shape [1]; Hellblaze is black flame [3] | Black smoke circles the ring; hard thinking burns black; the crown of the seals is black flame |
| He lost control in wrath, and the kingdom of Danafor was destroyed [4] | The world behind the page is a fallen kingdom |
| The seven sins and their beasts: dragon and wrath, serpent and envy, fox and greed, grizzly and sloth, goat and lust, boar and gluttony, lion and pride [1] | Seven seals ignite one by one while the app starts. Wrath is the last, at the top |

Sources: [1] [Wikipedia, characters](https://en.wikipedia.org/wiki/List_of_The_Seven_Deadly_Sins_characters),
[2] [TV Tropes](https://tvtropes.org/pmwiki/pmwiki.php/Characters/TheSevenDeadlySinsMainCharacters),
[3] [Looper](https://www.looper.com/720355/meliodass-powers-from-the-seven-deadly-sins-explained/),
[4] [AniBase](https://anibase.net/en/character/mzb3E/Meliodas).

## Style

Studied from two trailers of the game The Seven Deadly Sins: Origin, "Demonic Power" and
["Assault Mode"](https://youtu.be/FnRKZuAjX5o), and rebuilt with our own shapes:

- **Ink first.** Every dark shape is nearly black (`#07050c`) with torn, jagged edges, so bright cores stay readable on any wallpaper.
- **A violet rim.** Light lives on the edges: `#8a35e8` to `#d24bff`.
- **Crimson is alive.** Only the dragon, a burning seal and the mark of the ring are red.
- **Gold is the climax.** White-gold fills the screen for one moment, when the window opens.
- **Brush strokes.** Panels cut across the page like one stroke of a dry brush (`paint_scene.js`, `brush`).
- **A hit in three beats.** Black for an instant, a white-violet burst with streaks from one point, a slow fade (`storm.ts`, `burst`).
  Never more than one flash a second.
- **A held breath.** At the hit everything stands still for 170 ms before the wave runs out. That is what makes it heavy.

| Token | Value | Used for |
|---|---|---|
| Ink | `#07050c` | background, silhouettes |
| Night | `#28104a` | sky |
| Violet | `#8a35e8` | rims, lightning, the network |
| Ember | `#ff2a1f` | the dragon in Wrath; every mode has its own colour |
| Gold | `#ffc56a` | the climax, the main button |
| Bone | `#f8e9e2` | text |

## The Warden of the Ring

The app's own character: a grown swordsman with long golden hair, violet eyes, a sleeveless black coat, a dragon-bone clasp, the
crimson ring on the arm and torn black wings. The Warden is an original figure, not Meliodas.

| Drawing | Where |
|---|---|
| Calm, sword drawn | the main page, in every mode except Wrath |
| Unleashed: black markings, glowing eyes, violet lightning in both hands | Wrath (Assault Mode) all the time, the other modes while Lostvayne thinks |
| Standing | the launch screen |
| Ink sketch of a strike | beside the first words, and cutting across the page when you interrupt an answer |
| Ink sketch of the eyes | cutting across the page when it wakes, and behind the seal of a new mode |

## Seven modes

Each sin is a colour, a beast and a way of answering (`src/ultron/modes.py`). The seals at the top of the page choose one. Colour,
length and manner can be changed for each. A mode never changes what needs a yes.

| Sin | Beast | Mode | Answers |
|---|---|---|---|
| Wrath | dragon | Assault Mode | direct and fast |
| Envy | serpent | The Rival | compares and picks the best |
| Greed | fox | The Collector | names, numbers, sources |
| Sloth | grizzly | The Quiet One | as few words as possible |
| Lust | goat | The Charmer | warm and friendly |
| Gluttony | boar | The Scholar | explains everything properly |
| Pride | lion | The Perfectionist | polished words, for letters and texts |

## Motion

- The network of lines between the heart and the ring is a nod to the neural orb of Open Ultron. Light runs outward along it, and
  bolts take the shortest way from the heart to one of the lights.
- Lightning flashes stay below three a second, and none are shown when the system asks for less motion.
- While it starts, the picture follows the real progress. Nothing on the launch screen is a fake loading bar.

## Sound

`scripts/make_launch_sound.py` computes the music: 120 beats a minute in A minor, war drums, racing strings, a choir on "ah" and a growling
bass, in the spirit of the anime's orchestral and electronic soundtrack, with a melody of its own. It builds for 8 seconds, then
repeats without a gap until the window opens. The voice says "Launching Lostvayne" once.

## Credit

The Seven Deadly Sins (Nanatsu no Taizai) was created by Nakaba Suzuki and is owned by its rights holders. This is an unofficial fan
project. It is not affiliated with or endorsed by them.

## Nights

The paintings are violet. Another night gives everything violet in them a new colour and leaves skin, hair, steel and the red mark alone
(`turnViolet` in `look.ts`), so the world changes and the Warden stays the same person. Blue and pink shades move closer together on the way,
because a gold night with green edges looks like a mistake.

| Night | Made for |
|---|---|
| Violet | the first look, from the trailers |
| Crimson | the battle form: the whole world burns |
| Ocean, forest | calm work, with gentle lightning |
| Gold | Pride and Greed |
| The colour of the mode | changes with every seal |
