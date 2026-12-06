# postfx-01

**Version 1.0.0-rc.5**


System-level post-process drop-in stack for Unicorn Viz.

This drop-in hosts post-process effects in `effects/` so new effects can be
added without modifying core app render code.

## Developer Guide

See [DEVELOPER_NOTES.md](DEVELOPER_NOTES.md) for lessons learned building the first four effects,
architecture decisions, common pitfalls, and a checklist for adding new effects.

## Hotkeys

Slots are ordered alphabetically by effect name:
- `Ctrl+Alt+1` -> Chromatic Aberration
- `Ctrl+Alt+2` -> Film Grain + Dither
- `Ctrl+Alt+3` -> Glitch Slices
- `Ctrl+Alt+4` -> Heat Haze Refraction
- `Ctrl+Alt+5` -> Lens Distortion + Vignette
- `Ctrl+Alt+6` -> Multi-pass Bloom
- `Ctrl+Alt+7` -> Radial Zoom Blur
- `Ctrl+Alt+8` -> Temporal Feedback Trail

All post FX in this drop-in are one-shot quick hitters (burst-style), not
latched toggles.

## Effect checklist (8-slot roadmap)

- [x] 1. Temporal Feedback Trail
- [x] 2. Chromatic Aberration
- [x] 3. Film Grain + Dither
- [x] 4. Lens Distortion + Vignette
- [x] 5. Radial Zoom Blur
- [x] 6. Glitch Slices
- [x] 7. Multi-pass Bloom
- [x] 8. Heat Haze Refraction

## Layout

- `postfx_controller.py` - slot routing, lifecycle, hotkey-facing selection API
- `effects/base.py` - shared fullscreen pass helpers
- `effects/*.py` - individual post-process effect implementations

## Notes

- The built-in Ctrl+U burst remains in core system code by design.
- This drop-in is optional; app runs normally when absent.

---

## Structured Docs

- docs/operations.md
- docs/configuration.md
- docs/integration.md
- docs/troubleshooting.md

## Changelog

- **1.0.0-rc.5** — Public `set_hue_offset()`, `set_rotation_degrees()` and `slot_hit_duration()` on the controller, with the same semantics core's `vj_api` used when it wrote the private fields directly (audit 2026-11-27 P3-18); per-frame DEBUG log lines removed from seven effects' `apply()` (P3-4). No visible change.
- **1.0.0-rc.4** — Every slot hit now fades to the source image as its strength runs to 0, instead of ending with a hard cut (nine of ten slots ended 6-81/255 away from the source; now under 1.1). Lens Distortion + Vignette darkens the edges instead of the center (white frame: center 65 → 255, corner 144 → 177). Ctrl+wheel rotation keeps proportions on wide screens (a circle no longer turns into an oval). After the 3 s idle timeout the next wheel notch starts from zero instead of jumping back to the old hue or angle (audit 2026-11-27 P2-2, P2-3, P3-1, P3-2).
- **1.0.0-rc.3** — Fix a slot hit combined with a wheel hue shift and a Ctrl+wheel rotation: the hue pass no longer reads the buffer it renders into (output was off by about half the color range); a second internal buffer is ping-ponged (audit 2026-11-27 P2-1).
- **1.0.0-rc.2** — **Control Room panel (P2 of
  `docs/planning/control-room-drop-in-integration-plan-2026-09-05.md`).**
  Registers a full-width `postfx` panel on the shared `fx` page (one button
  per implemented slot plus CLR, routed through the same `trigger_slot()` /
  `clear_active_slot()` the hotkeys use), unregistered in `destroy()`. Retires
  control-room-01's hardcoded POST FX row, which read `vj_api.postfx_slots()`
  / `set_postfx_slot()` — a duck-typed reach into this controller's own
  `SLOT_MAP` via app internals.
- **1.0.0-rc.1** — initial versioned release.
