# venbes-carplay

Personal, educational project: fix the Bluetooth/CarPlay failure of a VENBES 7" CarPlay screen (Allwinner F133, Melis RTOS) and, if viable, improve sound and options by modifying its firmware. Success: wireless CarPlay with the iPhone works on every boot, and understanding why. Second goal (owner, 2026-12-12): improve the firmware's interface and features (UI `.data` files, `app_config.fex`, modules), not only the Bluetooth fix. No client, no deadline.

## Stack and commands

- Own code: byte patches and the interface build in `scripts/`, xfel build and flashing in `tools/`. Full pipeline (dump, extract, patch, build UI, pack, flash, restore) in `README.md`.
- Third-party tools: `d1s-melis-tools` (`dump_tool`) and `xfel` with `patches/`, in `repos/` (ignored). Windows PC, LLVM in `C:\Program Files\LLVM\bin`, Python with Pillow.
- Status (2026-12-13): project closed. Installed: sound fix, settings checksum, boot-time display settings hook, microphone Save button, full interface redesign. Repository public.

## Project rules

- **No flashing without a full flash dump** stored in two different places, original untouched.
- **CarPlay wireless with iPhone must keep working.** Any alternative that loses it is discarded.
- **No contact with the seller or the manufacturer.**
- **Verified vs hypothesis**: every claim in `contexto/` is marked as confirmed on this unit, or as "other model" to verify. Say what is not verified and flag risks unasked.
- **Firmware stays private**: dumps, extracted images and anything from the device live only in ignored folders (`dumps/`, `extracted/`, `repos/`). Check `git status` for binaries before every commit.
- **Third-party code** is read as untrusted: review scripts before running them.
- Explain the why of each step, one step at a time. Every new tool or dependency: warn and justify first.
- Phase 2 closes with an explicit decision: is the fault in the MCU firmware (not touchable) or in Melis (touchable)? Continue to Phase 3 only if touchable.

## Context map

Read only what the task needs:

- `contexto/arquitectura.md`: platform, folder layout, tools, decisions with their reason.
- `contexto/contenido.md`: symptom, device identification and what is confirmed vs hypothesis.
- `contexto/tareas.md`: phases and checklist.
- `contexto/diseno.md`: no visual design (functional project).
