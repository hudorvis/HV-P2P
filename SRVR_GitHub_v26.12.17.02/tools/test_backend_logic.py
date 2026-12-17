#!/usr/bin/env python3
"""Focused regression tests for safety/motion/calibration protocol behaviour."""
from __future__ import annotations

import errno
import json
import math
import os
import struct
import tempfile
import time
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

# Make repository modules importable regardless of whether this test is run as
# `python tools/test_backend_logic.py`, `python -m tools.test_backend_logic`, or
# from a CI shell whose script directory becomes sys.path[0].
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Keep test config isolated from the runner account.
TMP_HOME = tempfile.TemporaryDirectory(prefix="hvp2p-test-home-")
os.environ["HOME"] = TMP_HOME.name
os.environ["LOCALAPPDATA"] = TMP_HOME.name
os.environ["APPDATA"] = TMP_HOME.name
os.environ["XDG_CONFIG_HOME"] = TMP_HOME.name

from PySide6.QtCore import QCoreApplication
from backend import (
    HVP2PBackend,
    _atomic_write_text,
    _freed_checksum_valid,
    _lens24be,
    CONTROL_PACKET_CODE,
    FLAG_ADS1115_FAULT,
    FLAG_AUX1,
    FLAG_AUX5,
    FLAG_CTRL_HMI_FAULT,
    FLAG_ESTOP_PRESSED,
    HMI_STATUS_TIMEOUT_S,
    WINCH_STATUS_TIMEOUT_S,
    SERVER_BIND_PORT,
)

app = QCoreApplication.instance() or QCoreApplication([])
b = HVP2PBackend(version="26.12.17.02", smoke_test=True)
assert b.reverse_joystick is False, "New/reset CTRL joystick direction must default to Normal"

def healthy_ctrl_status(*, ctrl_ts=1, ads=1, version="vTEST", compatible=1, backend=b):
    now = time.monotonic()
    backend._ctrl_rx_times.clear()
    backend._ctrl_rx_times.extend([now - 0.05, now])
    backend._handle_ctrl_hmi_status(
        f"HMI_STATUS|ctrl_ts={int(ctrl_ts)}|ctrl_version=v26.12.17.02|"
        f"fw_match=1|fw_authority=matched|fw_required=v26.12.17.02|"
        f"version={version}|required=v26.12.17.02|fw_state=idle|image=1|"
        f"compatible={int(compatible)}|age_ms=12|ads={int(ads)}"
    )

def healthy_w1p_status(*, pos=None, vel=0.0, ip="172.20.1.102", boot_id="A1B2C3D4"):
    # A stationary peer reports the current position, including after limit tests.
    if pos is None:
        pos = 0.0 if b.state.pos_m is None else float(b.state.pos_m)
    b.w1p.last_seen = time.monotonic()
    b._parse_w1p(
        f"STATUS POS_M={pos} VEL_MPS={vel} IP={ip} FW=v26.12.17.02 BOOT_ID={boot_id} "
        "FW_MATCH=1 FW_AUTH=matched ESTOP=0 VEL_WD=0 SERVICE_LOCK=0 "
        "WRITE_EN=0 SW_SRVON=0 SW_SRVON_INHIBIT=1 BRAKE_OUT=0 BRAKE_DO0=0 "
        "RS_STAT=CONNECTED LEAD_CFG=OK MODBUS=1 READY=1 POS_READ=1 "
        "IO_READ=1 DO2_CFG=1 DO3_CFG=1 DO4_CFG=1 DO5_CFG=1 SRDY=1"
    )

try:
    # Per-user data locations must follow each desktop OS rather than hard-code
    # macOS paths into Windows builds.  These helpers are deterministic so CI
    # validates all mappings on every runner.
    test_home = Path("/tmp/hvp2p-home")
    assert HVP2PBackend._app_data_dir("darwin", {}, test_home) == test_home / "Library" / "Application Support" / "HV P2P SRVR"
    assert HVP2PBackend._app_data_dir("win32", {"LOCALAPPDATA": "C:/Users/Test/AppData/Local"}, test_home).as_posix() == "C:/Users/Test/AppData/Local/HV P2P SRVR"
    assert HVP2PBackend._app_data_dir("win32", {}, test_home) == test_home / "AppData" / "Local" / "HV P2P SRVR"
    assert HVP2PBackend._app_data_dir("linux", {"XDG_CONFIG_HOME": "/tmp/xdg"}, test_home) == Path("/tmp/xdg/HV P2P SRVR")

    # A macOS log sits beside the visible app bundle. Windows uses the exe's
    # folder and a source run uses the source folder regardless of cwd.
    export_dir = Path(TMP_HOME.name).resolve() / "Equipment Release"
    export_dir.mkdir()
    mac_exe = export_dir / "HV P2P SRVR.app" / "Contents" / "MacOS" / "HV P2P SRVR"
    mac_exe.parent.mkdir(parents=True)
    portable = SimpleNamespace(smoke_test=False)
    with patch("backend.sys.argv", [str(mac_exe)]), patch("backend.sys.platform", "darwin"):
        with patch.dict(HVP2PBackend._log_export_dir.__globals__, {"__compiled__": object()}):
            assert HVP2PBackend._log_export_dir(portable) == export_dir
    with (patch("backend.sys.executable", str(export_dir / "HV P2P SRVR.exe")),
          patch("backend.sys.platform", "win32"), patch("backend.sys.frozen", True, create=True)):
        assert HVP2PBackend._log_export_dir(portable) == export_dir
    assert HVP2PBackend._log_export_dir(portable) == ROOT
    assert b._log_export_dir() == b._config_path.parent

    b._log("[SRVR] export location regression")
    with (patch.object(b, "_log_export_dir", return_value=export_dir),
          patch("backend.time.strftime", return_value="20261114_150748")):
        first = Path(b.saveLog())
        second = Path(b.saveLog())
    assert first == export_dir / "HV_P2P_SRVR_Log_20261114_150748.txt"
    assert second == export_dir / "HV_P2P_SRVR_Log_20261114_150748_2.txt"
    assert "[SRVR] export location regression" in first.read_text(encoding="utf-8")
    assert f"Log saved: {first}" in second.read_text(encoding="utf-8")
    with patch.object(b, "_log_export_dir", return_value=export_dir / "unavailable"):
        assert b.saveLog() == ""
    assert "Log save failed" in b._logs[-1] and str(export_dir / "unavailable") in b.logSaveError()

    translocated = export_dir / "AppTranslocation" / "run" / "d"
    with (patch.object(b, "_log_export_dir", return_value=translocated),
          patch("backend.sys.platform", "darwin"),
          patch("backend.Path.open", side_effect=OSError(errno.EROFS, "Read-only file system"))):
        assert b.saveLog() == ""
    assert "macOS opened SRVR from a temporary read-only location" in b.logSaveError()
    assert str(translocated) in b.logSaveError() and "Read-only file system" in b.logSaveError()

    chosen_dir = export_dir / "Log exports & notes"
    chosen_dir.mkdir()
    with (patch.object(b, "_log_export_dir", return_value=translocated),
          patch("backend.time.strftime", return_value="20261115_150748")):
        chosen = Path(b.saveLog(chosen_dir.as_uri()))
    assert chosen == chosen_dir / "HV_P2P_SRVR_Log_20261115_150748.txt"
    assert "[SRVR] export location regression" in chosen.read_text(encoding="utf-8")
    assert b.logSaveError() == "" and not translocated.exists()

    # Qt FileDialog emits file:///C:/... on Windows. The URI-only leading slash
    # must not turn C: into a Unix-rooted pseudo-path. UNC paths are preserved.
    assert HVP2PBackend._dialog_path("file:///C:/Users/Test/HV%20P2P/config.json").as_posix() == "C:/Users/Test/HV P2P/config.json"
    assert HVP2PBackend._dialog_path("file://server/share/HV%20P2P/config.json").as_posix() == "//server/share/HV P2P/config.json"

    # Atomic file helper must retain a previous-good recovery copy and never
    # expose a partially-written destination.
    atomic_path = Path(TMP_HOME.name) / "atomic-config.json"
    _atomic_write_text(atomic_path, '{"seq":1}\n')
    _atomic_write_text(atomic_path, '{"seq":2}\n')
    assert json.loads(atomic_path.read_text()) == {"seq": 2}
    assert json.loads(atomic_path.with_suffix('.json.bak').read_text()) == {"seq": 1}

    # Free-D lens output must cover the entire unsigned 24-bit domain; signed
    # packing remains unchanged for the other supported lens data types.
    assert _lens24be(0xFFFFFF, "u24") == b"\xff\xff\xff"
    assert _lens24be(0x800000, "u24") == b"\x80\x00\x00"
    assert _lens24be(0xFFFFFF + 1, "u24") == b"\xff\xff\xff"
    assert _lens24be(-1, "i24") == b"\xff\xff\xff"

    # Free-D D1 checksum matches the transmitter's 0x40 low-byte sum contract.
    freed = bytearray([0xD1, 1]) + bytearray(26)
    freed.append((0x40 - sum(freed[:28])) & 0xFF)
    assert len(freed) == 29 and _freed_checksum_valid(bytes(freed))
    freed[5] ^= 0x01
    assert not _freed_checksum_valid(bytes(freed))

    # CTRL packet compatibility (A6 and extended A7).
    a6 = bytes([CONTROL_PACKET_CODE, 0x04]) + struct.pack("!f", 0.5) + b"\x00\x00"
    flags, joy = b._parse_control_packet(a6)
    assert flags == 0x04 and abs(joy - 0.5) < 1e-6
    a7 = bytes([0xA7, 0x02, 0x10]) + struct.pack("!f", -0.25) + b"\x00\x00\x00"
    flags, joy = b._parse_control_packet(a7)
    assert flags == 0x0210 and abs(joy + 0.25) < 1e-6
    for invalid_axis in (float("nan"), float("inf"), -float("inf")):
        axis = struct.pack("!f", invalid_axis)
        assert b._parse_control_packet(a6[:2] + axis + a6[6:]) is None
        assert b._parse_control_packet(a7[:3] + axis + a7[7:]) is None

    # Secondary CTRL/W1P touchscreen diagnostic packets are part of the proven
    # controller interface and must not be confused with the binary control stream.
    now = time.monotonic()
    b._ctrl_rx_times.extend([now - 0.05, now])
    b._handle_ctrl_hmi_status("HMI_STATUS|ctrl_ts=1|ctrl_version=v26.12.17.02|fw_match=1|fw_authority=matched|fw_required=v26.12.17.02|version=vTEST|required=v26.12.17.02|fw_state=idle|image=1|compatible=1|age_ms=12|ads=1")
    assert b.ctrlTsConnected and b.ads1115Connected
    assert b._ctrl_ts_version == "vTEST" and b._ctrl_ts_age_ms == 12
    b._handle_ctrl_hmi_status("HMI_STATUS|ctrl_ts=0|ctrl_version=v26.12.17.02|fw_match=1|fw_authority=matched|fw_required=v26.12.17.02|version=vTEST|required=v26.12.17.02|fw_state=idle|image=1|compatible=0|age_ms=20|ads=0")
    assert not b.ctrlTsConnected and not b.ads1115Connected
    # Old CTRL firmware without a fresh explicit ads= field remains compatible:
    # live joystick packets + no ADS fault bit infer a healthy ADS link.
    b._ads1115_status_last_seen = time.monotonic() - HMI_STATUS_TIMEOUT_S - 1.0
    b._ctrl_flags = 0
    assert b.ads1115Connected
    b.w1p.last_seen = now
    b._parse_w1p("W1P_HMI_STATUS|w1p_ts=1|version=wTEST|age_ms=15")
    assert b.w1pTsConnected and b._w1p_ts_version == "wTEST" and b._w1p_ts_age_ms == 15
    healthy_w1p_status()
    assert b.w1p_reported_ip == "172.20.1.102"

    # Legacy automatic OTA is intentionally upgrade-only: .01 can bridge directly
    # to .04, but a future/newer node must never be silently downgraded by SRVR.
    assert b._firmware_version_is_older("v26.10.01.01")
    assert not b._firmware_version_is_older("v26.12.17.03")
    assert not b._firmware_version_is_older("v26.12.17.02")
    assert not b._firmware_version_is_older("unknown")

    # Setup RS485 indicator is transport-only: a valid operational Modbus
    # response lights Active even with EL7 in alarm/config fault/servo off.
    # The motion gate MUST remain inhibited, using strict winch_rs_status.
    healthy_ctrl_status(); healthy_w1p_status()
    assert b.rs485Connected is True
    b._parse_w1p(
        "STATUS POS_M=0 VEL_MPS=0 FW=v26.12.17.02 BOOT_ID=A1B2C3D4 "
        "FW_MATCH=1 FW_AUTH=matched ESTOP=0 VEL_WD=0 SERVICE_LOCK=0 "
        "WRITE_EN=0 SW_SRVON_INHIBIT=1 BRAKE_OUT=0 BRAKE_DO0=0 "
        "RS_STAT=CONNECTED LEAD_CFG=MISMATCH MODBUS=0 READY=0 POS_READ=0 "
        "IO_READ=0 DO2_CFG=0 DO3_CFG=0 DO4_CFG=0 DO5_CFG=0 SRDY=0"
    )
    assert b.rs485Connected is True, "Valid EL7 reply should display RS485 Active"
    assert b.winch_rs_status == "Configuration Fault", "Strict motion gate was weakened"
    b._parse_w1p(
        "STATUS POS_M=0 VEL_MPS=0 FW=v26.12.17.02 BOOT_ID=A1B2C3D4 "
        "FW_MATCH=1 FW_AUTH=matched ESTOP=0 VEL_WD=0 SERVICE_LOCK=0 "
        "WRITE_EN=0 SW_SRVON_INHIBIT=1 BRAKE_OUT=0 BRAKE_DO0=0 "
        "RS_STAT=FAULT LEAD_CFG=READ_FAULT MODBUS=0 READY=0 POS_READ=0 "
        "IO_READ=0 DO2_CFG=0 DO3_CFG=0 DO4_CFG=0 DO5_CFG=0 SRDY=0"
    )
    assert b.rs485Connected is False, "No valid reply must display Disconnected"
    healthy_w1p_status()
    assert b.rs485Connected is True
    b._parse_w1p("HELLO VER=v26.12.17.02")
    assert b.rs485Connected is False, "New W1P session must clear stale RS485 connection"
    healthy_w1p_status()

    # Firmware authority must be explicit and fresh. Missing FW_MATCH in CTRL
    # HMI_STATUS is fail-closed. For W1P, one malformed/incomplete STATUS is now
    # rejected atomically while the last complete safety snapshot remains valid
    # until its normal freshness timeout; a HELLO still marks a real new session
    # boundary and invalidates the old snapshot. PONG is liveness-only.
    healthy_ctrl_status(); healthy_w1p_status()
    b._handle_ctrl_hmi_status("HMI_STATUS|ctrl_ts=1|ctrl_version=v26.12.17.02|version=vTEST|age_ms=12|ads=1")
    b._ctrl_axis = 0.0; b._ctrl_flags = 0; b._motion_tick()
    assert b.state.estop_active and not b._ctrl_fw_match, "Missing CTRL FW_MATCH did not fail closed"
    healthy_ctrl_status(); healthy_w1p_status()
    rejected_before = b._w1p_status_rejected
    b._parse_w1p("STATUS FW_MATCH=1 ESTOP=0 VEL_WD=0 SERVICE_LOCK=0 WRITE_EN=0")
    assert b._w1p_status_fresh() and b._w1p_fw_match and b.winch_rs_status == "Connected"
    assert b._w1p_status_rejected == rejected_before + 1
    # A syntactically complete frame with a corrupt safety boolean must also be
    # rejected atomically; it must not manufacture a transient E-stop/red state.
    corrupt = (
        "STATUS POS_M=0 VEL_MPS=0 FW=v26.12.17.02 BOOT_ID=A1B2C3D4 "
        "FW_MATCH=1 FW_AUTH=matched ESTOP=x VEL_WD=0 SERVICE_LOCK=0 "
        "WRITE_EN=0 SW_SRVON_INHIBIT=1 BRAKE_OUT=0 BRAKE_DO0=0 RS_STAT=CONNECTED "
        "LEAD_CFG=OK MODBUS=1 READY=1 POS_READ=1 IO_READ=1 "
        "DO2_CFG=1 DO3_CFG=1 DO4_CFG=1 DO5_CFG=1 SRDY=1"
    )
    b._parse_w1p(corrupt)
    assert b._w1p_status_fresh() and not b._w1p_estop and b.winch_rs_status == "Connected"
    assert b._w1p_status_rejected == rejected_before + 2
    nonfinite = corrupt.replace("ESTOP=x", "ESTOP=0").replace("POS_M=0", "POS_M=nan")
    b._parse_w1p(nonfinite)
    assert b._w1p_status_fresh() and b.winch_rs_status == "Connected"
    assert b._w1p_status_rejected == rejected_before + 3
    b._parse_w1p("PONG")
    assert b._w1p_status_fresh() and b._w1p_fw_match and b.winch_rs_status == "Connected"
    b._parse_w1p("HELLO VER=v26.12.17.02")
    assert not b._w1p_status_fresh() and not b._w1p_fw_match and b.winch_rs_status == "Disconnected"
    healthy_w1p_status()
    b._not_calibrated = False
    b._parse_w1p("HELLO VER=v26.12.17.02 BOOT_ID=DEADBEEF")
    assert b._not_calibrated, "W1P HELLO/reboot did not invalidate position reference"
    healthy_w1p_status(boot_id="DEADBEEF")
    b._not_calibrated = False
    healthy_w1p_status(boot_id="CAFEBABE")
    assert b._not_calibrated, "W1P BOOT_ID change did not invalidate position reference"
    # Slip/Limit Calibration are the only intended ways to restore reference.
    b._not_calibrated = False
    # Clear the deliberate safety transition through the required neutral gate
    # so later motion tests start from a genuinely re-armed healthy state.
    b._ctrl_axis = 0.0; b._ctrl_flags = 0; b._motion_tick()
    assert not b.state.estop_active and not b._joystick_neutral_required

    # CTRL-TS display packet must retain the required DSP1 contract understood by
    # the proven CTRL relay/CTRL-TS firmware. It is display-only, not motion data.
    b.state.near_limit.position_m = 0.0
    b.state.far_limit.position_m = 100.0
    b.state.ref_point.position_m = 50.0
    b.state.pos_m = 25.0
    b.winch_rs_status = "Connected"
    b.state.estop_active = False
    b.current_speed_mps = -1.25
    display = b._build_controller_display_packet()
    assert display.startswith("DSP1|") and display.endswith("\n")
    assert "|speed_mps=-1.25|" in display and "|speed_kmh=-4.50|" in display
    for required in ("|ctrl=", "|srvr=1", "|w1p=", "|flags=", "|speed_mps=",
                     "|aux1=", "|aux4=", "|aux5=", "|preset_names=", "|preset_pos="):
        assert required in display, required

    # Simulate healthy live links for motion tests.
    healthy_ctrl_status()
    healthy_w1p_status()
    b._ctrl_flags = 0
    b._ctrl_axis = 1.0
    b.state.near_limit.position_m = 0.0
    b.state.far_limit.position_m = 100.0
    b.state.pos_m = 50.0

    # Not Calibrated must be a 5 km/h service state, not an E-stop.
    b._not_calibrated = True
    b._motion_tick()
    assert not b.state.estop_active, "Not Calibrated incorrectly triggered E-stop"
    assert 0.0 < abs(b.requested_speed_mps) <= (5.0 / 3.6 + 1e-6), b.requested_speed_mps
    # CTRL transport convention is now physical: Left=-1, Right=+1. With the
    # default Normal direction, SRVR readout and requested velocity must agree.
    b._ctrl_axis = -0.5
    b._motion_tick()
    assert b.joystickPercentage < 0.0 and b.requested_speed_mps < 0.0
    b._ctrl_axis = 0.5
    b._motion_tick()
    assert b.joystickPercentage > 0.0 and b.requested_speed_mps > 0.0

    # Predictive stopping produces a monotonic speed envelope before the hard
    # boundary and still reaches zero at the fixed safety margin. W1P repeats
    # this independently; this verifies the SRVR side of the same contract.
    v_far = b._predictive_speed_cap(10.0, 5.0)
    v_mid = b._predictive_speed_cap(2.0, 5.0)
    v_near = b._predictive_speed_cap(0.5, 5.0)
    v_stop = b._predictive_speed_cap(0.05, 5.0)
    assert v_far > v_mid > v_near > 0.0 and abs(v_stop) < 1e-12

    # In normal mode the hard Near limit must block outward travel.
    b._not_calibrated = False
    b.state.pos_m = 0.0
    b._ctrl_axis = 1.0 if b.reverse_joystick else -1.0  # command negative/outward velocity at Near
    b._motion_tick()
    assert abs(b.requested_speed_mps) < 1e-9, "Near hard limit allowed outward motion"

    # ADS1115 fault flag is a fail-safe source.
    b.state.pos_m = 50.0
    b._ctrl_axis = 1.0
    b._ctrl_flags = FLAG_ADS1115_FAULT
    b._motion_tick()
    assert b.state.estop_active, "ADS1115 fault did not enter safety state"
    assert abs(b.requested_speed_mps) < 1e-9 and b._safety_servo_inhibited
    # Clearing a safety source while the joystick is still held must not restart
    # or restore software Servo Enable.
    b._ctrl_flags = 0
    b._ctrl_axis = 1.0
    b._motion_tick()
    assert b._joystick_neutral_required and b._safety_servo_inhibited and abs(b.requested_speed_mps) < 1e-9
    b._ctrl_axis = 0.0
    b._motion_tick()
    assert not b._joystick_neutral_required and not b._safety_servo_inhibited and abs(b.requested_speed_mps) < 1e-9

    # Presets are stored relative to Near and recalled as absolute positions.
    b.state.near_limit.position_m = 10.0
    b.state.far_limit.position_m = 110.0
    b.state.pos_m = 35.0
    b.savePreset(0)
    assert abs(b.preset_positions[0] - 25.0) < 1e-9
    b.recallPreset(0)
    assert b.goto_target_m is not None and abs(b.goto_target_m - 35.0) < 1e-9

    # Physical CTRL AUX assignments execute on a rising edge only. Holding AUX1
    # must not repeatedly overwrite a saved preset every 25 ms.
    b.goto_target_m = None
    b.ctrl_aux_assignments[0] = "Preset 1 Save"
    b.state.pos_m = 40.0
    b._ctrl_axis = 0.0
    b._ctrl_flags = FLAG_AUX1
    b._ctrl_aux_last = [False] * 5
    b._motion_tick()
    assert abs(float(b.preset_positions[0]) - 30.0) < 1e-9
    b.state.pos_m = 45.0
    b._motion_tick()
    assert abs(float(b.preset_positions[0]) - 30.0) < 1e-9, "held AUX retriggered"
    b._ctrl_flags = 0; b._motion_tick()
    b._ctrl_flags = FLAG_AUX1; b._motion_tick()
    assert abs(float(b.preset_positions[0]) - 35.0) < 1e-9
    b._ctrl_flags = 0; b._motion_tick()

    # AUX5 is a backward-compatible A7 extension used by the fifth CTRL-TS tile.
    b.ctrl_aux_assignments[4] = "Acceleration Mode"
    before_accel = b.acceleration_mode
    b._ctrl_flags = FLAG_AUX5
    b._motion_tick()
    assert b.acceleration_mode != before_accel
    display = b._build_controller_display_packet()
    assert "|aux5=Accel Mode / " in display
    b._ctrl_flags = 0; b._motion_tick()

    # W1P-TS AUX messages use the same assignment executor. The proven current
    # transport emits AUX1..AUX4; the fifth stored Setup row is future-compatible.
    b.w1p_aux_assignments[0] = "Drive Mode"
    before_mode = b.active_drive_mode
    b._parse_w1p("W1PTS_AUX 1")
    assert b.active_drive_mode == 1 - before_mode

    # Preset Slip re-references W1P/SRVR at the assigned known preset position.
    b.w1p_aux_assignments[1] = "Preset 1 Slip"
    b._not_calibrated = True
    b.state.pos_m = 70.0
    b._parse_w1p("W1PTS_AUX 2")
    assert abs(float(b.state.pos_m) - 45.0) < 1e-9 and not b._not_calibrated

    # Operator-editable Run fields persist through the backend interface.
    b.setPresetName(0, "Wide Establish")
    assert b.preset_names[0] == "Wide Establish"
    # Short/Long is one global display choice. The editable long name remains
    # stored independently while P1..P10 remain fixed short identifiers.
    b.setPresetNameMode("Short Names")
    assert b.presetNameMode == "Short Names" and b.presets[0]["displayName"] == "P1"
    assert "preset_names=P1," in b._build_controller_display_packet()
    b.setPresetNameMode("Long Names")
    assert b.presetNameMode == "Long Names" and b.presets[0]["displayName"] == "Wide Establish"
    assert "preset_names=Wide Establish," in b._build_controller_display_packet()
    b.setPresetNameMode("Short Names")
    b.setPresetPosition(0, 22.25)
    assert abs(b.preset_positions[0] - 22.25) < 1e-9
    b.setPresetPosition(0, 1234.0)
    assert abs(b.preset_positions[0] - 100.0) < 1e-9, "manual preset escaped cable span"
    b.setPresetPosition(0, 22.25)
    b.renameDriveMode(0, "Camera Move")
    b.renameDriveMode(1, "Cable Move")
    assert b.drive_modes[0]["name"] == "Camera Move"
    assert b.drive_modes[1]["name"] == "Cable Move"

    # Exact v26.06.26.25 configuration keys migrate without losing Mode B
    # dynamics, calibration state, AUX actions, limits, presets or Free-D weights.
    legacy = {
        "winch_host":"172.20.1.102", "controller_ip_ref":"172.20.1.101",
        "joy_cal":{"min":-0.9,"center":0.02,"max":0.95},
        "not_calibrated_mode":False, "accel_type":"Speed", "winch_units_per_m":21220.7,
        "drive_modes":[
            {"name":"Mode A","max_speed_mps":5,"max_goto_speed_mps":5,"max_accel_mps2":5,"max_decel_mps2":5,"max_crossover_mps2":10,"max_stop_decel_mps2":7.5},
            {"name":"Mode B","max_speed_mps":20,"max_goto_speed_mps":10,"max_accel_mps2":10,"max_decel_mps2":10,"max_crossover_mps2":20,"max_stop_decel_mps2":15}],
        "aux1_action":"Limit Calibration", "aux2_action":"Accel Mode", "aux3_action":"Battery Change", "aux4_action":"Drive Mode",
        "near_limit":{"position_m":0,"ramp_mode":"Distance","ramp_distance_m":10,"ramp_percentage":None},
        "ref_point":{"position_m":50}, "far_limit":{"position_m":100,"ramp_mode":"Distance","ramp_distance_m":10,"ramp_percentage":None},
        "presets":[12.5,25.0], "preset_names":["Preset 1","Preset 2"], "preset_visible":[True,True],
        "free_d":{"enabled":False,"weight_per_100m_kg":4.8,"sag_tension_kgf":1200.0,"height_points":[
            {"y_m":0,"z_m":6,"z_offset_m":0},{"y_m":25,"z_m":0,"z_offset_m":0},{"y_m":50,"z_m":8,"z_offset_m":0},{"y_m":75,"z_m":0,"z_offset_m":0},{"y_m":100,"z_m":12,"z_offset_m":0}]}}
    migrated, changed = b._migrate_config_dict(legacy)
    assert changed and migrated["ctrl_ip"] == "172.20.1.101" and migrated["w1p_ip"] == "172.20.1.102"
    modes = b._normalise_drive_modes(migrated["drive_modes"])
    assert modes[1]["name"] == "Mode B" and modes[1]["goto_speed_mps"] == 10.0
    assert modes[1]["accel_mps2"] == 10.0 and modes[1]["crossover_mps2"] == 20.0 and modes[1]["stop_decel_mps2"] == 15.0
    assert migrated["ctrl_aux_assignments"][:4] == ["Limit Calibration","Acceleration Mode","Battery Change Mode","Drive Mode"]
    assert migrated["preset_positions"][:2] == [12.5,25.0]
    assert migrated["free_d"]["cable_weight_kg100m"] == 4.8 and migrated["free_d"]["cable_tension_kg"] == 1200.0
    assert migrated["geometry"][2]["x"] == 50.0 and migrated["geometry"][2]["y"] == 8.0
    assert migrated["config_schema_version"] == 3 and migrated["not_calibrated_mode"] is True
    assert migrated["position_reference_persistent"] is False and migrated["reverse_joystick"] is False
    # Legacy captured electrical values are sign-migrated once to preserve their
    # physical Left/Centre/Right meaning under the corrected CTRL transport.
    jc = migrated["joystick_calibration"]
    assert abs(jc["left"] - 0.9) < 1e-9 and abs(jc["centre"] + 0.02) < 1e-9 and abs(jc["right"] + 0.95) < 1e-9

    # Once Near is staged, the calibration wizard uses that capture as its
    # temporary 0.00 m origin without mutating the existing live calibration.
    b._last_raw_pos = None
    b.state.pos_m = 9.51
    b.openLimitCalibration(); b.calibrationNext()
    assert abs(b.limitCalibrationPosition) < 1e-9
    assert b.limitCalibrationCaptures["current"] == "0.00 m"
    assert "cal_pos=0.00" in b._build_controller_display_packet()
    b.state.pos_m = 14.51
    assert abs(b.limitCalibrationPosition - 5.0) < 1e-9
    assert b.limitCalibrationCaptures["current"] == "5.00 m"
    assert "cal_pos=5.00" in b._build_controller_display_packet()
    b.cancelCalibration()

    # Hardware mode prefers raw encoder travel from the staged Near point, so
    # an old logical position origin cannot leak into the touchscreen wizard.
    b.position_source = "Encoder"
    b.winch_units_per_m = 1000.0
    b._last_raw_pos = 200000
    b.state.pos_m = 9.51
    b.openLimitCalibration(); b.calibrationNext()
    b._last_raw_pos = 205000
    b.state.pos_m = 123.45
    assert abs(b.limitCalibrationPosition - 5.0) < 1e-9
    assert "cal_pos=5.00" in b._build_controller_display_packet()
    b.cancelCalibration()

    # Limit calibration establishes Near->Far as the positive system axis even
    # when physical rope/winch threading initially makes the Far move negative.
    # Near/Far are staged transactionally; Winch Invert and live limits change
    # only at the final Ref commit.
    b._not_calibrated = True
    b.reverse_motor = False
    old_far = float(b.state.far_limit.position_m)
    b._last_raw_pos = None
    b.state.pos_m = 0.0
    b.openLimitCalibration(); b.calibrationNext()  # stage Near
    b.state.pos_m = -80.0; b.calibrationNext()     # stage Far
    assert not b.reverse_motor and abs(float(b.state.far_limit.position_m) - old_far) < 1e-9
    assert b.calibration_step == 2 and b._not_calibrated
    assert b.limitCalibrationCaptures["far"] == "80.00 m"
    b.state.pos_m = -40.0; b.calibrationNext()     # Ref & Done
    assert b.reverse_motor, "negative Near->Far travel did not auto-correct Winch Invert at commit"
    assert abs(float(b.state.far_limit.position_m) - 80.0) < 1e-9
    assert abs(float(b.state.ref_point.position_m) - 40.0) < 1e-9
    assert not b.calibration_open and not b._not_calibrated

    # Goto stops before reversing against forward momentum after crossing target.
    b.current_speed_mps = 0.5
    b._goto_approach_dir = 1.0
    vel, reached = b._goto_velocity(-0.05)
    assert not reached and abs(vel) < 1e-9
    b.current_speed_mps = 0.01
    vel, reached = b._goto_velocity(-0.05)
    assert not reached and -0.12 <= vel < 0.0

    # Setup/System edit controls are real backend writes, not display-only fields.
    b.setNetwork("CTRL", "172.20.1.111")
    b.setNetwork("W1P", "172.20.1.112")
    b.setDirection("CTRL", True)
    b.setDirection("W1P", True)
    b.setUnitsPerM(22000.5)
    b.setAccelerationMode("Power")
    b.setDriveMode(1)
    assert b.ctrlIp == "172.20.1.111" and b.w1pIp == "172.20.1.112"
    assert b.ctrlInverted and b.w1pInverted
    assert abs(b.unitsPerM - 22000.5) < 1e-9
    assert b.accelerationMode == "Power" and b.activeDriveMode == 1

    # Setup uses a stable QML mirror, but every accepted edit auto-saves and
    # becomes live immediately. Re-entering the page must simply mirror the
    # current saved state; no Apply/Reset interaction is required.
    b.beginSetupEdit()
    b.setSetupNetwork("CTRL", "172.20.1.210")
    b.setSetupJoystickDeadband(3.5)
    b.setSetupDriveModeValue(0, "max_speed_mps", 18.0)
    b.setSetupDriveModeValue(0, "goto_speed_mps", 7.0)
    b.renameSetupDriveMode(0, "Shared Mode")
    b.setSetupAuxAssignment("CTRL", 0, "Preset 1 Save")
    b.setSetupAuxAssignment("W1P", 4, "Preset 10 Save")
    assert b.ctrlIp == "172.20.1.210"
    assert abs(float(b.joystickDeadband) - 3.5) < 1e-9
    assert b.driveMode1Name == "Shared Mode" == b.driveModes[0]["name"]
    assert abs(float(b.driveModes[0]["max_speed_mps"]) - 18.0) < 1e-9
    assert b.ctrlAuxAssignments[0] == "Preset 1 Save"
    assert b.w1pAuxAssignments[4] == "Preset 10 Save"
    assert b.setupDraft["ctrl_ip"] == b.ctrlIp
    assert b.setupDraft["drive_modes"][0]["name"] == b.driveMode1Name
    saved_setup = json.loads(b._config_path.read_text())
    assert saved_setup["ctrl_ip"] == "172.20.1.210"
    assert saved_setup["drive_modes"][0]["name"] == "Shared Mode"
    assert abs(float(saved_setup["joystick_deadband_pct"]) - 3.5) < 1e-9
    b.beginSetupEdit()
    assert b.setupDraft["drive_modes"][0]["name"] == "Shared Mode"

    # Run-page name edits also save immediately; Setup mirror must refresh to the
    # latest live value rather than resurrecting a stale pre-edit snapshot.
    b.renameDriveMode(0, "Run Saved Mode")
    b.beginSetupEdit()
    assert b.setupDraft["drive_modes"][0]["name"] == "Run Saved Mode"

    # Virtual is an SRVR-local simulation source. It still inhibits any physical
    # W1P velocity output, but the simulation itself must remain usable with no
    # W1P/Leadshine connected. CTRL/SRVR safety remains authoritative.
    assert b.positionSource == "Encoder"
    b.beginSetupEdit()
    b.setSetupPositionSource("Virtual")
    assert b.positionSource == "Virtual" and b.setupDraft["position_source"] == "Virtual"
    assert b._safety_servo_inhibited
    healthy_ctrl_status()
    b._invalidate_w1p_status(); b.w1p.last_seen = 0.0; b._ctrl_flags = 0
    b.reverse_joystick = False
    b._not_calibrated = False
    b.calibration_open = False; b.calibration_type = ""
    b.battery_change_mode = False
    b.goto_target_m = None
    b.state.near_limit.position_m = 0.0; b.state.far_limit.position_m = 100.0
    b._ctrl_axis = 0.5; b.state.pos_m = 50.0
    b._safety_active_last = False; b._joystick_neutral_required = False
    b._motion_tick()
    assert not b.state.estop_active, "Virtual simulation incorrectly required W1P hardware"
    assert b.requested_speed_mps > 0.0 and b.current_speed_mps > 0.0
    assert abs(b.last_winch_output) < 1e-9 and abs(b.last_sent_vel) < 1e-9
    # A connected W1P must still be ignored as a position source while Virtual is
    # active and remains physically inhibited by the Virtual output path.
    healthy_w1p_status()
    b._not_calibrated = False; b._safety_active_last = False; b._joystick_neutral_required = False
    b._motion_tick()
    assert not b.state.estop_active and b.requested_speed_mps > 0.0 and b.current_speed_mps > 0.0
    assert abs(b.last_winch_output) < 1e-9 and abs(b.last_sent_vel) < 1e-9
    old_pos = float(b.state.pos_m)
    b._virtual_last_tick = time.monotonic() - 0.10
    b._virtual_motion_step()
    assert float(b.state.pos_m) > old_pos, "Virtual position did not integrate simulated speed"
    virtual_pos = float(b.state.pos_m); virtual_speed = float(b.current_speed_mps)
    healthy_w1p_status(pos=12.345, vel=-4.5)
    assert abs(float(b.state.pos_m) - virtual_pos) < 1e-9 and abs(float(b.current_speed_mps) - virtual_speed) < 1e-9

    # Limit calibration must be genuinely usable in Virtual mode: the simulated
    # position moves while the wizard is open and the live/captured readouts track
    # Near/Far/Ref without any W1P connection/encoder feedback.
    b._not_calibrated = True; b.state.pos_m = 0.0; b._virtual_velocity_mps = 0.0
    b.openLimitCalibration()
    assert b.limitCalibrationCaptures["current"] == "0.00 m"
    b.calibrationNext()  # Near -> canonical 0.00 m
    assert b.limitCalibrationCaptures["near"] == "0.00 m"
    b._virtual_velocity_mps = 2.0; b._virtual_last_tick = time.monotonic() - 0.20
    b._virtual_motion_step()
    assert float(b.state.pos_m) > 0.30 and b.limitCalibrationCaptures["current"] != "0.00 m"
    b.state.pos_m = 4.60; b.calibrationNext()  # Far
    assert b.limitCalibrationCaptures["far"] == "4.60 m"
    b.state.pos_m = 2.10; b.calibrationNext()  # Ref & Done
    assert b.limitCalibrationCaptures["ref"] == "2.10 m" and not b._not_calibrated
    assert b.calibration_step == 2 and not b.calibration_open
    saved_ref = float(b.state.ref_point.position_m)
    b.state.pos_m = 3.25
    b.calibrationNext()  # Late/duplicate confirm after close must be ignored.
    assert b.calibration_step == 2 and not b.calibration_open
    assert abs(float(b.state.ref_point.position_m) - saved_ref) < 1e-9

    # Leaving Virtual is deliberately fail-safe: no physical motion is accepted
    # until the normal neutral/re-arm sequence has completed.
    b.beginSetupEdit(); b.setSetupPositionSource("Encoder")
    assert b.positionSource == "Encoder" and b._joystick_neutral_required and b._safety_servo_inhibited
    healthy_ctrl_status(); healthy_w1p_status(); b._ctrl_flags = 0

    # Operator joystick readout snaps harmless centre ADC noise to exactly 0.0%
    # without changing the calibrated/raw motion axis.
    b.joystick_cal_left=-1.0; b.joystick_cal_centre=0.0; b.joystick_cal_right=1.0
    b._joystick_centre_trim_raw=0.0; b._ctrl_axis=0.002
    assert b.joystickPercentage == 0.0 and b.setupJoystickPercentage == 0.0

    # Joystick Calibration is a real three-step Left/Centre/Right wizard. Moving
    # the stick while it is open must never generate motion, and the captured
    # values must produce a centred, full-scale corrected axis.
    b._not_calibrated = False
    healthy_ctrl_status(); healthy_w1p_status(); b._ctrl_flags = 0
    b.state.near_limit.position_m = 0.0; b.state.far_limit.position_m = 100.0; b.state.pos_m = 50.0
    b._ctrl_axis = 0.75
    b.last_sent_vel = 1.0; b.requested_speed_mps = 1.0
    # If invoked after a service calibration, opening joystick calibration must
    # close that calibration and return W1P service mode to its normal state.
    b.calibration_open = True; b.calibration_type = "Limit"; b._last_service_mode_sent = 1
    b.openJoystickCalibration()
    assert not b.calibration_open and b._last_service_mode_sent == 0
    assert b.joystickCalibrationOpen and b.joystickCalibrationStep == 0
    b._motion_tick()
    assert abs(b.requested_speed_mps) < 1e-9, "joystick calibration allowed winch motion"
    b._ctrl_axis = -0.82; b.joystickCalibrationNext()
    assert b.joystickCalibrationStep == 1
    b._ctrl_axis = 0.08; b.joystickCalibrationNext()
    assert b.joystickCalibrationStep == 2
    # Reject an endpoint too close to Centre, then accept a proper Right point.
    b._ctrl_axis = 0.10; b.joystickCalibrationNext()
    assert b.joystickCalibrationOpen and b.joystickCalibrationError
    b._ctrl_axis = 0.91; b.joystickCalibrationNext()
    assert not b.joystickCalibrationOpen and not b.joystickCalibrationError
    # The final wizard capture is the save/activation point. The active mapping,
    # Setup mirror and persisted config must all change together.
    assert abs(b.joystick_cal_left + 0.82) < 1e-9
    assert abs(b.joystick_cal_centre - 0.08) < 1e-9
    assert abs(b.joystick_cal_right - 0.91) < 1e-9
    assert b.setupDraft["joystick_calibration"] == {"left":-0.82, "centre":0.08, "right":0.91}
    assert abs(b._calibrated_joystick(-0.82) + 1.0) < 1e-9
    assert abs(b._calibrated_joystick(0.08)) < 1e-9
    assert abs(b._calibrated_joystick(0.91) - 1.0) < 1e-9
    b._ctrl_axis = -0.82; assert abs(b.joystickPercentage + 100.0) < 1e-9
    b._ctrl_axis = 0.08; assert abs(b.joystickPercentage) < 1e-9
    b._ctrl_axis = 0.91; assert abs(b.joystickPercentage - 100.0) < 1e-9
    saved = json.loads(b._config_path.read_text())["joystick_calibration"]
    assert abs(float(saved["left"]) + 0.82) < 1e-9
    assert abs(float(saved["centre"]) - 0.08) < 1e-9
    assert abs(float(saved["right"]) - 0.91) < 1e-9

    # Completing at full Right must not turn into an immediate live motion command.
    assert b._joystick_neutral_required
    b._ctrl_axis = 0.91; b.last_sent_vel = 1.0; b.requested_speed_mps = 1.0
    b._motion_tick()
    assert abs(b.requested_speed_mps) < 1e-9 and b._joystick_neutral_required
    b._ctrl_axis = 0.08; b._motion_tick()
    assert abs(b.requested_speed_mps) < 1e-9 and not b._joystick_neutral_required

    # Cancel while displaced has the same neutral-return interlock and does not
    # alter the last accepted calibration values.
    before_cancel = (b.joystick_cal_left, b.joystick_cal_centre, b.joystick_cal_right)
    b.openJoystickCalibration(); b._ctrl_axis = -0.70; b.joystickCalibrationNext(); b.cancelJoystickCalibration()
    assert (b.joystick_cal_left, b.joystick_cal_centre, b.joystick_cal_right) == before_cancel
    assert b._joystick_neutral_required
    b._ctrl_axis = b.joystick_cal_centre; b._motion_tick()
    assert not b._joystick_neutral_required and abs(b.requested_speed_mps) < 1e-9
    # A user-configured 0% operating deadband must not make the release interlock
    # impossible to clear at Centre.
    old_deadband = b.joystick_deadband_pct
    b.joystick_deadband_pct = 0.0; b._joystick_neutral_required = True
    b._ctrl_axis = b.joystick_cal_centre; b._motion_tick()
    assert not b._joystick_neutral_required and abs(b.requested_speed_mps) < 1e-9
    b.joystick_deadband_pct = old_deadband

    # AUX calibration assignments are wizard Confirm controls. The first confirmed
    # press opens the chosen wizard; subsequent confirmed presses advance it rather
    # than reopening step 1. Joystick Calibration is available through the same path.
    b.ctrl_aux_assignments[0] = "Limit Calibration"
    b.calibration_open = False; b.joystick_calibration_open = False
    b._handle_aux_action(0)
    assert b.calibration_open and b.calibration_type == "Limit" and b.calibration_step == 0
    b._last_raw_pos = 100; b._handle_aux_action(0)
    assert b.calibration_open and b.calibration_type == "Limit" and b.calibration_step == 1
    b.cancelCalibration()

    b.ctrl_aux_assignments[0] = "Winch Calibration"
    b._handle_aux_action(0)
    assert b.calibration_open and b.calibration_type == "Winch" and b.calibration_step == 0
    b._last_raw_pos = 100; b._handle_aux_action(0)
    assert b.calibration_open and b.calibration_type == "Winch" and b.calibration_step == 1
    b.cancelCalibration()

    b.ctrl_aux_assignments[0] = "Joystick Calibration"
    b._handle_aux_action(0)
    assert b.joystickCalibrationOpen and b.joystickCalibrationStep == 0
    b._ctrl_axis = -0.75; b._handle_aux_action(0)
    assert b.joystickCalibrationOpen and b.joystickCalibrationStep == 1
    b.cancelJoystickCalibration()

    # Automatic centre-drift compensation is deliberately small and runtime-only.
    # Simulate a stable +2% neutral shift after a safe stationary dwell and prove
    # that the effective centre moves slowly without rewriting the saved centre.
    b.joystick_cal_left, b.joystick_cal_centre, b.joystick_cal_right = -0.80, 0.0, 0.80
    b._reset_joystick_centre_drift()
    healthy_ctrl_status(); healthy_w1p_status(); b._ctrl_flags = 0
    b.state.estop_active = False; b.goto_target_m = None; b.calibration_open = False
    b.battery_change_mode = False; b.joystick_calibration_open = False
    b._joystick_neutral_required = False; b.requested_speed_mps = 0.0; b.current_speed_mps = 0.0
    drift_now = time.monotonic()
    b._joystick_centre_idle_since = drift_now - 6.0
    b._joystick_centre_last_update = drift_now - 0.25
    for i in range(20):
        b._joystick_centre_samples.append((drift_now - 1.9 + i*0.095, 0.016))
    saved_centre = b.joystick_cal_centre
    b._ctrl_axis = 0.016
    b._update_joystick_centre_drift()
    assert 0.0 < b._joystick_centre_trim_raw <= 0.024 + 1e-12
    assert b.joystick_cal_centre == saved_centre
    assert b._effective_joystick_centre() > saved_centre
    b._reset_joystick_centre_drift()
    assert abs(b._joystick_centre_trim_raw) < 1e-12

    # Electrical reversal is also valid: physical Left must still map to -1.
    b.joystick_cal_left, b.joystick_cal_centre, b.joystick_cal_right = 0.80, 0.10, -0.70
    assert abs(b._calibrated_joystick(0.80) + 1.0) < 1e-9
    assert abs(b._calibrated_joystick(0.10)) < 1e-9
    assert abs(b._calibrated_joystick(-0.70) - 1.0) < 1e-9
    # Restore identity calibration so legacy motion assertions remain unchanged.
    b.joystick_cal_left, b.joystick_cal_centre, b.joystick_cal_right = -1.0, 0.0, 1.0
    b._save_config(); b._saved_setup_snapshot = b._setup_snapshot()

    # The deadband remains the proven 5% by default, but is now the Setup value.
    b._not_calibrated = False
    healthy_ctrl_status(); healthy_w1p_status(); b._ctrl_flags = 0
    b.state.near_limit.position_m = 0.0; b.state.far_limit.position_m = 100.0; b.state.pos_m = 50.0
    b._ctrl_axis = 0.03
    b.goto_target_m = None
    b.last_sent_vel = 0.5
    b.requested_speed_mps = 0.5
    b._motion_tick()
    assert abs(b.requested_speed_mps) < 1e-9, "configured joystick deadband not applied"

    # Locked Log page filters operate over a parallel structured model while the
    # original plain text log remains available for Save Log.
    b._log("[W1P] RS485 disconnected warning")
    b._log("[Free-D] packet received")
    net = b.filteredLogEntries("Network", "Warning", "rs485")
    freed = b.filteredLogEntries("Free-D", "All", "packet")
    assert net and net[-1]["source"] == "W1P"
    assert freed and freed[-1]["source"] == "FREE-D"
    assert "RS485 disconnected warning" in b.logText
    import errno
    before = b.logCount
    for _ in range(100):
        b.w1p._report_retry_error("TX", OSError(errno.EHOSTUNREACH, "Host is Down"))
    assert b.logCount == before
    for _ in range(10):
        b.w1p._report_retry_error("TX", OSError(errno.EACCES, "Permission denied"))
    assert b.logCount == before + 1 and "Permission denied" in b.logText
    for role in ("CTRL", "W1P"):
        for pct in (0, 9, 11, 19, 20, 25, 30, 45, 50, 50):
            b._set_fw_progress(role.lower(), True, "Downloading", pct)
        b._set_fw_progress(role.lower(), False, "Failed", 100)
        assert b._fw_progress[role.lower()]["phase"] == "Failed"
        progress = b.filteredLogEntries("Firmware", "All", role)
        assert [row["message"] for row in progress if row["source"] == role][-7:] == [
            "Downloading (0%)", "Downloading (10%)", "Downloading (20%)", "Downloading (30%)",
            "Downloading (40%)", "Downloading (50%)", "Failed (100%)",
        ]
    for pct in (0, 9, 11, 13, 20, 24):
        b._handle_ctrl_hmi_status(f"HMI_STATUS|fw_state=transferring|fw_pct={pct}")
    progress = b.filteredLogEntries("Firmware", "All", "CTRL-TS")
    assert [row["message"] for row in progress][-3:] == ["Updating (0%)", "Updating (10%)", "Updating (20%)"]
    assert b.ctrlTsFirmwareProgress == 24
    healthy_ctrl_status()

    # Exercise the accepted device packets, including an E-stop pulse between
    # two Qt ticks. Other interlocks and malformed packets are independent.
    stops = HVP2PBackend(smoke_test=True)
    try:
        peer = (stops.ctrl_ip, SERVER_BIND_PORT)
        packets = []
        for flags in (FLAG_CTRL_HMI_FAULT, FLAG_ESTOP_PRESSED, FLAG_ESTOP_PRESSED, 0):
            packet = struct.pack("!BHf", 0xA7, flags, 0.0) + b"\x00\x00\x00"
            packets.append((packet, peer))
        with patch("backend.socket.socket") as factory:
            factory.return_value.recvfrom.side_effect = [
                (packets[1][0], ("192.0.2.1", SERVER_BIND_PORT)), *packets, OSError("end of input"),
            ]
            stops._controller_worker()
        status = (
            "STATUS FW_MATCH=0 ESTOP={estop} ESTOP_SRC={source} VEL_WD={watchdog} SERVICE_LOCK=0 "
            "WRITE_EN=0 SW_SRVON_INHIBIT=1 BRAKE_OUT=0 BRAKE_DO0=0 RS_STAT=CONNECTED LEAD_CFG=OK "
            "MODBUS=1 READY=1 POS_READ=1 IO_READ=1 DO2_CFG=1 DO3_CFG=1 DO4_CFG=1 DO5_CFG=1 SRDY=1"
        )
        for estop, source, watchdog in ((0, "NONE", 1), (1, "W1P", 0), (1, "W1P", 0), ("x", "NONE", 0)):
            stops._w1p_rx.put_nowait(status.format(estop=estop, source=source, watchdog=watchdog))
        stops._tick()
        assert stops.w1pEStopActive
        stops._w1p_rx.put_nowait(status.format(estop=0, source="NONE", watchdog=0))
        stops._tick()
        stops.toggleSrvrEStop()
        stops.toggleSrvrEStop()
        events = stops.filteredLogEntries("Safety", "All", "E-Stop")
        expected = [
            ("CTRL-ES", "FAULT"), ("CTRL-ES", "INFO"), ("W1P-ES", "FAULT"),
            ("W1P-ES", "INFO"), ("SRVR", "FAULT"), ("SRVR", "INFO"),
        ]
        assert [(row["source"], row["level"]) for row in events] == expected, events
        assert len(stops.filteredLogEntries("Live", "Fault", "E-Stop")) == 3
        assert "[CTRL-ES] E-Stop active" in stops.logText and "[W1P-ES] E-Stop clear" in stops.logText
        assert "joystick neutral required" in events[-1]["message"]
    finally:
        stops.shutdown()

    # The motion path must consume an accepted press even if release arrived
    # before the tick. Cover manual input, a preset already in motion and the
    # independence of the Virtual position source from physical W1P.
    for source, position_source in (("CTRL", "Encoder"), ("W1P", "Encoder"),
                                    ("CTRL", "Virtual"), ("W1P", "Virtual")):
        stops = HVP2PBackend(version=b.version, smoke_test=True)
        try:
            healthy_ctrl_status(backend=stops)
            status = (
                f"STATUS POS_M=20 VEL_MPS=0 FW={stops._current_firmware_version()} FW_MATCH=1 FW_AUTH=matched "
                "ESTOP={estop} ESTOP_SRC={source} VEL_WD=0 SERVICE_LOCK=0 "
                "WRITE_EN=1 SW_SRVON_INHIBIT=0 BRAKE_OUT=0 BRAKE_DO0=0 RS_STAT=CONNECTED LEAD_CFG=OK "
                "MODBUS=1 READY=1 POS_READ=1 IO_READ=1 DO2_CFG=1 DO3_CFG=1 DO4_CFG=1 DO5_CFG=1 SRDY=1"
            )
            stops.w1p.last_seen = time.monotonic()
            stops._parse_w1p(status.format(estop=0, source="NONE"))
            stops.position_source = position_source
            stops._not_calibrated = False
            stops.state.pos_m = 20.0
            stops.state.near_limit.position_m = 0.0
            stops.state.far_limit.position_m = 100.0
            stops._ctrl_axis = 0.0
            stops._motion_tick()  # Confirm neutral after a saved change of peer.
            if source == "CTRL":
                stops._ctrl_axis = 0.35
            else:
                stops.setPresetPosition(0, 70.0)
                stops.recallPreset(0)
            stops._motion_tick()
            assert stops.requested_speed_mps > 0.0 and not stops.state.estop_active

            if source == "CTRL":
                peer = (stops.ctrl_ip, SERVER_BIND_PORT)
                packets = [struct.pack("!BHf3x", 0xA7, flags, 0.35) for flags in (FLAG_ESTOP_PRESSED, 0)]
                with patch("backend.socket.socket") as factory:
                    factory.return_value.recvfrom.side_effect = [
                        (packets[0], peer), (packets[1], peer), OSError("end of input"),
                    ]
                    stops._controller_worker()
            else:
                stops._w1p_rx.put_nowait(status.format(estop=1, source="W1P"))
                stops._w1p_rx.put_nowait(status.format(estop=0, source="NONE"))

            with patch.object(stops, "_send_safety_stop_limited", wraps=stops._send_safety_stop_limited) as halt:
                stops._tick()
                if source == "W1P" and position_source == "Virtual":
                    halt.assert_not_called()
                    assert stops.requested_speed_mps > 0.0 and stops.goto_target_m is not None
                    continue
                halt.assert_called_once_with(force=True)
            assert stops.goto_target_m is None
            assert stops.requested_speed_mps == 0.0 and stops._joystick_neutral_required
            assert stops._safety_servo_inhibited and not stops.state.estop_active
            stops._ctrl_axis = -0.35
            stops._motion_tick()
            assert stops.requested_speed_mps == 0.0 and stops._joystick_neutral_required
            stops._ctrl_axis = 0.0
            stops._motion_tick()
            assert stops.requested_speed_mps == 0.0 and not stops._joystick_neutral_required
            if position_source == "Encoder":
                assert not stops._safety_servo_inhibited
            stops._ctrl_axis = -0.35
            stops._motion_tick()
            assert stops.requested_speed_mps < 0.0
        finally:
            stops.shutdown()

    old_vis = bool(b.preset_visible[0])
    b.togglePresetVisible(0)
    assert bool(b.preset_visible[0]) is (not old_vis)
    b.togglePresetVisible(0)
    b.state.pos_m = 5.0
    b.saveLimit("Near")
    assert abs(float(b.state.near_limit.position_m) - 5.0) < 1e-9
    b.state.pos_m = 105.0
    b.saveLimit("Far")
    assert abs(float(b.state.far_limit.position_m) - 105.0) < 1e-9
    b.state.pos_m = 55.0
    b.saveLimit("Ref")
    assert abs(float(b.state.ref_point.position_m) - 55.0) < 1e-9
    b.recallLimit("Ref")
    assert b.goto_target_m is not None

    # Ramping mode changes must convert the existing physical ramp instead of
    # reinterpreting the numeric value. 20 m on a 100 m span == 20%.
    b.state.near_limit.position_m = 0.0
    b.state.far_limit.position_m = 100.0
    b.setRamping("Near", "Distance", 20.0)
    assert abs(b.state.near_limit.ramp_distance_m - 20.0) < 1e-9
    b.changeRampingMode("Near", "Percentage")
    assert b.state.near_limit.ramp_mode == "Percentage"
    assert abs(b.nearRampValue - 20.0) < 1e-9
    b.setRamping("Near", "Percentage", 35.0)
    assert abs(b.state.near_limit.ramp_distance_m - 35.0) < 1e-9
    b.changeRampingMode("Near", "Distance")
    assert b.state.near_limit.ramp_mode == "Distance"
    assert abs(b.nearRampValue - 35.0) < 1e-9

    # Free-D uses the same auto-save model. Unit conversion, values, network
    # fields and highline mode become live and persistent at each commit.
    b.skate_weight_kg = 25.0
    b._save_config(); b.beginFreeDEdit()
    b.setWeightUnit("Skate", "lbs")
    assert abs(float(b.freeDDraft["skate_weight_value"]) - 55.1155655) < 1e-4
    b.setWeightValue("Skate", 44.0924524)
    assert abs(b.skate_weight_kg - 20.0) < 1e-4
    assert abs(float(b.freeDDraft["skate_weight_kg"]) - 20.0) < 1e-4
    b.setWeightUnit("Skate", "kg")
    assert abs(float(b.freeDDraft["skate_weight_value"]) - 20.0) < 1e-4

    b.setFreeDEnabled("Input", True)
    b.setFreeDEnabled("Output", True)
    b.setFreeDNetwork("Input", "IP", "0.0.0.0")
    b.setFreeDNetwork("Input", "Port", "5001")
    b.setHighlineMode("Dual Highline")
    b.setWeightUnit("Cable", "lbs/100m")
    b.setWeightValue("Cable", b._kg_to_lb(4.5))
    b.setWeightUnit("Cable", "kg/100m")
    b.setWeightUnit("Tension", "lbs")
    b.setWeightValue("Tension", b._kg_to_lb(100.0))
    b.setWeightUnit("Tension", "kg")
    assert b.freeDInputPort == 5001 and b.highlineMode == "Dual Highline"
    assert abs(float(b.freeDDraft["cable_weight_value"]) - 4.5) < 1e-4
    assert abs(float(b.freeDDraft["cable_tension_value"]) - 100.0) < 1e-4
    b.beginFreeDEdit()
    assert b.freeDDraft["input_port"] == 5001 and b.freeDDraft["highline_mode"] == "Dual Highline"
    saved_fd = json.loads(b._config_path.read_text())["free_d"]
    assert saved_fd["input_port"] == 5001 and saved_fd["highline_mode"] == "Dual Highline"

    # The operator banner rolls all lower-level faults up to CTRL/W1P names.
    # Connection loss to both must read exactly CTRL & W1P (no RS485/ADS text).
    # Start with expired position feedback, as on a slow runner. A healthy
    # status must supply its own plausible sample before testing a CTRL loss.
    held_position = b.state.pos_m
    assert held_position is not None and held_position != 0.0
    b._winch_last_pos_accept_t = b._drive_sample_at = time.monotonic() - WINCH_STATUS_TIMEOUT_S - 0.25
    assert not b._drive_sample_fresh()
    healthy_ctrl_status(); healthy_w1p_status()
    assert b._drive_sample_fresh() and b.state.pos_m == held_position
    b._srvr_estop = False
    b._ctrl_estop = False
    b._w1p_estop = False
    b._ctrl_flags = 0
    b.state.estop_active = True

    # CTRL-only loss with W1P explicitly healthy.
    b._ctrl_rx_times.clear()
    assert b.bannerText == "E-Stop | CTRL", b.bannerText

    # W1P-only loss with CTRL explicitly healthy.
    healthy_ctrl_status()
    b.w1p.last_seen = 0.0
    assert b.bannerText == "E-Stop | W1P", b.bannerText

    # Both links lost.
    b._ctrl_rx_times.clear()
    assert b.bannerText == "E-Stop | CTRL & W1P", b.bannerText
    # When safety is healthy, startup/reference state is yellow and only a
    # known-position Slip/Limit Calibration may promote the system to green Ready.
    healthy_ctrl_status(); healthy_w1p_status(); b._ctrl_flags = 0
    b.state.estop_active = False; b._not_calibrated = True
    assert b.systemStatusLevel == 1 and not b.systemReady and b.bannerText == "System | Uncalibrated"
    b._not_calibrated = False
    # The new normal-motion status states are position/velocity dependent. Create
    # a clean stationary mid-span fixture before asserting canonical Active so
    # earlier ramp/recall tests cannot leak state into this assertion.
    b.state.near_limit.position_m = 0.0
    b.state.far_limit.position_m = 100.0
    b.state.pos_m = 50.0
    b.current_speed_mps = 0.0
    b.last_sent_vel = 0.0
    assert b.systemStatusLevel == 0 and b.systemReady and b.bannerText == "System | Active"

    # Normal-operation endpoint/ramp presentation is canonical in backend so
    # SRVR and CTRL-TS receive the same yellow status without changing control.
    b.state.near_limit.position_m = 0.0
    b.state.far_limit.position_m = 100.0
    b.state.near_limit.ramp_mode = "Distance"; b.state.near_limit.ramp_distance_m = 10.0
    b.state.far_limit.ramp_mode = "Distance"; b.state.far_limit.ramp_distance_m = 10.0
    b.current_speed_mps = 0.0; b.last_sent_vel = 0.0
    b.state.pos_m = 0.75
    assert b.bannerText == "System | Near Limit" and b.systemStatusLevel == 1
    b.state.pos_m = 99.25
    assert b.bannerText == "System | Far Limit" and b.systemStatusLevel == 1
    b.state.pos_m = 5.0; b.current_speed_mps = -1.0; b.last_sent_vel = -1.0
    assert b.bannerText == "System | Ramping" and b.systemStatusLevel == 1
    b.current_speed_mps = 0.0; b.last_sent_vel = 0.0
    assert b.bannerText == "System | Ramping" and b.systemStatusLevel == 1
    b.state.pos_m = 95.0; b.current_speed_mps = 1.0; b.last_sent_vel = 1.0
    assert b.bannerText == "System | Ramping" and b.systemStatusLevel == 1
    b.current_speed_mps = 0.0; b.last_sent_vel = 0.0
    assert b.bannerText == "System | Ramping" and b.systemStatusLevel == 1
    b.state.pos_m = 50.0; b.current_speed_mps = 0.0; b.last_sent_vel = 0.0
    assert b.bannerText == "System | Active" and b.systemStatusLevel == 0
    # Safety/service states retain priority over the new normal-motion states.
    b.battery_change_mode = True; b.state.pos_m = 0.5
    assert b.bannerText == "System | Battery Change Mode" and b.systemStatusLevel == 1
    b.battery_change_mode = False

    # Restore healthy authoritative links for the remaining tests.
    healthy_ctrl_status(); healthy_w1p_status()

    # Skate/camera-package weight and Single/Dual Highline must materially
    # affect the Free-D sag calculation; these fields must not be decorative.
    b.state.near_limit.position_m = 0.0
    b.state.far_limit.position_m = 100.0
    b.state.pos_m = 50.0
    # Geometry points are deliberately inboard. Near/Far, not P1/P5, define
    # the physical cable supports and the complete Free-D X domain.
    b.geometry = [
        {"name":"P1","x":10.0,"y":0.0,"z":0.0},
        {"name":"P2","x":30.0,"y":0.0,"z":None},
        {"name":"P3","x":50.0,"y":0.0,"z":None},
        {"name":"P4","x":70.0,"y":0.0,"z":None},
        {"name":"P5","x":90.0,"y":0.0,"z":0.0},
    ]
    span_profile = b._cable_profile(samples=101)
    assert abs(span_profile[0]["x"] - 0.0) < 1e-9
    assert abs(span_profile[-1]["x"] - 100.0) < 1e-9
    before_span_change = b.freeDPreviewCableProfile
    b.state.far_limit.position_m = 125.0
    assert b.freeDPreviewCableProfile[-1]["x"] == 125.0
    b.state.far_limit.position_m = 100.0
    assert b.freeDPreviewCableProfile == before_span_change
    b.cable_weight_kg100m = 0.0
    b.cable_tension_kg = 100.0
    b.skate_weight_kg = 20.0
    b.highline_mode = "Single Highline"
    single_y = b._xyz()[1]
    b.highline_mode = "Dual Highline"
    dual_y = b._xyz()[1]
    assert single_y < dual_y < 0.0, (single_y, dual_y)
    assert abs(single_y + 5.0) < 1e-6 and abs(dual_y + 2.5) < 1e-6

    # The loaded-path profile is independent of the current parked position.
    # This is important for offline Free-D configuration: changing Single/Dual
    # must visibly alter the whole-run sag preview even if the skate is at Near.
    b.state.pos_m = 0.0
    b.cable_weight_kg100m = 0.0
    b.cable_tension_kg = 100.0
    b.skate_weight_kg = 20.0
    b.highline_mode = "Single Highline"
    single_profile_mid = b._cable_profile(samples=101, moving_skate_path=True)[50]["y"]
    b.highline_mode = "Dual Highline"
    dual_profile_mid = b._cable_profile(samples=101, moving_skate_path=True)[50]["y"]
    assert single_profile_mid < dual_profile_mid < 0.0, (single_profile_mid, dual_profile_mid)

    # The Free-D loaded-path preview uses the same sag equation as live XYZ.
    # Changing cable tension must immediately change the calculated sag.
    b.skate_weight_kg = 0.0
    b.cable_weight_kg100m = 4.5
    b.highline_mode = "Single Highline"
    b.cable_tension_kg = 100.0
    nominal_self_weight_mid = b._cable_profile(samples=101, moving_skate_path=True)[50]["y"]
    assert abs(nominal_self_weight_mid + 0.5625) < 1e-9, nominal_self_weight_mid
    b.cable_tension_kg = 50.0
    low_tension_profile = b._cable_profile(samples=101, moving_skate_path=True)
    low_mid = low_tension_profile[len(low_tension_profile)//2]["y"]
    b.cable_tension_kg = 200.0
    high_tension_profile = b._cable_profile(samples=101, moving_skate_path=True)
    high_mid = high_tension_profile[len(high_tension_profile)//2]["y"]
    assert low_mid < high_mid <= 0.0, (low_mid, high_mid)

    # Every Free-D sag input must materially participate in the same canonical
    # model used by the UI and Free-D Y output.
    # Keep P1/P5 inboard for every physical-sag assertion below.
    b.state.pos_m = 50.0
    b.skate_weight_kg = 20.0
    b.cable_weight_kg100m = 4.5
    b.cable_tension_kg = 100.0
    b.highline_mode = "Single Highline"
    base_y = b._xyz()[1]

    b.skate_weight_kg = 40.0
    heavier_skate_y = b._xyz()[1]
    assert heavier_skate_y < base_y, (heavier_skate_y, base_y)

    b.skate_weight_kg = 20.0
    b.cable_weight_kg100m = 9.0
    heavier_cable_y = b._xyz()[1]
    assert heavier_cable_y < base_y, (heavier_cable_y, base_y)

    b.cable_weight_kg100m = 4.5
    b.cable_tension_kg = 200.0
    higher_tension_y = b._xyz()[1]
    assert higher_tension_y > base_y, (higher_tension_y, base_y)

    b.cable_tension_kg = 100.0
    b.highline_mode = "Dual Highline"
    dual_loaded_y = b._xyz()[1]
    assert dual_loaded_y > base_y, (dual_loaded_y, base_y)

    # Free-D Y at the live skate must be exactly the canonical sag curve value
    # (before output offset/inversion), not a second independent calculation.
    b.highline_mode = "Single Highline"
    direct_y = b._cable_y_at(50.0, b.geometry, b.cable_weight_kg100m,
                             b.cable_tension_kg, b.skate_weight_kg,
                             b.highline_mode, 50.0)
    assert abs(b._xyz()[1] - direct_y) < 1e-9

    # Top-view Z is a complete Near-to-Far line defined by P1/P5. Because P1
    # and P5 are inboard here, Z must extrapolate through them to both supports.
    # P2/P4 are deliberately moved outside P1/P5 in X to prove sorting the Y
    # interpolation cannot steal the P1/P5 identity from the Z definition.
    b.geometry[1]["x"] = 5.0
    b.geometry[3]["x"] = 95.0
    b.geometry[0]["z"] = 1.0
    b.geometry[4]["z"] = 5.0
    z_profile = b._cable_profile(samples=17)
    assert len(z_profile) >= 17
    assert abs(z_profile[0]["z"] - 0.5) < 1e-9
    assert abs(z_profile[len(z_profile)//2]["z"] - 3.0) < 1e-9
    assert abs(z_profile[-1]["z"] - 5.5) < 1e-9
    b.geometry[0]["z"] = 0.0
    b.geometry[4]["z"] = 0.0
    # Restore requested nominal values, then verify every Free-D control
    # auto-saves as soon as its edit is committed.
    b.cable_weight_kg100m = 4.5
    b.cable_tension_kg = 100.0
    b.skate_weight_kg = 20.0
    b.highline_mode = "Dual Highline"
    b._save_config(); b.beginFreeDEdit()

    b.setFreeDNetwork("Output", "IP", "172.20.1.30")
    b.setFreeDNetwork("Output", "Port", "5002")
    b.setFreeDNetwork("Output", "FPS", "50")
    b.setFreeDOffset("Output", "X", 1.25)
    b.setFreeDInvert("Output", "Y", True)
    b.setFreeDOffset("Input", "Pan", -2.5)
    b.setFreeDInvert("Input", "Zoom", True)
    b.setGeometryPoint(1, "x", 26.0)
    b.setGeometryPoint(1, "y", 6.0)
    old_p2_z = b.freeDDraft["geometry"][1]["z"]
    b.setGeometryPoint(1, "z", 99.0)
    assert b.freeDDraft["geometry"][1]["z"] == old_p2_z is None, "P2 Z must remain disabled"

    # Sag inputs update both the live Free-D path and its mirror immediately.
    b.setWeightValue("Skate", 20.0)
    b.setWeightValue("Cable", 4.5)
    b.setWeightValue("Tension", 100.0)
    b.setHighlineMode("Single Highline")
    base = b.freeDPreviewCableProfile[len(b.freeDPreviewCableProfile)//2]["y"]
    b.setWeightValue("Skate", 40.0)
    assert b.freeDPreviewCableProfile[len(b.freeDPreviewCableProfile)//2]["y"] < base
    b.setWeightValue("Skate", 20.0)
    b.setWeightValue("Cable", 9.0)
    assert b.freeDPreviewCableProfile[len(b.freeDPreviewCableProfile)//2]["y"] < base
    b.setWeightValue("Cable", 4.5)
    b.setWeightValue("Tension", 200.0)
    assert b.freeDPreviewCableProfile[len(b.freeDPreviewCableProfile)//2]["y"] > base
    b.setWeightValue("Tension", 100.0)
    b.setHighlineMode("Dual Highline")
    assert b.freeDPreviewCableProfile[len(b.freeDPreviewCableProfile)//2]["y"] > base

    b.setLensType("i24")
    b.setLensScale("Manual")
    b.setLensCalibration("zoom_wide", -100.0)
    b.captureLens("zoom_tele", 1000.0)
    assert b.freeDOutputIp == "172.20.1.30" and b.freeDOutputPort == 5002
    assert abs(b.freeDOutputRate - 50.0) < 1e-9
    assert abs(b.freeDOutputOffsets["X"] - 1.25) < 1e-9
    assert b.freeDOutputInverts["Y"] is True
    assert abs(b.freeDInputOffsets["Pan"] + 2.5) < 1e-9
    assert b.freeDInputInverts["Zoom"] is True
    assert b.lensType == "i24" and b.lensScale == "Manual"
    saved = json.loads(b._config_path.read_text())
    assert saved["free_d"]["target_ip"] == "172.20.1.30"
    assert abs(float(saved["free_d"]["skate_weight_kg"]) - float(b.skate_weight_kg)) < 1e-4

    # Export must use the current in-memory snapshot while disk autosave lags.
    disk_before = b._config_path.read_bytes()
    name_before = b.drive_modes[0]["name"]
    with patch.object(b, "_queue_config_write"):
        b.renameSetupDriveMode(0, "PENDING ASYNC EXPORT")
        async_export = b.exportConfigFile(str(Path(TMP_HOME.name) / "pending_export"))
        assert json.loads(Path(async_export).read_text())["drive_modes"][0]["name"] == "PENDING ASYNC EXPORT"
        assert b._config_path.read_bytes() == disk_before
    b.renameSetupDriveMode(0, name_before)

    # Rejected non-finite edits must neither mutate state nor persist changes.
    before_setup, before_freed = b._setup_snapshot(), b._freed_snapshot()
    before_presets = list(b.preset_positions)
    disk_before = b._config_path.read_bytes()
    for invalid in (math.nan, math.inf, -math.inf):
        b.setPresetPosition(0, invalid)
        b.setRamping("near", "Distance", invalid)
        b.setUnitsPerM(invalid)
        b.setJoystickDeadband(invalid)
        b.setDriveModeValue(0, "max_speed_mps", invalid)
        b.setSetupUnitsPerM(invalid)
        b.setSetupJoystickDeadband(invalid)
        b.setSetupDriveModeValue(0, "max_speed_mps", invalid)
        b.setFreeDNetwork("Output", "rate", str(invalid))
        b.setFreeDNetwork("Input", "port", str(invalid))
        b.setFreeDOffset("Output", "X", invalid)
        b.setGeometryPoint(2, "y", invalid)
        b.setWeightValue("Tension", invalid)
        b.setLensCalibration("zoom_wide", invalid)
        b.captureLens("zoom_tele", invalid)
        assert b._setup_snapshot() == before_setup
        assert b._freed_snapshot() == before_freed
        assert b.preset_positions == before_presets
        assert b._config_path.read_bytes() == disk_before

    # Transferable Save/Load Config exports the latest auto-saved state, and a
    # valid import becomes live/persistent immediately with no second Apply.
    transfer_dir = Path(TMP_HOME.name) / "transfer"
    transfer_dir.mkdir(parents=True, exist_ok=True)
    b.beginSetupEdit(); b.renameSetupDriveMode(0, "AUTO-SAVED EXPORT MODE")
    b.beginFreeDEdit(); b.setFreeDNetwork("Output", "IP", "10.9.8.7")
    exported = b.exportConfigFile((transfer_dir / "camera_A").as_uri())
    assert exported.endswith(".hvp2p.json") and Path(exported).is_file()
    transfer = json.loads(Path(exported).read_text())
    assert transfer["drive_modes"][0]["name"] == "AUTO-SAVED EXPORT MODE"
    assert transfer["free_d"]["target_ip"] == "10.9.8.7"
    before_setup, before_freed = b._setup_snapshot(), b._freed_snapshot()
    disk_before = b._config_path.read_bytes()
    invalid_import = transfer_dir / "invalid.hvp2p.json"
    for invalid in (math.nan, math.inf, "Infinity", "1e999", "invalid number"):
        invalid_import.write_text(json.dumps({"units_per_m": invalid, "reverse_motor": not b.reverse_motor}))
        assert not b.stageConfigFile(str(invalid_import))
        assert b._setup_snapshot() == before_setup
        assert b._freed_snapshot() == before_freed
        assert b._config_path.read_bytes() == disk_before

    transfer["ctrl_ip"] = "172.20.1.222"
    transfer["drive_modes"][0]["name"] = "Imported Mode"
    transfer["preset_names"][0] = "Imported Preset"
    transfer["free_d"]["target_ip"] = "172.20.1.77"
    import_path = transfer_dir / "imported.hvp2p.json"
    import_path.write_text(json.dumps(transfer, indent=2))
    assert b.stageConfigFile(import_path.as_uri())
    assert b.ctrlIp == "172.20.1.222" and b.driveMode1Name == "Imported Mode"
    assert b.preset_names[0] == "Imported Preset"
    assert b.freeDOutputIp == "172.20.1.77"
    imported_saved = json.loads(b._config_path.read_text())
    assert imported_saved["ctrl_ip"] == "172.20.1.222"
    assert imported_saved["free_d"]["target_ip"] == "172.20.1.77"

    # SRVR status banner E-stop toggles only the software latch and leaves
    # other safety sources to the normal safety aggregation.
    b._srvr_estop = False
    b.toggleSrvrEStop()
    assert b._srvr_estop is True
    b.toggleSrvrEStop()
    assert b._srvr_estop is False

    # Slip re-references to the known saved physical point and clears the
    # startup Not-Calibrated service state.
    b.goto_target_m = None
    b.state.ref_point.position_m = 60.0
    b._not_calibrated = True
    b.slipLimit("Ref")
    assert abs(float(b.state.pos_m) - 60.0) < 1e-9
    assert not b._not_calibrated
    # The runtime reference must never be persisted as authority. The saved
    # config explicitly records non-persistence, and a fresh backend starts yellow.
    saved_cfg = json.loads(b._config_path.read_text())
    assert saved_cfg["not_calibrated_mode"] is True and saved_cfg["position_reference_persistent"] is False
    b2 = HVP2PBackend(version="26.12.17.02", smoke_test=True)
    # WinchState intentionally starts fail-safe with estop_active=True until the
    # first live safety evaluation. This regression is specifically proving that
    # the runtime position reference is not persisted, so isolate that yellow
    # service-state assertion from the synthetic startup safety latch.
    assert b2._not_calibrated
    b2.state.estop_active = False
    assert b2.bannerText == "System | Uncalibrated"
    b2.shutdown()

    # Battery Change only auto-cancels after going outside then safely returning.
    b.state.near_limit.position_m = 0.0
    b.state.far_limit.position_m = 100.0
    b._not_calibrated = False
    b.calibration_open = False
    b.setBatteryChange(True)
    assert b.setupDraft["battery_change_mode"] is True
    b.state.pos_m = -0.2
    assert abs(b.toNear - (-0.2)) < 1e-9 and abs(b.toFar - 100.2) < 1e-9
    b._update_battery_change_auto_cancel()
    assert b.battery_change_mode and b._battery_change_went_outside_limits
    b.state.pos_m = 50.0
    b._update_battery_change_auto_cancel()
    assert not b.battery_change_mode and b.setupDraft["battery_change_mode"] is False

    # Limit Calibration coordinate contract: Near/Far/Ref are staged without
    # partially overwriting the previous valid calibration and commit together
    # only after Reference is saved.
    b._not_calibrated = True
    b._last_raw_pos = None
    old_limits = (float(b.state.near_limit.position_m), float(b.state.far_limit.position_m), float(b.state.ref_point.position_m))
    b.state.pos_m = 12.0
    b.openLimitCalibration()
    b.calibrationNext()  # stage Near
    assert b.calibration_step == 1 and (float(b.state.near_limit.position_m), float(b.state.far_limit.position_m), float(b.state.ref_point.position_m)) == old_limits
    b.state.pos_m = -88.0
    b.calibrationNext()  # stage Far, 100 m from Near
    assert b.calibration_step == 2 and b.limitCalibrationCaptures["far"] == "100.00 m"
    assert (float(b.state.near_limit.position_m), float(b.state.far_limit.position_m), float(b.state.ref_point.position_m)) == old_limits
    b.state.pos_m = -48.0
    b.calibrationNext()  # Ref & Done
    assert b.calibration_step == 2 and abs(b.state.near_limit.position_m) < 1e-9
    assert abs(b.state.far_limit.position_m - 100.0) < 1e-9
    assert abs(b.state.ref_point.position_m - 60.0) < 1e-9
    assert not b._not_calibrated and not b.calibration_open
    saved_ref = float(b.state.ref_point.position_m)
    b.state.pos_m = 55.0
    b.calibrationNext()  # Duplicate/late confirmation must not recapture Ref.
    assert b.calibration_step == 2 and not b.calibration_open
    assert abs(float(b.state.ref_point.position_m) - saved_ref) < 1e-9

    # Position sanity filter rejects a physically implausible stationary jump.
    b._not_calibrated = False
    b.state.near_limit.position_m = 0.0
    b.state.far_limit.position_m = 100.0
    b.state.pos_m = 50.0
    b.last_winch_output = 0.0
    b.goto_target_m = None
    b._winch_position_accept_jump_until = 0.0
    b._winch_last_pos_accept_t = time.monotonic() - 0.05
    assert not b._sanity_accept_winch_position(80.0, {"POS_READ": "1"}), "implausible position jump accepted"

    # End-to-end protocol emission simulation. This does not need physical
    # hardware: it records exactly what the backend would put on the W1P/CTRL
    # UDP transports and guards the proven command vocabulary/port contract.
    class FakeW1P:
        def __init__(self):
            self.sent = []
            self.last_seen = time.monotonic()
            self.host = b.w1p_ip
            self.port = b.w1p_port
            # Mirror the production W1PClient firmware-order interface.  This
            # test double is intentionally authoritative/current so unrelated
            # DSP1/AUX protocol assertions do not get blocked by the firmware
            # coordinator gate.
            self._fw_snapshot = (f"v{b.version}", True, "matched", time.monotonic())
        @property
        def connected(self): return True
        def firmware_snapshot(self): return self._fw_snapshot
        def send(self, text): self.sent.append(str(text))
        def arm_velocity_refresh(self, text, source_axis=None):
            self.refresh = str(text); self.refresh_axis = source_axis
        def renew_velocity_refresh_from_controller(self, source_axis, unsafe=False):
            if unsafe: self.refresh = ""
            return bool(self.refresh) and not unsafe
        def clear_velocity_refresh(self): self.refresh = ""
        def reconfigure(self, host, port): self.host, self.port = host, port
        def close(self): pass

    class FakeDisplaySocket:
        def __init__(self): self.sent = []
        def sendto(self, payload, target): self.sent.append((bytes(payload), target))
        def close(self): pass

    original_w1p = b.w1p
    original_display_sock = b._ctrl_display_sock
    original_smoke = b.smoke_test
    fake_w1p = FakeW1P()
    fake_display = FakeDisplaySocket()
    try:
        b.w1p = fake_w1p
        b._ctrl_display_sock = fake_display
        b.smoke_test = False
        b.reverse_motor = False
        b.winch_units_per_m = 21220.7
        b.max_accel_mps2 = 5.0; b.max_decel_mps2 = 5.0
        b.max_crossover_mps2 = 10.0; b.max_stop_decel_mps2 = 7.5
        b.acceleration_mode = "Speed"
        b.state.near_limit.position_m = 0.0; b.state.far_limit.position_m = 100.0
        b._not_calibrated = False; b.battery_change_mode = False; b.calibration_open = False
        b._last_service_mode_sent = None
        b._sync_w1p_settings()
        expected = {
            "SET_UNITS_PER_M 21220.7", "SET_MOTOR_REVERSE 0",
            "SET_ACCEL 5.000", "SET_DECEL 5.000", "SET_CROSSOVER 10.000",
            "SET_STOP_DECEL 7.500", "SET_ACCEL_MODE DYNAMIC",
            "SET_SPAN 100.000", "SET_LIMIT_NEAR 0.000", "SET_LIMIT_FAR 100.000",
            "SERVICE_MODE 0",
        }
        # Persistent W1P configuration is intentionally paced: one SET command
        # at a time, then STATUS confirmation before moving on. Simulate each
        # acknowledgement and prove every desired command converges without a burst.
        desired = b._desired_w1p_settings()
        order = ("SERVICE", "MOTOR_REV", "UPM", "ACC_MODE", "ACCEL", "DECEL", "CROSS", "STOP_DECEL", "SPAN_M", "NL", "FL")
        for key in order:
            want, _cmd = desired[key]
            b._w1p_reported_config[key] = want
            b._w1p_settings_pending.discard(key)
            b._w1p_setting_last_any_tx = 0.0
            b._service_w1p_setting_sync()
        assert expected.issubset(set(fake_w1p.sent)), set(fake_w1p.sent)
        fake_w1p.sent.clear(); b._send_velocity(12.345, force=True); b._send_velocity(0.0, force=True)
        assert fake_w1p.sent == ["VEL 12.345", "VEL 0"], fake_w1p.sent
        fake_w1p.sent.clear(); b._sync_position(42.0)
        assert "VEL 0" in fake_w1p.sent and "SYNC_POS 42.000" in fake_w1p.sent

        # SRVR software E-stop must issue immediate W1P STOP + Servo Enable OFF.
        # Clearing the latch deliberately keeps SW_SRVON OFF until the common
        # safety-neutral path explicitly restores it.
        b._srvr_estop = False; fake_w1p.sent.clear(); b.toggleSrvrEStop()
        assert "STOP" in fake_w1p.sent and "SW_SRVON 0" in fake_w1p.sent
        fake_w1p.sent.clear(); b.toggleSrvrEStop()
        assert "STOP" in fake_w1p.sent and "SW_SRVON 0" in fake_w1p.sent and "SW_SRVON 1" not in fake_w1p.sent
        fake_w1p.sent.clear(); b._restore_servo_after_safety_neutral()
        assert "STOP" in fake_w1p.sent and "SW_SRVON 1" in fake_w1p.sent

        # Setup W1P-IP changes use the currently connected old address until the
        # EdgeBox confirms that its safe service gate accepted the new local IP.
        while not b._w1p_rx.empty():
            b._w1p_rx.get_nowait()
        b._w1p_rx.put_nowait("OK SET_NETWORK W1P_IP=172.20.1.120 REBOOTING=1")
        fake_w1p.sent.clear()
        assert b._request_w1p_readdress("172.20.1.120", timeout_s=0.25)
        assert "SET_NETWORK|w1p_ip=172.20.1.120" in fake_w1p.sent

        # If the UDP acknowledgement is lost after W1P has rebooted, SRVR must
        # accept the change only after independently proving that the requested
        # new address is alive and reports itself as that IP. W1P itself keeps a
        # provisional previous-IP rollback armed until this contact occurs.
        original_probe = b._probe_w1p_address
        try:
            b._probe_w1p_address = lambda host, timeout_s=2.8: host == "172.20.1.121"
            while not b._w1p_rx.empty():
                b._w1p_rx.get_nowait()
            fake_w1p.sent.clear()
            assert b._request_w1p_readdress("172.20.1.121", timeout_s=0.01)
            assert "SET_NETWORK|w1p_ip=172.20.1.121" in fake_w1p.sent

            b._probe_w1p_address = lambda host, timeout_s=2.8: False
            while not b._w1p_rx.empty():
                b._w1p_rx.get_nowait()
            fake_w1p.sent.clear()
            assert not b._request_w1p_readdress("172.20.1.122", timeout_s=0.01)
        finally:
            b._probe_w1p_address = original_probe
        try:
            b._normalise_ipv4("999.1.1.1")
            raise AssertionError("invalid W1P IPv4 address accepted")
        except ValueError:
            pass

        # Full AUX action/value labels must survive SRVR packet formatting. The
        # old 24-character display-field cap turned Practice Mode into Practice Mo.
        b.ctrl_aux_assignments[0] = "Drive Mode"
        b.active_drive_mode = 0
        b.drive_modes[0]["name"] = "Practice Mode"
        aux_packet = b._build_controller_display_packet()
        assert "aux1=Drive Mode / Practice Mode" in aux_packet, aux_packet

        # DSP1 remains separate display telemetry, but .10 stages it onto the
        # controller worker's proven bound UDP/5760 return socket rather than an
        # unbound ephemeral socket. Flush through the fake bound socket here.
        b._last_ctrl_display_packet = b""
        b._send_controller_display_packet(force=True)
        assert b._ctrl_bound_display_pending is not None
        b._flush_ctrl_display_datagram(fake_display)
        assert fake_display.sent
        payload, target = fake_display.sent[-1]
        assert target == (b.ctrl_ip, 5760) and payload.startswith(b"DSP1|") and payload.endswith(b"\n")
        assert b._ctrl_bound_display_pending is None
    finally:
        b.smoke_test = original_smoke
        b.w1p = original_w1p
        b._ctrl_display_sock = original_display_sock

    # Corrupt the primary private config after a valid backup exists. A fresh
    # backend must recover the previous-good .bak and atomically restore primary.
    b._save_config(); b._save_config()
    backup_cfg = b._config_path.with_suffix(b._config_path.suffix + ".bak")
    assert backup_cfg.is_file()
    expected_backup = json.loads(backup_cfg.read_text())
    b._config_path.write_text('{broken-json', encoding='utf-8')
    b2 = HVP2PBackend(version="26.12.17.02", smoke_test=True)
    try:
        # Smoke persistence is isolated per PROCESS, not per Backend instance:
        # a fresh backend in the same test process must see the same config and
        # previous-good backup, exactly like a real SRVR restart.
        assert b2._config_path == b._config_path
        assert json.loads(b2._config_path.read_text()) == expected_backup

        # Use the production STATUS parser and Qt tick, including the W1P boot
        # boundary and deferred diagnostic emission after display construction.
        b2._apply_position_source_runtime("Encoder", send_safety=False)
        status = (
            "STATUS FW=v26.12.17.02 BOOT_ID=TIMING FW_MATCH=1 ESTOP=0 VEL_WD=0 SERVICE_LOCK=0 "
            "WRITE_EN=0 SW_SRVON_INHIBIT=1 BRAKE_OUT=0 BRAKE_DO0=0 RS_STAT=CONNECTED "
            "LEAD_CFG=OK MODBUS=1 READY=1 POS_READ=1 IO_READ=1 DO2_CFG=1 DO3_CFG=1 "
            "DO4_CFG=1 DO5_CFG=1 SRDY=1"
        )
        waiting = status.replace("RS_STAT=CONNECTED", "RS_STAT=WAITING")
        b2._parse_w1p(waiting)
        b2._tick()
        assert not any("[W1P RS485]" in line for line in b2._logs)
        b2._parse_w1p(status.replace("LEAD_CFG=OK", "LEAD_CFG=READ_FAULT"))
        b2._tick()
        assert not any("[W1P RS485] FAULT" in line for line in b2._logs)

        original_raw = (1 << 53) + 1
        b2._parse_w1p(f"{status} POS_M=10 RAW_POS=1 RAW_POS_EXT={original_raw} POS_SEQ=1 POS_T_MS=100")
        b2._tick()
        assert (b2.state.pos_m, b2._last_raw_pos) == (10, original_raw)
        assert any("[W1P RS485] Connected:" in line for line in b2._logs)
        assert not any("[W1P RS485] FAULT" in line for line in b2._logs)

        for invalid_raw in ("12.5", str(1 << 63)):
            b2._parse_w1p(f"{status} POS_M=11 RAW_POS_EXT={invalid_raw} POS_SEQ=2 POS_T_MS=200")
            assert (b2.state.pos_m, b2._last_raw_pos, b2._winch_last_pos_seq) == (10, original_raw, 1)
        b2._parse_w1p(f"{status} POS_SRC=NONE POS_M=99 RAW_POS_EXT=99 POS_SEQ=2 POS_T_MS=200")
        assert (b2.state.pos_m, b2._last_raw_pos, b2._winch_last_pos_seq) == (10, original_raw, 1)
        b2._parse_w1p(f"{status} POS_M=11 RAW_POS_EXT=12345 POS_SEQ=2 POS_T_MS=200")
        assert (b2.state.pos_m, b2._last_raw_pos) == (11, 12345)

        b2._apply_position_source_runtime("Virtual", send_safety=False)
        b2.state.pos_m = 1000
        b2._apply_position_source_runtime("Encoder", send_safety=False)
        b2._parse_w1p(f"{status} POS_M=12 RAW_POS=456 POS_SEQ=3 POS_T_MS=300")
        assert (b2.state.pos_m, b2._last_raw_pos) == (12, 456)
        assert b2._joystick_neutral_required

        b2.openWinchCalibration()
        b2._winch_last_pos_accept_t -= 1.0
        b2.calibrationNext()
        assert b2.calibration_step == 0
        b2._parse_w1p(f"{status} POS_M=12 RAW_POS=456 POS_SEQ=4 POS_T_MS=400")
        b2.calibrationNext()
        assert b2.calibration_step == 1 and b2._winch_cal_zero_raw == 456
        b2._parse_w1p("HELLO BOOT_ID=NEWBOOT")
        assert b2._not_calibrated and not b2.calibration_open and b2._last_raw_pos is None

        fault = status.replace("BOOT_ID=TIMING", "BOOT_ID=NEWBOOT").replace("RS_STAT=CONNECTED", "RS_STAT=FAULT")
        b2._parse_w1p(fault)
        b2._tick()
        assert not any("[W1P RS485] FAULT" in line for line in b2._logs)
        b2._w1p_rs485_diag_started_at -= b2._link_log_startup_grace_s
        b2._tick()
        b2._parse_w1p(fault)
        b2._tick()
        assert sum("[W1P RS485] FAULT" in line for line in b2._logs) == 1

        # A manual/NTP wall-clock rollback cannot extend a safety lease.
        from unittest.mock import patch
        expired_at = time.monotonic() - 60.0
        b2._ctrl_rx_times.extend([expired_at, expired_at])
        b2._ctrl_ts_last_seen = expired_at
        b2._w1p_status_last_seen = expired_at
        b2.w1p.last_seen = expired_at
        with patch.object(time, "time", return_value=0.0):
            assert not b2._ctrl_connected()
            assert not b2._ctrl_authority_fresh()
            assert not b2._w1p_status_fresh()
            assert not b2.w1p.connected
        print("BACKEND ENCODER STATUS AND STARTUP LOGGING PASS")
    finally:
        b2.shutdown()

    print("BACKEND REGRESSION PASS")
finally:
    b.shutdown()
    TMP_HOME.cleanup()
