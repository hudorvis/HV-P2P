#!/usr/bin/env python3
from pathlib import Path
import os, subprocess
ROOT=Path(__file__).resolve().parents[1]
checks=[
    ['python3',str(ROOT/'tools'/'test_encoder_position_feedback_101901.py')],
    ['python3',str(ROOT/'tools'/'test_w1p_feedback_timing.py')],
    ['python3',str(ROOT/'tools'/'test_w1p_watchdog_host.py')],
    ['python3',str(ROOT/'tools'/'test_audit_regressions.py')],
    ['python3',str(ROOT/'tools'/'validate_edgebox_integration.py')],
    ['python3',str(ROOT/'tools'/'test_rs485_frame_host.py')],
    ['python3',str(ROOT/'tools'/'test_hmi_fw_retry_contract.py')],
    ['python3',str(ROOT/'tools'/'test_hmi_target_gate.py')],
    ['python3',str(ROOT/'tools'/'test_hmi_transport_contract.py')],
    ['python3',str(ROOT/'tools'/'test_hmi_bus_serialization_contract.py')],
    ['python3',str(ROOT/'tools'/'test_runtime_regression_contract.py')],
    ['python3',str(ROOT/'tools'/'test_bench_regression_0304.py')],
    ['python3',str(ROOT/'tools'/'test_end_to_end_comm_contract_0305.py')],
    ['python3',str(ROOT/'tools'/'test_ctrl_ts_aux_confirm_crash_0401.py')],
    ['python3',str(ROOT/'tools'/'test_ctrl_ts_progress_and_ramp_0402.py')],
    ['python3',str(ROOT/'tools'/'test_settings_virtual_firmware_0403.py')],
    ['python3',str(ROOT/'tools'/'test_limit_ramp_geometry_0404.py')],
    ['python3',str(ROOT/'tools'/'test_bench_regression_0405.py')],
    ['python3',str(ROOT/'tools'/'test_bench_regression_0406.py')],
    ['python3',str(ROOT/'tools'/'test_limit_calibration_runtime_contract_0407.py')],
    ['python3',str(ROOT/'tools'/'test_bench_regression_0501.py')],
    ['python3',str(ROOT/'tools'/'test_backend_status_runtime_contract_0502.py')],
    ['python3',str(ROOT/'tools'/'test_firmware_coordinator_0503.py')],
    ['python3',str(ROOT/'tools'/'test_firmware_update_convergence_0506.py')],
    ['python3',str(ROOT/'tools'/'test_bench_regression_0509.py')],
    ['python3',str(ROOT/'tools'/'test_bench_regression_0510.py')],
    ['python3',str(ROOT/'tools'/'test_firmware_background_convergence_0511.py')],
    ['python3',str(ROOT/'tools'/'test_backend_test_double_contract_0601.py')],
    ['python3',str(ROOT/'tools'/'test_bench_regression_0602.py')],
    ['python3',str(ROOT/'tools'/'test_firmware_autoupdate_recovery_0603.py')],
    ['python3',str(ROOT/'tools'/'test_firmware_rs485_recovery_0604.py')],
    ['python3',str(ROOT/'tools'/'test_bench_regression_0605.py')],
    ['python3',str(ROOT/'tools'/'test_backend_status_fixture_contract_0606.py')],
    ['python3',str(ROOT/'tools'/'test_firmware_splash_recovery_0607.py')],
    ['python3',str(ROOT/'tools'/'test_bench_regression_0608.py')],
    ['python3',str(ROOT/'tools'/'test_estop_banner_fixture_contract_0609.py')],
    ['python3',str(ROOT/'tools'/'test_hmi_display_bound_transport_0610.py')],
    ['python3',str(ROOT/'tools'/'test_ctrl_ts_marker_smoothness_0611.py')],
    ['python3',str(ROOT/'tools'/'test_w1p_edgebox_brake_do0_1008.py')],
    ['python3',str(ROOT/'tools'/'test_w1p_estop_di0.py')],
    ['python3',str(ROOT/'tools'/'test_full_system_update_status_1008.py')],
    ['python3',str(ROOT/'tools'/'test_bench_regression_0504.py')],
    ['python3',str(ROOT/'tools'/'test_ctrl_ts_parser_diagnostics_contract.py')],
    ['python3',str(ROOT/'tools'/'test_ctrl_ts_safe_update_contract.py')],
    ['python3',str(ROOT/'tools'/'test_splash_render_contract.py')],
    ['python3',str(ROOT/'tools'/'test_leadshine_commissioning_contract.py')],
    ['python3',str(ROOT/'tools'/'test_w1p_rs485_fault_logging_100804.py')],
    ['python3',str(ROOT/'tools'/'test_rs485_transport_only_1016.py')],
    ['python3',str(ROOT/'tools'/'test_srvr_startup_connection_logging_101602.py')],
    ['python3',str(ROOT/'tools'/'test_macos_frozen_rs485_diag_crash_100805.py')],
    ['python3',str(ROOT/'tools'/'test_macos_frozen_runtime_hardening_101102.py')],
    ['python3',str(ROOT/'tools'/'test_auto_ota_contract.py')],
    ['python3',str(ROOT/'tools'/'test_srvr_authority_server.py')],
    ['python3',str(ROOT/'tools'/'test_pdm_integration.py')],
    ['python3',str(ROOT/'tools'/'test_pdm_ota_host.py')],
    ['python3',str(ROOT/'tools'/'test_pdm_ring_host.py')],
    ['python3',str(ROOT/'tools'/'test_embed_tool.py')],
    ['python3',str(ROOT/'tools'/'test_native_build_orchestration.py')],
    ['python3',str(ROOT/'tools'/'test_arduino_ci_install.py')],
    ['python3',str(ROOT/'tools'/'test_stage_esp32_archives.py')],
    ['python3',str(ROOT/'tools'/'validate_build_pipeline.py')],
    ['python3',str(ROOT/'tools'/'test_modbus_contract_host.py')],
    ['python3',str(ROOT/'tools'/'test_srvr_wire_contract.py')],
    ['python3',str(ROOT/'tools'/'test_speed_mode_contract.py')],
    ['python3',str(ROOT/'tools'/'test_motion_innovations_contract.py')],
    ['python3',str(ROOT/'tools'/'test_release_consistency.py')],
    ['python3',str(ROOT/'tools'/'test_source_hygiene.py')],
    ['python3',str(ROOT/'tools'/'test_python_syntax.py')],
    ['python3',str(ROOT/'SRVR_GitHub_v26.12.17.02'/'tools'/'validate_project.py')],
]
env=os.environ.copy(); env['PYTHONDONTWRITEBYTECODE']='1'
for cmd in checks:
    print('\n==>', ' '.join(cmd), flush=True)
    subprocess.run(cmd,check=True,cwd=ROOT,env=env)
# Backend runtime tests require PySide6 and run in the desktop CI jobs after
# dependencies are installed. Run locally too when the module is available.
try:
    import PySide6  # noqa: F401
except Exception:
    print('\nBACKEND_RUNTIME_TEST_SKIPPED: PySide6 not installed in source-audit environment')
else:
    for test in (ROOT/'SRVR_GitHub_v26.12.17.02'/'tools'/'test_backend_logic.py',
                 ROOT/'tools'/'test_audit_runtime.py', ROOT/'tools'/'test_pdm_qt_runtime.py', ROOT/'tools'/'test_srvr_startup_ui.py',
                 ROOT/'tools'/'test_srvr_web_runtime.py'):
        cmd=['python3',str(test)]
        print('\n==>', ' '.join(cmd), flush=True)
        subprocess.run(cmd,check=True,cwd=ROOT,env=env)
print('\nALL_SOURCE_CHECKS_PASS')
print('NOTE: Native Arduino and frozen desktop compilation remain GitHub Actions gates; physical RS485/EL7/motion tests remain bench commissioning gates.')
