"""The moving pictures in README.md:   python scripts/readme_pictures.py [widget] [modes] [main] [looks] [launch] [pets] [ink]

Drawn from the filmed dragon and from the page itself with made-up data, never from the screen of this PC. "main" and
"looks" need Lostvayne to be running; they only read the page from it, every question and answer in them is made up here. Each film also
gets a still picture, for people who have switched moving pictures off.
"""

import base64
import io
import json
import random
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
OUT = ROOT / "assets/readme"
CHROME = ["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist", "--mute-audio", "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"]
APPS = {"apps": [{"app": "Editor", "minutes": 74}, {"app": "Browser", "minutes": 41}, {"app": "Music", "minutes": 18}]}
BONE = "#f8e9e2"


def save(frames: list[Image.Image], name: str, fps: float, quality: int, still: int, blend: int = 0) -> None:
    """*blend*: the last frames fade into the first ones, so that the loop has no seam."""
    frames[still].save(OUT / name.replace(".", "-still."), quality=88, method=6)
    if blend:
        tail, frames = frames[-blend:], frames[:-blend]
        frames[:blend] = [Image.blend(t, f, (i + 1) / (blend + 1)) for i, (t, f) in enumerate(zip(tail, frames))]
    path = OUT / name
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=round(1000 / fps), loop=0, quality=quality, method=4)
    print(name, frames[0].size, len(frames), "frames", path.stat().st_size // 1024, "KB")


# --- the small dragon -------------------------------------------------------------------------------------------------


def night(w: int, h: int) -> Image.Image:
    im = Image.open(ROOT / "app/ui/scene/sky.webp").convert("RGB").resize((w, round(w * 9 / 16)))
    return Image.blend(im.crop((0, 0, w, h)), Image.new("RGB", (w, h), (7, 5, 12)), 0.35)


def paste(on: Image.Image, frame, x: int, y: int) -> None:
    """The frames have premultiplied colours."""
    a = Image.fromarray(frame[..., 3])
    dark = Image.composite(Image.new("RGB", a.size), on.crop((x, y, x + a.width, y + a.height)), a)
    on.paste(ImageChops.add(dark, Image.fromarray(frame[..., :3])), (x, y))


SIZE, COUNT, STEP, FPS = 200, 48, 2, 10  # the films have 96 pictures at 20 a second: every second one is enough here


def ground() -> tuple[Image.Image, ImageFont.FreeTypeFont, ImageFont.FreeTypeFont]:
    return night(SIZE * 7 + 20, SIZE + 78), ImageFont.truetype("bahnschrift.ttf", 23), ImageFont.truetype("segoeui.ttf", 15)


def widget() -> None:
    from ultron.orb_window import Film, Seals, overlay

    film, seals = Film(), Seals()
    look = [("starting", "Starting", "seven seals ignite"), ("idle", "Waiting", "say its name"), ("hearing", "Listening", "follows your voice"),
            ("thinking", "Thinking", "burns black"), ("speaking", "Speaking", "talk over it to stop"), ("holding", "On hold", "“wait a sec”"),
            ("paused", "Muted", "every microphone off")]  # fmt: skip
    base, big, small = ground()
    d = ImageDraw.Draw(base)
    for i, (_, title, text) in enumerate(look):
        d.text((10 + (i + 0.5) * SIZE, SIZE + 22), title, BONE, big, "mm")
        d.text((10 + (i + 0.5) * SIZE, SIZE + 48), text, "#d9c6dd", small, "mm")
    muted, frames = overlay(SIZE, False, True, ""), []
    for n in range(COUNT):
        im, t = base.copy(), n * STEP
        for i, (mood, *_) in enumerate(look):
            length, x = film.length(mood), 10 + i * SIZE
            if length >= 200:  # too long for this loop: its end fades into its beginning
                share = max(0.0, (n - COUNT + 13) / 13)
                now, back = film.frame(mood, t + 26, SIZE), film.frame(mood, max(0, t + 26 - COUNT * STEP), SIZE)
                frame = (now * (1 - share) + back * share).astype(np.uint8)
            else:
                frame = film.frame(mood, round(t * length / (COUNT * STEP)), SIZE)
            paste(im, frame, x, 6)
            if mood == "starting":
                fade = min(1.0, (COUNT - n) / 6)
                paste(im, (seals.draw(SIZE, min(1.0, t / 74), t) * fade).astype(np.uint8), x, 6)
            if mood == "paused":
                paste(im, muted, x, 6)
        frames.append(im)
    save(frames, "widget.webp", FPS, 62, still=26)


def modes() -> None:
    """All seven dance; one after the other steps into the light."""
    from ultron.modes import MODES
    from ultron.orb_window import Film

    film, (base, big, small), cells = Film(), ground(), []
    for name, m in MODES.items():
        film.wear(m["accent"], m["beast"])
        long = film.length("speaking")
        cells.append((name.capitalize(), m, [film.frame("speaking", round(n * long / COUNT) + 9 * len(cells), SIZE) for n in range(COUNT)]))
    dim, frames, total = ImageEnhance.Brightness(base).enhance(0.72), [], COUNT * 2
    for n in range(total):
        im = dim.copy()
        for i, (title, m, reel) in enumerate(cells):
            away = abs((n / total * 7 - i - 0.5 + 3.5) % 7 - 3.5)  # 0: this one's turn
            light, x = max(0.0, min(1.0, 1.35 - away * 1.6)), 10 + i * SIZE
            if light:
                im.paste(Image.blend(im.crop((x, 0, x + SIZE, im.height)), base.crop((x, 0, x + SIZE, im.height)), light), (x, 0))
            frame = reel[n % COUNT] if light == 1 else (reel[n % COUNT] * (0.58 + 0.42 * light)).astype(np.uint8)
            paste(im, frame, x, 6)
            d, mid = ImageDraw.Draw(im), x + SIZE / 2
            colour = tuple(int(int(m["accent"][k : k + 2], 16) * (0.72 + 0.28 * light)) for k in (1, 3, 5))
            d.text((mid, SIZE + 20), title, colour, big, "mm")
            d.text((mid, SIZE + 45), m["title"], tuple(int(c * (0.72 + 0.28 * light)) for c in (217, 198, 221)), small, "mm")
            if light:
                d.rectangle((mid - 62 * light, SIZE + 61, mid + 62 * light, SIZE + 63), fill=colour)
        frames.append(im)
    save(frames, "modes.webp", FPS, 58, still=7)


# --- the page and the launch screen, filmed in slow motion ------------------------------------------------------------

# Time in the page runs K times slower, so a small laptop films it as smoothly as a fast one.
SLOWLY = """(() => { const K = %d, now = performance.now.bind(performance), p = now(), date = Date.now, d = date(), later = setTimeout, again = setInterval, raf = requestAnimationFrame;
performance.now = () => p + (now() - p) / K; Date.now = () => d + (date() - d) / K;
window.setTimeout = (f, t = 0, ...a) => later(f, t * K, ...a); window.setInterval = (f, t = 0, ...a) => again(f, t * K, ...a);
window.requestAnimationFrame = (f) => raf(() => f(performance.now())); window.__K = K; })();"""

# The page talks to this instead of the assistant.
ACTOR = """(() => { const real = window.fetch.bind(window), modes = %s, apps = %s, answer = %s; let current = 'wrath';
const json = (x) => new Response(JSON.stringify(x), { headers: { 'Content-Type': 'application/json' } }), wait = (ms) => new Promise((r) => setTimeout(r, ms));
function voice(seconds) { const rate = 8000, n = Math.round(rate * seconds * __K), b = new DataView(new ArrayBuffer(44 + n * 2));
  [0x52494646, 0, 0x57415645, 0x666d7420].forEach((v, i) => b.setUint32(i * 4, v)); b.setUint32(4, 36 + n * 2, true); b.setUint32(16, 16, true); b.setUint16(20, 1, true); b.setUint16(22, 1, true);
  b.setUint32(24, rate, true); b.setUint32(28, rate * 2, true); b.setUint16(32, 2, true); b.setUint16(34, 16, true); b.setUint32(36, 0x64617461); b.setUint32(40, n * 2, true);
  for (let i = 0; i < n; i++) { const t = i / rate / __K; b.setInt16(44 + i * 2, 15000 * Math.sin(i * 0.12) * (0.25 + 0.75 * Math.abs(Math.sin(t * 11) * Math.sin(t * 3.1 + 1))), true); }
  return new Response(new Blob([b.buffer], { type: 'audio/wav' })); }
window.fetch = async (url, opt = {}) => { const u = String(url.url ?? url);
  if (u.includes('/ultron/modes')) { if (opt.method === 'POST') current = JSON.parse(opt.body).current ?? current; return json({ current, modes }); }
  if (u.includes('/ultron/events')) return json({ events: [], hud_listening: false, muted: false, mode: modes.find((m) => m.name === current), mute: null });
  if (u.includes('/ultron/apps')) return json(apps);
  if (u.includes('/ultron/speak')) return voice(2.3);
  if (u.includes('/ultron/reply/stream')) return new Response(new ReadableStream({ async start(c) { const e = new TextEncoder();
    c.enqueue(e.encode('\\x1e' + JSON.stringify({ type: 'effort', level: 'hard' }) + '\\n')); await wait(2000);
    for (const w of answer.split(/(?<= )/)) { c.enqueue(e.encode(w)); await wait(28); } c.close(); } }));
  if (opt.method === 'POST' || u.includes('/ultron/actions')) return json({});
  return real(url, opt); }; })();"""


def film(g, seconds: float, slow: int, fps: float, steps, width: int) -> list[Image.Image]:
    """*steps*: (moment, what to do), in the time of the film."""
    cdp, shots, rolling = g.context.new_cdp_session(g), [], [True]

    def shot(e) -> None:
        if rolling:
            shots.append((time.monotonic(), e["data"]))
            cdp.send("Page.screencastFrameAck", {"sessionId": e["sessionId"]})

    cdp.on("Page.screencastFrame", shot)
    cdp.send("Animation.enable")
    cdp.send("Animation.setPlaybackRate", {"playbackRate": 1 / slow})
    size = g.viewport_size
    cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 93, "maxWidth": size["width"], "maxHeight": size["height"]})
    g.wait_for_timeout(700)
    start = time.monotonic()
    for at, do in [*steps, (seconds, lambda: None)]:
        g.wait_for_timeout(max(1, (start + at * slow - time.monotonic()) * 1000))
        do()
    rolling.clear()
    cdp.send("Page.stopScreencast")
    out, k = [], 0
    for i in range(int(seconds * fps)):
        while k + 1 < len(shots) and shots[k + 1][0] <= start + i / fps * slow:
            k += 1
        im = Image.open(io.BytesIO(base64.b64decode(shots[k][1]))).convert("RGB")
        out.append(im.resize((width, round(width * im.height / im.width)), Image.LANCZOS) if im.width != width else im)
    print(f"  filmed {len(shots)} pictures for {len(out)}")
    return out


def studio(p):
    return p.chromium.launch(channel="chrome", headless=True, args=CHROME)


def actor() -> str:
    from ultron.modes import MODES

    answer = "Dear teacher, your patience turned my questions into confidence. Thank you."
    return ACTOR % (json.dumps([{"name": n, **m, "changed": False} for n, m in MODES.items()]), json.dumps(APPS), json.dumps(answer))


def main() -> None:
    from playwright.sync_api import sync_playwright

    slow = 4
    with sync_playwright() as p:
        g = studio(p).new_page(viewport={"width": 1366, "height": 768})
        g.on("pageerror", lambda e: print("  page error:", str(e)[:200]))
        g.add_init_script(SLOWLY % slow + actor())
        g.goto("http://127.0.0.1:8010/lostvayne", wait_until="load")
        g.wait_for_timeout(9000)

        def seal(n: int):
            return lambda: g.evaluate(f"document.querySelectorAll('.lv-seals button')[{n}].click()")

        words, steps = "Thank my teacher in one line", [(1.3, seal(6)), (3.1, lambda: g.evaluate("document.getElementById('jv-input').focus()"))]
        steps += [(3.2 + 0.045 * i, lambda c=c: g.keyboard.insert_text(c)) for i, c in enumerate(words)]
        steps += [(4.8, lambda: g.keyboard.press("Enter")), (10.0, seal(0))]
        frames = film(g, 12.0, slow, 12, steps, 1100)
    save(frames, "main.webp", 12, 56, still=10, blend=6)


def looks() -> None:
    """The settings on the left, and the whole page that follows them."""
    from playwright.sync_api import sync_playwright

    slow = 4
    with sync_playwright() as p:
        g = studio(p).new_page(viewport={"width": 1366, "height": 768})
        g.on("pageerror", lambda e: print("  page error:", str(e)[:200]))
        g.add_init_script(SLOWLY % slow + actor())
        g.goto("http://127.0.0.1:8010/lostvayne", wait_until="load")
        g.wait_for_timeout(5000)
        g.evaluate("document.querySelector('[aria-label=\"Settings\"]').click()")
        g.wait_for_timeout(300)
        g.evaluate("document.querySelectorAll('[role=tab]')[1].click()")
        g.wait_for_timeout(4000)
        steps = [(1.2 + 1.45 * i, lambda n=n: g.evaluate(f"document.querySelectorAll('.lv-cards button')[{n}].click()")) for i, n in enumerate((1, 2, 3, 4, 5, 0))]
        frames = film(g, 10.0, slow, 10, steps, 1100)
    save(frames, "looks.webp", 10, 54, still=22, blend=4)


def launch() -> None:
    from playwright.sync_api import sync_playwright

    slow, seconds = 3, 8.0
    with sync_playwright() as p:
        g = studio(p).new_page(viewport={"width": 1100, "height": 618})
        g.add_init_script(SLOWLY % slow + """window.__share = 0; window.__TAURI__ = { core: { invoke: async (c) => c === 'status'
          ? { text: __share < .3 ? 'Waking the AI models' : __share < .75 ? 'Starting its mind' : 'Opening the page', progress: __share, left: Math.ceil(30 * (1 - __share)), ready: false, error: '' }
          : null }, event: { listen: async () => () => 0 } };""")
        g.goto(serve(ROOT / "app/ui"), wait_until="load")
        g.wait_for_timeout(3500)
        steps = [(i * 0.1, lambda i=i: g.evaluate(f"__share = {min(1, i / 62)}")) for i in range(1, 70)]
        frames = film(g, seconds, slow, 14, steps, 1100)
    save(frames, "launch.webp", 14, 60, still=78, blend=8)


def serve(folder: Path) -> str:
    import functools
    import http.server
    import threading

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(folder)))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{s.server_port}/index.html"


# --- ink: two drawings that move by themselves ------------------------------------------------------------------------

CALM = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
SAYS = [("Lost Vein, open Calculator", "opens the app"), ("Search the web for quiet keyboards", "in a window you can watch"),
        ("Pride mode", "gold, and very polite"), ("Wait a sec", "it stops listening"),
        ("I’m back", "and goes on where you were"), ("Stop", "silent at once")]  # fmt: skip


def bolt(rng: random.Random, x: float, end: float, y: float, wild: float) -> str:
    points = [(x, y)]
    while x < end:
        x += rng.uniform(9, 34)
        points.append((min(x, end), y + rng.uniform(-wild, wild)))
    return "M" + "L".join(f"{a:.0f} {b:.1f}" for a, b in points)


def divider() -> str:
    """The line between two chapters: a torn stroke, a diamond from the dragon's back, lightning that runs along it."""
    rng = random.Random(7)
    torn = [(x, 20 - (1 - abs(x - 500) / 500) * rng.uniform(1.5, 4)) for x in range(0, 1001, 20)]
    torn += [(x, 20 + (1 - abs(x - 500) / 500) * rng.uniform(1.5, 4)) for x in range(1000, -1, -20)]
    stroke = "M" + "L".join(f"{x} {y:.1f}" for x, y in torn) + "Z"
    bolts = "".join(f'<path class="b b{i}" d="{bolt(rng, *span, 20, 12)}"/>' for i, span in enumerate([(30, 480), (520, 970), (60, 480), (520, 940)]))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 40" aria-hidden="true">
<style>.b{{fill:none;stroke:#b45cff;stroke-width:1.8;stroke-linejoin:bevel;stroke-dasharray:130 1200;stroke-dashoffset:140;animation:run 5s linear infinite}}
.b2,.b3{{stroke:#e9c8ff;stroke-width:1;animation-delay:.18s}}@keyframes run{{0%{{stroke-dashoffset:140}}26%,100%{{stroke-dashoffset:-760}}}}
.g{{transform-origin:500px 20px;animation:beat 5s ease-in-out infinite}}@keyframes beat{{0%,32%,100%{{transform:none}}12%{{transform:scale(1.35)}}}}{CALM}</style>
<defs><linearGradient id="s"><stop offset="0" stop-color="#8a35e8" stop-opacity="0"/><stop offset=".3" stop-color="#8a35e8"/><stop offset=".5" stop-color="#ff2a1f"/><stop offset=".7" stop-color="#8a35e8"/><stop offset="1" stop-color="#8a35e8" stop-opacity="0"/></linearGradient></defs>
<path d="{stroke}" fill="url(#s)"/>{bolts}
<g class="g"><path d="M500 3L511 20L500 37L489 20Z" fill="#07050c" stroke="#ff2a1f" stroke-width="2"/><path d="M500 12L505 20L500 28L495 20Z" fill="#ff6a3a"/></g></svg>
"""


def sword() -> str:
    """The bar you type in (Brand.tsx), with things to say."""
    n, total, lines, rules = len(SAYS), 3.4 * len(SAYS), "", ""
    for i, (say, what) in enumerate(SAYS):
        wide = round(len(say) * 12.4)
        a, b, c = (100 * (i + share) / n for share in (0.03, 0.36, 0.94))
        out = min(100.0, c + 0.7)
        rules += (f"@keyframes t{i}{{0%,{a:.2f}%{{width:0}}{b:.2f}%,100%{{width:{wide + 6}px}}}}"
                  f"@keyframes o{i}{{0%,{a - 0.02:.2f}%{{opacity:0}}{a:.2f}%,{c:.2f}%{{opacity:1}}{out:.2f}%,100%{{opacity:0}}}}"
                  f"@keyframes w{i}{{0%,{b:.2f}%{{opacity:0}}{b + 1.2:.2f}%,{c:.2f}%{{opacity:1}}{out:.2f}%,100%{{opacity:0}}}}"
                  f".t{i}{{width:{wide + 6}px;animation:t{i} {total:.1f}s steps({len(say)},end) infinite}}"
                  f".o{i}{{opacity:{int(i == 0)};animation:o{i} {total:.1f}s linear infinite}}.w{i}{{opacity:{int(i == 0)};animation:w{i} {total:.1f}s linear infinite}}\n")  # fmt: skip
        lines += (f'<clipPath id="c{i}"><rect class="t{i}" x="176" y="18" height="60"/></clipPath>'
                  f'<g class="o{i}"><text class="say" x="178" y="57" textLength="{wide}" clip-path="url(#c{i})">{say}</text></g>'
                  f'<text class="what w{i}" x="878" y="56" text-anchor="end">{what}</text>\n')  # fmt: skip
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 -6 1000 112" role="img" aria-label="Things to say: {"; ".join(s for s, _ in SAYS)}">
<style>.say{{font:600 25px Bahnschrift,'Segoe UI',system-ui,sans-serif;fill:{BONE}}}.what{{font:400 18px 'Segoe UI',system-ui,sans-serif;fill:#c9a8dd}}
.glint{{fill:none;stroke:#fff;stroke-width:3;stroke-linecap:round;stroke-dasharray:60 2000;stroke-dashoffset:80;animation:glint 3.4s cubic-bezier(.4,0,.2,1) infinite}}@keyframes glint{{0%{{stroke-dashoffset:80}}40%,100%{{stroke-dashoffset:-1000}}}}
.core{{animation:glow 1.7s ease-in-out infinite alternate}}@keyframes glow{{from{{opacity:.5}}to{{opacity:1}}}}
{rules}{CALM}</style>
<defs><linearGradient id="k" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#2a1420"/><stop offset=".22" stop-color="#12080f"/><stop offset=".74" stop-color="#0c070c"/><stop offset="1" stop-color="#27322c"/></linearGradient>
<radialGradient id="r"><stop offset="0" stop-color="#ffe2b0"/><stop offset=".4" stop-color="#ff4a22"/><stop offset="1" stop-color="#ff2a1f" stop-opacity="0"/></radialGradient></defs>
<g transform="translate(104 17) scale(.886 1)"><path fill="url(#k)" d="M0 9C300 6 660 5 1000 0C982 30 940 57 862 57C560 59 250 57 0 55Z"/><path d="M0 9C300 6 660 5 1000 0" fill="none" stroke="#ff2a1f" stroke-width="2"/>
<path d="M0 55C250 57 560 59 862 57C940 57 982 30 1000 0" fill="none" stroke="#a9c4b2" stroke-width="2" opacity=".8"/><path class="glint" pathLength="1000" d="M0 55C250 57 560 59 862 57C940 57 982 30 1000 0"/></g>
<g transform="translate(0 4)" stroke="#ff2a1f"><path d="M0 46L12 33L74 31V61L12 59Z" fill="#1c070a" stroke-width="2"/><path d="M20 33L30 59M32 32.5L42 60M44 32L54 60.5M56 31.5L66 61M30 33L20 59M42 32L32 60M54 32L44 60.5M66 31L56 61" stroke-width="1.6"/>
<path d="M88 46L78 24L92 14L98 -6L108 12L124 4L118 20L134 24L120 34L128 46L120 58L134 68L118 72L124 88L108 80L98 98L92 78L78 68Z" fill="#8c1512" stroke-width="2"/><circle cx="102" cy="46" r="23" fill="#14070d" stroke-width="3"/></g>
<circle class="core" cx="102" cy="50" r="21" fill="url(#r)"/>
{lines}</svg>
"""


def pets() -> None:
    """The seven companions, each acting out what Lostvayne does: drawn by the page's own code (lib/pet.ts)."""
    import subprocess
    import tempfile

    from playwright.sync_api import sync_playwright

    w, h, n, fps = 1200, 190, 96, 16
    with tempfile.TemporaryDirectory() as tmp:
        js = Path(tmp) / "pet.js"
        subprocess.run(["npx", "esbuild", "src/lib/pet.ts", "--bundle", "--format=iife", "--global-name=P", f"--outfile={js}"], cwd=ROOT / "frontend", check=True, shell=True, stdin=subprocess.DEVNULL, capture_output=True)  # nosemgrep
        code = js.read_text(encoding="utf-8")
    page = """<body style="margin:0;background:transparent"><canvas id="c"></canvas><script>%s
const W = %d, H = %d, c = document.getElementById('c'), g = c.getContext('2d'); c.width = W; c.height = H;
const A = [['dragon','#ff2a1f'],['serpent','#2fe39a'],['fox','#ff8a1f'],['grizzly','#4aa8ff'],['goat','#ff4fa3'],['boar','#a45cff'],['lion','#ffd25e']];
const M = ['listen', 'think', 'work', 'speak', 'done', 'idle'], pets = A.map((_, i) => { const p = P.newPet(100); p.dir = i < 4 ? 1 : -1; p.t = i; return p; });
let seed = 7; const chance = () => (seed = (seed * 16807) %% 2147483647) / 2147483647;
window.shot = (t) => { g.setTransform(1,0,0,1,0,0); g.clearRect(0,0,W,H);
  pets.forEach((p, i) => { const mood = M[Math.floor(t + i * 0.86) %% M.length], w = { width: 200, mood, level: 0.35 + 0.35 * Math.sin(t * 9 + i), look: i < 4 ? 400 : -400, calm: false };
    for (let k = 0; k < 4; k++) { p.goal = null; P.step(p, w, 1 / 64, chance); p.x = 100; } if (mood === 'think') p.goal = 1;
    g.setTransform(1.24,0,0,1.24, W * (i + 0.5) / 7, H - 14 + p.y * 0.42); P.draw(g, p, A[i][0], A[i][1], w); }); return c.toDataURL('image/png'); };
</script>""" % (code, w, h)
    with sync_playwright() as p:
        b = studio(p)
        g = b.new_page(viewport={"width": w, "height": h})
        g.set_content(page)
        frames = []
        for i in range(n):
            im = night(w, h).convert("RGB")
            shot = Image.open(io.BytesIO(base64.b64decode(g.evaluate(f"shot({i / fps})").split(",")[1])))
            im.paste(shot, (0, 0), shot)
            frames.append(im)
        b.close()
    save(frames, "pets.webp", fps, 78, 10)


def ink() -> None:
    for name, text in (("divider.svg", divider()), ("say.svg", sword())):
        (OUT / name).write_text(text, encoding="utf-8", newline="\n")
        print(name, len(text), "characters")


PARTS = {"widget": widget, "modes": modes, "main": main, "looks": looks, "launch": launch, "pets": pets, "ink": ink}
if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for part in sys.argv[1:] or PARTS:
        PARTS[part]()
