# HV P2P v26.12.17.02 | Feature verification matrix

17 December 2026 • All results below concern the checked source, fixtures or host programs. A source check can confirm a software rule without exercising a physical device. See the [audit report](DEEP_CODE_AUDIT_v26.12.17.02.md) for measurement details.

Most test scripts are under the root tools directory. The backend regression is in the SRVR tools directory.

| Feature | Evidence | Result and remaining check |
| --- | --- | --- |
| CTRL A7 joystick, E-Stop flags, AUX capture | test_srvr_wire_contract.py, test_end_to_end_comm_contract_0305.py, backend runtime | Pass • physical ADC/digital loop pending |
| CTRL-TS RS485 framing, retries, queueing | test_rs485_frame_host.py, test_hmi_bus_serialization_contract.py, test_hmi_transport_contract.py | Pass • cabling/noise bench pending |
| CTRL-TS AUX confirmation and cancel | test_ctrl_ts_aux_confirm_crash_0401.py, test_ctrl_ts_progress_and_ramp_0402.py | Pass • physical touch pending |
| CTRL-TS safe headless OTA and image target | test_ctrl_ts_safe_update_contract.py, test_hmi_target_gate.py, test_embed_tool.py | Pass • real interrupted update pending |
| CTRL-TS gradient UI, icons and readouts | Sketch comparison and display contracts | Prior application logic preserved • visual and touch checks pending |
| E-Stop aggregation and brief-pulse retention | test_w1p_estop_di0.py, test_estop_banner_fixture_contract_0609.py, backend runtime | Pass including CTRL-only banner after expired W1P feedback is refreshed at the held position • physical E-Stop bench pending |
| W1P Modbus configuration/readback | test_modbus_contract_host.py, test_leadshine_commissioning_contract.py | Pass • EL7 commissioning pending |
| DO0 brake sequencing and fail-closed paths | test_w1p_edgebox_brake_do0_1008.py, reviewed start/hold/shutdown gates | Pass • physical brake timing pending |
| Velocity repeat, watchdog, servo gates and no-motion detection | test_audit_runtime.py, test_w1p_watchdog_host.py, W1P source checks | 0.180 s last repeat in test • stop callback at 501 ms including rollover • physical timing pending |
| Position, encoder rollover and plausibility | test_encoder_position_feedback_101901.py, test_w1p_feedback_timing.py | Simulated travel passed • encoder bench pending |
| Presets, limits, ramps and neutral re-arm | backend runtime, test_motion_innovations_contract.py, test_speed_mode_contract.py | Pass • motion bench pending |
| Calibration and position-reference invalidation | test_limit_calibration_runtime_contract_0407.py, backend runtime | Pass • measured travel calibration pending |
| Virtual position source isolation | test_settings_virtual_firmware_0403.py, backend runtime | Pass • no physical motion authority from demo source |
| Free-D geometry, input/output and offsets | measure_freed_loopback.py, test_audit_runtime.py, test_srvr_web_runtime.py | Five rates and packet checks passed • camera and tracker pending |
| Config autosave, migration and backup | Backend runtime, test_audit_runtime.py | Missing and malformed primary recovered from backup • both files invalid can leave startup defaults |
| Config file export and import | Pending-write backend tests and test_audit_runtime.py | Invalid files rejected • physical Mac dialog appearance pending |
| Live desktop and concurrent browser views | test_srvr_web_runtime.py, --stall-after-input | Passed independent sizing, focus, PNG and controls |
| Localhost/Host/Origin validation | test_srvr_web_runtime.py | Passed loopback and rejection paths |
| Browser recall control-loss STOP | test_srvr_web_runtime.py, backend runtime | Fixture passed • isolated motion bench pending |
| Log categories, transitions and export paths | test_srvr_startup_connection_logging_101602.py, backend/QML runtime | Pass • writable Google Drive location pending |
| SRVR firmware roles/targets/hash authority | test_srvr_authority_server.py, test_auto_ota_contract.py | Pass • actual board transfer/reboot pending |
| PDM automatic OTA independent of motion | test_pdm_ota_host.py, test_pdm_integration.py | Host fixture passed • physical OTA pending |
| PDM sampling, calibration and channel settings | test_pdm_integration.py, test_pdm_qt_runtime.py, source review | Fixtures passed • ADC reference checks pending |
| PDM SD history, RAM retention and CSV | test_pdm_ring_host.py, test_pdm_integration.py, test_pdm_dashboard.cjs | 240 RAM rows recovered after wrap • SD media and power interruption pending |
| PDM browser dashboard on port 80, Ethernet and Wi-Fi | Embedded asset equality and Chromium with fixture API | Name, calibration, thresholds, duration, interval, CSV and reconnect passed • actual LAN and AP pending |
| WSI monitoring, log settings and optional OTA route | test_pdm_integration.py, test_pdm_qt_runtime.py | Simulated endpoint passed • sensor firmware absent |
| Native release matching and packaging | validate_build_pipeline.py, test_native_build_orchestration.py, release consistency | Source checks passed • native builds pending |
| Python, QML and JavaScript static checks | Ruff F rules, Qt lint and Node syntax checks | No lint errors at project settings • 1,122 Qt unqualified-access warnings |
| Controller and W1P address changes | test_audit_runtime.py, test_srvr_startup_ui.py, backend tests | Readdress acknowledgement and peer checks • installed equipment pending |
| Stale feedback, drive sample identity and age | test_audit_runtime.py, test_backend_logic.py | Expired, duplicate, missing authority and simulated feedback checked |
| Smoke-test isolation and startup recovery | test_audit_runtime.py, test_srvr_startup_ui.py, main.py --smoke-test | No W1P or CTRL shutdown packets from the test backend • port conflict and Retry passed |

W3P and the deferred rack indicator lights are outside this five-component release. Commissioning remains open for every physical node.
