"""Seasonal date-range & quiet-hours scheduler + preset applier for Chimes and Doorbells."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from .config_store import ConfigStore
from .protect_client import UniFiProtectClient

logger = logging.getLogger(__name__)


def _parse_mmdd(value: str) -> tuple[int, int] | None:
    """Parse MM-DD (or YYYY-MM-DD) and validate real calendar month/day bounds."""
    if not value:
        return None
    parts = value.strip().split("-")
    try:
        if len(parts) == 2:
            month, day = int(parts[0]), int(parts[1])
        elif len(parts) == 3:
            year, month, day = int(parts[0]), int(parts[1]), int(parts[2])
            date(year, month, day)
            return month, day
        else:
            return None
        # Validate against leap year 2024 so 02-29 is allowed while 02-30 / 13-01 are rejected
        date(2024, month, day)
        return month, day
    except ValueError:
        return None


def _parse_ymd(value: str) -> date | None:
    if not value:
        return None
    parts = value.strip().split("-")
    if len(parts) != 3:
        return None
    try:
        return date(int(parts[0]), int(parts[1]), int(parts[2]))
    except ValueError:
        return None


def _parse_hhmm(value: str) -> int | None:
    """Parse HH:MM and validate 00:00..23:59 bounds."""
    if not value:
        return None
    parts = value.strip().split(":")
    if len(parts) != 2:
        return None
    try:
        hour, minute = int(parts[0]), int(parts[1])
    except ValueError:
        return None
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    return hour * 60 + minute


def validate_schedule_date(value: str, recurring: bool) -> str:
    """Validate and normalize a schedule date string (empty allowed)."""
    cleaned = (value or "").strip()
    if not cleaned:
        return ""
    if recurring:
        parsed = _parse_mmdd(cleaned)
        if not parsed:
            raise ValueError(f"Ungültiges Datum '{cleaned}' (erwartet MM-TT, z. B. 12-24).")
        return f"{parsed[0]:02d}-{parsed[1]:02d}"
    parsed_ymd = _parse_ymd(cleaned)
    if not parsed_ymd:
        raise ValueError(f"Ungültiges Datum '{cleaned}' (erwartet JJJJ-MM-TT, z. B. 2026-12-24).")
    return parsed_ymd.isoformat()


def validate_schedule_time(value: str) -> str:
    """Validate and normalize a schedule time string HH:MM (empty allowed)."""
    cleaned = (value or "").strip()
    if not cleaned:
        return ""
    parsed = _parse_hhmm(cleaned)
    if parsed is None:
        raise ValueError(f"Ungültige Uhrzeit '{cleaned}' (erwartet HH:MM, z. B. 22:00).")
    return f"{parsed // 60:02d}:{parsed % 60:02d}"


def schedule_matches_now(schedule: dict[str, Any], now: datetime) -> bool:
    """Evaluate whether a schedule matches `now` (supports cross-year dates and overnight quiet hours)."""
    if not schedule.get("enabled", True):
        return False

    # 1. Weekday filter (0=Mon .. 6=Sun; empty = all days)
    weekdays = schedule.get("weekdays") or []
    if weekdays and now.weekday() not in [int(d) for d in weekdays]:
        return False

    # 2. Date range check (recurring MM-DD or exact YYYY-MM-DD)
    start_date = (schedule.get("start_date") or "").strip()
    end_date = (schedule.get("end_date") or "").strip()
    recurring = bool(schedule.get("recurring", True))

    if start_date and end_date:
        if recurring:
            s_md = _parse_mmdd(start_date)
            e_md = _parse_mmdd(end_date)
            if not (s_md and e_md):
                return False
            cur_md = (now.month, now.day)
            if s_md <= e_md:
                if not (s_md <= cur_md <= e_md):
                    return False
            else:
                # Wraps across New Year (e.g., 12-20 .. 01-06)
                if not (cur_md >= s_md or cur_md <= e_md):
                    return False
        else:
            s_ymd = _parse_ymd(start_date)
            e_ymd = _parse_ymd(end_date)
            if not (s_ymd and e_ymd):
                return False
            if not (s_ymd <= now.date() <= e_ymd):
                return False

    # 3. Optional time-of-day window (supports overnight e.g. 22:00 .. 07:00)
    raw_st = (schedule.get("start_time") or "").strip()
    raw_et = (schedule.get("end_time") or "").strip()
    if raw_st and raw_et:
        start_time = _parse_hhmm(raw_st)
        end_time = _parse_hhmm(raw_et)
        if start_time is None or end_time is None:
            return False
        cur_min = now.hour * 60 + now.minute
        if start_time <= end_time:
            if not (start_time <= cur_min < end_time):
                return False
        else:
            # Overnight window
            if not (cur_min >= start_time or cur_min < end_time):
                return False

    return True


class PresetScheduler:
    """Applies presets to UniFi Protect Chimes & Doorbells and evaluates active schedules every 60s."""

    def __init__(
        self,
        store: ConfigStore,
        protect: UniFiProtectClient,
        on_state_changed: Callable[[], Awaitable[None]] | None = None,
    ) -> None:
        self.store = store
        self.protect = protect
        self.on_state_changed = on_state_changed
        self._task: asyncio.Task[None] | None = None
        self._stop_event = asyncio.Event()
        self._apply_lock = asyncio.Lock()
        self._last_loop_error: str | None = None

    def start(self) -> None:
        if self._task and not self._task.done():
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(self._loop(), name="chime_scheduler")

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    def _now(self) -> datetime:
        tz_name = self.store.get_settings().get("timezone") or "Europe/Berlin"
        try:
            tz = ZoneInfo(tz_name)
        except (KeyError, ValueError, OSError):
            tz = ZoneInfo("UTC")
        return datetime.now(tz)

    def resolve_active_schedule(
        self,
        now: datetime | None = None,
    ) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        """Return (winning_schedule, target_preset) or (None, default_preset)."""
        ref = now or self._now()
        schedules = self.store.list_schedules()
        matching = [sc for sc in schedules if schedule_matches_now(sc, ref)]
        matching.sort(key=lambda s: (-int(s.get("priority", 10)), str(s.get("name", ""))))

        for sc in matching:
            preset = self.store.get_preset(sc.get("preset_id") or "")
            if preset:
                return sc, preset

        # Fallback to preset marked as default
        for preset in self.store.list_presets():
            if preset.get("is_default"):
                return None, preset

        return None, None

    def simulate(self, target_dt: datetime) -> dict[str, Any]:
        """Dry-run schedule evaluation for an arbitrary date/time without modifying Protect or state."""
        schedules = self.store.list_schedules()
        matching = [sc for sc in schedules if schedule_matches_now(sc, target_dt)]
        matching.sort(key=lambda s: (-int(s.get("priority", 10)), str(s.get("name", ""))))

        winning_schedule: dict[str, Any] | None = None
        target_preset: dict[str, Any] | None = None
        valid_matches: list[dict[str, Any]] = []

        for sc in matching:
            preset = self.store.get_preset(sc.get("preset_id") or "")
            if not preset:
                continue
            valid_matches.append(
                {
                    "id": sc.get("id"),
                    "name": sc.get("name"),
                    "priority": int(sc.get("priority", 10)),
                    "preset_id": preset.get("id"),
                    "preset_name": preset.get("name"),
                    "preset_icon": preset.get("icon") or "🎵",
                }
            )
            if winning_schedule is None:
                winning_schedule = sc
                target_preset = preset

        if target_preset is None:
            for preset in self.store.list_presets():
                if preset.get("is_default"):
                    target_preset = preset
                    break

        return {
            "timestamp": target_dt.isoformat(),
            "weekday": target_dt.weekday(),
            "winning_schedule": winning_schedule,
            "target_preset": target_preset,
            "is_default_fallback": winning_schedule is None and target_preset is not None,
            "matching_schedules": valid_matches,
        }

    @staticmethod
    def schedule_key(schedule: dict[str, Any] | None, preset: dict[str, Any] | None) -> str:
        if schedule and schedule.get("id"):
            return f"schedule:{schedule['id']}"
        if preset and preset.get("id"):
            return f"default:{preset['id']}"
        return "none"

    def current_schedule_key(self, now: datetime | None = None) -> str:
        sc, pr = self.resolve_active_schedule(now=now)
        return self.schedule_key(sc, pr)

    async def apply_preset(
        self,
        preset_id: str,
        schedule_id: str | None = None,
        reason: str = "manual",
        now: datetime | None = None,
        notify: bool = True,
    ) -> dict[str, Any]:
        preset = self.store.get_preset(preset_id)
        if not preset:
            raise KeyError(f"Preset '{preset_id}' nicht gefunden.")

        async with self._apply_lock:
            results: list[dict[str, Any]] = []
            errors: list[str] = []

            # 1. Apply Chime actions
            for ch_cfg in preset.get("chimes") or []:
                chime_id = ch_cfg.get("chime_id")
                ringtone_id = ch_cfg.get("ringtone_id")
                if not chime_id or not ringtone_id:
                    continue
                try:
                    res = await self.protect.set_chime_ring_setting(
                        chime_id=chime_id,
                        camera_id=ch_cfg.get("camera_id") or None,
                        ringtone_id=ringtone_id,
                        volume=ch_cfg.get("volume"),
                        repeat_times=ch_cfg.get("repeat_times"),
                    )
                    results.append({"type": "chime", "chime_id": chime_id, "result": res})
                except Exception as exc:
                    errors.append(f"Chime {chime_id}: {exc}")

            # 2. Apply Doorbell / G6 Entry actions (directly in UniFi Protect)
            for db_cfg in preset.get("doorbells") or []:
                camera_id = db_cfg.get("camera_id")
                ringtone_id = db_cfg.get("ringtone_id") or None
                ring_volume = db_cfg.get("ring_volume")
                repeat_times = db_cfg.get("repeat_times")
                if not camera_id or (ringtone_id is None and ring_volume is None and repeat_times is None):
                    continue
                try:
                    res = await self.protect.set_doorbell_tone(
                        camera_id=camera_id,
                        ringtone_id=ringtone_id,
                        ring_volume=ring_volume,
                        repeat_times=repeat_times,
                    )
                    results.append({"type": "doorbell", "camera_id": camera_id, "result": res})
                except Exception as exc:
                    errors.append(f"Doorbell {camera_id}: {exc}")

            is_manual = reason in ("GUI", "MQTT", "manual")
            cur_key = self.current_schedule_key(now=now)
            self.store.set_active_status(
                preset_id=preset_id,
                schedule_id=schedule_id,
                manual_override=is_manual,
                last_schedule_key=cur_key,
            )
            if errors:
                self.store.add_log(
                    "warning",
                    f"Preset '{preset.get('name')}' ({reason}) mit Hinweisen angewendet",
                    "; ".join(errors),
                )
            else:
                self.store.add_log(
                    "info",
                    f"Preset '{preset.get('name')}' erfolgreich angewendet ({reason})",
                )

            if notify and self.on_state_changed:
                try:
                    await self.on_state_changed()
                except Exception as exc:
                    logger.warning("State-changed callback failed: %s", exc)

            return {
                "success": len(errors) == 0,
                "preset": preset,
                "applied": results,
                "errors": errors,
            }

    async def evaluate_once(
        self,
        force: bool = False,
        now: datetime | None = None,
        notify: bool = True,
    ) -> dict[str, Any]:
        settings = self.store.get_settings()
        if not settings.get("scheduler_enabled", True) and not force:
            return {"skipped": True, "reason": "scheduler_disabled"}
        if not settings.get("protect_host"):
            return {"skipped": True, "reason": "protect_not_configured"}

        winning_schedule, target_preset = self.resolve_active_schedule(now=now)
        if not target_preset:
            return {"skipped": True, "reason": "no_matching_or_default_preset"}

        status = self.store.get_active_status()
        target_pid = target_preset["id"]
        target_sid = winning_schedule["id"] if winning_schedule else None
        cur_key = self.schedule_key(winning_schedule, target_preset)
        prev_key = status.get("last_schedule_key")
        manual_override = bool(status.get("manual_override", False))

        if not force:
            # Respect manual presets/changes until the active schedule window actually transitions
            if manual_override and prev_key == cur_key:
                return {
                    "unchanged": True,
                    "manual_override": True,
                    "active_preset_id": status.get("active_preset_id"),
                    "active_schedule_id": status.get("active_schedule_id"),
                }
            if status.get("active_preset_id") == target_pid and status.get("active_schedule_id") == target_sid:
                if prev_key != cur_key:
                    self.store.set_active_status(
                        preset_id=target_pid,
                        schedule_id=target_sid,
                        manual_override=False,
                        last_schedule_key=cur_key,
                    )
                return {
                    "unchanged": True,
                    "active_preset_id": target_pid,
                    "active_schedule_id": target_sid,
                }

        reason = f"Zeitplan: {winning_schedule['name']}" if winning_schedule else "Standard-Preset"
        return await self.apply_preset(
            target_pid,
            schedule_id=target_sid,
            reason=reason,
            now=now,
            notify=notify,
        )

    async def _loop(self) -> None:
        # Initial gentle wait so app starts fast
        try:
            await asyncio.wait_for(self._stop_event.wait(), timeout=10.0)
            return
        except TimeoutError:
            pass

        while not self._stop_event.is_set():
            try:
                await self.evaluate_once(force=False)
                if self._last_loop_error is not None:
                    self.store.add_log("info", "Zeitplan-Prüfung wieder erfolgreich")
                    self._last_loop_error = None
            except Exception as exc:
                err_text = str(exc)
                if err_text != self._last_loop_error:
                    self.store.add_log("error", "Zeitplan-Prüfung fehlgeschlagen", err_text)
                    self._last_loop_error = err_text
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=60.0)
            except TimeoutError:
                pass
