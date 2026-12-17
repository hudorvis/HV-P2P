#!/usr/bin/env python3
"""Exercise the W1P VEL watchdog with the ESP32 32-bit millisecond clock."""

from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

source = next(
    Path(__file__).resolve().parents[1].glob("HV_P2P_W1P_EDGEBOX_v*/*.ino")
).read_text(encoding="utf-8")
constants = (
    "MAX_CMD_VEL_MPS",
    "MOTION_ZERO_EPS_MPS",
    "AUTO_DRIVE_ARM_MIN_REQUEST_MPS",
    "W1P_VEL_COMMAND_TIMEOUT_MS",
)
declarations = [
    re.search(rf"^static const [^\n;]+\b{name}\s*=[^;]+;", source, re.M).group()
    for name in constants
]
for name in (
    "lastVelocityCommandMs",
    "lastNonZeroVelocityCommandMs",
    "velocityCommandSeen",
):
    match = re.search(
        rf"^(?:static )?(?:unsigned long|uint32_t|bool) {name} = [^;]+;", source, re.M
    )
    if match:
        declarations.append(match.group().replace("unsigned long", "uint32_t"))
functions = []
for name in ("applyVelocity", "serviceVelocityCommandWatchdog"):
    function = re.search(
        rf"^static \w+ {name}\([^)]*\) \{{.*?^\}}", source, re.M | re.S
    ).group()
    functions.append(function.replace("const unsigned long now", "const uint32_t now"))
harness = r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
static uint32_t nowMs;
static uint32_t millis() {return nowMs;}
static float constrain(float value, float lo, float hi) {return std::clamp(value, lo, hi);}
static struct {
    bool local_estop, drive_writes_enabled, simulation_enabled, vel_watchdog_fault;
    float vel_request_mps, vel_profile_mps, vel_cmd_mps;
} g{};
static unsigned stops, inhibits, reports;
static void driveStopNow() {
    ++stops;
    g.vel_request_mps = g.vel_profile_mps = g.vel_cmd_mps = 0;
}
static void requestSoftwareSrvonInhibit(bool set, const char* reason) {
    assert(set && !g.drive_writes_enabled && !std::strcmp(reason,"VEL_WATCHDOG"));
    ++inhibits;
}
static void sendStatusLine(bool force) {assert(force); ++reports;}
static struct {void printf(const char*, unsigned long) {}} Serial;
"""
exercise = r"""
int main() {
    serviceVelocityCommandWatchdog();
    assert(!g.vel_watchdog_fault);
    for (uint32_t stamp : {1000U, UINT32_MAX - 250U, 0U}) {
        g = {};
        stops = inhibits = reports = 0;
        g.drive_writes_enabled = true;
        nowMs = stamp;
        assert(applyVelocity(.25f));
        nowMs = stamp + 500U;
        serviceVelocityCommandWatchdog();
        assert(!g.vel_watchdog_fault && !stops);
        ++nowMs;
        serviceVelocityCommandWatchdog();
        std::printf("VEL timestamp %u at +501 ms, stops=%u inhibits=%u reports=%u\n",stamp,stops,inhibits,reports);
        std::fflush(stdout);
        assert(g.vel_watchdog_fault && !g.drive_writes_enabled && !g.vel_request_mps);
        assert(stops == 1 && inhibits == 1 && reports == 1);
        serviceVelocityCommandWatchdog();
        assert(stops == 1);
    }
    g = {};
    g.local_estop = true;
    assert(!applyVelocity(1.0f) && g.vel_request_mps == 0);
    std::puts("W1P_VELOCITY_WATCHDOG_PASS");
}
"""
with TemporaryDirectory() as tmp:
    file = Path(tmp) / "watchdog.cpp"
    app = Path(tmp) / "watchdog"
    file.write_text(
        harness + "\n".join(declarations + functions) + exercise, encoding="utf-8"
    )
    subprocess.run(
        ["g++", "-std=c++17", "-Wall", "-Wextra", "-Werror", str(file), "-o", str(app)],
        check=True,
    )
    subprocess.run([str(app)], cwd=tmp, check=True, timeout=10)
