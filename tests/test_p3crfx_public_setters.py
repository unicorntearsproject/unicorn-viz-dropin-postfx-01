"""Public setters for vj_api (audit 2026-11-27 P3-18).

Core's ``vj_api.set_hue_offset()`` / ``set_rotation_degrees()`` /
``postfx_slot_duration()`` wrote and read this controller's private fields.
These public methods carry exactly those semantics so core can call them.
Pure Python: no GL context.
"""
from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

import pytest

_MOD = Path(__file__).resolve().parents[1] / 'postfx_controller.py'
_spec = importlib.util.spec_from_file_location('postfx_controller_p3crfx', _MOD)
ctrl_mod = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = ctrl_mod
_spec.loader.exec_module(ctrl_mod)


def _bare(enabled: bool = True):
    c = object.__new__(ctrl_mod.PostFxController)
    c.enabled = enabled
    c._hue_offset = 0.0
    c._hue_idle_t = 0.0
    c._hue_idle_timeout = 2.5
    c._hue_active = False
    c._rot_angle = 0.0
    c._rot_idle_t = 0.0
    c._rot_idle_timeout = 4.0
    c._rot_active = False
    c._slot_hit_duration = {3: 0.75}
    return c


@pytest.mark.parametrize(('value', 'want'), [(0.4, 0.4), (-1.0, 0.0), (7.0, 1.0)])
def test_set_hue_offset_clamps_and_arms(value: float, want: float) -> None:
    c = _bare(enabled=False)
    c.set_hue_offset(value)
    assert c._hue_offset == want
    assert c._hue_idle_t == 2.5
    assert c._hue_active is True


def test_set_rotation_degrees_is_absolute() -> None:
    c = _bare()
    c._rot_angle = 1.0
    c.set_rotation_degrees(90.0)
    assert c._rot_angle == pytest.approx(math.pi / 2)
    assert c._rot_idle_t == 4.0
    assert c._rot_active is True


def test_slot_hit_duration_defaults_to_one_second() -> None:
    c = _bare()
    assert c.slot_hit_duration(3) == 0.75
    assert c.slot_hit_duration(9) == 1.0
