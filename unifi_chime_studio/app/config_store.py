"""Universal configuration, sound library, preset, schedule, and log storage.

All sensitive credentials and user-specific settings are stored strictly at
runtime inside DATA_DIR (default `/data` in Home Assistant OS), never in code.
"""

from __future__ import annotations

import copy
import json
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


HA_OPTIONS_FILE = Path("/data/options.json")

DEFAULT_SETTINGS: dict[str, Any] = {
    "protect_host": "",
    "verify_ssl": False,
    "api_key": "",
    "username": "",
    "password": "",
    "custom_doorbell_tone_path": "",
    "custom_upload_endpoint": "",
    "mqtt_enabled": True,
    "mqtt_auto_supervisor": True,
    "mqtt_host": "",
    "mqtt_port": 1883,
    "mqtt_username": "",
    "mqtt_password": "",
    "mqtt_topic_prefix": "unifi_chime_studio",
    "mqtt_discovery_prefix": "homeassistant",
    "scheduler_enabled": True,
    "timezone": os.environ.get("TZ", "Europe/Berlin"),
    "language": "de",
}

DEFAULT_STATE: dict[str, Any] = {
    "sounds": [],
    "presets": [],
    "schedules": [],
    "active_preset_id": None,
    "active_schedule_id": None,
    "manual_override": False,
    "last_schedule_key": None,
    "last_applied_at": None,
    "ringtone_cache": [],
    "devices_cache": {"chimes": [], "doorbells": []},
    "logs": [],
}

MAX_LOG_ENTRIES = 120


class ConfigStore:
    """Thread-safe JSON persistence for universal runtime config & state."""

    def __init__(self, data_dir: Path | None = None) -> None:
        self._lock = threading.RLock()
        self.data_dir = Path(data_dir) if data_dir is not None else Path(os.environ.get("DATA_DIR", "/data"))
        self.audio_dir = self.data_dir / "audio"
        self.raw_audio_dir = self.audio_dir / "raw"
        self.export_audio_dir = self.audio_dir / "exports"
        self.settings_file = self.data_dir / "settings.json"
        self.state_file = self.data_dir / "state.json"

        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.raw_audio_dir.mkdir(parents=True, exist_ok=True)
        self.export_audio_dir.mkdir(parents=True, exist_ok=True)

        # Tighten permissions on existing settings.json containing secrets
        if self.settings_file.exists():
            try:
                os.chmod(self.settings_file, 0o600)
            except OSError:
                pass

        self._settings = self._load_settings()
        self._state = self._load_state()

    def _read_json(self, path: Path) -> dict[str, Any]:
        if not path.exists():
            return {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _atomic_write(self, path: Path, payload: dict[str, Any], mode: int | None = None) -> None:
        tmp = path.with_suffix(path.suffix + ".tmp")
        encoded = json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
        if mode is not None:
            fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
            try:
                os.write(fd, encoded)
            finally:
                os.close(fd)
            try:
                os.chmod(tmp, mode)
            except OSError:
                pass
        else:
            tmp.write_bytes(encoded)
        tmp.replace(path)

    def _load_settings(self) -> dict[str, Any]:
        merged = dict(DEFAULT_SETTINGS)
        # Allow optional seed values from HA App options.json (if present)
        if HA_OPTIONS_FILE.exists():
            ha_opts = self._read_json(HA_OPTIONS_FILE)
            for key in ("timezone", "language", "mqtt_enabled", "mqtt_auto_supervisor", "scheduler_enabled"):
                if key in ha_opts and ha_opts[key] not in (None, ""):
                    merged[key] = ha_opts[key]
        saved = self._read_json(self.settings_file)
        merged.update(saved)
        return merged

    def _load_state(self) -> dict[str, Any]:
        merged = copy.deepcopy(DEFAULT_STATE)
        saved = self._read_json(self.state_file)
        merged.update(saved)
        return merged

    def get_settings(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._settings)

    def get_public_settings(self) -> dict[str, Any]:
        """Return settings with secrets masked so credentials never leak to UI."""
        with self._lock:
            s = dict(self._settings)
            return {
                "protect_host": s.get("protect_host", ""),
                "verify_ssl": bool(s.get("verify_ssl", False)),
                "has_api_key": bool(s.get("api_key")),
                "username": s.get("username", ""),
                "has_password": bool(s.get("password")),
                "custom_doorbell_tone_path": s.get("custom_doorbell_tone_path", ""),
                "custom_upload_endpoint": s.get("custom_upload_endpoint", ""),
                "mqtt_enabled": bool(s.get("mqtt_enabled", True)),
                "mqtt_auto_supervisor": bool(s.get("mqtt_auto_supervisor", True)),
                "mqtt_host": s.get("mqtt_host", ""),
                "mqtt_port": int(s.get("mqtt_port", 1883)),
                "mqtt_username": s.get("mqtt_username", ""),
                "has_mqtt_password": bool(s.get("mqtt_password")),
                "mqtt_topic_prefix": s.get("mqtt_topic_prefix", "unifi_chime_studio"),
                "mqtt_discovery_prefix": s.get("mqtt_discovery_prefix", "homeassistant"),
                "scheduler_enabled": bool(s.get("scheduler_enabled", True)),
                "timezone": s.get("timezone", "Europe/Berlin"),
                "language": s.get("language", "de"),
            }

    def update_settings(self, updates: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            secret_fields = {"api_key", "password", "mqtt_password"}
            for key, value in updates.items():
                if key not in DEFAULT_SETTINGS:
                    continue
                # Preserve existing secret if UI sent empty/None, allow explicit clear via "__CLEAR__"
                if key in secret_fields:
                    if value == "__CLEAR__":
                        self._settings[key] = ""
                    elif value:
                        self._settings[key] = str(value).strip()
                    continue
                if key == "protect_host" and isinstance(value, str):
                    host = value.strip().rstrip("/")
                    if host and not host.startswith(("http://", "https://")):
                        host = f"https://{host}"
                    self._settings[key] = host
                elif key == "mqtt_port":
                    port = int(value or 1883)
                    if not (1 <= port <= 65535):
                        raise ValueError("MQTT Port muss zwischen 1 und 65535 liegen.")
                    self._settings[key] = port
                else:
                    self._settings[key] = value
            self._atomic_write(self.settings_file, self._settings, mode=0o600)
            return self.get_public_settings()

    def get_state(self) -> dict[str, Any]:
        with self._lock:
            return copy.deepcopy(self._state)

    def get_ringtones(self) -> list[dict[str, Any]]:
        """Lightweight getter for cached ringtones without copying logs or presets."""
        with self._lock:
            return copy.deepcopy(self._state.get("ringtone_cache") or [])

    def get_devices(self) -> dict[str, list[dict[str, Any]]]:
        """Lightweight getter for cached devices."""
        with self._lock:
            return copy.deepcopy(self._state.get("devices_cache") or {"chimes": [], "doorbells": []})

    def get_active_status(self) -> dict[str, Any]:
        """Lightweight getter for active preset/schedule tracking fields."""
        with self._lock:
            return {
                "active_preset_id": self._state.get("active_preset_id"),
                "active_schedule_id": self._state.get("active_schedule_id"),
                "manual_override": bool(self._state.get("manual_override", False)),
                "last_schedule_key": self._state.get("last_schedule_key"),
                "last_applied_at": self._state.get("last_applied_at"),
            }

    def _save_state(self) -> None:
        self._atomic_write(self.state_file, self._state)

    # --- Sound library ---

    def list_sounds(self) -> list[dict[str, Any]]:
        with self._lock:
            return copy.deepcopy(self._state.get("sounds", []))

    def get_sound(self, sound_id: str) -> dict[str, Any] | None:
        with self._lock:
            for item in self._state.get("sounds", []):
                if item.get("id") == sound_id:
                    return copy.deepcopy(item)
            return None

    def upsert_sound(self, record: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            sounds = self._state.setdefault("sounds", [])
            sid = record.get("id") or str(uuid.uuid4())[:12]
            item = copy.deepcopy(record)
            item["id"] = sid
            item.setdefault("created_at", datetime.now(timezone.utc).isoformat())
            for idx, existing in enumerate(sounds):
                if existing.get("id") == sid:
                    sounds[idx] = item
                    self._save_state()
                    return copy.deepcopy(item)
            sounds.insert(0, item)
            self._save_state()
            return copy.deepcopy(item)

    def delete_sound(self, sound_id: str) -> dict[str, Any] | None:
        with self._lock:
            sounds = self._state.setdefault("sounds", [])
            for idx, existing in enumerate(sounds):
                if existing.get("id") == sound_id:
                    removed = sounds.pop(idx)
                    self._save_state()
                    return removed
            return None

    # --- Presets ---

    def list_presets(self) -> list[dict[str, Any]]:
        with self._lock:
            return copy.deepcopy(self._state.get("presets", []))

    def get_preset(self, preset_id: str) -> dict[str, Any] | None:
        with self._lock:
            for p in self._state.get("presets", []):
                if p.get("id") == preset_id:
                    return copy.deepcopy(p)
            return None

    def upsert_preset(self, preset: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            presets = self._state.setdefault("presets", [])
            pid = preset.get("id") or str(uuid.uuid4())[:10]
            item = copy.deepcopy(preset)
            item["id"] = pid
            item["updated_at"] = datetime.now(timezone.utc).isoformat()

            # Enforce single default preset invariant
            if item.get("is_default"):
                for existing in presets:
                    if existing.get("id") != pid and existing.get("is_default"):
                        existing["is_default"] = False

            for idx, existing in enumerate(presets):
                if existing.get("id") == pid:
                    presets[idx] = item
                    self._save_state()
                    return copy.deepcopy(item)
            presets.append(item)
            self._save_state()
            return copy.deepcopy(item)

    def delete_preset(self, preset_id: str) -> bool:
        with self._lock:
            presets = self._state.setdefault("presets", [])
            before = len(presets)
            self._state["presets"] = [p for p in presets if p.get("id") != preset_id]

            removed_schedule_ids: set[str] = set()
            kept_schedules: list[dict[str, Any]] = []
            for sc in self._state.get("schedules", []):
                if sc.get("preset_id") == preset_id:
                    if sc.get("id"):
                        removed_schedule_ids.add(str(sc["id"]))
                else:
                    kept_schedules.append(sc)
            self._state["schedules"] = kept_schedules

            if self._state.get("active_preset_id") == preset_id:
                self._state["active_preset_id"] = None
                self._state["active_schedule_id"] = None
                self._state["manual_override"] = False
                self._state["last_schedule_key"] = None
            elif self._state.get("active_schedule_id") in removed_schedule_ids:
                self._state["active_schedule_id"] = None
                self._state["last_schedule_key"] = None

            changed = len(self._state["presets"]) != before
            if changed:
                self._save_state()
            return changed

    # --- Schedules ---

    def list_schedules(self) -> list[dict[str, Any]]:
        with self._lock:
            return copy.deepcopy(self._state.get("schedules", []))

    def upsert_schedule(self, schedule: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            schedules = self._state.setdefault("schedules", [])
            sid = schedule.get("id") or str(uuid.uuid4())[:10]
            item = copy.deepcopy(schedule)
            item["id"] = sid
            item.setdefault("enabled", True)
            item.setdefault("priority", 10)
            for idx, existing in enumerate(schedules):
                if existing.get("id") == sid:
                    schedules[idx] = item
                    self._save_state()
                    return copy.deepcopy(item)
            schedules.append(item)
            self._save_state()
            return copy.deepcopy(item)

    def delete_schedule(self, schedule_id: str) -> bool:
        with self._lock:
            schedules = self._state.setdefault("schedules", [])
            before = len(schedules)
            self._state["schedules"] = [s for s in schedules if s.get("id") != schedule_id]
            if self._state.get("active_schedule_id") == schedule_id:
                self._state["active_schedule_id"] = None
                self._state["last_schedule_key"] = None
            changed = len(self._state["schedules"]) != before
            if changed:
                self._save_state()
            return changed

    # --- Runtime tracking & caches ---

    def set_active_status(
        self,
        preset_id: str | None,
        schedule_id: str | None = None,
        manual_override: bool = False,
        last_schedule_key: str | None = None,
    ) -> None:
        with self._lock:
            self._state["active_preset_id"] = preset_id
            self._state["active_schedule_id"] = schedule_id
            self._state["manual_override"] = bool(manual_override)
            if last_schedule_key is not None:
                self._state["last_schedule_key"] = last_schedule_key
            self._state["last_applied_at"] = datetime.now(timezone.utc).isoformat()
            self._save_state()

    def set_manual_override(self, last_schedule_key: str | None = None) -> None:
        with self._lock:
            self._state["manual_override"] = True
            if last_schedule_key is not None:
                self._state["last_schedule_key"] = last_schedule_key
            self._save_state()

    def update_protect_cache(
        self,
        chimes: list[dict[str, Any]],
        doorbells: list[dict[str, Any]],
        ringtones: list[dict[str, Any]],
    ) -> None:
        with self._lock:
            self._state["devices_cache"] = {
                "chimes": copy.deepcopy(chimes),
                "doorbells": copy.deepcopy(doorbells),
            }
            self._state["ringtone_cache"] = copy.deepcopy(ringtones)
            self._save_state()

    def add_log(self, level: str, message: str, details: str | None = None) -> None:
        with self._lock:
            logs = self._state.setdefault("logs", [])
            logs.insert(
                0,
                {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "level": level,
                    "message": message,
                    "details": details,
                },
            )
            del logs[MAX_LOG_ENTRIES:]
            self._save_state()

    def list_logs(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            return copy.deepcopy(self._state.get("logs", [])[:limit])
