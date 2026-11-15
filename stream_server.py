"""
Play the game in a web browser WITHOUT pygbag.

The game runs normally on this computer (no window is shown).  Every frame is
sent to the browser as a live JPEG stream, and the browser sends mouse and
keyboard input back.  Music and click sounds play in the browser.

    pip install flask pillow pygame-ce
    python stream_server.py              # then open http://localhost:8080

Options:  --port 8080   --local (only this PC)   --fps 30   --quality 75
"""
import argparse
import asyncio
import io
import json
import logging
import os
import queue
import socket
import sys
import threading
import time
import traceback
from pathlib import Path

# The game draws into memory only; the browser is the screen and the speaker.
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ["MARS_NO_EXIT"] = "1"          # no EXIT button: a visitor must not stop the server

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

try:
    import pygame
    from flask import Flask, Response, request, send_from_directory
    from PIL import Image
except ImportError as err:
    sys.exit(f"Missing package ({err}).\nInstall them with:  pip install flask pillow pygame-ce")

# --------------------------------------------------------------------------
# Settings (overridden by the command line in main())
# --------------------------------------------------------------------------
FPS = 30
JPEG_QUALITY = 75

# --------------------------------------------------------------------------
# Shared state between the game (main thread) and the web server (threads)
# --------------------------------------------------------------------------
_cond = threading.Condition()          # signals "a new frame is ready"
_latest_jpeg = None
_frame_no = 0
_viewers = 0                           # only encode frames while someone is watching
_pending = None                        # (size, raw RGB bytes) waiting for the encoder
_pending_ready = threading.Event()

_remote_lock = threading.Lock()
_remote_events = []                    # pygame events typed by the browser
_mouse_pos = (0, 0)
_mouse_buttons = [False, False, False]
_keys_down = set()

_subs = []                             # one queue per open /events connection
_subs_lock = threading.Lock()
_state = {"music": None, "cursor": "default"}


def broadcast(message):
    data = json.dumps(message)
    with _subs_lock:
        for q in _subs:
            q.put(data)


# --------------------------------------------------------------------------
# Frame capture: runs inside pygame.display.flip() on the game thread
# --------------------------------------------------------------------------
_tobytes = getattr(pygame.image, "tobytes", None) or pygame.image.tostring
_last_capture = 0.0


def _capture_frame():
    global _pending, _last_capture
    if _viewers <= 0:
        return
    now = time.perf_counter()
    if now - _last_capture < 1.0 / FPS:
        return
    surface = pygame.display.get_surface()
    if surface is None:
        return
    _last_capture = now
    _pending = (surface.get_size(), _tobytes(surface, "RGB"))
    _pending_ready.set()


def _encoder_loop():
    global _latest_jpeg, _frame_no
    while True:
        _pending_ready.wait()
        _pending_ready.clear()
        job = _pending
        if job is None:
            continue
        size, raw = job
        buffer = io.BytesIO()
        Image.frombytes("RGB", size, raw).save(buffer, "JPEG", quality=JPEG_QUALITY)
        with _cond:
            _latest_jpeg = buffer.getvalue()
            _frame_no += 1
            _cond.notify_all()


# --------------------------------------------------------------------------
# Browser input -> pygame
# --------------------------------------------------------------------------
_JS_KEYS = {
    "Enter": pygame.K_RETURN, "Backspace": pygame.K_BACKSPACE, "Tab": pygame.K_TAB,
    "Escape": pygame.K_ESCAPE, " ": pygame.K_SPACE, "Delete": pygame.K_DELETE,
    "ArrowUp": pygame.K_UP, "ArrowDown": pygame.K_DOWN,
    "ArrowLeft": pygame.K_LEFT, "ArrowRight": pygame.K_RIGHT,
    "Home": pygame.K_HOME, "End": pygame.K_END,
    "PageUp": pygame.K_PAGEUP, "PageDown": pygame.K_PAGEDOWN,
    "Shift": pygame.K_LSHIFT, "Control": pygame.K_LCTRL, "Alt": pygame.K_LALT,
}


def _pygame_key(js_key):
    if js_key in _JS_KEYS:
        return _JS_KEYS[js_key]
    if len(js_key) == 1:
        return ord(js_key.lower())      # letters, digits and punctuation match ASCII
    return None


def _handle_input(ev):
    global _mouse_pos
    kind = ev.get("t")
    events = []

    if kind in ("move", "down", "up"):
        new_pos = (int(ev.get("x", 0)), int(ev.get("y", 0)))
        button = {0: 1, 1: 2, 2: 3}.get(ev.get("b", 0), 1)
        with _remote_lock:
            rel = (new_pos[0] - _mouse_pos[0], new_pos[1] - _mouse_pos[1])
            _mouse_pos = new_pos
            if kind == "down":
                _mouse_buttons[button - 1] = True
                events.append(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                                 pos=new_pos, button=button, touch=False))
            elif kind == "up":
                _mouse_buttons[button - 1] = False
                events.append(pygame.event.Event(pygame.MOUSEBUTTONUP,
                                                 pos=new_pos, button=button, touch=False))
            else:
                events.append(pygame.event.Event(pygame.MOUSEMOTION, pos=new_pos, rel=rel,
                                                 buttons=tuple(_mouse_buttons), touch=False))

    elif kind == "wheel":
        y = 1 if ev.get("y", 0) > 0 else -1
        events.append(pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=y, flipped=False,
                                         precise_x=0.0, precise_y=float(y)))

    elif kind == "key":
        js_key = str(ev.get("key", ""))
        key = _pygame_key(js_key)
        if key is not None:
            if ev.get("down"):
                _keys_down.add(key)
                text = js_key if len(js_key) == 1 else ""
                events.append(pygame.event.Event(pygame.KEYDOWN, key=key, mod=0,
                                                 unicode=text, scancode=0))
                if text:                       # the name/age boxes read TEXTINPUT
                    events.append(pygame.event.Event(pygame.TEXTINPUT, text=text))
            else:
                _keys_down.discard(key)
                events.append(pygame.event.Event(pygame.KEYUP, key=key, mod=0, unicode="",
                                                 scancode=0))

    elif kind == "blur":                       # tab lost focus: release everything
        _keys_down.clear()
        _mouse_buttons[:] = [False, False, False]

    if events:
        with _remote_lock:
            _remote_events.extend(events)


class _KeyState:
    """Stands in for pygame.key.get_pressed()."""
    def __getitem__(self, key):
        return key in _keys_down


def _install_pygame_patches():
    real_flip, real_update, real_get = (pygame.display.flip, pygame.display.update,
                                        pygame.event.get)

    def flip():
        real_flip()
        _capture_frame()

    def update(*args, **kwargs):
        real_update(*args, **kwargs)
        _capture_frame()

    def get(*args, **kwargs):
        events = real_get(*args, **kwargs)
        if args or kwargs:
            return events
        with _remote_lock:
            remote = list(_remote_events)
            _remote_events.clear()
        return list(events) + remote

    def set_cursor(*args, **kwargs):
        value = "pointer" if args and args[0] == pygame.SYSTEM_CURSOR_HAND else "default"
        if value != _state["cursor"]:
            _state["cursor"] = value
            broadcast({"type": "cursor", "value": value})

    pygame.display.flip = flip
    pygame.display.update = update
    pygame.event.get = get
    pygame.mouse.get_pos = lambda: _mouse_pos
    pygame.mouse.get_pressed = lambda num_buttons=3, *a, **k: tuple(_mouse_buttons[:num_buttons])
    pygame.mouse.set_cursor = set_cursor
    pygame.key.get_pressed = lambda: _KeyState()


def _install_sound_patches():
    """Sounds are played by the browser, so the game just reports what it wants."""
    import core.music as music            # must happen before the screens import it

    def set_music(name):
        _state["music"] = name
        broadcast({"type": "music", "name": name})

    music.home_music_start = lambda: set_music("home")
    music.game_music_start = lambda: set_music("game")
    music.music_stop = lambda: set_music(None)
    music.button_click = lambda: broadcast({"type": "click"})


# --------------------------------------------------------------------------
# The web page and the server
# --------------------------------------------------------------------------
PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, user-scalable=no">
<title>Junior Astronaut Mission Trainer</title>
<style>
  html, body { margin: 0; height: 100%; background: #05060f; overflow: hidden; }
  #wrap { position: fixed; inset: 0; display: flex; align-items: center; justify-content: center; }
  #screen { width: min(100vw, calc(100vh * 11 / 6)); height: auto; aspect-ratio: 11 / 6;
            background: #0a0e28; touch-action: none; user-select: none; -webkit-user-drag: none; }
  #start { position: fixed; inset: 0; display: flex; flex-direction: column; gap: 14px;
           align-items: center; justify-content: center; background: rgba(5, 6, 15, .92);
           color: #cfd6ff; font-family: system-ui, sans-serif; z-index: 2; }
  #go { font-size: 28px; padding: 16px 40px; border: 0; border-radius: 14px; cursor: pointer;
        background: #16849d; color: #fff; }
  #go:hover { background: #28aebe; }
</style></head>
<body>
<div id="wrap"><img id="screen" src="/stream" alt="game" draggable="false"></div>
<div id="start"><button id="go">&#9654; Click to play</button><div>Sound is on - check your volume</div></div>
<script>
const img = document.getElementById('screen');
const startBox = document.getElementById('start');

// ---------- sound (the game tells us what to play) ----------
let unlocked = false, wantMusic = null;
const bgm = new Audio(); bgm.loop = true; bgm.volume = 0.3;
const clickSnd = new Audio('/music/click.ogg'); clickSnd.volume = 0.8;

function applyMusic(restart) {
  if (!unlocked) return;
  if (!wantMusic) { bgm.pause(); return; }
  const src = '/music/' + wantMusic + '.ogg';
  if (!bgm.src.endsWith(src)) bgm.src = src;
  if (restart) bgm.currentTime = 0;
  bgm.play().catch(() => {});
}
document.getElementById('go').addEventListener('click', () => {
  unlocked = true; startBox.style.display = 'none'; applyMusic(false);
});
const events = new EventSource('/events');
events.onmessage = (e) => {
  const m = JSON.parse(e.data);
  if (m.type === 'music') { wantMusic = m.name; applyMusic(true); }
  else if (m.type === 'click') { if (unlocked) { const a = clickSnd.cloneNode(); a.volume = 0.8; a.play().catch(() => {}); } }
  else if (m.type === 'cursor') { img.style.cursor = m.value; }
};

// ---------- input (sent in order, one request at a time) ----------
let queue = [], lastMove = null, inflight = false;
function pos(e) {
  const r = img.getBoundingClientRect();
  const w = img.naturalWidth || 1100, h = img.naturalHeight || 600;
  const x = Math.round((e.clientX - r.left) * w / r.width);
  const y = Math.round((e.clientY - r.top) * h / r.height);
  return [Math.max(0, Math.min(w - 1, x)), Math.max(0, Math.min(h - 1, y))];
}
function flushMove() { if (lastMove) { queue.push(lastMove); lastMove = null; } }
function flush() {
  flushMove();
  if (inflight || !queue.length) return;
  const body = JSON.stringify(queue); queue = []; inflight = true;
  fetch('/input', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body })
    .catch(() => {}).finally(() => { inflight = false; });
}
setInterval(flush, 16);

img.addEventListener('pointermove', (e) => { const [x, y] = pos(e); lastMove = { t: 'move', x, y }; });
img.addEventListener('pointerdown', (e) => {
  img.setPointerCapture(e.pointerId); flushMove();
  const [x, y] = pos(e); queue.push({ t: 'down', x, y, b: e.button }); e.preventDefault();
});
img.addEventListener('pointerup', (e) => {
  flushMove(); const [x, y] = pos(e); queue.push({ t: 'up', x, y, b: e.button });
});
img.addEventListener('wheel', (e) => { queue.push({ t: 'wheel', y: e.deltaY > 0 ? -1 : 1 }); e.preventDefault(); }, { passive: false });
img.addEventListener('contextmenu', (e) => e.preventDefault());

const GAME_KEYS = new Set(['ArrowUp','ArrowDown','ArrowLeft','ArrowRight',' ','Backspace','Tab','Enter','Escape','PageUp','PageDown','Home','End','Delete']);
window.addEventListener('keydown', (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey) return;      // keep browser shortcuts working
  if (GAME_KEYS.has(e.key)) e.preventDefault();
  queue.push({ t: 'key', down: true, key: e.key });
});
window.addEventListener('keyup', (e) => queue.push({ t: 'key', down: false, key: e.key }));
window.addEventListener('blur', () => queue.push({ t: 'blur' }));
</script></body></html>
"""

app = Flask(__name__)


@app.route("/")
def index():
    return Response(PAGE, mimetype="text/html")


@app.route("/stream")
def stream():
    def frames():
        global _viewers
        with _cond:
            _viewers += 1
        last = -1
        try:
            while True:
                with _cond:
                    _cond.wait_for(lambda: _frame_no != last, timeout=2)
                    jpeg, last = _latest_jpeg, _frame_no
                if jpeg:
                    yield (b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                           + str(len(jpeg)).encode() + b"\r\n\r\n" + jpeg + b"\r\n")
        finally:
            with _cond:
                _viewers -= 1
    return Response(frames(), mimetype="multipart/x-mixed-replace; boundary=frame",
                    headers={"Cache-Control": "no-store"})


@app.route("/events")
def events():
    q = queue.Queue()
    with _subs_lock:
        _subs.append(q)

    def messages():
        try:
            yield "data: " + json.dumps({"type": "music", "name": _state["music"]}) + "\n\n"
            yield "data: " + json.dumps({"type": "cursor", "value": _state["cursor"]}) + "\n\n"
            while True:
                try:
                    yield "data: " + q.get(timeout=15) + "\n\n"
                except queue.Empty:
                    yield ": keep-alive\n\n"
        finally:
            with _subs_lock:
                if q in _subs:
                    _subs.remove(q)
    return Response(messages(), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


@app.route("/input", methods=["POST"])
def receive_input():
    batch = request.get_json(silent=True)
    if isinstance(batch, list):
        for ev in batch:
            if isinstance(ev, dict):
                _handle_input(ev)
    return "", 204


@app.route("/music/<path:name>")
def music_file(name):
    return send_from_directory(ROOT / "music", name)


# --------------------------------------------------------------------------
# Start everything
# --------------------------------------------------------------------------
def _lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return None
    finally:
        s.close()


async def _play():
    from screens.user_input import run_user
    from screens.home import run_home
    from core.dataset import personal_infor_read, initialize_user, initialize_history
    while True:
        initialize_user()
        initialize_history()
        if not personal_infor_read():
            await run_user().main_loop()        # name + age -> how to play -> home
        else:
            await run_home().main_loop()        # returns only after RESET


def main():
    global FPS, JPEG_QUALITY
    parser = argparse.ArgumentParser(description="Play the game in a web browser.")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--local", action="store_true", help="only allow this computer")
    parser.add_argument("--fps", type=int, default=FPS)
    parser.add_argument("--quality", type=int, default=JPEG_QUALITY, help="JPEG quality 30-95")
    args = parser.parse_args()
    FPS, JPEG_QUALITY = max(5, args.fps), max(30, min(95, args.quality))

    logging.getLogger("werkzeug").setLevel(logging.ERROR)   # no log line per mouse move
    threading.Thread(target=_encoder_loop, daemon=True).start()
    host = "127.0.0.1" if args.local else "0.0.0.0"
    threading.Thread(
        target=lambda: app.run(host=host, port=args.port, threaded=True,
                               use_reloader=False, debug=False),
        daemon=True).start()

    print(f"\n  Game is running.  Open  http://localhost:{args.port}")
    ip = None if args.local else _lan_ip()
    if ip:
        print(f"  Same Wi-Fi/network:     http://{ip}:{args.port}")
    print("  Press Ctrl+C here to stop.\n")

    _install_pygame_patches()
    _install_sound_patches()
    try:
        asyncio.run(_play())
    except KeyboardInterrupt:
        print("Stopped.")
    except Exception:
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
