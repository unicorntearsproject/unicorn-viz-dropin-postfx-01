"""postfx-01's three-pass chain (slot -> hue shift -> scene rotation).

Regression for audit 2026-11-27 P2-1: with a slot, a hue shift and a
rotation all active, the hue pass sampled the texture it was rendering into
(undefined in OpenGL; measured 128/255 off).  Every pass must read one
buffer and write another, and the chained output must match the same three
passes run through separate buffers.  Headless GL only; skips without it.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

_MOD = Path(__file__).resolve().parents[1] / 'postfx_controller.py'
_spec = importlib.util.spec_from_file_location('postfx_controller_chain_test', _MOD)
ctrl_mod = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = ctrl_mod
_spec.loader.exec_module(ctrl_mod)
PostFxController = ctrl_mod.PostFxController

_W, _H = 160, 90
_DT = 1.0 / 60.0


@pytest.fixture
def ctx():
    moderngl = pytest.importorskip('moderngl')
    try:
        # EGL: mixing the default backend with other test files' EGL
        # contexts crashes the shared pytest process.
        c = moderngl.create_standalone_context(require=330, backend='egl')
    except Exception as exc:  # pragma: no cover - environment dependent
        pytest.skip(f'no headless GL context: {exc}')
    yield c
    c.release()


def _target(ctx):
    tex = ctx.texture((_W, _H), 4)
    return tex, ctx.framebuffer(color_attachments=[tex])


def _pattern() -> np.ndarray:
    yy, xx = np.mgrid[0:_H, 0:_W].astype(np.float32)
    rgb = np.stack([
        127 + 127 * np.sin(xx / 7.0),
        127 + 127 * np.sin(yy / 5.0),
        127 + 127 * np.sin((xx + yy) / 11.0),
    ], -1).astype(np.uint8)
    rgb[30:50, 40:90] = (255, 40, 40)
    return np.dstack([rgb, np.full((_H, _W, 1), 255, np.uint8)])


def _read(fbo) -> np.ndarray:
    raw = np.frombuffer(fbo.read(components=3), np.uint8)
    return raw.reshape(_H, _W, 3).astype(np.float32)


def _all_three_active(ctx) -> PostFxController:
    c = PostFxController(ctx, _W, _H, {})
    c.trigger_slot(1)
    c.on_scroll(3)
    c.on_ctrl_scroll(2)
    return c


def test_no_pass_samples_the_texture_it_renders_into(ctx) -> None:
    src_tex, _ = _target(ctx)
    src_tex.write(_pattern().tobytes())
    _dst_tex, dst = _target(ctx)
    c = _all_three_active(ctx)
    calls: list[tuple[str, bool]] = []

    def spy(name, effect):
        orig = effect.apply

        def wrapped(src, dst_fbo, *args):
            calls.append((name, src in dst_fbo.color_attachments))
            return orig(src, dst_fbo, *args)
        effect.apply = wrapped

    spy('slot', c._active_effect)
    spy('hue', c._hue_shift)
    spy('rotation', c._scene_rotation)
    assert c.apply(src_tex, dst, _DT, 0.0, 0.0, 0.0, 0.0) is True
    assert [name for name, _ in calls] == ['slot', 'hue', 'rotation']
    assert [name for name, feedback in calls if feedback] == []
    c.destroy()


def test_three_pass_chain_matches_separate_buffer_reference(ctx) -> None:
    src_tex, _ = _target(ctx)
    src_tex.write(_pattern().tobytes())
    _dst_tex, dst = _target(ctx)
    c = _all_three_active(ctx)
    c.apply(src_tex, dst, _DT, 0.0, 0.0, 0.0, 0.0)
    chained = _read(dst)

    # Reference: the same three passes, each into its own buffer.
    tex_a, fbo_a = _target(ctx)
    tex_b, fbo_b = _target(ctx)
    ref = PostFxController(ctx, _W, _H, {})
    ref.trigger_slot(1)
    ref._active_effect.apply(src_tex, fbo_a, _DT, 0.0, 0.0, 0.0, 0.0, 1.0)
    ref._hue_shift.hue_offset = c._hue_offset
    ref._hue_shift.apply(tex_a, fbo_b, _DT, 0.0, 0.0, 0.0, 0.0, 1.0)
    ref._scene_rotation.angle = c._rot_angle
    ref._scene_rotation.apply(tex_b, dst, _DT, 0.0, 0.0, 0.0, 0.0, 1.0)
    expected = _read(dst)

    assert float(np.abs(chained - expected).mean()) < 1.0
    # Guard against a vacuous pass: the chain must have changed the image.
    assert float(np.abs(chained - _pattern()[..., :3]).mean()) > 5.0
    c.destroy()
    ref.destroy()


def test_resize_keeps_the_three_pass_chain_feedback_free(ctx) -> None:
    c = _all_three_active(ctx)
    c.resize(_W, _H)
    src_tex, _ = _target(ctx)
    _dst_tex, dst = _target(ctx)
    seen: list[bool] = []
    orig = c._hue_shift.apply

    def wrapped(src, dst_fbo, *args):
        seen.append(src in dst_fbo.color_attachments)
        return orig(src, dst_fbo, *args)
    c._hue_shift.apply = wrapped
    c.apply(src_tex, dst, _DT, 0.0, 0.0, 0.0, 0.0)
    assert seen == [False]
    c.destroy()
