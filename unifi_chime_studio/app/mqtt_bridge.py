"""Home Assistant MQTT Discovery bridge with automatic Supervisor Mosquitto detection."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
from typing import Any

import httpx
import paho.mqtt.client as mqtt

from . import APP_VERSION
from .config_store import ConfigStore
from .protect_client import UniFiProtectClient
from .scheduler import PresetScheduler

logger = logging.getLogger(__name__)


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9_]+", "_", (text or "device").lower()).strip("_") or "device"


class MqttBridge:
    """Publishes Home Assistant MQTT Discovery entities and handles HA automation commands."""

    def __init__(
        self,
        store: ConfigStore,
        protect: UniFiProtectClient,
        scheduler: PresetScheduler,
    ) -> None:
        self.store = store
        self.protect = protect
        self.scheduler = scheduler
        self._client: mqtt.Client | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._connected: bool = False
        self._last_error: str | None = None
        self._broker_info: str = ""
        self._ringtone_name_to_id: dict[str, str] = {}
        self._ringtone_id_to_name: dict[str, str] = {}
        self._preset_name_to_id: dict[str, str] = {}
        self._preset_id_to_name: dict[str, str] = {}
        self._published_discovery_topics: set[str] = set()

    @property
    def status(self) -> dict[str, Any]:
        return {
            "enabled": bool(self.store.get_settings().get("mqtt_enabled", True)),
            "connected": self._connected,
            "broker": self._broker_info,
            "last_error": self._last_error,
        }

    async def _resolve_broker_config(self) -> dict[str, Any] | None:
        cfg = self.store.get_settings()
        if not cfg.get("mqtt_enabled", True):
            return None

        # Try Home Assistant Supervisor MQTT service auto-discovery first
        sup_token = os.environ.get("SUPERVISOR_TOKEN")
        if cfg.get("mqtt_auto_supervisor", True) and sup_token:
            try:
                async with httpx.AsyncClient(timeout=8.0) as client:
                    resp = await client.get(
                        "http://supervisor/services/mqtt",
                        headers={"Authorization": f"Bearer {sup_token}"},
                    )
                    if resp.status_code == 200:
                        data = (resp.json() or {}).get("data") or {}
                        if data.get("host"):
                            return {
                                "host": data["host"],
                                "port": int(data.get("port") or 1883),
                                "username": data.get("username") or "",
                                "password": data.get("password") or "",
                                "source": "supervisor",
                            }
            except Exception as exc:
                self._last_error = f"Supervisor MQTT nicht erreichbar: {exc}"

        host = (cfg.get("mqtt_host") or "").strip()
        if not host:
            return None
        return {
            "host": host,
            "port": int(cfg.get("mqtt_port") or 1883),
            "username": cfg.get("mqtt_username") or "",
            "password": cfg.get("mqtt_password") or "",
            "source": "manual",
        }

    async def start(self) -> None:
        self._loop = asyncio.get_running_loop()
        await self.reconnect()

    async def stop(self) -> None:
        if self._client:
            try:
                prefix = self.store.get_settings().get("mqtt_topic_prefix", "unifi_chime_studio")
                self._client.publish(f"{prefix}/availability", "offline", retain=True)
                self._client.loop_stop()
                self._client.disconnect()
            except Exception as exc:
                logger.debug("MQTT disconnect cleanup ignored: %s", exc)
            self._client = None
        self._connected = False

    async def reconnect(self) -> None:
        await self.stop()
        self._last_error = None
        broker = await self._resolve_broker_config()
        if not broker:
            self._broker_info = "Nicht konfiguriert"
            return

        prefix = self.store.get_settings().get("mqtt_topic_prefix", "unifi_chime_studio")
        self._broker_info = f"{broker['host']}:{broker['port']} ({broker['source']})"

        client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=f"unifi_chime_studio_{os.getpid()}",
        )
        if broker.get("username"):
            client.username_pw_set(broker["username"], broker.get("password") or "")
        client.will_set(f"{prefix}/availability", "offline", retain=True)

        def on_connect(c: mqtt.Client, _userdata: Any, _flags: Any, reason_code: Any, _props: Any = None) -> None:
            if reason_code == 0:
                self._connected = True
                self._last_error = None
                c.publish(f"{prefix}/availability", "online", retain=True)
                c.subscribe(f"{prefix}/cmd/#")
                if self._loop:
                    asyncio.run_coroutine_threadsafe(self.publish_discovery_and_state(), self._loop)
            else:
                self._connected = False
                self._last_error = f"MQTT Verbindung abgelehnt: {reason_code}"

        def on_disconnect(_c: mqtt.Client, _userdata: Any, _flags: Any, _rc: Any, _props: Any = None) -> None:
            self._connected = False

        def on_message(_c: mqtt.Client, _userdata: Any, msg: mqtt.MQTTMessage) -> None:
            payload = msg.payload.decode("utf-8", errors="ignore").strip()
            if self._loop:
                asyncio.run_coroutine_threadsafe(self._handle_command(msg.topic, payload), self._loop)

        client.on_connect = on_connect
        client.on_disconnect = on_disconnect
        client.on_message = on_message

        try:
            client.connect_async(broker["host"], broker["port"], keepalive=60)
            client.loop_start()
            self._client = client
        except Exception as exc:
            self._last_error = f"MQTT Verbindungsfehler: {exc}"
            self._connected = False

    def _pub(self, topic: str, payload: Any, retain: bool = True) -> None:
        if not self._client or not self._connected:
            return
        body = json.dumps(payload, ensure_ascii=False) if isinstance(payload, (dict, list)) else str(payload)
        self._client.publish(topic, body, retain=retain)

    def _pub_discovery(self, topic: str, payload: dict[str, Any], active_topics: set[str]) -> None:
        active_topics.add(topic)
        self._pub(topic, payload, retain=True)

    async def publish_discovery_and_state(self) -> None:
        if not self._client or not self._connected:
            return

        cfg = self.store.get_settings()
        prefix = cfg.get("mqtt_topic_prefix", "unifi_chime_studio")
        disc = cfg.get("mqtt_discovery_prefix", "homeassistant")

        devices_cache = self.store.get_devices()
        chimes = devices_cache.get("chimes") or []
        doorbells = devices_cache.get("doorbells") or []
        ringtones = self.store.get_ringtones()
        presets = self.store.list_presets()
        schedules = self.store.list_schedules()
        active_status = self.store.get_active_status()

        # Build clean unique option labels for ringtones & presets (map ALL dual IDs -> label)
        self._ringtone_name_to_id = {}
        self._ringtone_id_to_name = {}
        rt_options: list[str] = []
        for rt in ringtones:
            label = str(rt.get("name") or rt.get("id"))
            if label in self._ringtone_name_to_id:
                label = f"{label} ({str(rt['id'])[:6]})"
            self._ringtone_name_to_id[label] = rt["id"]
            self._ringtone_id_to_name[rt["id"]] = label
            for alias_id in (
                rt.get("chime_ringtone_id"),
                rt.get("doorbell_ringtone_id"),
                rt.get("bootstrap_ringtone_id"),
                *(rt.get("all_ids") or []),
            ):
                if alias_id:
                    self._ringtone_id_to_name[str(alias_id)] = label
            rt_options.append(label)

        self._preset_name_to_id = {}
        self._preset_id_to_name = {}
        preset_options: list[str] = []
        for p in presets:
            label = str(p.get("name") or p.get("id"))
            if label in self._preset_name_to_id:
                label = f"{label} ({str(p['id'])[:5]})"
            self._preset_name_to_id[label] = p["id"]
            self._preset_id_to_name[p["id"]] = label
            preset_options.append(label)

        hub_device = {
            "identifiers": ["unifi_chime_studio_hub"],
            "name": "UniFi Chime Studio",
            "manufacturer": "UniFi Chime Studio",
            "model": "Home Assistant App",
            "sw_version": APP_VERSION,
        }
        avail = f"{prefix}/availability"
        active_topics: set[str] = set()

        # 1. Global Switch: Zeitpläne aktiv
        self._pub_discovery(
            f"{disc}/switch/unifi_chime_studio/schedules_enabled/config",
            {
                "name": "Zeitpläne aktiv",
                "unique_id": "ucs_schedules_enabled",
                "state_topic": f"{prefix}/state/schedules_enabled",
                "command_topic": f"{prefix}/cmd/schedules_enabled",
                "availability_topic": avail,
                "payload_on": "ON",
                "payload_off": "OFF",
                "icon": "mdi:calendar-clock",
                "device": hub_device,
            },
            active_topics,
        )
        self._pub(
            f"{prefix}/state/schedules_enabled",
            "ON" if cfg.get("scheduler_enabled", True) else "OFF",
        )

        # 2. Global Select: Aktives Preset
        if preset_options:
            self._pub_discovery(
                f"{disc}/select/unifi_chime_studio/active_preset/config",
                {
                    "name": "Aktives Preset",
                    "unique_id": "ucs_active_preset",
                    "state_topic": f"{prefix}/state/active_preset",
                    "command_topic": f"{prefix}/cmd/active_preset",
                    "availability_topic": avail,
                    "options": preset_options,
                    "icon": "mdi:music-box-multiple",
                    "device": hub_device,
                },
                active_topics,
            )
            active_pid = active_status.get("active_preset_id")
            if active_pid and active_pid in self._preset_id_to_name:
                self._pub(f"{prefix}/state/active_preset", self._preset_id_to_name[active_pid])

        # 3. Global Sensor: Aktiver Zeitplan
        self._pub_discovery(
            f"{disc}/sensor/unifi_chime_studio/active_schedule/config",
            {
                "name": "Aktiver Zeitplan",
                "unique_id": "ucs_active_schedule",
                "state_topic": f"{prefix}/state/active_schedule",
                "availability_topic": avail,
                "icon": "mdi:calendar-star",
                "device": hub_device,
            },
            active_topics,
        )
        active_sid = active_status.get("active_schedule_id")
        sched_name = "Keiner (Standard)"
        for sc in schedules:
            if sc.get("id") == active_sid:
                sched_name = sc.get("name") or sched_name
                break
        self._pub(f"{prefix}/state/active_schedule", sched_name)

        # 4. Per-Chime Ringtone Select + Test Button
        for ch in chimes:
            cid = ch["id"]
            cslug = _slug(cid)
            ch_device = {
                "identifiers": [f"ucs_chime_{cid}"],
                "name": ch.get("name") or f"Chime {cid[:6]}",
                "manufacturer": "Ubiquiti (via Chime Studio)",
                "model": ch.get("model") or "Smart Chime",
                "via_device": "unifi_chime_studio_hub",
            }
            if rt_options:
                self._pub_discovery(
                    f"{disc}/select/unifi_chime_studio/chime_{cslug}_tone/config",
                    {
                        "name": "Klingelton",
                        "unique_id": f"ucs_chime_{cslug}_tone",
                        "state_topic": f"{prefix}/state/chime/{cid}/tone",
                        "command_topic": f"{prefix}/cmd/chime/{cid}/tone",
                        "availability_topic": avail,
                        "options": rt_options,
                        "icon": "mdi:bell-ring",
                        "device": ch_device,
                    },
                    active_topics,
                )
                rs = ch.get("ring_settings") or []
                cur_rt = rs[0].get("ringtoneId") if rs else None
                if cur_rt and cur_rt in self._ringtone_id_to_name:
                    self._pub(f"{prefix}/state/chime/{cid}/tone", self._ringtone_id_to_name[cur_rt])

            self._pub_discovery(
                f"{disc}/button/unifi_chime_studio/chime_{cslug}_test/config",
                {
                    "name": "Klingelton testen",
                    "unique_id": f"ucs_chime_{cslug}_test",
                    "command_topic": f"{prefix}/cmd/chime/{cid}/test",
                    "availability_topic": avail,
                    "icon": "mdi:play-circle",
                    "device": ch_device,
                },
                active_topics,
            )

        # 5. Per-Doorbell (e.g., G6 Entry) Ringtone Select (when detected or custom field configured)
        for db in doorbells:
            tc = db.get("tone_control") or {}
            if not (tc.get("supported") or cfg.get("custom_doorbell_tone_path")):
                continue
            did = db["id"]
            dslug = _slug(did)
            db_device = {
                "identifiers": [f"ucs_doorbell_{did}"],
                "name": db.get("name") or f"Doorbell {did[:6]}",
                "manufacturer": "Ubiquiti (via Chime Studio)",
                "model": db.get("model") or "UniFi Doorbell",
                "via_device": "unifi_chime_studio_hub",
            }
            if rt_options:
                self._pub_discovery(
                    f"{disc}/select/unifi_chime_studio/doorbell_{dslug}_tone/config",
                    {
                        "name": "Türklingel-Ton",
                        "unique_id": f"ucs_doorbell_{dslug}_tone",
                        "state_topic": f"{prefix}/state/doorbell/{did}/tone",
                        "command_topic": f"{prefix}/cmd/doorbell/{did}/tone",
                        "availability_topic": avail,
                        "options": rt_options,
                        "icon": "mdi:doorbell-video",
                        "device": db_device,
                    },
                    active_topics,
                )
                cur_rt = tc.get("current_ringtone_id")
                if cur_rt and cur_rt in self._ringtone_id_to_name:
                    self._pub(f"{prefix}/state/doorbell/{did}/tone", self._ringtone_id_to_name[cur_rt])

        # Retire removed discovery entities (Home Assistant removes entities on empty retained config)
        stale_topics = self._published_discovery_topics - active_topics
        for stale in stale_topics:
            self._pub(stale, "", retain=True)
        self._published_discovery_topics = active_topics

    async def _handle_command(self, topic: str, payload: str) -> None:
        prefix = self.store.get_settings().get("mqtt_topic_prefix", "unifi_chime_studio")
        sub = topic.removeprefix(f"{prefix}/cmd/")
        try:
            if sub == "schedules_enabled":
                enabled = payload.upper() in ("ON", "TRUE", "1")
                self.store.update_settings({"scheduler_enabled": enabled})
                self.store.add_log("info", f"Zeitpläne via MQTT {'aktiviert' if enabled else 'deaktiviert'}")
                await self.publish_discovery_and_state()
                if enabled:
                    await self.scheduler.evaluate_once(force=True)
            elif sub == "active_preset":
                pid = self._preset_name_to_id.get(payload) or payload
                await self.scheduler.apply_preset(pid, reason="MQTT")
            elif sub.startswith("chime/") and sub.endswith("/tone"):
                chime_id = sub.split("/")[1]
                rt_id = self._ringtone_name_to_id.get(payload) or payload
                await self.protect.set_chime_ring_setting(chime_id=chime_id, camera_id=None, ringtone_id=rt_id)
                self.store.set_manual_override(self.scheduler.current_schedule_key())
                await self.protect.discover()
                await self.publish_discovery_and_state()
            elif sub.startswith("chime/") and sub.endswith("/test"):
                chime_id = sub.split("/")[1]
                await self.protect.play_chime_test(chime_id=chime_id)
            elif sub.startswith("doorbell/") and sub.endswith("/tone"):
                cam_id = sub.split("/")[1]
                rt_id = self._ringtone_name_to_id.get(payload) or payload
                await self.protect.set_doorbell_tone(camera_id=cam_id, ringtone_id=rt_id)
                self.store.set_manual_override(self.scheduler.current_schedule_key())
                await self.protect.discover()
                await self.publish_discovery_and_state()
        except Exception as exc:
            self.store.add_log("error", f"MQTT Befehl fehlgeschlagen ({sub})", str(exc))
