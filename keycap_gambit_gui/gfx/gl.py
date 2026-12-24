"""OpenGL 3.3 core renderer (moderngl): marbling field -> composite -> post.

Works on a real window (``open_window``) or headless through a standalone context
(``open_headless``, EGL on Linux) rendering into an offscreen framebuffer.
"""

from __future__ import annotations

import os
import re
import time

import numpy as np
import pygame

from .. import config as C
from . import shaders as S
from .base import Frame, canvas_rect, make_paper, surface_is_bgra

FIELD_DIV = {"high": 3, "low": 5}
# software rasterizers: they "support" GL 3.3 but run our pipeline at 10-300 ms per frame
SOFTWARE_GL = re.compile(r"llvmpipe|softpipe|swrast|software|lavapipe|swiftshader|gdi generic|basic render", re.I)


def max_frame_ms() -> float:
    try:
        return float(os.environ.get("KG_GL_MAX_MS", "20"))
    except ValueError:
        return 20.0


class GLRenderer:
    kind = "gl"

    def __init__(self, ctx, size: tuple, headless: bool = False):
        import moderngl
        self.mgl = moderngl
        self.ctx = ctx
        self.headless = headless
        self.size = (max(1, int(size[0])), max(1, int(size[1])))
        self.quality = "high"
        self.capture_next = False
        self.last_capture: pygame.Surface | None = None
        self._bgra: bool | None = None
        self._fdiv = None
        self.last_ms = 0.0            # CPU+GPU time of the last present (only measured with sync=True)
        force = os.environ.get("KG_FORCE_GL") == "1"
        info = ctx.info
        ident = f"{info.get('GL_RENDERER', '')} {info.get('GL_VENDOR', '')}"
        if SOFTWARE_GL.search(ident) and not force:
            raise RuntimeError(f"software OpenGL ({ident.strip()}): using the software renderer")
        ctx.disable(moderngl.BLEND | moderngl.DEPTH_TEST)
        self.p_field = ctx.program(vertex_shader=S.VERT, fragment_shader=S.FIELD)
        self.p_comp = ctx.program(vertex_shader=S.VERT, fragment_shader=S.COMPOSITE)
        self.p_post = ctx.program(vertex_shader=S.VERT, fragment_shader=S.POST)
        quad = np.array([-1, -1, 1, -1, -1, 1, 1, 1], dtype="f4")
        self.vbo = ctx.buffer(quad.tobytes())
        self.vao_field = ctx.vertex_array(self.p_field, [(self.vbo, "2f", "in_pos")])
        self.vao_comp = ctx.vertex_array(self.p_comp, [(self.vbo, "2f", "in_pos")])
        self.vao_post = ctx.vertex_array(self.p_post, [(self.vbo, "2f", "in_pos")])
        self.ui_tex = ctx.texture(C.SIZE, 4)
        self.ui_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.ui_tex.repeat_x = self.ui_tex.repeat_y = False
        self.cover_tex = None          # full-window transition layer, made when first needed
        self.paper = ctx.texture((256, 256), 4, make_paper().tobytes())
        self.paper.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.paper.repeat_x = self.paper.repeat_y = True
        self.field_tex = self.field_fbo = self.scene_tex = self.scene_fbo = None
        self.out_tex = self.out_fbo = None
        self._alloc()
        # one dry frame: surfaces driver problems now (and falls back) rather than mid-game
        blank = pygame.Surface(C.SIZE, pygame.SRCALPHA)
        self.present(blank, Frame(), flip=False)
        ctx.finish()
        # some broken drivers "succeed" and draw nothing: the middle pixel must be ink, not black
        w, h = self.size
        fbo = self.out_fbo if headless else ctx.screen
        px = fbo.read(viewport=(w // 2, h // 2, 1, 1), components=3, alignment=1)
        if len(px) >= 3 and max(px[:3]) == 0:
            raise RuntimeError("OpenGL drew a black frame")
        # a quick benchmark: a GL that is too slow (VM, remote session) is worse than software
        if not force:
            times = []
            for i in range(4):
                t0 = time.perf_counter()
                self.present(blank, Frame(time=i / 60, phase=i / 60), flip=False)
                ctx.finish()
                times.append((time.perf_counter() - t0) * 1000)
            med = sorted(times)[len(times) // 2]
            if med > max_frame_ms():
                raise RuntimeError(f"OpenGL too slow ({med:.1f} ms/frame): using the software renderer")

    # ------------------------------------------------------------ resources
    def _alloc(self) -> None:
        mgl = self.mgl
        for obj in (self.field_fbo, self.field_tex, self.scene_fbo, self.scene_tex, self.out_fbo, self.out_tex):
            if obj is not None:
                obj.release()
        w, h = self.size
        div = FIELD_DIV.get(self.quality, 3)
        self._fdiv = div
        fs = (max(32, w // div), max(18, h // div))
        try:
            self.field_tex = self.ctx.texture(fs, 4, dtype="f2")     # smooth vein contours
        except Exception:
            self.field_tex = self.ctx.texture(fs, 4)
        self.field_tex.filter = (mgl.LINEAR, mgl.LINEAR)
        self.field_tex.repeat_x = self.field_tex.repeat_y = False
        self.field_fbo = self.ctx.framebuffer([self.field_tex])
        self.scene_tex = self.ctx.texture((w, h), 4)
        self.scene_tex.filter = (mgl.LINEAR, mgl.LINEAR)
        self.scene_tex.repeat_x = self.scene_tex.repeat_y = False
        self.scene_fbo = self.ctx.framebuffer([self.scene_tex])
        if self.headless:
            self.out_tex = self.ctx.texture((w, h), 4)
            self.out_fbo = self.ctx.framebuffer([self.out_tex])
        else:
            self.out_tex = self.out_fbo = None

    def resize(self, w: int, h: int) -> None:
        size = (max(1, int(w)), max(1, int(h)))
        if size != self.size:
            self.size = size
            self._alloc()

    def set_quality(self, quality: str) -> None:
        if quality != self.quality:
            self.quality = quality
            self._alloc()

    @property
    def canvas(self) -> pygame.Rect:
        return canvas_rect(*self.size)

    # ------------------------------------------------------------ frame
    @staticmethod
    def _set(prog, name, value) -> None:
        try:
            prog[name].value = value
        except KeyError:
            pass

    def _upload(self, ui: pygame.Surface) -> None:
        if ui.get_size() != C.SIZE:
            ui = pygame.transform.scale(ui, C.SIZE)
        if self._bgra is None:
            self._bgra = surface_is_bgra(ui)
        if ui.get_bitsize() != 32 or ui.get_pitch() != C.W * 4:
            ui = ui.convert_alpha() if pygame.display.get_surface() else ui.convert(32, pygame.SRCALPHA)
        self.ui_tex.write(ui.get_view("1"))

    def _upload_cover(self, surf: pygame.Surface) -> None:
        size = surf.get_size()
        if self.cover_tex is None or self.cover_tex.size != size:
            if self.cover_tex is not None:
                self.cover_tex.release()
            self.cover_tex = self.ctx.texture(size, 4)
            self.cover_tex.filter = (self.mgl.LINEAR, self.mgl.LINEAR)
            self.cover_tex.repeat_x = self.cover_tex.repeat_y = False
        if surf.get_bitsize() != 32 or surf.get_pitch() != size[0] * 4 or surface_is_bgra(surf) != self._bgra:
            surf = surf.convert_alpha() if pygame.display.get_surface() else surf.convert(32, pygame.SRCALPHA)
        self.cover_tex.write(surf.get_view("1"))

    def present(self, ui: pygame.Surface, frame: Frame, flip: bool = True, sync: bool = False,
                cover=None) -> None:
        """Compose and show a frame. ``sync`` waits for the GPU before the flip and stores
        the time in ``last_ms`` (vsync waits excluded): used by the App's slow-GPU watchdog.
        ``cover``: optional (surface, bounds) composed over everything, ``bounds`` being its place
        in canvas coordinates (a transition reaching past the canvas into the window margins)."""
        t0 = time.perf_counter()
        ctx = self.ctx
        w, h = self.size
        self._upload(ui)
        sx, sy = frame.shake
        cr = self.canvas
        scale = cr.width / C.W
        # 1. field
        self.field_fbo.use()
        ctx.viewport = (0, 0) + self.field_tex.size
        p = self.p_field
        self._set(p, "u_phase", float(frame.phase))
        self._set(p, "u_energy", float(frame.energy))
        self._set(p, "u_aspect", (w / h, 1.0))
        self._set(p, "u_drift", (frame.time * 0.004 + sx * 0.0008, frame.time * -0.002 - sy * 0.0008))
        self.vao_field.render(self.mgl.TRIANGLE_STRIP)
        # 2. composite
        self.scene_fbo.use()
        ctx.viewport = (0, 0, w, h)
        self.field_tex.use(0)
        self.ui_tex.use(1)
        self.paper.use(2)
        p = self.p_comp
        self._set(p, "u_field", 0)
        self._set(p, "u_ui", 1)
        self._set(p, "u_paper", 2)
        c0, c1, c2 = frame.palette
        self._set(p, "u_c0", tuple(c0))
        self._set(p, "u_c1", tuple(c1))
        self._set(p, "u_c2", tuple(c2))
        self._set(p, "u_res", (float(w), float(h)))
        self._set(p, "u_ui_rect", (cr.x + sx * scale, cr.y + sy * scale, float(cr.width), float(cr.height)))
        self._set(p, "u_ui_size", (float(C.W), float(C.H)))
        self._set(p, "u_bgra", 1 if self._bgra else 0)
        self._set(p, "u_time", float(frame.time))
        self._set(p, "u_energy", float(frame.energy))
        self._set(p, "u_dot", max(3.0, 4.2 * max(1.0, scale)))
        self._set(p, "u_low", 1 if self.quality == "low" else 0)
        if cover is not None:
            csurf, b = cover
            self._upload_cover(csurf)
            self.cover_tex.use(3)
            self._set(p, "u_cover", 3)
            self._set(p, "u_has_cover", 1)
            self._set(p, "u_cover_rect", (cr.x + (b.x + sx) * scale, cr.y + (b.y + sy) * scale,
                                          b.width * scale, b.height * scale))
        else:
            self._set(p, "u_has_cover", 0)
        self.vao_comp.render(self.mgl.TRIANGLE_STRIP)
        # 3. post
        if self.headless:
            self.out_fbo.use()
        else:
            ctx.screen.use()
        ctx.viewport = (0, 0, w, h)
        self.scene_tex.use(0)
        self.paper.use(1)
        p = self.p_post
        self._set(p, "u_scene", 0)
        self._set(p, "u_paper", 1)
        self._set(p, "u_res", (float(w), float(h)))
        self._set(p, "u_time", float(frame.time))
        self._set(p, "u_aberr", float(frame.aberr) * scale)
        self._set(p, "u_aberr_dir", tuple(frame.aberr_dir))
        self._set(p, "u_flash", float(frame.flash))
        self._set(p, "u_flash_color", tuple(frame.flash_color))
        self._set(p, "u_vignette", float(frame.vignette))
        self._set(p, "u_ink", tuple(v / 255 for v in C.INK))
        self._set(p, "u_crt", 1.0 if frame.crt else 0.0)
        self._set(p, "u_grain", float(frame.grain) * (1.0 if self.quality == "high" else 0.6))
        self.vao_post.render(self.mgl.TRIANGLE_STRIP)
        if self.capture_next and not self.headless:
            self.capture_next = False
            self.last_capture = self._read(ctx.screen)
        if sync:
            ctx.finish()
            self.last_ms = (time.perf_counter() - t0) * 1000
        if flip and not self.headless:
            pygame.display.flip()

    def _read(self, fbo) -> pygame.Surface:
        w, h = self.size
        data = fbo.read(viewport=(0, 0, w, h), components=3, alignment=1)
        return pygame.image.frombytes(data, (w, h), "RGB", True)

    def snapshot(self) -> pygame.Surface:
        """The last composed frame at window size (headless only; windows use capture_next)."""
        if self.headless:
            return self._read(self.out_fbo)
        return self.last_capture or pygame.Surface(self.size)

    def close(self) -> None:
        try:
            self.ctx.release()
        except Exception:
            pass

    @property
    def description(self) -> str:
        try:
            return f"OpenGL · {self.ctx.info['GL_RENDERER']}"
        except Exception:
            return "OpenGL"


def _gl_attributes() -> None:
    ga = pygame.display.gl_set_attribute
    ga(pygame.GL_CONTEXT_MAJOR_VERSION, 3)
    ga(pygame.GL_CONTEXT_MINOR_VERSION, 3)
    ga(pygame.GL_CONTEXT_PROFILE_MASK, pygame.GL_CONTEXT_PROFILE_CORE)
    ga(pygame.GL_CONTEXT_FORWARD_COMPATIBLE_FLAG, 1)   # required by macOS
    ga(pygame.GL_DOUBLEBUFFER, 1)
    ga(pygame.GL_DEPTH_SIZE, 0)


def open_window(size: tuple, title: str) -> GLRenderer:
    """Open the game window with an OpenGL 3.3 core context. Raises on any failure."""
    import moderngl
    _gl_attributes()
    flags = pygame.OPENGL | pygame.DOUBLEBUF | pygame.RESIZABLE
    try:
        pygame.display.set_mode(size, flags, vsync=1)
    except (pygame.error, TypeError):
        pygame.display.set_mode(size, flags)
    pygame.display.set_caption(title)
    ctx = moderngl.create_context(require=330)
    w, h = pygame.display.get_window_size()
    return GLRenderer(ctx, (w, h), headless=False)


def open_headless(size: tuple) -> GLRenderer:
    """A standalone (windowless) context rendering offscreen. Raises if none is available."""
    import sys

    import moderngl
    errors = []
    backends = ["egl", None] if sys.platform.startswith("linux") else [None]
    for backend in backends:
        try:
            if backend:
                ctx = moderngl.create_standalone_context(require=330, backend=backend)
            else:
                ctx = moderngl.create_standalone_context(require=330)
        except Exception as e:  # noqa: PERF203
            errors.append(f"{backend or 'default'}: {e}")
            continue
        # a context exists: if it is rejected (software GL, too slow, black frames) do NOT try
        # another backend (a second driver in the same process can abort natively, e.g. GLX)
        try:
            return GLRenderer(ctx, size, headless=True)
        except Exception:
            try:
                ctx.release()
            except Exception:
                pass
            raise
    raise RuntimeError("no standalone OpenGL context: " + "; ".join(errors))
