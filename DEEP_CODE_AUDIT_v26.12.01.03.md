# HV P2P v26.12.01.03 deep code audit

## Outcome

Two confirmed configuration defects were repaired: stale exports during asynchronous autosave, and acceptance of non-finite numeric settings. No additional failing implemented feature was found in the completed source and fixture checks. This is bounded evidence from source review and automated fixtures; physical operation of the complete rack is a separate commissioning step.

## Configuration corrections

Export previously called the background saver and immediately read config.json. That disk file could still contain the preceding edit. The serializer now returns the exact payload submitted for autosave; Export writes that snapshot directly. The regression deliberately leaves disk content unchanged while editing and exporting, and verifies the export contains the new values.

Thirteen float-valued UI slots now reject NaN/infinity before any mutation. String-based Free-D numeric edits also validate finiteness. A shared configuration reader validates numeric leaves, including numeric strings in current and legacy numeric keys, before primary/backup/import application. Settings serialization refuses non-finite JSON. Tests exercise NaN, positive/negative infinity, overflow text and malformed numeric imports; previous settings and disk bytes are preserved on rejection. Existing valid config import, migration and backup recovery tests remain enabled.

The config validator is module-level, preserving the existing frozen-macOS rule against nested backend callables. Motion calculations and electrical output logic were not changed by this audit.

## Coverage

Reviewed SRVR motion/input gating, connection/status parsing, firmware authority, browser request/input gating, config persistence, Free-D settings, monitoring and log paths; reviewed CTRL/CTRL-TS transport and updater constraints, W1P brake/drive/watchdog checks, and PDM measurement/config/log/OTA boundaries. The feature matrix maps these areas to the automated checks. Host C++ fixtures exercise protocol and feedback algorithms; desktop fixtures exercise actual Qt/QML and HTTP components. Source contracts complement runtime fixtures and are not substitutes for hardware verification.

All 71 source-check programs passed with PySide6 6.11.1. Additional checks passed: delayed-input browser regression, Ruff F-series analysis across all Python files, both JavaScript parsers, Qt's QML checker at the existing project warning threshold, release/source validators and source/ZIP integrity checks.

## Cleanup

Removed 37 redundant comment lines, decorative separators, old revision prefixes, an unused duplicate QRC file and ten unused tool imports. Hardware mappings, fail-safe reasoning, platform workarounds, licensing, build guards and operator-facing status/help remain. The missing NoReturn typing import in the firmware embed tool was added. A test that depended on an obsolete comment now checks the real diagnostic-before-DSP1 execution order.

## GitHub and hardware status

The baseline v26.12.01.02 GitHub run 46636992321 passed firmware, macOS Intel, macOS Apple Silicon, Windows x64 and complete-release packaging. These are baseline results, not results for this revision. v26.12.01.03 requires its own native build; record that run separately.

Physical W1P/Leadshine motion, brake timing and E-Stop, CTRL ADC/digital inputs, Waveshare rendering/touch performance, Olimex ADC scaling, SD retention across actual power loss, real Ethernet/AP access, and interrupted OTA on the target boards still require bench verification. Native macOS dialog appearance, Google Drive permissions and Retina appearance need confirmation on the installed Mac.

WSI monitoring client support exists; a complete WSI sensor firmware and future W3P are not delivered as operational nodes by this release. Deferred rack status LEDs remain deferred. This audit does not mark planned functionality as implemented.
