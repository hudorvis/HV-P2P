# HV P2P v26.12.01.03 feature verification matrix

All test paths below are relative to tools/ unless a component is named. PASS describes source/fixture checks, not physical commissioning.

| Implemented area | Main evidence | Result / remaining check |
| --- | --- | --- |
| CTRL A7 joystick, E-Stop flags, AUX capture | test_srvr_wire_contract.py; test_end_to_end_comm_contract_0305.py; backend runtime | PASS; physical ADC/digital loop pending |
| CTRL-TS RS485 framing, retries, queueing | test_rs485_frame_host.py; test_hmi_bus_serialization_contract.py; test_hmi_transport_contract.py | PASS; cabling/noise bench pending |
| CTRL-TS AUX confirmation and cancel | test_ctrl_ts_aux_confirm_crash_0401.py; test_ctrl_ts_progress_and_ramp_0402.py | PASS; physical touch pending |
| CTRL-TS safe headless OTA and image target | test_ctrl_ts_safe_update_contract.py; test_hmi_target_gate.py; test_embed_tool.py | PASS; real interrupted update pending |
| CTRL-TS gradient UI, icons and readouts | source/QML alignment contracts; prior native build | Preserved; Waveshare appearance/performance pending |
| E-Stop aggregation and brief-pulse retention | test_w1p_estop_di0.py; test_estop_banner_fixture_contract_0609.py; backend runtime | PASS; physical E-Stop bench pending |
| W1P Modbus configuration/readback | test_modbus_contract_host.py; test_leadshine_commissioning_contract.py | PASS; EL7 commissioning pending |
| DO0 brake sequencing and fail-closed paths | test_w1p_edgebox_brake_do0_1008.py; reviewed start/hold/shutdown gates | PASS; physical brake timing pending |
| Velocity watchdog, servo gates, no-motion detection | backend/runtime and W1P safety contracts | PASS; loaded-drive bench pending |
| Position, encoder rollover and plausibility | test_encoder_position_feedback_101901.py; test_w1p_feedback_timing.py | PASS simulated travel; encoder bench pending |
| Presets, limits, ramps and neutral re-arm | backend runtime; test_motion_innovations_contract.py; test_speed_mode_contract.py | PASS; motion bench pending |
| Calibration and position-reference invalidation | test_limit_calibration_runtime_contract_0407.py; backend runtime | PASS; measured travel calibration pending |
| Virtual position source isolation | test_settings_virtual_firmware_0403.py; backend runtime | PASS; no physical motion authority from demo source |
| Free-D geometry, input/output and offsets | backend runtime; test_srvr_web_runtime.py; QML checker | PASS; external camera/tracker integration pending |
| Config autosave, migration and backup | backend runtime; test_runtime_regression_contract.py | PASS including new invalid numeric checks |
| Config file Export/Import | pending-write and invalid-import backend regressions | PASS; native Mac picker appearance pending |
| Live desktop and concurrent browser views | test_srvr_web_runtime.py; --stall-after-input | PASS independent sizing, focus, PNG and controls |
| Localhost/Host/Origin validation | test_srvr_web_runtime.py | PASS loopback and rejection paths |
| Browser recall control-loss STOP | test_srvr_web_runtime.py; backend runtime | PASS fixture; isolated motion bench pending |
| Log categories, transitions and export paths | test_srvr_startup_connection_logging_101602.py; backend/QML runtime | PASS; writable Google Drive location pending |
| SRVR firmware roles/targets/hash authority | test_srvr_authority_server.py; test_auto_ota_contract.py | PASS; actual board transfer/reboot pending |
| PDM automatic OTA independent of motion | test_pdm_ota_host.py; test_pdm_integration.py | PASS host fixture; physical OTA pending |
| PDM sampling, calibration and channel settings | test_pdm_integration.py; test_pdm_qt_runtime.py; source review | PASS fixtures; ADC reference checks pending |
| PDM SD history, retention and CSV paths | test_pdm_integration.py; log worker review | PASS fixture; actual SD/power interruption pending |
| PDM embedded dashboard, LAN/AP and port 80 | embedded asset equality; PDM integration/source checks; JS parser | PASS; actual LAN/AP access pending |
| WSI monitoring/settings client | test_pdm_integration.py; test_pdm_qt_runtime.py | PASS simulated WSI; sensor firmware remains planned |
| Native release matching and packaging | validate_build_pipeline.py; test_native_build_orchestration.py; release consistency | PASS source; new GitHub native run separate |
| Python/QML/JavaScript static checks | Ruff F-series; QML checker; node --check | PASS at project gates; existing QML warnings remain |

W3P and deferred rack status LEDs are future work, not completed hardware features.
