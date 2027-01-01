"""FastAPI entrypoint for UniFi Chime Studio (Home Assistant App with Ingress support)."""

from __future__ import annotations

import json
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any, Literal

import httpx
from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator

from . import APP_VERSION
from .audio_studio import MAX_UPLOAD_BYTES, AudioStudio, safe_filename_stem
from .config_store import ConfigStore
from .mqtt_bridge import MqttBridge
from .protect_client import UniFiProtectClient
from .scheduler import PresetScheduler, validate_schedule_date, validate_schedule_time

STATIC_DIR = Path(__file__).parent / "static"
PROTECT_CREDENTIAL_KEYS = {"protect_host", "verify_ssl", "api_key", "username", "password"}


def _map_http_error(exc: Exception) -> HTTPException:
    """Translate domain and upstream errors into accurate HTTP status codes."""
    if isinstance(exc, HTTPException):
        return exc
    if isinstance(exc, (FileNotFoundError, KeyError)):
        detail = exc.args[0] if exc.args else str(exc)
        return HTTPException(status_code=404, detail=str(detail))
    if isinstance(exc, ValueError):
        return HTTPException(status_code=400, detail=str(exc))
    if isinstance(exc, (httpx.TimeoutException, TimeoutError)):
        return HTTPException(status_code=504, detail=f"Zeitüberschreitung bei externer Anfrage: {exc}")
    if isinstance(exc, (httpx.HTTPError, RuntimeError)):
        return HTTPException(status_code=502, detail=str(exc))
    return HTTPException(status_code=500, detail=str(exc))


async def _read_upload_limited(upload: UploadFile, max_bytes: int = MAX_UPLOAD_BYTES) -> bytes:
    """Read an uploaded file in chunks and reject immediately if it exceeds `max_bytes`."""
    buf = bytearray()
    while True:
        chunk = await upload.read(65536)
        if not chunk:
            break
        buf.extend(chunk)
        if len(buf) > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"Datei überschreitet das Limit von {max_bytes // (1024 * 1024)} MB.",
            )
    return bytes(buf)


class SettingsUpdate(BaseModel):
    protect_host: str | None = None
    verify_ssl: bool | None = None
    api_key: str | None = None
    username: str | None = None
    password: str | None = None
    custom_doorbell_tone_path: str | None = None
    custom_upload_endpoint: str | None = None
    mqtt_enabled: bool | None = None
    mqtt_auto_supervisor: bool | None = None
    mqtt_host: str | None = None
    mqtt_port: int | None = Field(default=None, ge=1, le=65535)
    mqtt_username: str | None = None
    mqtt_password: str | None = None
    mqtt_topic_prefix: str | None = None
    mqtt_discovery_prefix: str | None = None
    scheduler_enabled: bool | None = None
    timezone: str | None = None
    language: str | None = None


class ChimeToneRequest(BaseModel):
    camera_id: str | None = None
    ringtone_id: str = Field(min_length=1)
    volume: int | None = Field(default=None, ge=0, le=100)
    repeat_times: int | None = Field(default=None, ge=1, le=10)


class ChimeTestRequest(BaseModel):
    ringtone_id: str | None = None
    volume: int | None = Field(default=None, ge=0, le=100)
    repeat_times: int = Field(default=1, ge=1, le=5)


class DoorbellToneRequest(BaseModel):
    ringtone_id: str | None = None
    ring_volume: int | None = Field(default=None, ge=0, le=100)
    repeat_times: int | None = Field(default=None, ge=1, le=10)
    field_path_override: str | None = None


class UrlDownloadRequest(BaseModel):
    url: str = Field(min_length=4)
    title: str | None = None


class ProcessAudioRequest(BaseModel):
    name: str | None = None
    start_sec: float = Field(default=0.0, ge=0.0)
    end_sec: float | None = Field(default=None, ge=0.0)
    fade_in: float = Field(default=0.0, ge=0.0, le=10.0)
    fade_out: float = Field(default=0.0, ge=0.0, le=10.0)
    volume_db: float = Field(default=0.0, ge=-24.0, le=24.0)
    normalize: bool = False


class PresetChimeItem(BaseModel):
    chime_id: str = Field(min_length=1)
    camera_id: str | None = None
    ringtone_id: str = Field(min_length=1)
    volume: int | None = Field(default=None, ge=0, le=100)
    repeat_times: int | None = Field(default=None, ge=1, le=10)


class PresetDoorbellItem(BaseModel):
    camera_id: str = Field(min_length=1)
    ringtone_id: str | None = None
    ring_volume: int | None = Field(default=None, ge=0, le=100)
    repeat_times: int | None = Field(default=None, ge=1, le=10)


class PresetPayload(BaseModel):
    id: str | None = None
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=240)
    icon: str = Field(default="🎵", max_length=8)
    is_default: bool = False
    chimes: list[PresetChimeItem] = Field(default_factory=list)
    doorbells: list[PresetDoorbellItem] = Field(default_factory=list)


class SchedulePayload(BaseModel):
    id: str | None = None
    name: str = Field(min_length=1, max_length=80)
    preset_id: str = Field(min_length=1)
    enabled: bool = True
    recurring: bool = True
    start_date: str = ""
    end_date: str = ""
    start_time: str = ""
    end_time: str = ""
    weekdays: list[int] = Field(default_factory=list)
    priority: int = Field(default=10, ge=1, le=100)

    @model_validator(mode="after")
    def validate_ranges(self) -> SchedulePayload:
        self.start_date = validate_schedule_date(self.start_date, self.recurring)
        self.end_date = validate_schedule_date(self.end_date, self.recurring)
        if bool(self.start_date) != bool(self.end_date):
            raise ValueError("Bitte entweder Start- UND Enddatum angeben oder beide leer lassen.")

        self.start_time = validate_schedule_time(self.start_time)
        self.end_time = validate_schedule_time(self.end_time)
        if bool(self.start_time) != bool(self.end_time):
            raise ValueError("Bitte entweder Start- UND End-Uhrzeit angeben oder beide leer lassen.")

        for day in self.weekdays:
            if not (0 <= int(day) <= 6):
                raise ValueError("Wochentage müssen zwischen 0 (Mo) und 6 (So) liegen.")
        return self


class SimulateScheduleRequest(BaseModel):
    timestamp: str = Field(min_length=10, max_length=40)


class BackupImportPayload(BaseModel):
    presets: list[PresetPayload] = Field(default_factory=list)
    schedules: list[SchedulePayload] = Field(default_factory=list)
    mode: Literal["merge", "replace"] = "merge"


def create_app(data_dir: Path | None = None) -> FastAPI:
    store = ConfigStore(data_dir=data_dir)
    protect = UniFiProtectClient(store)
    audio = AudioStudio(store)
    mqtt_bridge: MqttBridge | None = None
    cached_index_html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")

    async def _on_state_changed() -> None:
        if mqtt_bridge:
            await mqtt_bridge.publish_discovery_and_state()

    scheduler = PresetScheduler(store, protect, on_state_changed=_on_state_changed)
    mqtt_bridge = MqttBridge(store, protect, scheduler)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        store.add_log("info", f"UniFi Chime Studio v{APP_VERSION} gestartet")
        scheduler.start()
        await mqtt_bridge.start()
        if store.get_settings().get("protect_host"):
            try:
                await protect.discover()
                await mqtt_bridge.publish_discovery_and_state()
            except Exception as exc:
                store.add_log("warning", "Initiale Protect-Synchronisation ausstehend", str(exc))
        yield
        await scheduler.stop()
        await mqtt_bridge.stop()
        await protect.close()

    app = FastAPI(title="UniFi Chime Studio", version=APP_VERSION, lifespan=lifespan)
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    # Expose services on app.state for tests
    app.state.store = store
    app.state.protect = protect
    app.state.audio = audio
    app.state.scheduler = scheduler
    app.state.mqtt = mqtt_bridge

    @app.get("/", response_class=HTMLResponse)
    async def index() -> HTMLResponse:
        return HTMLResponse(cached_index_html)

    @app.get("/api/health")
    async def health() -> dict[str, Any]:
        return {"status": "ok", "version": APP_VERSION}

    @app.get("/api/overview")
    async def overview() -> dict[str, Any]:
        state = store.get_state()
        return {
            "version": APP_VERSION,
            "settings": store.get_public_settings(),
            "mqtt": mqtt_bridge.status,
            "devices": state.get("devices_cache") or {"chimes": [], "doorbells": []},
            "ringtones": state.get("ringtone_cache") or [],
            "protect_slots": store.get_protect_slot_stats(),
            "storage": store.get_storage_stats(),
            "sounds": state.get("sounds") or [],
            "presets": state.get("presets") or [],
            "schedules": state.get("schedules") or [],
            "active_preset_id": state.get("active_preset_id"),
            "active_schedule_id": state.get("active_schedule_id"),
            "manual_override": bool(state.get("manual_override", False)),
            "last_applied_at": state.get("last_applied_at"),
            "logs": store.list_logs(60),
        }

    # --- Settings ---

    @app.get("/api/settings")
    async def get_settings() -> dict[str, Any]:
        return store.get_public_settings()

    @app.put("/api/settings")
    async def update_settings(payload: SettingsUpdate) -> dict[str, Any]:
        try:
            updates = payload.model_dump(exclude_none=True)
            public = store.update_settings(updates)
        except Exception as exc:
            raise _map_http_error(exc) from exc

        if PROTECT_CREDENTIAL_KEYS.intersection(updates.keys()):
            await protect.reset_session()

        store.add_log("info", "Einstellungen gespeichert")
        if any(k.startswith("mqtt_") for k in updates):
            await mqtt_bridge.reconnect()
        await mqtt_bridge.publish_discovery_and_state()
        return {"settings": public, "mqtt": mqtt_bridge.status}

    # --- Protect Discovery, Controls & Diagnostics ---

    @app.post("/api/protect/sync")
    async def protect_sync() -> dict[str, Any]:
        try:
            result = await protect.discover()
            await mqtt_bridge.publish_discovery_and_state()
            return result
        except Exception as exc:
            raise _map_http_error(exc) from exc

    @app.get("/api/protect/diagnostics")
    async def protect_diagnostics() -> dict[str, Any]:
        try:
            return await protect.run_diagnostics()
        except Exception as exc:
            raise _map_http_error(exc) from exc

    @app.get("/api/protect/ringtones/{ringtone_id}/stream")
    async def stream_protect_ringtone(ringtone_id: str) -> Response:
        try:
            audio_bytes, media_type, filename = await protect.fetch_ringtone_audio(ringtone_id)
            return Response(
                content=audio_bytes,
                media_type=media_type,
                headers={
                    "Content-Disposition": f'inline; filename="{filename}"',
                    "Cache-Control": "private, max-age=300",
                },
            )
        except Exception as exc:
            raise _map_http_error(exc) from exc

    @app.delete("/api/protect/ringtones/{ringtone_id}")
    async def delete_protect_ringtone(
        ringtone_id: str,
        force: Annotated[bool, Query()] = False,
    ) -> dict[str, Any]:
        try:
            res = await protect.delete_ringtone(ringtone_id, force=force)
            await protect.discover()
            await mqtt_bridge.publish_discovery_and_state()
            return res
        except Exception as exc:
            raise _map_http_error(exc) from exc

    @app.post("/api/protect/chimes/{chime_id}/tone")
    async def set_chime_tone(chime_id: str, body: ChimeToneRequest) -> dict[str, Any]:
        try:
            res = await protect.set_chime_ring_setting(
                chime_id=chime_id,
                camera_id=body.camera_id,
                ringtone_id=body.ringtone_id,
                volume=body.volume,
                repeat_times=body.repeat_times,
            )
            store.set_manual_override(scheduler.current_schedule_key())
            await protect.discover()
            await mqtt_bridge.publish_discovery_and_state()
            return res
        except Exception as exc:
            raise _map_http_error(exc) from exc

    @app.post("/api/protect/chimes/{chime_id}/test")
    async def test_chime(chime_id: str, body: ChimeTestRequest) -> dict[str, Any]:
        try:
            return await protect.play_chime_test(
                chime_id=chime_id,
                ringtone_id=body.ringtone_id,
                volume=body.volume,
                repeat_times=body.repeat_times,
            )
        except Exception as exc:
            raise _map_http_error(exc) from exc

    @app.post("/api/protect/doorbells/{camera_id}/tone")
    async def set_doorbell_tone(camera_id: str, body: DoorbellToneRequest) -> dict[str, Any]:
        try:
            res = await protect.set_doorbell_tone(
                camera_id=camera_id,
                ringtone_id=body.ringtone_id,
                ring_volume=body.ring_volume,
                repeat_times=body.repeat_times,
                field_path_override=body.field_path_override,
            )
            store.set_manual_override(scheduler.current_schedule_key())
            await protect.discover()
            await mqtt_bridge.publish_discovery_and_state()
            return res
        except Exception as exc:
            raise _map_http_error(exc) from exc

    # --- Audio Studio: Upload, URL/yt-dlp, MyInstants, Trim/Fade, Download, Push to Protect ---

    @app.get("/api/sounds")
    async def list_sounds() -> list[dict[str, Any]]:
        return store.list_sounds()

    @app.post("/api/sounds/upload")
    async def upload_sound(
        file: Annotated[UploadFile, File()],
        title: Annotated[str | None, Form()] = None,
    ) -> dict[str, Any]:
        try:
            content = await _read_upload_limited(file)
            return await audio.save_upload(
                filename=file.filename or "sound.mp3",
                content=content,
                title=title,
                source="upload",
            )
        except Exception as exc:
            raise _map_http_error(exc) from exc

    @app.post("/api/sounds/download-url")
    async def download_url(body: UrlDownloadRequest) -> dict[str, Any]:
        try:
            return await audio.download_from_url(url=body.url, title=body.title)
        except Exception as exc:
            raise _map_http_error(exc) from exc

    @app.get("/api/sounds/myinstants")
    async def search_myinstants(q: str = Query(default="")) -> list[dict[str, Any]]:
        try:
            return await audio.search_myinstants(query=q)
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"MyInstants Suche fehlgeschlagen: {exc}") from exc

    @app.post("/api/sounds/{sound_id}/process")
    async def process_sound(sound_id: str, body: ProcessAudioRequest) -> dict[str, Any]:
        try:
            return await audio.process_sound(
                sound_id=sound_id,
                name=body.name,
                start_sec=body.start_sec,
                end_sec=body.end_sec,
                fade_in=body.fade_in,
                fade_out=body.fade_out,
                volume_db=body.volume_db,
                normalize=body.normalize,
            )
        except Exception as exc:
            raise _map_http_error(exc) from exc

    @app.get("/api/sounds/{sound_id}/stream")
    async def stream_sound(sound_id: str, raw: bool = Query(default=False)) -> FileResponse:
        try:
            path = audio.get_audio_file(sound_id, raw=raw)
        except Exception as exc:
            raise _map_http_error(exc) from exc
        media_type = "audio/mpeg" if path.suffix.lower() == ".mp3" else "application/octet-stream"
        return FileResponse(path, media_type=media_type)

    @app.get("/api/sounds/{sound_id}/download")
    async def download_sound(sound_id: str) -> FileResponse:
        sound = store.get_sound(sound_id)
        if not sound:
            raise HTTPException(status_code=404, detail="Sound nicht gefunden.")
        try:
            path = audio.get_audio_file(sound_id, raw=False)
        except Exception as exc:
            raise _map_http_error(exc) from exc
        fname = f"{safe_filename_stem(sound.get('name') or 'CustomTone')}.mp3"
        return FileResponse(path, media_type="audio/mpeg", filename=fname)

    @app.post("/api/sounds/{sound_id}/push-protect")
    async def push_sound_to_protect(sound_id: str) -> dict[str, Any]:
        sound = store.get_sound(sound_id)
        if not sound:
            raise HTTPException(status_code=404, detail="Sound nicht gefunden.")
        try:
            mp3_path = audio.get_audio_file(sound_id, raw=False)
            result = await protect.upload_ringtone(mp3_path, sound["name"])
            if result.get("success"):
                if result.get("ringtone_id"):
                    sound["protect_ringtone_id"] = result["ringtone_id"]
                    store.upsert_sound(sound)
                await protect.discover()
                await mqtt_bridge.publish_discovery_and_state()
            return result
        except Exception as exc:
            raise _map_http_error(exc) from exc

    @app.delete("/api/sounds/{sound_id}")
    async def delete_sound(sound_id: str) -> dict[str, Any]:
        if not audio.delete_sound(sound_id):
            raise HTTPException(status_code=404, detail="Sound nicht gefunden.")
        return {"deleted": True}

    # --- Presets & Schedules ---

    @app.get("/api/presets")
    async def list_presets() -> list[dict[str, Any]]:
        return store.list_presets()

    @app.post("/api/presets")
    async def save_preset(body: PresetPayload) -> dict[str, Any]:
        saved = store.upsert_preset(body.model_dump())
        await mqtt_bridge.publish_discovery_and_state()
        return saved

    @app.delete("/api/presets/{preset_id}")
    async def delete_preset(preset_id: str) -> dict[str, Any]:
        if not store.delete_preset(preset_id):
            raise HTTPException(status_code=404, detail="Preset nicht gefunden.")
        await mqtt_bridge.publish_discovery_and_state()
        return {"deleted": True}

    @app.post("/api/presets/{preset_id}/apply")
    async def apply_preset(preset_id: str) -> dict[str, Any]:
        try:
            res = await scheduler.apply_preset(preset_id, reason="GUI", notify=False)
            await protect.discover()
            await mqtt_bridge.publish_discovery_and_state()
            return res
        except Exception as exc:
            raise _map_http_error(exc) from exc

    @app.get("/api/schedules")
    async def list_schedules() -> list[dict[str, Any]]:
        return store.list_schedules()

    @app.post("/api/schedules")
    async def save_schedule(body: SchedulePayload) -> dict[str, Any]:
        if not store.get_preset(body.preset_id):
            raise HTTPException(status_code=404, detail="Ausgewähltes Ziel-Preset nicht gefunden.")
        saved = store.upsert_schedule(body.model_dump())
        await mqtt_bridge.publish_discovery_and_state()
        return saved

    @app.delete("/api/schedules/{schedule_id}")
    async def delete_schedule(schedule_id: str) -> dict[str, Any]:
        if not store.delete_schedule(schedule_id):
            raise HTTPException(status_code=404, detail="Zeitplan nicht gefunden.")
        await mqtt_bridge.publish_discovery_and_state()
        return {"deleted": True}

    @app.post("/api/schedules/evaluate")
    async def evaluate_schedules(force: bool = Query(default=True)) -> dict[str, Any]:
        try:
            res = await scheduler.evaluate_once(force=force, notify=False)
            if not res.get("skipped") and not res.get("unchanged"):
                await protect.discover()
            await mqtt_bridge.publish_discovery_and_state()
            return res
        except Exception as exc:
            raise _map_http_error(exc) from exc

    @app.post("/api/schedules/simulate")
    async def simulate_schedules(body: SimulateScheduleRequest) -> dict[str, Any]:
        try:
            raw_ts = body.timestamp.strip().replace("Z", "+00:00")
            target_dt = datetime.fromisoformat(raw_ts)
            return scheduler.simulate(target_dt)
        except Exception as exc:
            raise _map_http_error(ValueError(f"Ungültiges Datum/Uhrzeit-Format: {exc}")) from exc

    # --- Preset & Schedule Backup Export / Import (no credentials!) ---

    @app.get("/api/backup/export")
    async def export_backup() -> Response:
        data = store.export_presets_and_schedules()
        payload = {
            "format": "unifi-chime-studio-backup",
            "schema_version": 1,
            "app_version": APP_VERSION,
            "exported_at": datetime.now(UTC).isoformat(),
            "presets": data["presets"],
            "schedules": data["schedules"],
        }
        return Response(
            content=json.dumps(payload, indent=2, ensure_ascii=False),
            media_type="application/json",
            headers={"Content-Disposition": 'attachment; filename="unifi-chime-studio-backup.json"'},
        )

    @app.post("/api/backup/import")
    async def import_backup(body: BackupImportPayload) -> dict[str, Any]:
        try:
            result = store.import_presets_and_schedules(
                presets=[p.model_dump() for p in body.presets],
                schedules=[s.model_dump() for s in body.schedules],
                mode=body.mode,
            )
            await mqtt_bridge.publish_discovery_and_state()
            return result
        except Exception as exc:
            raise _map_http_error(exc) from exc

    return app
