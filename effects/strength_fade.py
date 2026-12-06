"""Strength fade pass for one-shot slot hits.

The quick-hit contract (DEVELOPER_NOTES.md, "One-Shot Quick-Hit Model") is
that a hit's strength runs from 1.0 at trigger to 0.0 at expiration and the
picture fades with it.  Most slot effects keep a floor that does not scale
with strength (a fixed tone map, ``0.28 + 0.62 * s`` style mixes), so they
sat far from the source on their last frame and then cut.  The controller
renders such an effect into a scratch buffer and this pass blends it back
over the untouched source by strength, so every hit ends on the source
image.  Effects that already do this themselves set ``FADES_WITH_STRENGTH``.
"""
from __future__ import annotations

import moderngl

from postfx_effects_base import FullscreenPass

_FRAG = """
#version 330
// Fragment shader: mix(source, effect, strength).
// Uniforms: src_tex (unit 0, untouched frame), fx_tex (unit 1, the slot
// effect's output), uStrength (hit envelope, 0..1).
uniform sampler2D src_tex;
uniform sampler2D fx_tex;
uniform float uStrength;
in vec2 v_uv;
out vec4 fragColor;
void main() {
    vec3 src = texture(src_tex, v_uv).rgb;
    vec3 fx = texture(fx_tex, v_uv).rgb;
    fragColor = vec4(mix(src, fx, clamp(uStrength, 0.0, 1.0)), 1.0);
}
"""


class StrengthFade:
    """Blend a slot effect's output over the source by hit strength."""

    NAME = 'Strength Fade'

    def __init__(self, ctx: moderngl.Context, width: int, height: int) -> None:
        self._ctx = ctx
        self._pass = FullscreenPass.build(ctx, _FRAG)

    def apply(
        self,
        src_tex: moderngl.Texture,
        fx_tex: moderngl.Texture,
        dst_fbo: moderngl.Framebuffer,
        strength: float,
    ) -> None:
        """Write ``mix(src_tex, fx_tex, strength)`` into ``dst_fbo``."""
        dst_fbo.use()
        self._ctx.viewport = (0, 0, dst_fbo.size[0], dst_fbo.size[1])
        src_tex.use(location=0)
        fx_tex.use(location=1)
        self._pass.prog['src_tex'].value = 0
        self._pass.prog['fx_tex'].value = 1
        self._pass.prog['uStrength'].value = max(0.0, min(1.0, float(strength)))
        self._pass.vao.render(moderngl.TRIANGLE_STRIP)

    def resize(self, width: int, height: int) -> None:
        """Nothing sized to keep; present for the effect protocol."""

    def destroy(self) -> None:
        """Release the shader pass."""
        self._pass.release()
