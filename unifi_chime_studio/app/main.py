"""FastAPI entrypoint for UniFi Chime Studio (Home Assistant App with Ingress support)."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .audio_studio import AudioStudio, safe_filename_stem
from .config_store import ConfigStore
from .mqtt_bridge import MqttBridge
from .protect_client import UniFiProtectClient
from .scheduler import PresetScheduler


APP_VERSION = "1.2.1"
STATIC_DIR = Path(__file__).parent / "static"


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
    mqtt_port: int | None = None
    mqtt_username: str | None = None
    mqtt_password: str | None = None
    mqtt_topic_prefix: str | None = None
    mqtt_discovery_prefix: str | None = None
    scheduler_enabled: bool | None = None
    timezone: str | None = None
    language: str | None = None


class ChimeToneRequest(BaseModel):
    camera_id: str | None = None
    ringtone_id: str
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
    url: str
    title: str | None = None


class ProcessAudioRequest(BaseModel):
    name: str | None = None
    start_sec: float = 0.0
    end_sec: float | None = None
    fade_in: float = 0.0
    fade_out: float = 0.0
    volume_db: float = 0.0
    normalize: bool = False


class PresetPayload(BaseModel):
    id: str | None = None
    name: str
    description: str = ""
    icon: str = "🎵"
    is_default: bool = False
    chimes: list[dict[str, Any]] = Field(default_factory=list)
    doorbells: list[dict[str, Any]] = Field(default_factory=list)


class SchedulePayload(BaseModel):
    id: str | None = None
    name: str
    preset_id: str
    enabled: bool = True
    recurring: bool = True
    start_date: str = ""
    end_date: str = ""
    start_time: str = ""
    end_time: str = ""
    weekdays: list[int] = Field(default_factory=list)
    priority: int = 10


def create_app(data_dir: Path | None = None) -> FastAPI:
    store = ConfigStore(data_dir=data_dir)
    protect = UniFiProtectClient(store)
    audio = AudioStudio(store)
    mqtt_bridge: MqttBridge | None = None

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
        return HTMLResponse((STATIC_DIR / "index.html").read_text(encoding="utf-8"))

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
        updates = payload.model_dump(exclude_none=True)
        public = store.update_settings(updates)
        store.add_log("info", "Einstellungen gespeichert")
        # Refresh MQTT if any mqtt field changed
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
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/protect/diagnostics")
    async def protect_diagnostics() -> dict[str, Any]:
        try:
            return await protect.run_diagnostics()
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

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
            raise HTTPException(status_code=400, detail=str(exc)) from exc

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
            raise HTTPException(status_code=400, detail=str(exc)) from exc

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
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    # --- Audio Studio: Upload, URL/yt-dlp, MyInstants, Trim/Fade, Download, Push to Protect ---

    @app.get("/api/sounds")
    async def list_sounds() -> list[dict[str, Any]]:
        return store.list_sounds()

    @app.post("/api/sounds/upload")
    async def upload_sound(
        file: UploadFile = File(...),
        title: str | None = Form(default=None),
    ) -> dict[str, Any]:
        try:
            content = await file.read()
            return await audio.save_upload(
                filename=file.filename or "sound.mp3",
                content=content,
                title=title,
                source="upload",
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/sounds/download-url")
    async def download_url(body: UrlDownloadRequest) -> dict[str, Any]:
        try:
            return await audio.download_from_url(url=body.url, title=body.title)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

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
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/sounds/{sound_id}/stream")
    async def stream_sound(sound_id: str, raw: bool = Query(default=False)) -> FileResponse:
        try:
            path = audio.get_audio_file(sound_id, raw=raw)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        media_type = "audio/mpeg" if path.suffix.lower() == ".mp3" else "application/octet-stream"
        return FileResponse(path, media_type=media_type)

    @app.get("/api/sounds/{sound_id}/download")
    async def download_sound(sound_id: str) -> FileResponse:
        sound = store.get_sound(sound_id)
        if not sound:
            raise HTTPException(status_code=404, detail="Sound nicht gefunden.")
        try:
            path = audio.get_audio_file(sound_id, raw=False)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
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
            raise HTTPException(status_code=400, detail=str(exc)) from exc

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
        data = body.model_dump()
        # Only one default preset at a time
        if data.get("is_default"):
            for existing in store.list_presets():
                if existing.get("is_default") and existing.get("id") != data.get("id"):
                    existing["is_default"] = False
                    store.upsert_preset(existing)
        saved = store.upsert_preset(data)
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
            res = await scheduler.apply_preset(preset_id, reason="GUI")
            await protect.discover()
            await mqtt_bridge.publish_discovery_and_state()
            return res
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/schedules")
    async def list_schedules() -> list[dict[str, Any]]:
        return store.list_schedules()

    @app.post("/api/schedules")
    async def save_schedule(body: SchedulePayload) -> dict[str, Any]:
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
            return await scheduler.evaluate_once(force=force)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return app

