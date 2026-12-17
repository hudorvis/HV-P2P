# HV P2P SYS | Code audit and release decision

**17 December 2026 • Source candidate v26.12.17.02**

**Hold live motion.** The v26.12.01.03 SRVR can repeat a velocity request after the motion calculation stalls. The candidate corrected this in isolated software tests. Its native applications, ESP32 images and the installed winch have yet to be verified together. The timing measurements below refer to commands and test callbacks. They do not measure when the motor stops or the brake engages.

## Build follow-up

[GitHub Actions run 93](https://github.com/hudorvis/HV-P2P/actions/runs/49968948439) compiled the firmware for v26.12.17.01. Its Windows test simulated a winch jumping from 55 m to 0 m. The position filter rejected that sample. When the preceding feedback expired, the banner correctly included W1P as well as CTRL. This was reproduced locally with an extra one-second delay.

v26.12.17.02 corrects the simulated stationary position. It deliberately ages the previous sample, checks that a fresh status recovers the held position, then expects only CTRL in the banner. The E-Stop assertions, safety checks and production logic are unchanged. The original measurements and coverage below are from v26.12.17.01. The source regression log includes the new verification followed by the original evidence.

## Release evidence

| Scope | Evidence | Decision |
| --- | --- | --- |
| Baseline v26.12.01.03 | [GitHub commit 45ab711](https://github.com/hudorvis/HV-P2P/commit/45ab711f6612d63d86b67f426e912eb9c86b64f4) and [Actions run 46645047535](https://github.com/hudorvis/HV-P2P/actions/runs/46645047535) | Firmware, macOS Intel, macOS Apple Silicon, Windows x64 and packaging jobs succeeded. All 71 original local checks also passed. The additional tests below uncovered faults those checks missed. |
| Candidate v26.12.17.02 | 74 local source and runtime checks, additional delayed-input test, Qt smoke, Chromium, loopback UDP and nine instrumented host C++ checks | Ready for native build and controlled verification. GitHub results are tracked separately. No flashing or deployment. |
| Physical system | No live device was connected to these tests | No commissioning approval. The [bench checklist](NATIVE_BUILD_AND_BENCH_CHECKLIST_v26.12.17.02.md) records the outstanding work. |

## Findings that affect motion

| Finding | Baseline observation | Candidate change and verification |
| --- | --- | --- |
| Stalled SRVR decision loop | One request for 0.250 m/s followed by unchanged controller input produced 17 transmissions in three seconds of simulated time. The final transmission was 2.880 s after the decision. Repeated input kept extending the command lifetime. | Only the motion calculation can renew a decision. The same test made two transmissions at 0 and 0.180 s. Neither queued packets nor periodic repeats could transmit at or beyond the 0.220 s deadline without a new decision. |
| Small commands crossing zero | A request for 0.005 m/s followed by zero queued only the nonzero command. The 0.01 m/s comparison ignored the transition. | Zero crossings and direction reversals bypass that comparison. A stop, zero or inhibit request revokes repeat permission. The queue saturation test retained STOP and inhibit. These are SRVR queue observations. |
| Watchdog timestamp at wrap | The W1P watchdog treated a command timestamp of zero as an uninitialised clock. At 501 ms the test produced zero stop calls. Ordinary timestamps and crossing through wrap worked. | W1P tracks receipt separately. The extracted production watchdog made one stop, inhibit and status call at 501 ms in all three cases, and none at 500 ms. The existing comparison remains strictly greater than 500 ms. |
| Queued feedback and a changed peer | Processing time could make an old reply appear fresh. Fresh STATUS messages alone could mask an old drive sample. | Preserve reception time and peer, account for POS_AGE_MS, reject another endpoint and require fresh accepted drive feedback in Encoder mode. Duplicate sequence numbers cannot renew position freshness. SIM and NONE cannot replace the last physical position. Controller address changes invalidate the old input state and require neutral. |
| New stop during a calculation | An arriving input could revoke a command between sampling and the next transmission decision. | The motion loop checks pending stops, freshness and controller input again before issuing physical velocity. A simulated press during calculation left the request at zero with neutral required. The existing between-tick press and release checks also passed. |
| Centred stick with zero deadband | A perfectly centred stick cancelled a preset recall when the configured deadband was 0%. | A centred input retains the target. Moving the stick cancels it. Tests exercised both paths using Virtual mode. |

The W1P code changes are limited to the version and timestamp validity bookkeeping in four functions. The source comparison used the previous sketch plus those exact edits. The validator now pins the revised hashes of **sendStatusLine** and **serviceVelocityCommandWatchdog** and adds pins for **applyVelocity** and **serviceAutomaticDriveEnable**. The [regression log](SOURCE_REGRESSION_LOG_v26.12.17.02.txt) records the hashes. Existing pin checks for DI0, brake sequencing, Modbus, motion profiles and limit functions still pass. A matching hash establishes source identity only.

The 220 ms SRVR decision lifetime and the 500 ms W1P watchdog serve different purposes. The latter measures elapsed time since receipt of the most recent command on the device. Network delay, firmware scheduling, drive response and mechanical stopping time remain unmeasured.

## Settings and operator controls

- A JSON string containing the word “false” could enable motor reversal or battery change. Unrelated files, invalid nested values and non-finite legacy values could also be accepted. The candidate validates before applying or migrating and checks the result again. Duplicate keys, invalid types, conflicting addresses and a Free-D input on the CTRL UDP port are refused.
- Missing or invalid primary configuration now uses a valid backup before applying settings. Twelve invalid imports preserved both the setup snapshot and the stored primary. A valid import and both backup cases passed. If neither file is usable, startup can still fall back to defaults. Check the settings and calibration before enabling motion. Disk failure after a queued autosave remains possible.
- Selecting the second drive mode and editing joystick deadband previously restored the first mode. Updating the Setup copy after live edits keeps the current mode. Older files retain zero-valued reference points and use the separate recall speed when available.
- SRVR constrains speed settings to 0.01–20 m/s, profile rates to 0.05–20 m/s² and units per metre to 1–100,000,000. Recall speed cannot exceed the selected maximum. A previous 25 m/s profile therefore displays 20 m/s. These limits follow the software interface. They are not equipment ratings. Review the installed profile, direction, limits and calibration against the approved rig settings.
- The Run panel widths now address the containing item by ID. The diagram uses a platform font fallback. The Qt smoke test rendered the desktop and the independent browser view without the previous canvas font warning on Linux. The panel proportions and approved styling are retained.
- Smoke-test shutdown no longer requests a stop or announces an offline server to configured peers. Live shutdown still requests the stop and inhibit before waiting for worker teardown.

## Free-D output

The old output scheduler ran inside a 25 ms control timer. The candidate uses a separate precise Qt timer with monotonic deadlines. It drops missed slots after a stall. Expired input and disabled output return zero for the rate. Input workers check the active socket and packet format.

| Requested fps | Baseline fps | Candidate fps | Candidate packets |
| ---: | ---: | ---: | ---: |
| 25 | 19.898 | 24.999 | 57 |
| 30 | 19.998 | 29.982 | 68 |
| 50 | 39.997 | 49.991 | 113 |
| 59.94 | 39.993 | 59.919 | 135 |
| 100 | 40.006 | 99.650 | 225 |

The receiver measured first-to-last packet spacing over approximately 2.25 s per rate on Linux loopback. All 598 candidate datagrams had type D1, size 29 bytes and a valid checksum. The rate measures transmission of the latest state. It cannot establish camera sample rate, frame synchronisation, jitter under production load or hard real-time performance.

## Monitoring and updates

- In a five-sample PDM session without SD storage, the original browser retained one sample per channel. After the RAM buffer wrapped, the original C++ snapshot returned an empty page with a gap indication. The candidate keeps that indication and returns all available rows. The C++ test recovered the newest 240 of 257 samples across eight pages. Overwritten rows stay unavailable unless saved to SD.
- Chromium ran the actual dashboard code against simulated HTTP responses. Both the 5-row and 240-row cases retained the expected readings and exported four channel records per sample. Name, thresholds, calibration, logging interval, duration, disconnect and reconnect tests passed. The generated firmware assets matched the web sources. PDM sampling, its SD format, network credentials and persistence layout are unchanged.
- SRVR also tested history across a simulated reboot, duplicate and invalid data, the 80/5760 migration paths and optional WSI sessions. The PDM update path is independent of motion readiness and E-Stop state. It accepts a newer authorised release or repairs a same-version image mismatch. It preserves the existing refusal to downgrade a newer device. Role, image, version and board checks remain required.
- WSI has an SRVR view, a simulated device interface and an optional firmware route. No WSI sensor application or image ships in this five-component build. The existing WSI client expects HTTP 5760. PDM uses HTTP 80. Confirm the WSI port when the device is designed. W3P and the deferred rack LEDs remain future work.

## Limits of this review

The suite includes source assertions, simulated devices, extracted C++ functions, offline Qt runtime tests and loopback traffic. It does not exercise every possible branch or failure. Eight instrumented runs covered **78%** of combined statements and branches in the eight SRVR Python modules. That percentage excludes QML, JavaScript, C++ and hardware. Qt lint returned zero errors and 1,122 unqualified-access warnings. The runtime checks covered the main views, without proving every dynamic binding. The Linux environment restricted network interface enumeration. External LAN discovery and routing still need verification. AddressSanitizer and UndefinedBehaviorSanitizer ran with leak detection disabled because LeakSanitizer could not run under tracing.

Read the [feature matrix](AUDIT_FEATURE_MATRIX_v26.12.17.02.md) for the evidence by subsystem and [test results](TEST_RESULTS_v26.12.17.02.txt) for the reproduction commands. Resolve all build and physical gates before commissioning.
