"""Automated verification tests for UniFi Chime Studio."""

from __future__ import annotations

import asyncio
import math
import os
import shutil
import stat
import struct
import sys
import tempfile
import types
import unittest
import wave
from datetime import datetime
from pathlib import Path
from unittest.mock import AsyncMock

APP_ROOT = Path(__file__).resolve().parents[1] / "unifi_chime_studio"
sys.path.insert(0, str(APP_ROOT))

# Allow pure-logic unit tests to run even on minimal hosts without httpx installed
try:
    import httpx  # noqa: F401

    HAS_HTTPX = True
except ModuleNotFoundError:
    HAS_HTTPX = False
    _stub = types.ModuleType("httpx")
    _stub.Cookies = dict
    _stub.AsyncClient = object
    _stub.Response = object
    _stub.HTTPError = Exception
    _stub.TimeoutException = TimeoutError
    sys.modules["httpx"] = _stub

from app import APP_VERSION  # noqa: E402
from app.audio_studio import AudioStudio, sanitize_protect_name, validate_external_url  # noqa: E402
from app.config_store import ConfigStore  # noqa: E402
from app.protect_client import (  # noqa: E402
    UniFiProtectClient,
    _extract_uploaded_ringtone_id,
    sanitize_for_diagnostics,
)
from app.scheduler import (  # noqa: E402
    PresetScheduler,
    schedule_matches_now,
    validate_schedule_date,
    validate_schedule_time,
)


def make_test_wav(path: Path, duration_sec: float = 2.0, freq: float = 440.0) -> None:
    sample_rate = 44100
    n_samples = int(sample_rate * duration_sec)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(n_samples):
            val = int(16000 * math.sin(2.0 * math.pi * freq * i / sample_rate))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(bytes(frames))


class TestUniFiChimeStudio(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = Path(tempfile.mkdtemp(prefix="ucs_test_"))
        self.store = ConfigStore(data_dir=self.tmpdir)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_app_version_loaded_from_config_yaml(self) -> None:
        cfg_text = (APP_ROOT / "config.yaml").read_text(encoding="utf-8")
        self.assertIn(f'version: "{APP_VERSION}"', cfg_text)

    def test_universal_settings_secret_masking_and_file_permissions(self) -> None:
        pub = self.store.update_settings(
            {
                "protect_host": "192.168.1.1/",
                "api_key": "super-secret-api-key",
                "username": "chime-app",
                "password": "super-secret-password",
            }
        )
        self.assertEqual(pub["protect_host"], "https://192.168.1.1")
        self.assertTrue(pub["has_api_key"])
        self.assertTrue(pub["has_password"])
        self.assertNotIn("api_key", pub)
        self.assertNotIn("password", pub)

        # settings.json must be restricted to owner read/write (0o600) on POSIX
        if os.name == "posix":
            mode = stat.S_IMODE(self.store.settings_file.stat().st_mode)
            self.assertEqual(mode, 0o600)

        # Updating another setting preserves stored secrets
        pub2 = self.store.update_settings({"verify_ssl": True, "api_key": ""})
        self.assertTrue(pub2["has_api_key"])
        self.assertEqual(self.store.get_settings()["api_key"], "super-secret-api-key")

        # Explicit clear works
        pub3 = self.store.update_settings({"api_key": "__CLEAR__"})
        self.assertFalse(pub3["has_api_key"])

    def test_schedule_matching_seasonal_cross_year_and_overnight(self) -> None:
        xmas = {
            "enabled": True,
            "recurring": True,
            "start_date": "12-01",
            "end_date": "12-26",
            "priority": 20,
        }
        self.assertTrue(schedule_matches_now(xmas, datetime(2026, 12, 24, 15, 0)))
        self.assertFalse(schedule_matches_now(xmas, datetime(2026, 12, 27, 15, 0)))

        new_year = {
            "enabled": True,
            "recurring": True,
            "start_date": "12-30",
            "end_date": "01-02",
            "priority": 25,
        }
        self.assertTrue(schedule_matches_now(new_year, datetime(2026, 12, 31, 23, 30)))
        self.assertTrue(schedule_matches_now(new_year, datetime(2027, 1, 1, 10, 0)))
        self.assertFalse(schedule_matches_now(new_year, datetime(2027, 1, 3, 10, 0)))

        quiet = {
            "enabled": True,
            "recurring": True,
            "start_date": "",
            "end_date": "",
            "start_time": "22:00",
            "end_time": "07:00",
            "priority": 50,
        }
        self.assertTrue(schedule_matches_now(quiet, datetime(2026, 12, 24, 23, 15)))
        self.assertTrue(schedule_matches_now(quiet, datetime(2026, 12, 25, 6, 30)))
        self.assertFalse(schedule_matches_now(quiet, datetime(2026, 12, 25, 12, 0)))

    def test_schedule_date_and_time_validation(self) -> None:
        self.assertEqual(validate_schedule_date("12-1", recurring=True), "12-01")
        self.assertEqual(validate_schedule_date("02-29", recurring=True), "02-29")
        self.assertEqual(validate_schedule_date("2026-12-24", recurring=False), "2026-12-24")
        self.assertEqual(validate_schedule_time("7:5"), "07:05")
        self.assertEqual(validate_schedule_time("22:00"), "22:00")

        for bad_date in ("13-01", "02-30", "04-31", "00-10", "not-a-date"):
            with self.assertRaises(ValueError):
                validate_schedule_date(bad_date, recurring=True)
        with self.assertRaises(ValueError):
            validate_schedule_date("12-24", recurring=False)

        for bad_time in ("24:00", "12:60", "-1:00", "abc"):
            with self.assertRaises(ValueError):
                validate_schedule_time(bad_time)

    def test_scheduler_priority_preset_application_and_delete_cleanup(self) -> None:
        p_std = self.store.upsert_preset(
            {
                "name": "Standard",
                "is_default": True,
                "chimes": [{"chime_id": "ch1", "camera_id": "cam1", "ringtone_id": "rt_std", "volume": 80, "repeat_times": 1}],
                "doorbells": [{"camera_id": "cam1", "ringtone_id": "rt_std", "ring_volume": 30}],
            }
        )
        p_xmas = self.store.upsert_preset(
            {
                "name": "Weihnachten",
                "is_default": False,
                "chimes": [{"chime_id": "ch1", "camera_id": "cam1", "ringtone_id": "rt_xmas", "volume": 95, "repeat_times": 2}],
                "doorbells": [{"camera_id": "cam1", "ringtone_id": "rt_xmas", "ring_volume": 40}],
            }
        )
        self.store.upsert_schedule(
            {
                "name": "Weihnachten",
                "preset_id": p_xmas["id"],
                "recurring": True,
                "start_date": "12-01",
                "end_date": "12-26",
                "priority": 20,
                "enabled": True,
            }
        )

        protect = UniFiProtectClient(self.store)
        protect.set_chime_ring_setting = AsyncMock(return_value={"success": True})
        protect.set_doorbell_tone = AsyncMock(return_value={"success": True})
        sched = PresetScheduler(self.store, protect)

        sc, pr = sched.resolve_active_schedule(datetime(2026, 12, 24, 14, 0))
        self.assertIsNotNone(sc)
        self.assertEqual(pr["id"], p_xmas["id"])

        sc2, pr2 = sched.resolve_active_schedule(datetime(2026, 6, 15, 14, 0))
        self.assertIsNone(sc2)
        self.assertEqual(pr2["id"], p_std["id"])

        res = asyncio.run(sched.apply_preset(p_xmas["id"], reason="GUI"))
        self.assertTrue(res["success"])
        protect.set_chime_ring_setting.assert_awaited_once()
        protect.set_doorbell_tone.assert_awaited_once()

        # Deleting the active preset cleans up active state, manual_override, and referencing schedules
        self.assertTrue(self.store.delete_preset(p_xmas["id"]))
        status = self.store.get_active_status()
        self.assertIsNone(status["active_preset_id"])
        self.assertIsNone(status["active_schedule_id"])
        self.assertFalse(status["manual_override"])
        self.assertEqual(len(self.store.list_schedules()), 0)

    def test_manual_override_stays_active_until_next_schedule_transition(self) -> None:
        self.store.update_settings({"protect_host": "https://192.168.1.1", "scheduler_enabled": True})
        p_std = self.store.upsert_preset(
            {
                "name": "Standard",
                "is_default": True,
                "chimes": [{"chime_id": "ch1", "camera_id": "cam1", "ringtone_id": "rt_std", "volume": 100, "repeat_times": 1}],
                "doorbells": [{"camera_id": "cam1", "ringtone_id": "rt_std_ogg", "ring_volume": 30, "repeat_times": 1}],
            }
        )
        p_test = self.store.upsert_preset(
            {
                "name": "Test",
                "is_default": False,
                "chimes": [{"chime_id": "ch1", "camera_id": "cam1", "ringtone_id": "rt_test", "volume": 88, "repeat_times": 2}],
                "doorbells": [{"camera_id": "cam1", "ringtone_id": "rt_test_ogg", "ring_volume": 88, "repeat_times": 2}],
            }
        )
        p_xmas = self.store.upsert_preset(
            {
                "name": "Weihnachten",
                "is_default": False,
                "chimes": [{"chime_id": "ch1", "camera_id": "cam1", "ringtone_id": "rt_xmas", "volume": 100, "repeat_times": 1}],
                "doorbells": [{"camera_id": "cam1", "ringtone_id": "rt_xmas_ogg", "ring_volume": 30, "repeat_times": 1}],
            }
        )
        self.store.upsert_schedule(
            {
                "name": "Weihnachten",
                "preset_id": p_xmas["id"],
                "recurring": True,
                "start_date": "12-01",
                "end_date": "12-26",
                "priority": 20,
                "enabled": True,
            }
        )

        protect = UniFiProtectClient(self.store)
        protect.set_chime_ring_setting = AsyncMock(return_value={"success": True})
        protect.set_doorbell_tone = AsyncMock(return_value={"success": True})
        sched = PresetScheduler(self.store, protect)

        jan1 = datetime(2027, 1, 1, 12, 0)
        # 1. Initial tick applies Standard
        asyncio.run(sched.evaluate_once(force=False, now=jan1))
        self.assertEqual(self.store.get_active_status()["active_preset_id"], p_std["id"])
        self.assertFalse(self.store.get_active_status()["manual_override"])

        # 2. User manually activates Test preset via GUI
        asyncio.run(sched.apply_preset(p_test["id"], reason="GUI", now=jan1))
        self.assertEqual(self.store.get_active_status()["active_preset_id"], p_test["id"])
        self.assertTrue(self.store.get_active_status()["manual_override"])

        # 3. Subsequent 60s tick in the SAME window MUST NOT revert Test back to Standard
        tick_res = asyncio.run(sched.evaluate_once(force=False, now=datetime(2027, 1, 1, 12, 1)))
        self.assertTrue(tick_res.get("unchanged"))
        self.assertTrue(tick_res.get("manual_override"))
        self.assertEqual(self.store.get_active_status()["active_preset_id"], p_test["id"])

        # 4. Real transition on Dec 1 automatically switches to Weihnachten and clears manual override
        asyncio.run(sched.evaluate_once(force=False, now=datetime(2027, 12, 1, 0, 1)))
        self.assertEqual(self.store.get_active_status()["active_preset_id"], p_xmas["id"])
        self.assertFalse(self.store.get_active_status()["manual_override"])

        # 5. Real transition on Dec 27 automatically returns to Standard
        asyncio.run(sched.evaluate_once(force=False, now=datetime(2027, 12, 27, 0, 1)))
        self.assertEqual(self.store.get_active_status()["active_preset_id"], p_std["id"])

    def test_protect_diagnostics_redaction_and_doorbell_detection(self) -> None:
        client = UniFiProtectClient(self.store)
        raw_g6 = {
            "id": "cam123",
            "type": "UVC G6 Entry",
            "firmwareVersion": "5.6.31",
            "mac": "AA:BB:CC:DD:EE:FF",
            "nvrMac": "11:22:33:44:55:66",
            "apMac": "22:33:44:55:66:77",
            "bssid": "33:44:55:66:77:88",
            "host": "192.168.1.50",
            "connectionHost": "192.168.1.1",
            "someUnknownNetworkField": "10.0.0.15",
            "uplinkDevice": {"uri": "https://192.168.1.1/api"},
            "speakerSettings": {"ringVolume": 30, "ringtoneId": "rt_abc123"},
            "rtspsStreams": "secret-stream-key",
        }
        detected = client._detect_doorbell_tone_info(raw_g6)
        self.assertTrue(detected["supported"])
        self.assertEqual(detected["field_path"], "speakerSettings.ringtoneId")
        self.assertEqual(detected["current_ringtone_id"], "rt_abc123")

        # G4 Doorbell Pro where ringtoneId exists as explicit null
        raw_g4_null = {
            "id": "cam_g4",
            "type": "UVC G4 Doorbell Pro",
            "speakerSettings": {"ringVolume": 60, "ringtoneId": None},
        }
        detected_g4 = client._detect_doorbell_tone_info(raw_g4_null)
        self.assertTrue(detected_g4["supported"])
        self.assertEqual(detected_g4["field_path"], "speakerSettings.ringtoneId")
        self.assertIsNone(detected_g4["current_ringtone_id"])

        sanitized = sanitize_for_diagnostics(raw_g6)
        self.assertEqual(sanitized["mac"], "**REDACTED**")
        self.assertEqual(sanitized["nvrMac"], "**REDACTED**")
        self.assertEqual(sanitized["apMac"], "**REDACTED**")
        self.assertEqual(sanitized["bssid"], "**REDACTED**")
        self.assertEqual(sanitized["host"], "**REDACTED**")
        self.assertEqual(sanitized["connectionHost"], "**REDACTED**")
        self.assertEqual(sanitized["someUnknownNetworkField"], "**REDACTED**")
        self.assertEqual(sanitized["uplinkDevice"]["uri"], "**REDACTED**")
        self.assertEqual(sanitized["rtspsStreams"], "**REDACTED**")
        self.assertEqual(sanitized["firmwareVersion"], "5.6.31")
        self.assertEqual(sanitized["speakerSettings"]["ringtoneId"], "rt_abc123")

    def test_uploaded_ringtone_id_extraction_and_session_reset(self) -> None:
        # Protect 7.x returns a list containing both .ogg and .mp3 entries
        list_resp = [
            {
                "id": "abc-123.ogg",
                "name": "abc-123.ogg",
                "metadata": {"supportedBy": ["doorbell"]},
            },
            {
                "id": "abc-123.mp3",
                "name": "abc-123.mp3",
                "metadata": {"supportedBy": ["chime", "speaker"]},
            },
        ]
        self.assertEqual(_extract_uploaded_ringtone_id(list_resp), "abc-123.mp3")
        self.assertEqual(_extract_uploaded_ringtone_id({"id": "dict-rt-1"}), "dict-rt-1")
        self.assertIsNone(_extract_uploaded_ringtone_id([]))

        client = UniFiProtectClient(self.store)
        client._csrf_token = "csrf-old"
        client._logged_in_host = "https://192.168.1.1"
        client._logged_in_user = "chime"
        client._logged_in_pw_hash = "hash"
        asyncio.run(client.reset_session())
        self.assertEqual(client._csrf_token, "")
        self.assertEqual(client._logged_in_host, "")
        self.assertEqual(client._logged_in_pw_hash, "")

    def test_dual_id_files_ringtones_resolution_for_chime_and_g6_entry(self) -> None:
        client = UniFiProtectClient(self.store)
        file_ringtones = [
            {
                "id": "6a76d60801216103e40003ef",
                "name": "Default.mp3",
                "originalName": "Default",
                "size": 209972,
                "metadata": {"isDefault": True, "supportedBy": ["chime", "speaker"]},
            },
            {
                "id": "6a76d608012d6103e40003f0",
                "name": "Default.ogg",
                "originalName": "Default",
                "size": 28798,
                "metadata": {"isDefault": True, "supportedBy": ["doorbell"]},
            },
            {
                "id": "7a4bfa60-f0e6-11b1-29e7-590471b6512b.mp3",
                "name": "7a4bfa60-f0e6-11b1-29e7-590471b6512b.mp3",
                "originalName": "all i want for christmas",
                "size": 124051,
                "metadata": {"supportedBy": ["chime", "speaker"]},
            },
            {
                "id": "7a4bfa60-f0e6-11b1-29e7-590471b6512b.ogg",
                "name": "7a4bfa60-f0e6-11b1-29e7-590471b6512b.ogg",
                "originalName": "all i want for christmas",
                "size": 57069,
                "metadata": {"supportedBy": ["doorbell"]},
            },
        ]
        bootstrap = {
            "ringtones": [
                {"id": "6a76d60802bc6103e40003fd", "name": "Default", "isDefault": True},
                {"id": "6b146d4b003e8c03e407c9e0", "name": "all i want for christmas", "isDefault": False},
            ]
        }
        ringtones = client._extract_ringtones(bootstrap, chimes=[], file_ringtones=file_ringtones)
        self.assertEqual(len(ringtones), 2)
        self.store.update_protect_cache([], [], ringtones)

        self.assertEqual(
            client.resolve_ringtone_id("6b146d4b003e8c03e407c9e0", "chime"),
            "7a4bfa60-f0e6-11b1-29e7-590471b6512b.mp3",
        )
        self.assertEqual(
            client.resolve_ringtone_id("6b146d4b003e8c03e407c9e0", "doorbell"),
            "7a4bfa60-f0e6-11b1-29e7-590471b6512b.ogg",
        )
        self.assertEqual(
            client.resolve_ringtone_id("7a4bfa60-f0e6-11b1-29e7-590471b6512b.mp3", "doorbell"),
            "7a4bfa60-f0e6-11b1-29e7-590471b6512b.ogg",
        )
        self.assertEqual(client.resolve_ringtone_id("Default", "chime"), "6a76d60801216103e40003ef")
        self.assertEqual(client.resolve_ringtone_id("Default", "doorbell"), "6a76d608012d6103e40003f0")
        self.assertEqual(client.resolve_ringtone_name("6a76d60801216103e40003ef"), "Default")

    def test_url_ssrf_guard_and_name_sanitization(self) -> None:
        self.assertEqual(sanitize_protect_name("123 jingle bells!@#"), "Tone 123 jingle bells")
        for bad in (
            "file:///etc/passwd",
            "http://localhost:8123/api",
            "http://127.0.0.1/test.mp3",
            "https://192.168.1.1/test.mp3",
            "http://supervisor/services/mqtt",
        ):
            with self.assertRaises(ValueError):
                validate_external_url(bad)

    def test_ingress_relative_paths_in_frontend(self) -> None:
        html_src = (APP_ROOT / "app" / "static" / "index.html").read_text(encoding="utf-8")
        js_src = (APP_ROOT / "app" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertNotIn('href="/static/', html_src)
        self.assertNotIn('src="/static/', html_src)
        self.assertNotIn('"/api/', js_src)
        self.assertNotIn("'/api/", js_src)
        self.assertNotIn("`/api/", js_src)
        # Activity log lives in Settings & Diagnostics, and Guide tab exists
        sched_start = html_src.index('id="tab-schedules"')
        settings_start = html_src.index('id="tab-settings"')
        guide_start = html_src.index('id="tab-guide"')
        logs_pos = html_src.index('id="logs-list"')
        self.assertTrue(settings_start < logs_pos < guide_start)
        self.assertLess(sched_start, settings_start)

    def test_mqtt_retires_removed_discovery_topics_if_paho_available(self) -> None:
        try:
            from app.mqtt_bridge import MqttBridge
        except ModuleNotFoundError:
            self.skipTest("paho-mqtt not installed on bare host")

        published: list[tuple[str, str, bool]] = []

        class FakeMqttClient:
            def publish(self, topic: str, payload: str, retain: bool = False) -> None:
                published.append((topic, payload, retain))

        protect = UniFiProtectClient(self.store)
        sched = PresetScheduler(self.store, protect)
        bridge = MqttBridge(self.store, protect, sched)
        bridge._client = FakeMqttClient()
        bridge._connected = True

        p = self.store.upsert_preset({"name": "Weihnachten", "is_default": False, "chimes": [], "doorbells": []})
        asyncio.run(bridge.publish_discovery_and_state())
        preset_topic = "homeassistant/select/unifi_chime_studio/active_preset/config"
        self.assertTrue(any(t == preset_topic and body != "" for t, body, _ in published))

        # Deleting the last preset must retire the active_preset discovery topic with empty payload
        published.clear()
        self.store.delete_preset(p["id"])
        asyncio.run(bridge.publish_discovery_and_state())
        self.assertTrue(any(t == preset_topic and body == "" and retain for t, body, retain in published))

    def test_audio_upload_and_ffmpeg_trim_if_available(self) -> None:
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            self.skipTest("ffmpeg/ffprobe not installed on host")
        wav_path = self.tmpdir / "beep.wav"
        make_test_wav(wav_path, duration_sec=2.0)
        studio = AudioStudio(self.store)
        created = asyncio.run(
            studio.save_upload("jingle.wav", wav_path.read_bytes(), title="Jingle Bells")
        )
        self.assertTrue(created["protect_ready"])
        self.assertLess(created["size_bytes"], 950 * 1024)
        trimmed = asyncio.run(
            studio.process_sound(
                created["id"],
                name="Jingle Short",
                start_sec=0.2,
                end_sec=1.2,
                fade_in=0.1,
                fade_out=0.2,
            )
        )
        self.assertAlmostEqual(trimmed["duration"], 1.0, delta=0.15)
        self.assertEqual(trimmed["name"], "Jingle Short")

    def test_fastapi_http_endpoints_if_available(self) -> None:
        if not HAS_HTTPX:
            self.skipTest("FastAPI/httpx not installed on bare host")
        try:
            from fastapi.testclient import TestClient

            from app.main import create_app
        except ModuleNotFoundError:
            self.skipTest("FastAPI not installed on bare host")

        app = create_app(data_dir=self.tmpdir)
        with TestClient(app) as client:
            r_health = client.get("/api/health")
            self.assertEqual(r_health.status_code, 200)
            self.assertEqual(r_health.json()["status"], "ok")
            self.assertEqual(r_health.json()["version"], APP_VERSION)

            r_index = client.get("/")
            self.assertEqual(r_index.status_code, 200)
            self.assertIn("UniFi Chime Studio", r_index.text)

            r_set = client.put(
                "/api/settings",
                json={"protect_host": "192.168.1.1", "api_key": "abc123", "mqtt_enabled": False},
            )
            self.assertEqual(r_set.status_code, 200)
            self.assertTrue(r_set.json()["settings"]["has_api_key"])
            self.assertEqual(r_set.json()["settings"]["protect_host"], "https://192.168.1.1")

            r_preset = client.post(
                "/api/presets",
                json={"name": "Weihnachten", "icon": "🎄", "is_default": False, "chimes": [], "doorbells": []},
            )
            self.assertEqual(r_preset.status_code, 200)
            pid = r_preset.json()["id"]

            r_sched = client.post(
                "/api/schedules",
                json={
                    "name": "Weihnachten",
                    "preset_id": pid,
                    "recurring": True,
                    "start_date": "12-01",
                    "end_date": "12-26",
                    "priority": 20,
                },
            )
            self.assertEqual(r_sched.status_code, 200)

            # Invalid date must fail validation (HTTP 422)
            r_bad_date = client.post(
                "/api/schedules",
                json={
                    "name": "Ungültig",
                    "preset_id": pid,
                    "recurring": True,
                    "start_date": "13-45",
                    "end_date": "12-26",
                },
            )
            self.assertEqual(r_bad_date.status_code, 422)

            # Schedule referencing unknown preset must return HTTP 404
            r_bad_preset = client.post(
                "/api/schedules",
                json={
                    "name": "Fehlend",
                    "preset_id": "does-not-exist",
                    "recurring": True,
                },
            )
            self.assertEqual(r_bad_preset.status_code, 404)


if __name__ == "__main__":
    unittest.main()
