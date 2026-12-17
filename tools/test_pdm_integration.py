#!/usr/bin/env python3
"""Exercise optional authority and the SRVR client against PDM API fixtures."""
from contextlib import closing
from hashlib import sha256
from http.client import HTTPConnection
import gzip
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from embed_pdm_web import ASSETS
from native_build_firmware import PDM_TARGET, SEMVER, VER, make_firmware_bundle
from test_srvr_authority_server import fixture_image

ROOT = Path(__file__).resolve().parents[1]
PDM = ROOT / f"HV_P2P_PDM_v{VER}"
sys.path.insert(0, str(ROOT / f"SRVR_GitHub_v{VER}"))
from firmware_authority import AUTHORITY_PORT, LEGACY_AUTHORITY_PORT, PREVIOUS_NETWORK_PORT, FirmwareAuthorityServer, FirmwareBundle
from pdm_client import PDM_HTTP_PORT, WSI_HTTP_PORT, PdmSession, Timeline, WsiSession, parse_history_page

EPOCH = 1_794_233_000_000
HEADER = "t_ms,utc_ms,v48_1,v48_2,v24,v12\n"


def get(server, path, *, source="127.0.0.1", port=None):
    with closing(HTTPConnection("127.0.0.1", port or server.port, timeout=2, source_address=(source, 0))) as client:
        client.request("GET", path)
        response = client.getresponse()
        return response.status, response.read()


class Device:
    address = "172.20.1.110"
    live_path = "/api/voltages"
    keys = ("v48_1", "v48_2", "v24", "v12")
    role = "pdm"
    http_port = PDM_HTTP_PORT
    fw_update = "Current"
    fw_authority_port = AUTHORITY_PORT
    fw_authority_ip = ""
    fw_check_supported = False
    fw_progress = 0
    fw_version = SEMVER
    def __init__(self):
        self.samples = {}
        self.now = 10_500
        self.durable = 10_000
        self.generation = 1
        self.boot = "oldboot"
        self.online = True
        self.sd = True
        self.synced = True
        self.partial = False
        self.hours = 12
        self.period = 500
        self.offset = 0.75
        self.other_offsets = [0.0] * 3
        self.actuals = [None] * 4
        self.thresholds = [dict(low=40, high=55), dict(low=40, high=55),
                           dict(low=20, high=28), dict(low=10, high=14)]
        self.calibration_writes = []
        self.log_writes = []
        self.alarms = ["OK"] * len(self.keys)
        self.names = ("Radio supply", "Brake supply", "24 V", "12 V")
        self.cursors = []
        self.clock_writes = []
        self.firmware_checks = []
        for stamp in (8500, 9000, 9500, 10000, 10500):
            self.add(stamp, None if stamp == 9500 else 47.5)

    def add(self, sample_id, voltage=47.5):
        self.now = sample_id
        self.samples[sample_id] = (sample_id, EPOCH + sample_id if self.synced else 0, voltage, 49.5, 24.0, 12.0)

    def fetch(self, address, path, **kwargs):
        assert address == self.address
        if kwargs.get("port", self.http_port) != self.http_port:
            raise ConnectionRefusedError
        if not self.online:
            raise TimeoutError("PDM absent")
        url = urlsplit(path)
        query = parse_qs(url.query)
        if url.path == self.live_path:
            latest = self.samples[max(self.samples)]
            data = dict(boot=self.boot, generation=self.generation, now_t=self.now,
                        now_utc_ms=EPOCH + self.now if self.synced else 0,
                        stored_through=self.durable, t=latest[0], utc_ms=latest[1],
                        sd_ok=self.sd, log_healthy=self.sd, sample_period_ms=self.period,
                        log_hours=self.hours, offset0=self.offset, fw_version=self.fw_version,
                        fw_update=self.fw_update, fw_progress=self.fw_progress, alarms=self.alarms)
            if "after" in query:
                after = int(query["after"][0])
                self.cursors.append(after)
                rows = [row for row in self.samples.values() if row[0] > after]
                wrapped = len(rows) > 240
                rows = rows[-240:]
                data.update(recent=rows[:32], gap=wrapped, more=len(rows) > 32)
            if self.role == "pdm" and self.fw_authority_port is not None:
                data["fw_authority_port"] = self.fw_authority_port
            if self.role == "pdm" and self.fw_authority_ip:
                data["fw_authority_ip"] = self.fw_authority_ip
            if self.fw_check_supported:
                data["fw_check_supported"] = True
            data.update(zip(self.keys, latest[2:]))
            data.update({f"offset{i}": value for i, value in enumerate(self.other_offsets, 1)})
        elif url.path == "/api/history":
            assert query["format"] == ["csv"] and query["generation"] == [str(self.generation)]
            end = int(query["end"][0])
            before = int(query["before"][0])
            ids = sorted((stamp for stamp in self.samples if stamp < before and stamp <= min(end, self.durable)),
                         reverse=True)
            rows = "".join(",".join("" if value is None else str(value) for value in self.samples[stamp]) + "\n"
                           for stamp in ids[:2])
            tail = "" if self.partial else f"#end,{ids[1] if len(ids) > 2 else 0},0\n"
            return (",".join(("t_ms", "utc_ms", *self.keys)) + "\n" + rows + tail).encode()
        elif url.path == "/api/logcfg":
            settings = kwargs.get("body")
            if settings is not None:
                self.log_writes.append(settings)
                self.hours = settings["log_hours"]
                self.period = settings["sample_period_ms"]
            data = dict(log_hours=self.hours, sample_period_ms=self.period)
            if settings is not None:
                data["ok"] = True
        elif url.path == "/api/names":
            data = {f"ch{index}": name for index, name in enumerate(self.names, 1)}
            if settings := kwargs.get("body"):
                data.update(settings)
                self.names = tuple(data[f"ch{index}"] for index in range(1, 5))
                data["ok"] = True
        elif url.path == "/api/calibration":
            settings = kwargs.get("body")
            if settings is not None:
                self.calibration_writes.append(settings)
                index = settings["channel"] - 1
                self.thresholds[index] = dict(low=settings["low"], high=settings["high"])
                if "actual" in settings:
                    actual = settings["actual"]
                    self.actuals[index] = actual
                    raw = self.samples[max(self.samples)][index + 2]
                    offset = actual - raw if actual is not None else 0.0
                    if index == 0:
                        self.offset = offset
                    else:
                        self.other_offsets[index - 1] = offset
            data = dict(ok=settings is not None, thresholds=self.thresholds, actuals=self.actuals)
        elif url.path == "/api/time":
            self.clock_writes.append(kwargs["body"]["utc_ms"])
            data = {"ok": True}
        elif url.path == "/api/firmware/check":
            self.firmware_checks.append(kwargs["body"])
            data = {"ok": True}
        else:
            raise AssertionError(path)
        if self.role != "pdm":
            data["role"] = self.role
        return json.dumps(data).encode()


class WindDevice(Device):
    address = "172.20.1.111"
    live_path = "/api/wind"
    keys = ("wind_mps",)
    role = "wsi"
    http_port = WSI_HTTP_PORT

    def __init__(self):
        super().__init__()
        self.names = ("Wind Speed",)
        self.offset = 0
        self.add(11_000, 7.5)
        self.durable = 10_500

    def add(self, sample_id, voltage=7.5):
        self.now = sample_id
        self.samples[sample_id] = (sample_id, EPOCH + sample_id, voltage if voltage is None else min(voltage, 7.5))


class PdmIntegration(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.bundle = root / "bundle"
        self.apps = (fixture_image("CTRL"), fixture_image("W1P"), fixture_image("PDM", PDM_TARGET))
        files = []
        for index, image in enumerate(self.apps):
            path = root / f"{index}.bin"
            path.write_bytes(image)
            files.append(path)
        self.manifest = make_firmware_bundle(*files, self.bundle)

    def test_firmware_check_requires_an_online_capable_pdm_and_resumes_after_reboot(self):
        device = Device()
        device.fw_version = "v26.11.12.07"
        session = PdmSession(device.address, device.fetch)
        session.request_firmware_check()
        session.poll()
        session.request_firmware_check()
        self.assertEqual(device.firmware_checks, [])
        device.fw_check_supported = True
        session.poll()
        session.request_firmware_check()
        self.assertEqual(device.firmware_checks, [{}])
        device.fw_version, device.boot = SEMVER, "rebooted"
        device.cursors.clear()
        session.poll(track_samples=False)
        session.request_firmware_check()
        self.assertEqual(device.firmware_checks, [{}, {}])
        self.assertEqual(device.cursors, [])
        self.assertEqual(session.summary()["samples"], 0)

    def test_wind_history_and_independent_log_settings(self):
        power, wind = Device(), WindDevice()
        power.http_port = WSI_HTTP_PORT
        pdm = PdmSession(power.address, power.fetch)
        wsi = WsiSession(wind.address, wind.fetch)
        pdm.poll()
        self.assertEqual(pdm.log_settings((6, 1000)), (6, 1000))
        self.assertEqual(wsi.log_settings((3, 2000)), (3, 2000))
        self.assertEqual(pdm.log_settings(), (6, 1000))
        self.assertEqual(wsi.log_settings(), (3, 2000))
        wsi.poll()
        for _ in range(4):
            wsi.history_page()
        self.assertEqual(wsi.summary()["voltages"], [7.5])
        self.assertGreater(wsi.timeline.count, 0)
        self.assertEqual(len(wsi.timeline.graph(wsi.offsets, wsi.period)), 1)
        with self.assertRaisesRegex(ValueError, "Expected a WSI"):
            WsiSession(power.address, power.fetch).log_settings((1, 250))
        self.assertEqual(pdm.log_settings(), (6, 1000))

    def server(self, *, legacy_ports=()):
        server = FirmwareAuthorityServer(SEMVER, host="127.0.0.1", port=0, bundle_dir=self.bundle,
                                         legacy_ports=legacy_ports)
        server.start()
        self.addCleanup(server.close)
        return server

    def test_channel_calibration_and_legacy_dashboard_migration(self):
        power = Device()
        pdm = PdmSession(power.address, power.fetch)
        pdm.poll()
        self.assertEqual(pdm.port, 80)
        self.assertEqual(pdm.calibration(1), dict(low=40, high=55, actual=None))
        self.assertEqual(pdm.calibration(2, dict(low=44, high=58, actual=51)),
                         dict(low=44, high=58, actual=51))
        self.assertEqual(pdm.calibration(2, dict(low=43, high=58))["actual"], 51)
        self.assertNotIn("actual", power.calibration_writes[-1])
        self.assertEqual(pdm.calibration(1), dict(low=40, high=55, actual=None))
        with self.assertRaisesRegex(ValueError, "low alarm below"):
            pdm.calibration(2, dict(low=58, high=43))
        self.assertEqual(pdm.summary()["authority_port"], AUTHORITY_PORT)
        for port in (PREVIOUS_NETWORK_PORT, AUTHORITY_PORT, PDM_HTTP_PORT):
            power.http_port = port
            pdm.poll()
            self.assertEqual(pdm.port, port)
        self.assertEqual(pdm.summary()["voltages"][1], 51)
        pdm.calibration(2, dict(low=43, high=58, actual=None))
        pdm.poll()
        self.assertEqual(pdm.summary()["voltages"][1], 49.5)
        with self.assertRaisesRegex(ValueError, "Select a PDM"):
            WsiSession("172.20.1.111", WindDevice().fetch).calibration(1)

    def test_port_80_response_from_another_service_allows_pdm_migration(self):
        device = Device()
        device.http_port = AUTHORITY_PORT

        def fetch(address, path, **kwargs):
            if kwargs["port"] == PDM_HTTP_PORT:
                return b'{"service":"another dashboard"}'
            return device.fetch(address, path, **kwargs)

        session = PdmSession(device.address, fetch)
        session.poll()
        self.assertEqual(session.port, AUTHORITY_PORT)
        device.http_port = PDM_HTTP_PORT
        session.fetch = device.fetch
        session.poll()
        self.assertEqual(session.port, PDM_HTTP_PORT)

    def test_long_legacy_name_is_readable_and_editable(self):
        device = Device()
        inherited_name = "Standby 48 V — " * 12
        device.names = (inherited_name, *device.names[1:])
        pdm = PdmSession(device.address, device.fetch)
        pdm.poll()
        pdm.service_labels_and_clock()
        self.assertEqual(pdm.summary()["labels"][0], inherited_name)
        self.assertEqual(pdm.channel_name(1), inherited_name)
        pdm.calibration(1, dict(low=41, high=55))
        self.assertEqual(pdm.channel_name(1), inherited_name)
        self.assertEqual(pdm.channel_name(1, "Standby 48 V"), "Standby 48 V")

    def test_pdm_optional_and_wrong_target(self):
        for problem in ("absent", "wrong manifest target", "wrong binary target", "damaged"):
            with self.subTest(problem=problem):
                self.manifest["images"]["pdm"] = dict(self.manifest["images"].get("pdm", {}),
                    file="pdm.bin", role="PDM", target=PDM_TARGET, version=SEMVER,
                    sha256=sha256(self.apps[2]).hexdigest(), size=len(self.apps[2]))
                payload = self.apps[2]
                if problem == "absent":
                    del self.manifest["images"]["pdm"]
                elif problem == "wrong manifest target":
                    self.manifest["images"]["pdm"]["target"] = "EDGEBOX_ESP100"
                elif problem == "wrong binary target":
                    payload = payload.replace(PDM_TARGET.encode(), b"X" * len(PDM_TARGET))
                    self.manifest["images"]["pdm"]["sha256"] = sha256(payload).hexdigest()
                else:
                    payload = payload[:-1] + b"X"
                (self.bundle / "pdm.bin").write_bytes(payload)
                (self.bundle / "manifest.json").write_text(json.dumps(self.manifest))
                bundle = FirmwareBundle(self.bundle, SEMVER)
                self.assertEqual(set(bundle.images), {"ctrl", "w1p"})
                self.assertEqual("pdm" in bundle.monitor_errors, problem != "absent")
                server = self.server()
                server.w1p_gate.select_controller("127.0.0.1")
                server.w1p_gate.observe("127.0.0.1", server.w1p_gate._clock() + 3.5)
                self.assertEqual(get(server, "/firmware/pdm/manifest")[0], 404)
                self.assertEqual(get(server, "/firmware/ctrl/image"), (200, self.apps[0]))
                self.assertEqual(get(server, "/firmware/w1p/image"), (200, self.apps[1]))
                server.close()

    def test_monitor_routes_are_independent_of_the_edgebox_gate(self):
        self.assertEqual((AUTHORITY_PORT, PREVIOUS_NETWORK_PORT, LEGACY_AUTHORITY_PORT), (5760, 5000, 5088))
        for pattern in ("HV_P2P_CTRL_EDGEBOX_*", "HV_P2P_W1P_EDGEBOX_*", "HV_P2P_PDM_*"):
            header = next(ROOT.glob(pattern)) / "HV_P2P_SRVR_Authority_OTA.h"
            self.assertIn(f"AUTHORITY_PORT = {AUTHORITY_PORT};", header.read_text())
        pdm_source = (PDM / "pdm_app.cpp").read_text()
        self.assertIn(f"DEVICE_HTTP_PORT = {PDM_HTTP_PORT};", pdm_source)
        self.assertIn('server.on("/api/firmware/check", HTTP_POST, handleFirmwareCheck);', pdm_source)
        self.assertIn('requestPdmOta(server.client().remoteIP(), server.client().localIP())', pdm_source)
        self.assertIn('doc["fw_authority_port"] = pdmOtaAuthorityPort();', pdm_source)
        self.assertIn('pdmOtaAuthorityPort() { return HVP2PAuthorityOTA::AUTHORITY_PORT; }',
                      (PDM / "pdm_ota.cpp").read_text())
        server = self.server(legacy_ports=(0, 0))
        server.w1p_gate.select_controller("127.0.0.1")
        path = "/firmware/pdm"
        status, body = get(server, path + "/manifest")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["target"], PDM_TARGET)
        self.assertEqual(json.loads(body)["version"], SEMVER)
        self.assertEqual(server.monitor_activity("pdm", "127.0.0.1"), {"manifest": (server.port, 200)})
        self.assertEqual(len(server.legacy_ports), 2)
        for port in (server.port, *server.legacy_ports):
            self.assertEqual(get(server, path + "/manifest", port=port), (status, body))
            self.assertEqual(get(server, path + "/image", port=port)[0], 403)

        server.select_monitor_peer("pdm", "127.0.0.1")
        self.assertEqual(get(server, path + "/permit"), (200, f"{SEMVER} {sha256(self.apps[2]).hexdigest()}\n".encode()))
        for port in (server.port, *server.legacy_ports):
            self.assertEqual(get(server, path + "/image", port=port), (200, self.apps[2]))
            self.assertEqual(get(server, path + "/image", source="127.0.0.2", port=port)[0], 403)
        self.assertEqual(server.monitor_activity("pdm", "127.0.0.2")["image"], (server.legacy_ports[-1], 403))
        self.assertEqual(get(server, "/firmware/w1p/image")[0], 409)
        server.select_monitor_peer("pdm", "127.0.0.2")
        self.assertEqual(get(server, path + "/permit")[0], 403)
        self.assertEqual(get(server, path + "/image", source="127.0.0.2"), (200, self.apps[2]))
        server.w1p_gate.observe("127.0.0.1", server.w1p_gate._clock() + 3.5)
        self.assertEqual(get(server, "/firmware/w1p/image"), (200, self.apps[1]))

    def test_optional_wsi_image_has_its_own_verified_update_route(self):
        metadata = self.bundle / "manifest.json"
        doc = json.loads(metadata.read_text())
        image = fixture_image("WSI", PDM_TARGET)
        (self.bundle / "wsi.bin").write_bytes(image)
        doc["images"]["wsi"] = dict(file="wsi.bin", role="WSI", target=PDM_TARGET, version=SEMVER,
                                     size=len(image), sha256=sha256(image).hexdigest())
        metadata.write_text(json.dumps(doc))
        server = self.server()
        server.select_monitor_peer("pdm", "127.0.0.1")
        server.select_monitor_peer("wsi", "127.0.0.2")
        status, body = get(server, "/firmware/wsi/manifest", source="127.0.0.2")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["role"], "WSI")
        self.assertEqual(get(server, "/firmware/wsi/permit")[0], 403)
        self.assertEqual(get(server, "/firmware/wsi/permit", source="127.0.0.2"),
                         (200, f"{SEMVER} {sha256(image).hexdigest()}\n".encode()))
        self.assertEqual(get(server, "/firmware/wsi/image", source="127.0.0.2"), (200, image))
        self.assertEqual(get(server, "/firmware/pdm/image", source="127.0.0.2")[0], 403)
        self.assertEqual(get(server, "/firmware/w1p/image")[0], 409)

        doc["images"]["wsi"]["target"] = "EDGEBOX_ESP100"
        metadata.write_text(json.dumps(doc))
        bad = self.server()
        self.assertIn("wsi", bad.bundle.monitor_errors)
        self.assertEqual(get(bad, "/firmware/wsi/manifest")[0], 404)
        self.assertEqual(get(bad, "/firmware/pdm/manifest")[0], 200)

    def test_history_load_during_logging_and_reboot(self):
        device = Device()
        session = PdmSession("172.20.1.110", device.fetch)
        self.assertEqual(session.poll(), 0.05)
        session.service_labels_and_clock()
        self.assertEqual(session.summary()["labels"], list(device.names))
        self.assertEqual(session.summary()["voltages"][0], 48.25)
        self.assertEqual(session.summary()["version"], SEMVER)
        session.history_page()
        self.assertTrue(session.history_needed)
        device.add(11000, 48.0)
        device.durable = 11000
        session.poll()
        self.assertEqual(device.cursors[-1], 10000)
        session.history_page()
        self.assertFalse(session.history_needed)
        self.assertEqual([row.id for row in session.timeline.after(0)], sorted(device.samples))
        self.assertIn([EPOCH + 9500, None], session.timeline.graph(session.offsets, session.period)[0])
        device.offset = -0.5
        session.poll()
        self.assertEqual(session.timeline.count, 6)
        self.assertEqual(session.summary()["voltages"][0], 47.5)
        self.assertEqual(session.timeline.graph(session.offsets, session.period)[0][0], [EPOCH + 8500, 47.0])
        device.online = False
        with self.assertRaises(TimeoutError):
            session.poll()
        session.online = False
        self.assertFalse(session.summary()["online"])
        device.online = True
        device.boot = "newboot"
        device.generation += 1
        device.synced = False
        device.add(11500)
        with patch("pdm_client.time.time_ns", return_value=(EPOCH + device.now) * 1_000_000):
            session.poll()
            session.service_labels_and_clock()
            self.assertEqual(len(device.clock_writes), 1)
            self.assertTrue(session.summary()["estimated"])
            self.assertTrue(session.history_needed)
            session.poll()
            for _ in range(3):
                session.history_page()
        self.assertFalse(session.history_needed)
        self.assertEqual([row.id for row in session.timeline.after(0)], sorted(device.samples))
        self.assertEqual(session.summary()["labels"], list(device.names))
        self.assertEqual(session.summary()["voltages"][0], 47.0)
        self.assertTrue(session.summary()["logging"])

    def test_wrapped_ring_with_no_sd(self):
        device = Device()
        device.durable, device.sd = 0, False
        for stamp in range(11500, 150000, 500):
            device.add(stamp)
        session = PdmSession(device.address, device.fetch)
        for _ in range(7):
            self.assertEqual(session.poll(), 0.05)
        self.assertEqual(session.poll(), device.period / 1000)
        self.assertEqual([row.id for row in session.timeline.after(0)], sorted(device.samples)[-240:])
        device.add(150000)
        session.poll()
        self.assertEqual(session.cursor, 150000)
        self.assertEqual(session.timeline.count, 241)

    def test_volatile_history_first_connection_and_reboot(self):
        for device, session_type in ((Device(), PdmSession), (WindDevice(), WsiSession)):
            device.durable, device.sd = 0, False
            for stamp in range(11500, 32000, 500):
                device.add(stamp)
            session = session_type(device.address, device.fetch)
            self.assertEqual(session.poll(), 0.05)
            session.poll()
            self.assertEqual([row.id for row in session.timeline.after(0)], sorted(device.samples))
            device.samples.clear()
            device.boot = "replacement"
            for stamp in (500, 1000, 1500):
                device.add(stamp)
            session.poll()
            session.poll()
            self.assertEqual([row.id for row in session.timeline.after(0)], [500, 1000, 1500])
            previous = session.summary()
            device.samples.pop(1500)
            with self.assertRaises(ValueError):
                session.poll()
            self.assertEqual(session.summary(), previous)

    def test_partial_pages_and_missing_data(self):
        device = Device()
        session = PdmSession("172.20.1.110", device.fetch)
        session.poll()
        device.partial = True
        session.history_page()
        self.assertTrue(session.history_needed)
        self.assertIsNone(session.loading)
        device.partial = False
        device.sd = False
        session.history_retry = 0.0
        session.poll()
        session.history_page()
        self.assertEqual(session.summary()["history"], "SD history unavailable")
        device.now += 4000
        session.poll()
        self.assertFalse(session.summary()["fresh"])
        for invalid in ("", "#end,2,0\n", "2,0,1,2,3,4\n#end,3,0\n",
                        "2,0,1,2,3,4\n2,0,1,2,3,4\n#end,0,0\n"):
            with self.assertRaises(ValueError):
                parse_history_page((HEADER + invalid).encode(), 10)
        history = Timeline()
        for stamp, utc in ((10, 0), (20, EPOCH - 1000), (8000, 0)):
            history.add((stamp, utc, (48.0,) * 4), (0, EPOCH))
        self.assertEqual(history.graph((0, 0, 0, 0), 500)[0],
                         [[EPOCH + 10, 48.0], [EPOCH + 20, 48.0], [EPOCH + 21, None], [EPOCH + 8000, 48.0]])

    def test_firmware_embeds_the_exact_web_assets(self):
        header = (PDM / "pdm_web_assets.h").read_text()
        for filename, symbol in ASSETS.items():
            match = re.search(rf"\b{symbol}\[\] PROGMEM = \{{([^}}]+)\}};", header)
            self.assertIsNotNone(match, symbol)
            data = bytes(int(value, 16) for value in re.findall(r"0x([0-9a-f]{2})", match[1]))
            self.assertEqual(gzip.decompress(data), (PDM / "web" / filename).read_bytes())

    def test_pdm_dashboard_uses_the_monitoring_palette_and_button_order(self):
        dashboard = (PDM / "web" / "index.html").read_text()
        actions = re.search(r'<div class="status-actions">(.*?)</div>', dashboard, re.S)
        self.assertIsNotNone(actions)
        self.assertEqual(re.findall(r'id="(btn-[a-z-]+)"', actions[1]),
                         ["btn-lan-settings", "btn-wifi-settings", "btn-open-web", "btn-log-settings"])
        qml = ROOT / f"SRVR_GitHub_v{VER}" / "qml"
        panel = (qml / "components" / "Panel.qml").read_text()
        main = (qml / "Main.qml").read_text()
        for name, qml_text, property_name in (("panel", panel, "color"), ("border", panel, "border.color"),
                                              ("background", main, "bg"), ("cyan", main, "blue")):
            colour = re.search(rf'{re.escape(property_name)}: "(#[a-f0-9]{{6}})"', qml_text)[1]
            self.assertIn(f"--{name}: {colour};", dashboard)
        app = (PDM / "pdm_app.cpp").read_text()
        self.assertIn('server.on("/index_ios.html", HTTP_GET, [] { serveAsset(PdmWeb::index,', app)


if __name__ == "__main__":
    unittest.main(verbosity=2)
