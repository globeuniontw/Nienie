"""OpenGL 3.3 relief-mesh renderer (Studio) for Nienie 3D live desktop pet."""
from __future__ import annotations

from pathlib import Path
import time

import moderngl as gl
import numpy as np
from PIL import Image

from . import actions
from .clips import STYLES
from .relief import build_relief_map

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parents[1] / "assets"

STATE_FRAMES: dict[str, tuple[str, ...]] = {
    "idle": ("idle/idle_01.png", "idle/idle_02.png", "idle/idle_03.png", "idle/idle_04.png"),
    "walk": ("walk/walk_01.png", "walk/walk_02.png", "walk/walk_03.png", "walk/walk_04.png"),
    "drag": ("drag/drag_01.png", "drag/drag_02.png", "drag/drag_03.png"),
    "fall": ("fall/fall_01.png", "fall/fall_02.png"),
    "sit": ("sit/sit_01.png", "sit/sit_02.png"),
    "sing": ("sing/sing_01.png", "sing/sing_02.png", "sing/sing_03.png", "sing/sing_04.png"),
    "sleep": ("sleep/sleep_01.png", "sleep/sleep_02.png"),
    "special:wave": ("special/wave.png",),
    "special:happy": ("special/happy.png",),
    "special:plushie": ("special/plushie.png",),
}


def _grid_mesh(res: int = 48) -> tuple[np.ndarray, np.ndarray]:
    u = np.linspace(0.0, 1.0, res + 1, dtype=np.float32)
    v = np.linspace(0.0, 1.0, res + 1, dtype=np.float32)
    uu, vv = np.meshgrid(u, v)
    verts = np.stack([uu, vv], axis=-1).reshape(-1, 2)
    a, b = np.mgrid[0:res, 0:res]
    stride = res + 1
    idx = (a * stride + b).ravel()[:, None] + np.array([0, 1, stride, stride, 1, stride + 1], dtype=np.int32)
    return verts.astype("<f4"), idx.ravel().astype("<i4")


class Studio:
    """Renders 捏捏yoo with true off-axis 3D relief parallax on a transparent alpha surface."""

    def __init__(self, size: int = 256, ss: int = 2, sprites_root: Path | None = None) -> None:
        self.sprites_root = Path(sprites_root) if sprites_root else (ASSETS / "sprites")
        self.ctx = gl.create_standalone_context(require=330)
        c = self.ctx

        mesh_vert = (HERE / "mesh.vert").read_text("utf-8")
        paint_frag = (HERE / "paint.frag").read_text("utf-8")
        full_vert = (HERE / "full.vert").read_text("utf-8")
        prop_frag = (HERE / "prop.frag").read_text("utf-8")
        resolve_frag = (HERE / "resolve.frag").read_text("utf-8")

        self.prog = c.program(vertex_shader=mesh_vert, fragment_shader=paint_frag)
        self.prop_prog = c.program(vertex_shader=full_vert, fragment_shader=prop_frag)
        self.resolve_prog = c.program(vertex_shader=full_vert, fragment_shader=resolve_frag)

        verts, indices = _grid_mesh(48)
        vbo = c.buffer(verts.tobytes())
        ibo = c.buffer(indices.tobytes())
        self.vao = c.vertex_array(self.prog, [(vbo, "2f", "a_uv")], index_buffer=ibo)
        self.prop_vao = c.vertex_array(self.prop_prog, [])
        self.resolve_vao = c.vertex_array(self.resolve_prog, [])

        self._textures: dict[tuple[str, str, int], tuple[gl.Texture, gl.Texture]] = {}
        self.size = 0
        self.ss = 0
        self.fbo_hi = None
        self.fbo_out = None
        self.tex_hi = None
        self.tex_out = None
        self._ensure_targets(size, ss)
        self.last_render_ms = 0.0

    def _ensure_targets(self, size: int, ss: int) -> None:
        size = max(64, min(1024, int(size)))
        ss = 2 if int(ss) >= 2 else 1
        if size == self.size and ss == self.ss and self.fbo_hi is not None:
            return
        for obj in (self.fbo_hi, self.fbo_out, self.tex_hi, self.tex_out):
            if obj is not None:
                obj.release()
        c = self.ctx
        hi = size * ss
        self.tex_hi = c.texture((hi, hi), 4)
        self.tex_hi.filter = (gl.LINEAR, gl.LINEAR)
        depth_rb = c.depth_renderbuffer((hi, hi))
        self.fbo_hi = c.framebuffer(color_attachments=[self.tex_hi], depth_attachment=depth_rb)

        self.tex_out = c.texture((size, size), 4)
        self.tex_out.filter = (gl.LINEAR, gl.LINEAR)
        self.fbo_out = c.framebuffer(color_attachments=[self.tex_out])
        self.size = size
        self.ss = ss

    def _get_sprite_pair(self, skin: str, state: str, idx: int) -> tuple[gl.Texture, gl.Texture]:
        if skin not in STYLES:
            skin = "pajama"
        frames = STATE_FRAMES.get(state, STATE_FRAMES["idle"])
        fi = int(idx) % len(frames)
        key = (skin, state, fi)
        cached = self._textures.get(key)
        if cached is not None:
            return cached

        base = self.sprites_root if skin == "pajama" else (self.sprites_root / skin)
        path = base / frames[fi]
        if not path.is_file():
            path = base / "idle" / "idle_01.png"
        if not path.is_file():
            # Last resort blank transparent image
            rgba = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
        else:
            with Image.open(path) as im:
                rgba = im.convert("RGBA")

        c = self.ctx
        tex = c.texture(rgba.size, 4, rgba.tobytes())
        tex.build_mipmaps()
        tex.filter = (gl.LINEAR_MIPMAP_LINEAR, gl.LINEAR)

        relief = build_relief_map(rgba, size=128)
        dtex = c.texture((128, 128), 1, relief.tobytes(), dtype="f4")
        dtex.filter = (gl.LINEAR, gl.LINEAR)
        dtex.repeat_x = False
        dtex.repeat_y = False

        self._textures[key] = (tex, dtex)
        return tex, dtex

    def render(
        self,
        skin: str,
        action: str,
        elapsed: float,
        *,
        size: int = 256,
        ss: int = 2,
        look: tuple[float, float, float] = (0.0, 0.0, 1.0),
        seek: tuple[float, float] = (0.0, 0.0),
        touch: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0),
        tail_add: float = 0.0,
        posture_add: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0),
        flip_x: bool = False,
        return_bytes: bool = True,
    ) -> bytes | np.ndarray:
        t0 = time.perf_counter()
        self._ensure_targets(size, ss)
        c = self.ctx
        p = actions.pose(action, elapsed)
        tex, dtex = self._get_sprite_pair(skin, p.sprite_state, p.frame_idx)
        if p.frame_blend > 0.001 and p.next_frame_idx != p.frame_idx:
            tex_n, dtex_n = self._get_sprite_pair(skin, p.sprite_state, p.next_frame_idx)
            blend = float(p.frame_blend)
        else:
            tex_n, dtex_n = tex, dtex
            blend = 0.0

        pet, tilt_add, ear_add, hair_add = touch
        land_squash = posture_add[2]

        c.enable(gl.DEPTH_TEST)
        c.disable(gl.BLEND)

        self.fbo_hi.use()
        c.clear(0.0, 0.0, 0.0, 0.0, depth=1.0)

        tex.use(0)
        dtex.use(1)
        tex_n.use(2)
        dtex_n.use(3)
        self.prog["spriteTex"].value = 0
        self.prog["depthMap"].value = 1
        self.prog["spriteTexNext"].value = 2
        self.prog["depthMapNext"].value = 3
        self.prog["frameBlend"].value = blend
        self.prog["look"].value = (float(look[0]), float(look[1]), float(look[2]))
        self.prog["deform1"].value = (p.bob_y, p.shift_x, p.head_tilt + tilt_add, p.lean)
        self.prog["deform2"].value = (p.squash_x, p.squash_y, p.breath, p.hair_sway + hair_add * 0.04)
        self.prog["deform3"].value = (p.ear_wiggle + ear_add * 0.45, p.tail_wag + tail_add * 0.4, p.shake_x, p.shake_y)
        self.prog["extra"].value = (
            p.head_yaw + seek[0] * 0.65,
            p.head_pitch + seek[1] * 0.45,
            1.0 if flip_x else 0.0,
            float(land_squash),
        )
        self.prog["aspect"].value = 1.0
        self.prog["tint"].value = (p.tint_r, p.tint_g, p.tint_b)

        # Pass 1: Rear volumetric thickness shell (adds solid 3D side-view body/hair depth)
        self.prog["zScale"].value = 0.24
        self.prog["zBias"].value = -0.14
        self.prog["layerShade"].value = 0.94
        self.vao.render()

        # Pass 2: Foreground plump relief mesh (1:1 crisp original artwork on front)
        self.prog["zScale"].value = 0.36
        self.prog["zBias"].value = 0.0
        self.prog["layerShade"].value = 1.0
        self.vao.render()

        # Render optional 3D floating prop overlay (butterfly / heart / sparkle / crazy star / sleep bubble)
        if p.prop_kind != 0 and p.prop_alpha > 0.01:
            c.disable(gl.DEPTH_TEST)
            c.enable(gl.BLEND)
            c.blend_func = (gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA)
            hi = float(self.size * self.ss)
            px = (0.5 + p.prop_x * 0.44 + look[0] * 0.06) * hi
            py = (0.5 + p.prop_y * 0.44 + look[1] * 0.05) * hi
            psize = hi * (0.105 if p.prop_kind == 1 else 0.088)
            self.prop_prog["center"].value = (px, py)
            self.prop_prog["size"].value = psize
            self.prop_prog["kind"].value = int(p.prop_kind)
            self.prop_prog["phase"].value = float(p.prop_phase)
            self.prop_prog["alpha"].value = float(p.prop_alpha)
            self.prop_vao.render(mode=gl.TRIANGLES, vertices=3)

        # Downsample hi-res supersampled surface to output size
        c.disable(gl.DEPTH_TEST | gl.BLEND)
        self.fbo_out.use()
        c.clear(0.0, 0.0, 0.0, 0.0)
        self.tex_hi.use(0)
        self.resolve_prog["src"].value = 0
        self.resolve_prog["invSize"].value = (1.0 / self.size, 1.0 / self.size)
        self.resolve_vao.render(mode=gl.TRIANGLES, vertices=3)

        raw = self.fbo_out.read(components=4)
        # OpenGL framebuffer origin is bottom-left -> flip vertically for Qt/Pillow top-left
        arr = np.frombuffer(raw, dtype=np.uint8).reshape((self.size, self.size, 4))[::-1].copy()
        self.last_render_ms = (time.perf_counter() - t0) * 1000.0
        if return_bytes:
            return arr.tobytes()
        return arr

    def close(self) -> None:
        for tex, dtex in self._textures.values():
            tex.release()
            dtex.release()
        self._textures.clear()
        for obj in (self.fbo_hi, self.fbo_out, self.tex_hi, self.tex_out):
            if obj is not None:
                obj.release()
        self.fbo_hi = self.fbo_out = self.tex_hi = self.tex_out = None
        if self.ctx is not None:
            self.ctx.release()
            self.ctx = None
