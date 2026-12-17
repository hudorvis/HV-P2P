#!/usr/bin/env python3
"""Deterministic SRVR regressions using a fake clock, isolated files and inert transports."""

import json
from pathlib import Path
import sys
import time
from unittest.mock import Mock, patch

from PySide6.QtCore import QCoreApplication
from native_build_firmware import VER

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / f"SRVR_GitHub_v{VER}"))
import backend as back

STATUS = (
    f"STATUS POS_M=10 VEL_MPS=0 IP=172.20.1.102 FW=v{VER} BOOT_ID=SESSION "
    "FW_MATCH=1 ESTOP=0 VEL_WD=0 SERVICE_LOCK=0 WRITE_EN=1 SW_SRVON_INHIBIT=0 "
    "BRAKE_OUT=0 BRAKE_DO0=0 RS_STAT=CONNECTED LEAD_CFG=OK MODBUS=1 READY=1 "
    "POS_READ=1 IO_READ=1 DO2_CFG=1 DO3_CFG=1 DO4_CFG=1 DO5_CFG=1 SRDY=1 "
    "POS_SRC=DRIVE POS_SEQ=1 POS_T_MS=100 POS_AGE_MS=40"
)


def velocity(b):
    worker = b.w1p
    clock = [100.0]
    packets = []

    def step(seconds):
        clock[0] += seconds
        if clock[0] >= 103.0:
            worker.stop_evt.set()
        worker.renew_velocity_refresh_from_controller(0.0)

    worker.sock.recvfrom.side_effect = BlockingIOError
    worker.sock.sendto.side_effect = lambda data, peer: packets.append(
        (clock[0], data.strip())
    )
    cmd = "VEL 0.250"
    with (
        patch.object(back.time, "monotonic", side_effect=lambda: clock[0]),
        patch.object(back.time, "sleep", side_effect=step),
    ):
        worker.arm_velocity_refresh(cmd, source_axis=0.0)
        worker.run()
        sent = [t - 100.0 for t, data in packets if data.startswith(b"VEL ")]
        assert len(sent) >= 2 and 0.17 <= sent[-1] < 0.22, sent
        print(
            f"One decision, 3 s of unchanged CTRL input, last send at {sent[-1]:.3f} s"
        )
        worker.stop_evt.clear()
        packets.clear()
        for axis, unsafe in ((0.1, False), (0.0, True)):
            worker.arm_velocity_refresh(cmd, source_axis=0.0)
            assert not worker.renew_velocity_refresh_from_controller(
                axis, unsafe=unsafe
            )
            worker._transmit_velocity(cmd)
        worker.arm_velocity_refresh(cmd, source_axis=0.0)
        clock[0] += 0.23
        worker._transmit_velocity(cmd)
        assert not packets
    worker.clear_velocity_refresh()
    b.smoke_test = False
    try:
        b._send_velocity(0.005, force=True)
        b._send_velocity(-0.003)
        b._send_velocity(0)
        assert list(worker.txq.queue) == ["VEL 0.005", "VEL -0.003", "VEL 0"]
        assert b.requested_speed_mps == 0 and not worker._vel_refresh_text
        for stop in ("VEL 0", "SW_SRVON 0", "STOP"):
            worker.arm_velocity_refresh(cmd, source_axis=0)
            worker.send(stop)
            worker._transmit_velocity(cmd)
            assert not worker._vel_refresh_text and not packets
        worker.reconfigure(b.w1p_ip, b.w1p_port)
        worker.send("STOP")
        while not worker.txq.full():
            worker.send("STATUS")
        worker.send("SW_SRVON 0")
        assert list(worker.txq.queue) == ["STOP", "SW_SRVON 0"]
        worker.arm_velocity_refresh(cmd, source_axis=0)
        worker.reconfigure(b.w1p_ip, b.w1p_port)
        assert not worker._vel_refresh_text and worker.txq.empty()
    finally:
        b.smoke_test = True
    print(
        "Velocity expiry, revocation, direction change, zero, queue and peer reset PASS"
    )


def feedback(b):
    peer = (b.w1p_ip, b.w1p_port)
    now = time.monotonic()
    b._parse_w1p(back.W1PReceipt(STATUS, now, ("192.0.2.2", peer[1])))
    assert not b._drive_sample_fresh()
    b._parse_w1p(back.W1PReceipt(STATUS, now - 1, peer))
    assert not b._w1p_status_fresh() and not b._drive_sample_fresh()
    b._parse_w1p(back.W1PReceipt(STATUS, now, peer))
    assert b._w1p_status_fresh() and not b._drive_sample_fresh()  # duplicate position
    second = STATUS.replace("SEQ=1", "SEQ=2").replace("T_MS=100", "T_MS=200")
    b._parse_w1p(back.W1PReceipt(second, now, peer))
    assert b._drive_sample_fresh() and b._drive_sample_at == now - 0.04
    assert b._w1p_fw_match and b.state.pos_m == 10
    b._parse_w1p(second.replace("SRC=DRIVE", "SRC=SIM").replace("POS_M=10", "POS_M=11"))
    assert b.state.pos_m == 10 and not b._drive_sample_fresh()
    b._parse_w1p(second.replace(f"FW=v{VER} ", ""))
    assert not b._w1p_fw_match
    b._parse_w1p(second.replace("SEQ=2", "SEQ=3").replace("T_MS=200", "T_MS=300"))
    b.w1p.last_seen = time.monotonic()
    b._ctrl_flags = 0
    b._ctrl_ts_last_seen = time.monotonic()
    b._ctrl_rx_times.extend([time.monotonic()] * 2)
    b._ctrl_fw_match = True
    b._safety_active_last = b._joystick_neutral_required = False
    b._ctrl_axis = 0.3
    b._motion_tick()
    assert b.requested_speed_mps > 0

    def press():
        b._ctrl_estop_press_pending = True

    with patch.object(b, "_update_joystick_centre_drift", side_effect=press):
        b._motion_tick()
    assert b.requested_speed_mps == 0 and b._joystick_neutral_required
    assert b._ctrl_estop_press_pending
    b._motion_tick()
    b.position_source = "Virtual"
    b._ctrl_axis = 0.0
    b._motion_tick()
    b.state.pos_m = 10.0
    b.preset_positions[0] = 20
    b.joystick_deadband_pct = 0
    b.recallPreset(0)
    b._motion_tick()
    assert b.goto_target_m == 20 and b.requested_speed_mps > 0
    b._ctrl_axis = -0.2
    b._motion_tick()
    assert b.goto_target_m is None and b.requested_speed_mps < 0
    b._set_ctrl_address(b.ctrl_ip)
    assert b._ctrl_connected() and b._ctrl_fw_match
    b._set_ctrl_address("192.0.2.3")
    assert (
        not b._ctrl_fw_match
        and not b._ctrl_connected()
        and b._joystick_neutral_required
    )
    b._set_ctrl_address("172.20.1.101")
    b.position_source = "Encoder"
    b._send_velocity(0, force=True)
    print(
        "Peer, sample age, sequence, E-Stop during calculation and zero deadband recall PASS"
    )


def settings(b):
    path = b._config_path.parent / "audit-input.json"
    valid = json.loads(b._save_config())
    raw = b._config_path.read_bytes()
    cases = [
        dict(valid, reverse_motor="false"),
        dict(valid, battery_change_mode="false"),
        dict(valid, preset_visible=["false"] * 10),
        dict(valid, limits={"near": None}),
        dict(valid, position_source="Typo"),
        dict(valid, config_schema_version=4),
        dict(valid, free_d={"input_port": 5760}),
        dict(valid, ctrl_ip=valid["w1p_ip"]),
        {"unrelated": 1},
        {"presets": ["NaN"]},
        {"near_limit": {"position_m": "-Infinity"}},
    ]
    before = b._setup_snapshot()
    for text in [json.dumps(case) for case in cases] + ['{"limits": {}, "limits": {}}']:
        path.write_text(text, encoding="utf-8")
        assert not b.stageConfigFile(str(path)), text
        assert b._setup_snapshot() == before and b._config_path.read_bytes() == raw
    path.write_text(json.dumps(valid), encoding="utf-8")
    assert b.stageConfigFile(str(path))
    b.setDriveMode(1)
    b.setSetupJoystickDeadband(6)
    assert b.active_drive_mode == 1 and b.joystick_deadband_pct == 6
    assert back._profile_value("max_speed_mps", 25) == 20
    assert back._profile_value("decel_mps2", 0) == 0.05
    valid["reverse_motor"] = False
    backup = b._config_path.with_suffix(".json.bak")
    for missing in (False, True):
        backup.write_text(json.dumps(valid), encoding="utf-8")
        if missing:
            b._config_path.unlink()
        else:
            bad = dict(valid, reverse_motor=True, limits={"near": None})
            b._config_path.write_text(json.dumps(bad), encoding="utf-8")
        b.reverse_motor = True
        b._load_config()
        assert not b.reverse_motor and json.loads(b._config_path.read_text()) == valid
    print(
        "Config rejection, valid import, backup recovery, profile bounds and mode persistence PASS"
    )


def freed(b):
    b.freed_output_enabled = True
    with patch.object(back.time, "monotonic") as clock:
        for hz in (25.0, 30.0, 50.0, 59.94, 100.0):
            b.freed_rate_hz = hz
            b._sync_freed_output()
            b._freed_sock.reset_mock()
            ms = 0
            while ms < 2000:
                clock.return_value = 1000 + ms / 1000
                b._freed_timeout()
                step = b._freed_timer.interval()
                assert step >= 1
                ms += step
            count = b._freed_sock.sendto.call_count
            assert abs(count - 2 * hz) <= 1, (count, hz)
            for call in b._freed_sock.sendto.call_args_list:
                assert back._freed_checksum_valid(call.args[0])
            clock.return_value = 1004
            b._freed_timeout()
            b._freed_timeout()
            assert b._freed_sock.sendto.call_count == count + 1
        b.freed_output_enabled = False
        b._sync_freed_output()
        assert not b._freed_timer.isActive() and b.freeDOutput["fps"] == 0
        b.freed_input_last_rx = clock.return_value - 3
        b.freed_in_fps = 50
        assert not b.freeDActive and b.freeDFps == 0
    print("Free-D schedule, D1 checksums, no catch-up burst and inactive FPS PASS")


def main():
    app = QCoreApplication.instance() or QCoreApplication([])
    b = back.HVP2PBackend(version=VER, smoke_test=True)
    b.timer.stop()
    for obj, name in ((b.w1p, "sock"), (b, "_freed_sock"), (b, "_ctrl_display_sock")):
        getattr(obj, name).close()
        setattr(obj, name, Mock())
    try:
        velocity(b)
        feedback(b)
        settings(b)
        freed(b)
    finally:
        b.w1p.sock.reset_mock()
        b._ctrl_display_sock.reset_mock()
        b.shutdown()
        b.w1p.sock.sendto.assert_not_called()
        b._ctrl_display_sock.sendto.assert_not_called()
        app.quit()
    print("AUDIT_RUNTIME_PASS")


if __name__ == "__main__":
    main()
