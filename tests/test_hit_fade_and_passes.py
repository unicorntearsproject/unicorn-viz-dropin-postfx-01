"""Regression tests for the 2026-11-27 postfx audit P2-2, P2-3, P3-1, P3-2.

- P2-2: every slot hit must end on the source image (strength 1 -> 0 per
  DEVELOPER_NOTES.md), not hold a look and then cut.  Nine of ten slots ended
  6-81/255 away from the source.
- P2-3: the lens vignette darkened the center (white frame: center 65,
  corner 144).  Edges must darken, the center must not.
- P3-1: scene rotation must keep a circle round on a 16:9 target.
- P3-2: after the idle timeout the next wheel notch must start from zero,
  not jump back to the old accumulated hue/angle.

Headless EGL only; GL tests skip without a context.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

_MOD = Path(__file__).resolve().parents[1] / 'postfx_controller.py'
_spec = importlib.util.spec_from_file_location('postfx_controller_fade_test', _MOD)
ctrl_mod = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = ctrl_mod
_spec.loader.exec_module(ctrl_mod)
PostFxController = ctrl_mod.PostFxController

_W, _H = 160, 90
_DT = 1.0 / 60.0


@pytest.fixture(scope='module')
def ctx():
    moderngl = pytest.importorskip('moderngl')
    try:
        c = moderngl.create_standalone_context(require=330, backend='egl')
    except Exception as exc:  # pragma: no cover - environment dependent
        pytest.skip(f'no headless GL context: {exc}')
    yield c
    c.release()


def _target(ctx):
    import moderngl  # noqa: PLC0415
    tex = ctx.texture((_W, _H), 4)
    tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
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


def _source(ctx, rgba: np.ndarray):
    tex, _ = _target(ctx)
    tex.write(np.ascontiguousarray(rgba).tobytes())
    return tex


@pytest.mark.parametrize('slot', range(1, 11))
def test_every_slot_hit_ends_on_the_source_image(ctx, slot: int) -> None:
    pattern = _pattern()
    src = _source(ctx, pattern)
    _t, dst = _target(ctx)
    c = PostFxController(ctx, _W, _H, {})
    c.trigger_slot(slot)
    first = last = None
    for _ in range(400):
        if not c.is_active():
            break
        c.apply(src, dst, _DT, 0.0, 0.0, 0.0, 0.0)
        diff = float(np.abs(_read(dst) - pattern[..., :3]).mean())
        first = diff if first is None else first
        last = diff
    assert not c.is_active()
    assert last is not None and first is not None
    assert last < 2.0, f'slot {slot} ends {last:.2f}/255 from the source'
    c.destroy()


def test_vignette_darkens_edges_not_center(ctx) -> None:
    white = np.full((_H, _W, 4), 255, np.uint8)
    src = _source(ctx, white)
    _t, dst = _target(ctx)
    c = PostFxController(ctx, _W, _H, {})
    c.trigger_slot(5)
    c.apply(src, dst, _DT, 0.0, 0.0, 0.0, 0.0)
    px = _read(dst).mean(axis=2)
    center = px[_H // 2, _W // 2]
    corner = px[1, 1]
    assert center >= 245.0, center
    assert corner < center - 40.0, (center, corner)
    c.destroy()


def test_rotation_keeps_a_circle_round_on_16_by_9(ctx) -> None:
    yy, xx = np.mgrid[0:_H, 0:_W].astype(np.float32)
    rgba = np.zeros((_H, _W, 4), np.uint8)
    rgba[np.hypot(xx - _W / 2, yy - _H / 2) < _H * 0.25] = 255
    rgba[..., 3] = 255
    src = _source(ctx, rgba)
    _t, dst = _target(ctx)
    c = PostFxController(ctx, _W, _H, {})
    c.on_ctrl_scroll_degrees(90.0)
    c.apply(src, dst, _DT, 0.0, 0.0, 0.0, 0.0)
    ys, xs = np.nonzero(_read(dst)[..., 0] > 127)
    width = xs.max() - xs.min() + 1
    height = ys.max() - ys.min() + 1
    assert abs(width - height) <= 2, (width, height)
    c.destroy()


def test_rotation_and_hue_restart_from_zero_after_idle_timeout(ctx) -> None:
    src, _ = _target(ctx)
    _t, dst = _target(ctx)
    c = PostFxController(ctx, _W, _H, {})
    c.on_ctrl_scroll_degrees(90.0)
    c.on_scroll(3)
    c.apply(src, dst, 10.0, 0.0, 0.0, 0.0, 0.0)  # past both 3 s timeouts
    assert not c.is_rotation_active and not c.is_hue_active
    c.on_ctrl_scroll(1)
    c.on_scroll(1)
    assert c._rot_angle == pytest.approx(c._rot_step_rad)
    assert c._hue_offset == pytest.approx(c._hue_step)
    c.destroy()
