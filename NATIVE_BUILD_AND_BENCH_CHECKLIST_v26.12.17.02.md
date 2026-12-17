# HV P2P v26.12.17.02 — native-build and physical commissioning checklist

**Not proof of completed field commissioning.** Record actual results when running GitHub Actions and the motor bench.

## Items added by the 17 December audit

- [ ] Record the tested source checksum, build run, image identities, operator and test environment. Start with instrumented simulators and disconnected drive power. Keep people and suspended loads out of the test area.
- [ ] Capture the outgoing traffic when SRVR stops making decisions while unchanged CTRL data continues. Check the last nonzero request against the 220 ms decision lifetime. Verify the low-speed zero transition and revoked queued requests. Record physical stop time separately.
- [ ] With a simulated device clock, repeat the watchdog cases at ordinary time, across wrap and exactly at zero. Validate recovery, Servo Enable and neutral re-arm with the matched releases. Do not use elapsed packet timing as a mechanical stop measurement.
- [ ] Verify stale feedback, changed addresses and a press during a recall. Check the three E-Stop sources independently in the log and at the hardware with an appropriately qualified commissioning team.
- [ ] Check the installed configuration, both drive modes, units, limits and direction before motion. Review profiles altered by the 20 m/s speed cap or the 0.05–20 m/s² rate bounds. Validate an approved backup on a copy.
- [ ] Compare Free-D packet intervals and values with a real receiver under normal desktop and browser load.
- [ ] Check 5 samples and a wrapped 240-sample PDM buffer, with and without SD storage. Compare CSV records, the standalone page and SRVR. Confirm saved settings and historical records after an interrupted and a completed update.

## GitHub Actions

- [ ] Commit the *contents* of the source ZIP to repository root including `.github/workflows/complete-build.yml`.
- [ ] Trigger `HV P2P Complete Build v26.12.17.02`; record the run URL, SHA, commit and artifacts.
- [ ] Confirm the firmware job runs on Ubuntu 24.04 x64 and resolves Python 3.12.10. Confirm the packaging job runs on Ubuntu 24.04.
- [ ] Confirm native ESP32 core 3.3.8 / Arduino CLI 1.5.1, compiled CTRL-TS image staged into CTRL, and CTRL, W1P and Olimex PDM images. Verify the authority hashes and release identities, including the PDM OTA partition check.
- [ ] Confirm macOS Intel/Apple Silicon and Windows x64 dependency pin, source and frozen smoke, QML lint, Nuitka and packaged autorun.
- [ ] Verify the installed SRVR app icon reads `HV P2P` over `SRVR` in macOS Finder/Dock and Windows Explorer.
- [ ] Confirm `position_feedback.py` was included in frozen SRVR binaries; no module import errors on any platform.
- [ ] Verify GitHub release internal SHA-256 manifest and external ZIP checksum after native compilation.

On the Intel Mac, confirm SRVR opens with AirPlay Receiver active on TCP 5000. Verify a conflict on TCP 5760 names the port and Retry recovers after it is freed.

With a writable local `.app` parent folder, verify **Monitoring → Log → Save Log** writes beside SRVR. Repeat from the Google Drive folder. If the cloud folder or a translocated launch denies writes, confirm the dialog shows the real path and error. Check **Choose Folder**, Cancel and a successful export to a local folder.

## SRVR browser on the equipment LAN

- [ ] With SRVR running on the installed Mac or Windows host, open its IPv4 address on TCP 5760 from a second device. Confirm the live window and its controls open immediately. Compare Run, Setup, Free-D and Monitoring → PDM / WSI / Log.
- [ ] Alternate mouse and keyboard actions between the desktop and two browsers. Verify shared navigation and applied settings. Check that file dialogs open in the initiating view and access the SRVR host.
- [ ] Maximize and resize Safari and Chrome on macOS. Verify each view fills its window and maps clicks to the displayed controls. Resize the desktop while both browsers are open, then resize one browser while watching the desktop and the other browser.
- [ ] Compare Log text and graph labels against the desktop on standard and Retina displays. Resize or change browser zoom and verify sharp rendering and click alignment.
- [ ] Unplug and restore W1P and PDM on the isolated network. Confirm sustained loss and recovery appear once per transition. Repeat with WSI when its firmware is available. Check firmware stages under Monitoring → Log → Firmware.
- [ ] In Free-D Geometry, verify X, Y and Z headings align with P1–P5. Check the three weight and tension rows and select both metric and imperial units at different window sizes.
- [ ] Compare desktop input response with the browser closed, visible and in a background tab on the Mac. On a Retina display, check four corners of the browser mirror and click the corresponding controls at full size.
- [ ] Scroll the SRVR log with the Mac trackpad and verify the PDM and WSI Web UI buttons open on the browser that clicked them.
- [ ] Minimize and restore SRVR. Check that the browsers recover the live view. Close one browser while the second remains connected.
- [ ] On an isolated winch bench, confirm a preset or limit recall in one browser and disconnect it while the second stays active. Verify STOP and joystick-neutral recovery. Check the physical E-stop from CTRL/W1P separately.
- [ ] Transfer firmware while the browsers are connected. Verify CTRL/W1P sequencing and independent PDM updates.

## Hardware/bench gates

- [ ] Read motor nameplate/model and actual max rated RPM. Confirm MotionStudio RPM, electronic gear factor, 10,000 command units/revolution and winch `UPM` using a measured known distance.
- [ ] Verify RS485 UART 115200 8N1, Modbus ID 1, register read P08.44/45/46/47, word order, CRC, and actual drive feedback interval. Note the observed UDP `POS_SEQ`, `POS_T_MS`, `POS_AGE_MS`, `RAW_POS` and `RAW_POS_EXT` values.
- [ ] Mechanically isolate load/rope from personnel. Jog at 125 / 250 / 500 RPM then motor's verified rated maximum; compare physical measured travel with SRVR, CTRL-TS, Free-D and Leadshine counts.
- [ ] After Near slip, check 0–1000 m calibration, 1000+ m measured-travel reporting, reverse travel and allowed service-mode overshoot. Do **not** travel past installed physical limits to test software readouts: use an isolated encoder/drive simulation first.
- [ ] Inject invalid position jumps, late/duplicated/reordered UDP, unplugged RS485, W1P reboot and restored link; verify data freeze only when rejected, safety faults and reference re-arm requirement.
- [ ] Independently validate CTRL E-stop, W1P DI0 24 V E-Stop, EdgeBox DO0 24 V motor-brake release, EL7 DO2/SRDY, DO3/SRV-ST, DO4/BRK-OFF, DO5/ALARM, watchdog, drive soft limits and servo inhibit; confirm MotionStudio external control cannot bypass physical safety.
- [ ] On W1P v26.12.17.02, verify DI0 open at boot, press and release the NC contact, open either loop wire and interrupt the field signal. Verify servo inhibit, brake sequencing and the SRVR neutral re-arm.
- [ ] Operate CTRL-ES, W1P-ES and the SRVR E-Stop separately. In Monitoring → Log → Safety, check one activation and one clearance for each source and confirm the entries appear in the exported log.
- [ ] With motion isolated, simulate a short open-and-close input on CTRL-ES and W1P-ES separately while the joystick is displaced. Confirm the stop cancels motion and requires a return through neutral before accepting motion again.
- [ ] Compare Drive, Speed and Position on CTRL-TS against SRVR Run using live values. Verify both speed columns and changing digit counts in the position readouts.
- [ ] Cold-start an older W1P before CTRL has verified the new release. Confirm W1P starts downloading only after CTRL verifies the exact bundle, then confirm CTRL-TS installs and reports the new boot identity. Check startup connection logs, persisted settings and the optional HMI recovery case before applying load.
- [ ] Interrupt an EdgeBox download during an isolated service test. Confirm its progress clears, it retries or recovers via the approved fallback and it verifies the exact release after reboot.

## Physical Olimex PDM checks

- [ ] Back up the card and USB-bootstrap an existing PDM without erase. Confirm saved Ethernet/AP settings, labels, alarms, calibration, log interval and retained CSVs.
- [ ] Open the PDM in a browser using just the Ethernet or AP IP. Compare all four rails, timestamps and retained history with the SRVR Monitoring → PDM view while the device logs.
- [ ] On the Olimex bench, boot with older saved AP subnet `172.20.1.0/24` and Ethernet `172.20.1.110/16`. Confirm the AP comes up as `192.168.1.1/24` with the saved credentials and SRVR receives the wired manifest request. Repeat with a DHCP lease that overlaps the AP and verify the recovery subnet.
- [ ] On an isolated bench, start an older compatible PDM before the newer SRVR with the Monitoring tab closed. Check that it downloads automatically with the SRVR E-stop clear. Verify the new version, exact image, saved settings, logs and both browser access paths after reconnecting.
- [ ] Repeat from a different SRVR Ethernet IP on the same subnet with a factory-default authority. Then save an explicit authority with `SRVR_IP` and verify that only the saved SRVR can update it.
- [ ] Disconnect Ethernet or interrupt power during staging, then retry. Confirm the previous application boots after interruption before activation and prove USB recovery with the original card.
- [ ] Repeat with PDM absent. With winch feedback simulated, verify PDM update availability with motion active and with the SRVR E-stop latched. Check CTRL/W1P/CTRL-TS readiness and update-order protections.

## Monitoring checks on devices

- [ ] Open Monitoring → PDM → Settings while offline and apply the correct Ethernet address. Once connected, change Log Interval and Log Duration and confirm the PDM dashboard shows the new values. Repeat from the dashboard, then reopen the SRVR dialog.
- [ ] Check the refreshed dashboard on desktop and iOS via Ethernet and the Wi-Fi AP. Verify voltage readings, calibration, history and CSV export.
- [ ] Once sensor firmware is available, configure the WSI at a separate address and compare live readings, history, hover values, the web shortcut and saved log settings across both interfaces.

- [ ] With a v26.11.09.04 PDM running, verify its manifest request reaches SRVR on TCP 5088. After OTA, verify the dashboard and SRVR monitoring reconnect on TCP 80 and the PDM's new manifest request reaches SRVR on TCP 5760.
- [ ] With a v26.11.12.07 or .08 PDM, follow the manifest, permit and image requests in the SRVR Log. Confirm the PDM reports v26.12.17.02 after a verified download and reboot.
- [ ] Verify CTRL/W1P migrate using the legacy authority listener, then request the manifest on TCP 5760. Check that control UDP 5760 and CTRL-TS RS485 operate on the commissioned setup.
- [ ] Compare Live, Min and Max with the PDM web dashboard. Change alarms without changing calibration. Enter a measured Actual Voltage and verify the stored offset from both interfaces.
