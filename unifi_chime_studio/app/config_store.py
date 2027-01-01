"""Universal configuration, sound library, preset, schedule, and log storage.

All sensitive credentials and user-specific settings are stored strictly at
runtime inside DATA_DIR (default `/data` in Home Assistant OS), never in code.
"""

from __future__ import annotations

import copy
import json
import os
import shutil
import threading
import uuid
from datetime import UTC, datetime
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
        except (OSError, json.JSONDecodeError):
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
                elif key == "language":
                    lang = str(value or "de").strip().lower()
                    self._settings[key] = "en" if lang == "en" else "de"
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
            item.setdefault("created_at", datetime.now(UTC).isoformat())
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
            item["updated_at"] = datetime.now(UTC).isoformat()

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
            self._state["last_applied_at"] = datetime.now(UTC).isoformat()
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
                    "timestamp": datetime.now(UTC).isoformat(),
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

    # --- Storage & Protect slot metrics ---

    @staticmethod
    def _dir_bytes(directory: Path) -> int:
        total = 0
        if not directory.exists():
            return 0
        for entry in directory.iterdir():
            if entry.is_file():
                try:
                    total += entry.stat().st_size
                except OSError:
                    pass
        return total

    def get_storage_stats(self) -> dict[str, Any]:
        """Compute Home Assistant /data disk usage and Chime Studio app footprint."""
        with self._lock:
            sound_count = len(self._state.get("sounds", []))

        usage = shutil.disk_usage(self.data_dir)
        raw_bytes = self._dir_bytes(self.raw_audio_dir)
        export_bytes = self._dir_bytes(self.export_audio_dir)
        config_bytes = 0
        for meta_file in (self.settings_file, self.state_file):
            if meta_file.exists():
                try:
                    config_bytes += meta_file.stat().st_size
                except OSError:
                    pass

        app_total = raw_bytes + export_bytes + config_bytes
        used_pct = round((usage.used / usage.total) * 100.0, 1) if usage.total > 0 else 0.0
        status = "critical" if used_pct >= 90.0 else ("warn" if used_pct >= 75.0 else "ok")

        return {
            "data_dir": str(self.data_dir),
            "disk_total_bytes": usage.total,
            "disk_used_bytes": usage.used,
            "disk_free_bytes": usage.free,
            "disk_used_percent": used_pct,
            "app_total_bytes": app_total,
            "raw_audio_bytes": raw_bytes,
            "export_mp3_bytes": export_bytes,
            "config_state_bytes": config_bytes,
            "sound_count": sound_count,
            "status": status,
        }

    def get_protect_slot_stats(self, max_slots: int = 10) -> dict[str, Any]:
        """Summarize UniFi Protect ringtone slot occupancy (Smart Chime limit: 10 slots)."""
        with self._lock:
            ringtones = list(self._state.get("ringtone_cache") or [])

        total = len(ringtones)
        default_count = sum(1 for r in ringtones if r.get("is_default"))
        custom_count = total - default_count
        effective_max = max(max_slots, total)
        free_slots = max(0, effective_max - total)
        status = "full" if total >= max_slots else ("warn" if total >= max_slots - 2 else "ok")

        return {
            "total": total,
            "default_count": default_count,
            "custom_count": custom_count,
            "max_slots": effective_max,
            "recommended_max": max_slots,
            "free_slots": free_slots,
            "is_full": total >= max_slots,
            "status": status,
        }

    def find_ringtone_usage(self, ringtone: dict[str, Any]) -> dict[str, list[str]]:
        """Check whether a Protect ringtone is referenced by active devices or saved presets."""
        candidate_ids: set[str] = set()
        for key in ("id", "chime_ringtone_id", "doorbell_ringtone_id", "bootstrap_ringtone_id"):
            val = ringtone.get(key)
            if val:
                candidate_ids.add(str(val))
        for aid in ringtone.get("all_ids") or []:
            if aid:
                candidate_ids.add(str(aid))

        used_chimes: list[str] = []
        used_doorbells: list[str] = []
        used_presets: list[str] = []

        with self._lock:
            devices = self._state.get("devices_cache") or {}
            for ch in devices.get("chimes") or []:
                for rs in ch.get("ring_settings") or []:
                    if str(rs.get("ringtoneId") or "") in candidate_ids:
                        used_chimes.append(str(ch.get("name") or ch.get("id")))
                        break
            for db in devices.get("doorbells") or []:
                tc = db.get("tone_control") or {}
                if str(tc.get("current_ringtone_id") or "") in candidate_ids:
                    used_doorbells.append(str(db.get("name") or db.get("id")))
            for preset in self._state.get("presets") or []:
                matched = any(
                    str(c.get("ringtone_id") or "") in candidate_ids for c in (preset.get("chimes") or [])
                ) or any(
                    str(d.get("ringtone_id") or "") in candidate_ids for d in (preset.get("doorbells") or [])
                )
                if matched:
                    used_presets.append(str(preset.get("name") or preset.get("id")))

        return {
            "chimes": sorted(set(used_chimes)),
            "doorbells": sorted(set(used_doorbells)),
            "presets": sorted(set(used_presets)),
        }

    def clear_sound_protect_ref(self, candidate_ids: set[str]) -> None:
        """Remove stale protect_ringtone_id markers from local library sounds after Protect deletion."""
        with self._lock:
            changed = False
            for sound in self._state.get("sounds", []):
                if str(sound.get("protect_ringtone_id") or "") in candidate_ids:
                    sound["protect_ringtone_id"] = None
                    changed = True
            if changed:
                self._save_state()

    # --- Preset & Schedule Backup Export / Import (strictly credential-free) ---

    def export_presets_and_schedules(self) -> dict[str, Any]:
        """Return a credential-free snapshot of presets and schedules."""
        with self._lock:
            return {
                "presets": copy.deepcopy(self._state.get("presets", [])),
                "schedules": copy.deepcopy(self._state.get("schedules", [])),
            }

    def import_presets_and_schedules(
        self,
        presets: list[dict[str, Any]],
        schedules: list[dict[str, Any]],
        mode: str = "merge",
    ) -> dict[str, int]:
        """Import presets & schedules in 'merge' or 'replace' mode while preserving referential integrity."""
        with self._lock:
            if mode == "replace":
                self._state["presets"] = []
                self._state["schedules"] = []
                self._state["active_preset_id"] = None
                self._state["active_schedule_id"] = None
                self._state["manual_override"] = False
                self._state["last_schedule_key"] = None

            now_iso = datetime.now(UTC).isoformat()
            existing_presets = self._state.setdefault("presets", [])
            preset_id_map: dict[str, str] = {}
            imported_presets = 0

            for raw_p in presets:
                item = copy.deepcopy(raw_p)
                orig_id = str(item.get("id") or "").strip()
                pid = orig_id or str(uuid.uuid4())[:10]
                item["id"] = pid
                item["updated_at"] = now_iso
                if orig_id:
                    preset_id_map[orig_id] = pid

                if item.get("is_default"):
                    for ex in existing_presets:
                        if ex.get("id") != pid and ex.get("is_default"):
                            ex["is_default"] = False

                replaced = False
                for idx, ex in enumerate(existing_presets):
                    if ex.get("id") == pid:
                        existing_presets[idx] = item
                        replaced = True
                        break
                if not replaced:
                    existing_presets.append(item)
                imported_presets += 1

            valid_preset_ids = {str(p.get("id")) for p in existing_presets if p.get("id")}
            existing_schedules = self._state.setdefault("schedules", [])
            imported_schedules = 0
            skipped_schedules = 0

            for raw_s in schedules:
                item = copy.deepcopy(raw_s)
                target_pid = preset_id_map.get(str(item.get("preset_id") or ""), str(item.get("preset_id") or ""))
                if target_pid not in valid_preset_ids:
                    skipped_schedules += 1
                    continue
                item["preset_id"] = target_pid
                sid = str(item.get("id") or "").strip() or str(uuid.uuid4())[:10]
                item["id"] = sid
                item.setdefault("enabled", True)
                item.setdefault("priority", 10)

                replaced = False
                for idx, ex in enumerate(existing_schedules):
                    if ex.get("id") == sid:
                        existing_schedules[idx] = item
                        replaced = True
                        break
                if not replaced:
                    existing_schedules.append(item)
                imported_schedules += 1

            self._save_state()
            self.add_log(
                "info",
                f"Backup importiert ({imported_presets} Presets, {imported_schedules} Zeitpläne, Modus: {mode})",
            )
            return {
                "imported_presets": imported_presets,
                "imported_schedules": imported_schedules,
                "skipped_schedules": skipped_schedules,
            }
