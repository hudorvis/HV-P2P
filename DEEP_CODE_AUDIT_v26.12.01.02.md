# HV P2P v26.12.01.02 change review

Reviewed the failed macOS Intel job and the approved v26.12.01.01 source. The functional patch is confined to the browser runtime test helper and CI stress-test invocation. It distinguishes accepted HTTP input from delivered Qt input without removing or widening any production safety/freshness check. Production SRVR/firmware code differs only in matching release IDs and regenerated PDM version assets.

The old helper reproduces the reported Monitoring timeout under a controlled 1.35-second pause after HTTP acceptance. The corrected helper services WebMirror._tick on the existing Qt thread before that pause, and the complete scenario passes. The retained --stall-after-input option is enabled in all desktop CI jobs. All 71 source-check programs passed locally.

The approved styling and motion, E-Stop, brake, OTA and persistence implementation are preserved. Native GitHub compilation and physical commissioning remain separate gates. See TEST_RESULTS_v26.12.01.02.txt.
