#!/usr/bin/env python3
"""Optional Free-D loopback measurement with Qt. No live controller or drive traffic."""

from pathlib import Path
import socket
import sys
import time
from unittest.mock import Mock

sv = next(Path(__file__).resolve().parents[1].glob("SRVR_GitHub_v*"))
sys.path.insert(0, str(sv.resolve()))
import backend as mod
from PySide6.QtCore import QCoreApplication

app = QCoreApplication([])
b = mod.HVP2PBackend(version=sv.name.split("_v")[-1], smoke_test=True)
b.w1p.sock.close()
b.w1p.sock = Mock()
b._ctrl_display_sock.close()
b._ctrl_display_sock = Mock()
rx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
rx.bind(("127.0.0.1", 0))
rx.setblocking(False)
try:
    b.freed_target_ip = "127.0.0.1"
    b.freed_target_port = rx.getsockname()[1]
    b.freed_output_enabled = True
    for rate in (25.0, 30.0, 50.0, 59.94, 100):
        b.freed_rate_hz = rate
        b._sync_freed_output()
        b._freed_timer.start(1)
        t = time.monotonic()
        events = []
        while time.monotonic() - t < 2.25:
            app.processEvents()
            try:
                p = rx.recv(256)
                assert len(p) == 29 and p[0] == 0xD1 and sum(p) % 256 == 64
                events.append(time.monotonic() - t)
            except BlockingIOError:
                time.sleep(0.0005)
        assert len(events) > 1
        print(
            "requested",
            rate,
            "received",
            len(events),
            "measured fps",
            round((len(events) - 1) / (events[-1] - events[0]), 3),
            "Free-D D1/size/checksum PASS",
            flush=True,
        )
    b.setFreeDEnabled("output", False)
    assert b.freeDOutput["fps"] == 0
    print("Disabled output reads 0 fps")
finally:
    rx.close()
    b.shutdown()
