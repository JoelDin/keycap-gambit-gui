"""Sound through pygame.mixer: the game's synth sfx, its music loops and real switch recordings.

Everything comes from the logic package, nothing is bundled twice:

* sfx bank: ``keycap_gambit.synth.build_bank()`` ("select", "confirm", "back", "error", "coin",
  "chips", "mult", "xmult", "money", "tick0".."tick11", "win", "lose", "fanfare", "shatter",
  "bell", "boss", "score", "buy", "install", "discard", "sw_<profile>", "sp_<profile>")
* music: ``synth.TRACKS`` ("loading", "menu", "shop", "game", "boss"), rendered once and cached
  in the same folder the terminal edition uses (``synth.cache_dir()``)
* switch packs: ``keycap_gambit.keysound`` (press/release per physical key, tone, stereo)

API (``app.audio``)::

    audio.play("confirm")                       # gain=1.0, min_gap=0.0, pan=-1..1
    audio.play_switch("blue", space=False)       # the game's synth switch clicks
    audio.music("menu")                          # crossfade; music(None) fades out; scale=0.55
    audio.set_volumes(sfx=0.8, music=0.5); audio.set_enabled(False)
    audio.keys.select(pack_id, mode, layout, tone, stereo)   # real keyboard recordings
    audio.keys.down("KeyA"); audio.keys.up("KeyA")           # physical key codes (KeyboardEvent.code)
    audio.keys.press("a")                                    # a typed char without key-up events
    audio.active, audio.backend

With no audio device (or ``--mute``) every call is a silent no-op.
"""

from __future__ import annotations

import array
import os
import random
import subprocess
import sys
import threading
import time

import numpy as np
import pygame

from keycap_gambit import keysound as KS
from keycap_gambit import synth

MUSIC_FADE_MS = 650


def init_mixer() -> bool:
    """Call before ``pygame.init()`` so the mixer opens with low latency. Safe to call twice."""
    try:
        pygame.mixer.pre_init(44100, -16, 2, 512)
        return True
    except pygame.error:
        return False


RENDER_FLAG = "--render-music-cache"       # the packaged executable's music-rendering child mode


class _Delayed:
    __slots__ = ("at", "fn")

    def __init__(self, at, fn):
        self.at, self.fn = at, fn


class Audio:
    def __init__(self, enabled: bool = True, sfx_vol: float = 0.8, music_vol: float = 0.5,
                 render_music: bool = True):
        self.ok = False
        self.backend = None
        self.freq, self.fmt, self.nch = 44100, -16, 2
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(44100, -16, 2, 512)
            self.freq, self.fmt, self.nch = pygame.mixer.get_init()
            pygame.mixer.set_num_channels(48)
            pygame.mixer.set_reserved(2)              # 0 and 1: the music crossfade pair
            self.ok = True
            drv = os.environ.get("SDL_AUDIODRIVER") or ""
            try:
                from pygame import _sdl2  # noqa: F401
                names = pygame._sdl2.audio.get_audio_device_names(False)
                drv = names[0] if names else drv
            except Exception:
                pass
            self.backend = f"SDL mixer{(' · ' + drv) if drv else ''}"
        except (pygame.error, Exception):
            self.ok = False
        self.enabled = bool(enabled and self.ok)
        self.sfx_vol = float(sfx_vol)
        self.music_vol = float(music_vol)
        self._refresh_at = 0.0
        self.music_scale = 1.0
        self.bank: dict = {}
        self.tracks: dict = {}
        self._music_name = None
        self._music_ch = 0
        self._want = None
        self._last: dict = {}
        self._delayed: list = []
        self._lock = threading.Lock()
        self.ready_sfx = threading.Event()
        self.ready_music = threading.Event()
        self._render_proc = None
        self.keys = KeyPlayer(self)
        if self.ok:
            from .web import spawn                  # (in a web page there are no threads: it runs now)
            spawn(self._load_bank)
            spawn(self._load_music, render_music)
        else:
            self.ready_sfx.set()
            self.ready_music.set()

    # ------------------------------------------------------------ conversion
    def to_sound(self, pcm, rate: int) -> pygame.mixer.Sound | None:
        """Mono int16 samples at ``rate`` -> a Sound in the mixer's format."""
        if not self.ok:
            return None
        x = np.frombuffer(pcm, dtype=np.int16) if not isinstance(pcm, np.ndarray) else pcm
        if len(x) == 0:
            return None
        x = x.astype(np.float32)
        if rate != self.freq:
            n = max(1, int(len(x) * self.freq / rate))
            x = np.interp(np.linspace(0, len(x) - 1, n, dtype=np.float32), np.arange(len(x), dtype=np.float32), x)
        return self._make(x, x)

    def _make(self, left, right) -> pygame.mixer.Sound | None:
        try:
            if self.nch == 1:
                data = (left + right) * 0.5
                arr = np.clip(data, -32767, 32767).astype(np.int16)
            else:
                st = np.stack([left, right], axis=1)
                if self.nch > 2:
                    st = np.concatenate([st, np.zeros((len(st), self.nch - 2), np.float32)], axis=1)
                arr = np.clip(st, -32767, 32767).astype(np.int16)
            if self.fmt in (-16, 16, 32784, -32784) or abs(self.fmt) == 16:
                return pygame.mixer.Sound(buffer=arr.tobytes())
            if self.fmt in (32, -32, 33056):            # float mixers
                return pygame.mixer.Sound(buffer=(arr.astype(np.float32) / 32768.0).tobytes())
            return pygame.mixer.Sound(buffer=arr.tobytes())
        except (pygame.error, ValueError):
            return None

    # ------------------------------------------------------------ loading
    def _load_bank(self) -> None:
        try:
            raw = synth.build_bank()
            bank = {}
            for name, variants in raw.items():
                snds = [self.to_sound(synth.to_pcm(v), synth.SR) for v in variants]
                bank[name] = [s for s in snds if s is not None]
            self.bank = bank
        except Exception:
            self.bank = {}
        finally:
            self.ready_sfx.set()

    def _load_music(self, render: bool) -> None:
        try:
            directory = synth.cache_dir()
            os.makedirs(directory, exist_ok=True)
        except OSError:
            directory = None
        missing = [n for n in synth.TRACKS if not (directory and os.path.exists(os.path.join(directory, n + ".raw")))]
        if missing and render and directory:
            # rendering is pure Python and slow: do it in a child process so frames don't stutter
            # (a packaged executable has no "python -m": it runs itself with a hidden flag instead)
            cmd = ([sys.executable, RENDER_FLAG, directory] if getattr(sys, "frozen", False)
                   else [sys.executable, "-m", "keycap_gambit.synth", directory])
            try:
                flags = 0x08000000 if sys.platform == "win32" else 0   # CREATE_NO_WINDOW
                self._render_proc = subprocess.Popen(
                    cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
            except (OSError, ValueError):
                self._render_proc = None
        deadline = time.monotonic() + 120
        pending = list(synth.TRACKS)
        while pending and not getattr(self, "_closed", False):
            for name in list(pending):
                path = os.path.join(directory, name + ".raw") if directory else None
                data = None
                if path and os.path.exists(path):
                    try:
                        data = array.array("h")
                        with open(path, "rb") as f:
                            data.frombytes(f.read())
                    except (OSError, ValueError):
                        data = None
                elif self._render_proc is None or self._render_proc.poll() is not None:
                    if not render:
                        pending.remove(name)
                        continue
                    data = synth.TRACKS[name]().pcm()      # no child process: render here
                    if path:
                        try:
                            tmp = path + f".tmp{os.getpid()}"
                            with open(tmp, "wb") as f:
                                f.write(data.tobytes())
                            os.replace(tmp, path)
                        except OSError:
                            pass
                if data:
                    snd = self.to_sound(data, synth.SR)
                    if snd is not None:
                        self.tracks[name] = snd
                    pending.remove(name)
            if pending:
                if time.monotonic() < deadline:
                    time.sleep(0.15)
                else:                            # a slow first render: stop blocking, keep polling
                    self.ready_music.set()
                    time.sleep(2.0)
        self.ready_music.set()

    # ------------------------------------------------------------ sfx
    @property
    def active(self) -> bool:
        return self.enabled

    def _channel_play(self, snd, vol: float, pan: float = 0.0, loops: int = 0):
        ch = pygame.mixer.find_channel(True)
        if ch is None:
            return None
        ch.play(snd, loops=loops)
        pan = max(-1.0, min(1.0, pan))
        vol = max(0.0, min(1.0, vol))
        ch.set_volume(vol * min(1.0, 1.0 - pan), vol * min(1.0, 1.0 + pan))
        return ch

    def play(self, name: str, gain: float = 1.0, min_gap: float = 0.0, pan: float = 0.0) -> None:
        """A sound effect from the synth bank (random variant)."""
        if not self.enabled:
            return
        variants = self.bank.get(name)
        if not variants:
            return
        if min_gap:
            now = time.monotonic()
            if now - self._last.get(name, 0.0) < min_gap:
                return
            self._last[name] = now
        self._channel_play(random.choice(variants), self.sfx_vol * gain, pan)

    def play_switch(self, profile: str, space: bool = False, pan: float = 0.0, gain: float = 1.0) -> None:
        """The game's synthesised switch click for a profile (membrane, red, blue, ...)."""
        self.play(("sp_" if space else "sw_") + profile, gain, pan=pan)

    def after(self, delay: float, fn) -> None:
        """Run ``fn`` after ``delay`` seconds (checked every frame in ``update``)."""
        self._delayed.append(_Delayed(time.monotonic() + delay, fn))

    # ------------------------------------------------------------ music
    def _apply_music_volume(self) -> None:
        ch = pygame.mixer.Channel(self._music_ch)
        ch.set_volume(self._music_volume() if self.enabled else 0.0)
        if self._refresh_at:            # a fade is running: it would overwrite this, so repeat later
            self._refresh_at = max(self._refresh_at, time.monotonic() + 0.05)

    def _music_volume(self) -> float:
        return max(0.0, min(1.0, self.music_vol * self.music_scale * 0.9))

    def music(self, name: str | None, scale: float = 1.0) -> None:
        """Crossfade to a looping track (``None`` fades out). ``scale`` lowers it (e.g. 0.55)."""
        self.music_scale = scale
        if not self.ok:
            return
        if name == self._music_name:
            self._apply_music_volume()
            if name is None or pygame.mixer.Channel(self._music_ch).get_busy():
                return
        self._want = name
        self._start_music()

    def _start_music(self) -> None:
        name = self._want
        if name is not None and name not in self.tracks:
            return                                        # starts in update() once loaded
        self._want = None
        old = pygame.mixer.Channel(self._music_ch)
        if self._music_name is not None:
            old.fadeout(MUSIC_FADE_MS)
        self._music_name = name
        if name is None:
            return
        self._music_ch = 1 - self._music_ch
        ch = pygame.mixer.Channel(self._music_ch)
        ch.stop()
        # SDL_mixer's fade-in ramps to the volume the channel had BEFORE play() and ignores any
        # set_volume() during the fade: set it first, and again once the fade is over
        vol = self._music_volume() if self.enabled else 0.0
        ch.set_volume(vol)
        ch.play(self.tracks[name], loops=-1, fade_ms=MUSIC_FADE_MS if vol > 0 else 0)
        self._refresh_at = time.monotonic() + MUSIC_FADE_MS / 1000 + 0.05

    @property
    def music_name(self) -> str | None:
        return self._music_name

    # ------------------------------------------------------------ settings
    def set_volumes(self, sfx: float | None = None, music: float | None = None) -> None:
        if sfx is not None:
            self.sfx_vol = float(sfx)
        if music is not None:
            self.music_vol = float(music)
        if self.ok:
            self._apply_music_volume()

    def set_enabled(self, on: bool) -> None:
        self.enabled = bool(on and self.ok)
        if self.ok:
            if not self.enabled:
                for i in range(pygame.mixer.get_num_channels()):
                    if i > 1:
                        pygame.mixer.Channel(i).stop()
            self._apply_music_volume()

    # ------------------------------------------------------------ per frame
    def update(self, dt: float = 0.0) -> None:
        if self._refresh_at and time.monotonic() >= self._refresh_at and self.ok:
            self._refresh_at = 0.0
            pygame.mixer.Channel(self._music_ch).set_volume(self._music_volume() if self.enabled else 0.0)
        if self._want is not None and self._want in self.tracks:
            self._start_music()
        if self._delayed:
            now = time.monotonic()
            due = [d for d in self._delayed if d.at <= now]
            if due:
                self._delayed = [d for d in self._delayed if d.at > now]
                for d in due:
                    try:
                        d.fn()
                    except Exception:
                        if os.environ.get("KG_GUI_DEBUG") or os.environ.get("KG_GUI_STRICT"):
                            raise
                        import traceback
                        traceback.print_exc()

    def close(self) -> None:
        self._closed = True
        try:
            if self._render_proc is not None and self._render_proc.poll() is None:
                pass        # let it finish writing the cache: it exits by itself
            if self.ok:
                pygame.mixer.stop()
        except pygame.error:
            pass


# =================================================================== switch packs
class KeyPlayer:
    """Real keyboard recordings (``keycap_gambit.keysound`` packs) on pygame channels.

    ``down(code)`` / ``up(code)`` take physical key codes (``"KeyA"``, ``"Space"``...), which the
    App derives from SDL scancodes, so the press sounds on key-down and the release on key-up,
    each key panned to where it sits on the board.
    """

    def __init__(self, audio: Audio):
        self.audio = audio
        self.current: str | None = None
        self.mode = "full"
        self.tone = "normal"
        self.width = 0.6
        self.layout = None
        self.packs: dict = {}
        self.errors: dict = {}
        self._building = None
        self._lock = threading.Lock()
        self._sounds: dict = {}       # (pack key, code, which, variant) -> Sound
        self._chan: dict = {}         # ("p"/"r", code) -> Channel
        self.held: dict = {}
        self.rng = random.Random()
        self._last_code = None
        self._last_t = 0.0

    def select(self, pack_id: str | None, mode: str = "full", layout=None, tone: str = "normal",
               stereo: bool = True) -> None:
        p = KS.info(pack_id)
        self.current = p.id if p else None
        self.mode = mode if mode in KS.MODES else "full"
        self.tone = tone if tone in KS.TONES else "normal"
        self.width = 0.6 if stereo else 0.0
        self.layout = layout
        self._kick()

    def select_prefs(self, prefs: dict, layout=None) -> None:
        """Select from ``save["practice"]`` (sound, sound_mode, sound_tone, sound_stereo)."""
        self.select(prefs.get("sound"), prefs.get("sound_mode") or "full", layout,
                    prefs.get("sound_tone") or "normal", prefs.get("sound_stereo", True))

    @property
    def _key(self) -> tuple:
        return (self.current, self.tone)

    def _kick(self) -> None:
        if not self.audio.ok:
            return
        with self._lock:
            want = self._key
            if want[0] is None or want in self.packs or want[0] in self.errors or self._building is not None:
                return
            self._building = want
        from .web import spawn
        spawn(self._build, want)

    def _build(self, key: tuple) -> None:
        pid, tone = key
        try:
            base = self.packs.get((pid, "normal")) or KS.load(KS.info(pid))
            pack = base.toned(tone)
            with self._lock:
                self.packs[(pid, "normal")] = base
                self.packs[key] = pack
                for old in [k for k in self.packs if k[0] != self.current][:-4]:
                    del self.packs[old]
        except Exception as e:     # a broken user pack must not break the game
            self.errors[pid] = str(e) or type(e).__name__
        finally:
            with self._lock:
                self._building = None
            self._kick()

    @property
    def ready(self) -> bool:
        return self._key in self.packs

    @property
    def error(self) -> str | None:
        return self.errors.get(self.current or "")

    def wait(self, timeout: float = 3.0) -> bool:
        end = time.monotonic() + timeout
        while not self.ready and self.current not in self.errors and time.monotonic() < end:
            time.sleep(0.01)
        return self.ready

    # ------------------------------------------------------------ playing
    def _sound(self, pack, code: str, which: int, variant: int):
        k = (self._key, code, which, variant)
        s = self._sounds.get(k)
        if s is None:
            clip = (pack.keys.get(code) or pack.keys["KeyF"])[which]
            if not clip:
                return None
            x = np.frombuffer(clip, dtype=np.int16).astype(np.float32)
            f = KS.Pack.PITCHES[variant]
            if f != 1.0:
                n = max(1, int(len(x) / f))
                x = np.interp(np.arange(n, dtype=np.float32) * f, np.arange(len(x), dtype=np.float32), x)
            if KS.RATE != self.audio.freq:
                n = max(1, int(len(x) * self.audio.freq / KS.RATE))
                x = np.interp(np.linspace(0, len(x) - 1, n, dtype=np.float32), np.arange(len(x), dtype=np.float32), x)
            s = self.audio._make(x, x)
            if len(self._sounds) > 1200:
                self._sounds.clear()
            self._sounds[k] = s
        return s

    def _play(self, code: str, which: int, gain: float = 1.0, tag: str = "p") -> None:
        a = self.audio
        if not a.enabled:
            return
        pack = self.packs.get(self._key)
        if pack is None:
            return
        snd = self._sound(pack, code, which, self.rng.randrange(3))
        if snd is None:
            return
        old = self._chan.get((tag, code))
        if old is not None and old.get_busy():
            old.stop()
        g = gain * self.rng.uniform(0.9, 1.0) * a.sfx_vol / 0.8
        pan = (KS.key_x(code) - 0.5) * 2 * self.width
        ch = a._channel_play(snd, min(1.0, g), pan)
        if ch is not None:
            self._chan[(tag, code)] = ch

    def down(self, code: str | None) -> None:
        """A physical key went down."""
        if code is None:
            return
        self.held[code] = time.monotonic()
        rel = self._chan.get(("r", code))
        if rel is not None and rel.get_busy():
            rel.stop()
        if self.mode != "release":
            self._play(code, 0, tag="p")

    def up(self, code: str | None) -> None:
        """A physical key came back up."""
        self.held.pop(code, None)
        if code is None or self.mode == "press":
            return
        self._play(code, 1, gain=1.0 if self.mode == "release" else 0.95, tag="r")

    def press(self, ch: str) -> None:
        """A typed character with no key events: press now, release after a natural hold."""
        pack = self.packs.get(self._key)
        if pack is None:
            return
        code = KS.code_for(ch, self.layout)
        now = time.monotonic()
        if code == self._last_code and now - self._last_t < KS.REPEAT_GAP:
            self._last_t = now
            return
        self._last_code, self._last_t = code, now
        if self.mode == "release":
            self._play(code, 1, tag="r")
            return
        self._play(code, 0, tag="p")
        if self.mode == "full":
            _p, _r, at = pack.keys.get(code) or pack.keys["KeyF"]
            hold = at / KS.RATE if at else 0.095
            self.audio.after(hold, lambda: self._play(code, 1, gain=0.95, tag="r"))
