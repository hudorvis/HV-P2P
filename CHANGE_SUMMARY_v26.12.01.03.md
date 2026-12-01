# HV P2P v26.12.01.03

- Fix SRVR configuration Export reading the previous disk file while asynchronous autosave is pending. Export now uses the exact current serialized configuration snapshot and retains background autosave.
- Reject NaN/infinity in numeric UI edits before changing state or writing settings, including string-based Free-D rate/port edits. Reject invalid/non-finite numeric values in primary, backup and imported configuration JSON before application. Serialized settings use strict finite JSON.
- Extend backend tests with pending-autosave export, non-finite numeric edits and invalid numeric imports. Verify rejected edits/imports leave settings and saved data unchanged.
- Remove 37 redundant comment lines and historical prefixes, retaining safety/hardware explanations. Remove the unused duplicate resources (1).qrc and ten unused tool imports. Resolve the firmware embed helper's missing NoReturn type import. Replace a comment-text regression assertion with the actual frozen-smoke call order.
- Preserve approved styling, all existing motion/brake/E-Stop interlocks, OTA checks and persistence formats. Advance the five component release IDs together and regenerate embedded PDM dashboard assets.

Baseline: hudorvis/HV-P2P ecfddbde6c8d8a0912bc803c4e26494174798ea9 (v26.12.01.02).
Read DEEP_CODE_AUDIT_v26.12.01.03.md and AUDIT_FEATURE_MATRIX_v26.12.01.03.md for evidence and verification boundaries.
