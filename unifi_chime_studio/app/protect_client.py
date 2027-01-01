"""Universal UniFi Protect API client supporting BOTH official Integration API and internal Protect API.

- Official Integration API (`X-API-Key`):
  * GET /proxy/protect/integration/v1/chimes
  * PATCH /proxy/protect/integration/v1/chimes/{id}
  * GET /proxy/protect/integration/v1/cameras
- Internal Protect API (local admin login cookie + X-CSRF-Token):
  * GET /proxy/protect/api/bootstrap (discovers all ringtones, chimes, and doorbell/G6 Entry tone fields)
  * PATCH /proxy/protect/api/cameras/{id} (switches doorbell tone & volume directly in UniFi Protect)
  * PATCH /proxy/protect/api/chimes/{id} (fallback if no API key configured)
  * POST /proxy/protect/api/chimes/{id}/play-speaker (test ring)
  * Multi-strategy MP3 ringtone upload directly into UniFi Protect
  * Sanitized live API diagnostics inspector (redacts secrets, MACs, IPs, RTSP keys)
"""

from __future__ import annotations

import asyncio
import copy
from pathlib import Path
from typing import Any

import httpx

from .config_store import ConfigStore


# Candidate dot-paths where UniFi Protect stores a doorbell/G6 Entry's own ringtone ID
DOORBELL_TONE_FIELD_CANDIDATES: list[str] = [
    "ringtoneId",
    "speakerSettings.ringtoneId",
    "doorbellSettings.ringtoneId",
    "doorbellSettings.defaultRingtoneId",
    "ringSettings.ringtoneId",
    "speakerSettings.ringtone",
    "doorbellRingtoneId",
]

# Candidate upload endpoints for custom audio ringtones in UniFi Protect (v5/v6/v7)
UPLOAD_ENDPOINT_CANDIDATES: list[tuple[str, str]] = [
    ("/proxy/protect/api/files/ringtones", "file"),
    ("/proxy/protect/api/ringtones", "file"),
    ("/proxy/protect/integration/v1/files/ringtones", "file"),
    ("/proxy/protect/api/files/audio", "file"),
]

SENSITIVE_KEYS = {
    "password",
    "token",
    "api_key",
    "apikey",
    "secret",
    "cookie",
    "rtspsstreams",
    "mac",
    "host",
    "hosts",
    "ip",
    "email",
    "cloudid",
    "username",
    "ssh",
    "lastseen",
    "wifissid",
    "privatekey",
}


def get_nested(data: dict[str, Any], dot_path: str) -> Any:
    cur: Any = data
    for part in dot_path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def build_nested_patch(dot_path: str, value: Any) -> dict[str, Any]:
    parts = dot_path.split(".")
    out: dict[str, Any] = {}
    cur = out
    for part in parts[:-1]:
        cur[part] = {}
        cur = cur[part]
    cur[parts[-1]] = value
    return out


def sanitize_for_diagnostics(obj: Any, depth: int = 0) -> Any:
    """Recursively redact sensitive fields while keeping structure & tone/audio keys visible."""
    if depth > 6:
        return "<depth-limit>"
    if isinstance(obj, dict):
        result: dict[str, Any] = {}
        for k, v in obj.items():
            kl = str(k).lower()
            if kl in SENSITIVE_KEYS or "secret" in kl or "token" in kl or "password" in kl:
                result[k] = "**REDACTED**"
            else:
                result[k] = sanitize_for_diagnostics(v, depth + 1)
        return result
    if isinstance(obj, list):
        return [sanitize_for_diagnostics(item, depth + 1) for item in obj[:25]]
    return obj


class UniFiProtectClient:
    """Dual-mode client for UniFi Protect (official Integration API + local session API)."""

    def __init__(self, store: ConfigStore) -> None:
        self.store = store
        self._auth_lock = asyncio.Lock()
        self._cookies: httpx.Cookies = httpx.Cookies()
        self._csrf_token: str = ""
        self._logged_in_host: str = ""
        self._logged_in_user: str = ""

    def _cfg(self) -> dict[str, Any]:
        return self.store.get_settings()

    def _host(self) -> str:
        host = (self._cfg().get("protect_host") or "").strip().rstrip("/")
        if not host:
            raise ValueError("Kein UniFi Protect Host konfiguriert. Bitte zuerst unter Einstellungen eintragen.")
        return host

    def _verify_ssl(self) -> bool:
        return bool(self._cfg().get("verify_ssl", False))

    def _make_client(self, use_session: bool = False, timeout: float = 20.0) -> httpx.AsyncClient:
        headers: dict[str, str] = {"Accept": "application/json"}
        if use_session and self._csrf_token:
            headers["X-CSRF-Token"] = self._csrf_token
        return httpx.AsyncClient(
            base_url=self._host(),
            verify=self._verify_ssl(),
            timeout=timeout,
            headers=headers,
            cookies=self._cookies if use_session else None,
            follow_redirects=True,
        )

    # --- Official Integration API (X-API-Key) ---

    async def integration_request(
        self,
        method: str,
        path: str,
        json_body: dict[str, Any] | None = None,
        files: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
    ) -> httpx.Response:
        api_key = (self._cfg().get("api_key") or "").strip()
        if not api_key:
            raise ValueError("Kein UniFi Protect Integration API-Key konfiguriert.")
        headers = {
            "X-API-Key": api_key,
            "Accept": "application/json",
        }
        async with httpx.AsyncClient(
            base_url=self._host(),
            verify=self._verify_ssl(),
            timeout=25.0,
            headers=headers,
            follow_redirects=True,
        ) as client:
            return await client.request(method, path, json=json_body, files=files, data=data)

    # --- Internal Protect API (Local UniFi OS Session) ---

    async def ensure_local_session(self, force: bool = False) -> None:
        cfg = self._cfg()
        host = self._host()
        username = (cfg.get("username") or "").strip()
        password = cfg.get("password") or ""
        if not username or not password:
            raise ValueError(
                "Kein lokaler UniFi Protect Benutzer/Passwort konfiguriert "
                "(benötigt für Ringtone-Liste, G6 Entry Tonwechsel & Auto-Upload)."
            )

        async with self._auth_lock:
            if (
                not force
                and self._cookies
                and self._logged_in_host == host
                and self._logged_in_user == username
            ):
                return

            async with httpx.AsyncClient(
                base_url=host,
                verify=self._verify_ssl(),
                timeout=20.0,
                follow_redirects=True,
            ) as client:
                resp = await client.post(
                    "/api/auth/login",
                    json={"username": username, "password": password, "rememberMe": True},
                    headers={"Content-Type": "application/json", "Accept": "application/json"},
                )
                if resp.status_code >= 400:
                    raise RuntimeError(
                        f"UniFi OS Login fehlgeschlagen (HTTP {resp.status_code}): "
                        f"Bitte lokalen Benutzer, Passwort und Protect-Admin-Rechte prüfen."
                    )
                self._cookies = resp.cookies
                self._csrf_token = (
                    resp.headers.get("X-CSRF-Token")
                    or resp.headers.get("x-csrf-token")
                    or resp.headers.get("X-Updated-CSRF-Token")
                    or ""
                )
                self._logged_in_host = host
                self._logged_in_user = username

    async def local_request(
        self,
        method: str,
        path: str,
        json_body: dict[str, Any] | None = None,
        files: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
        timeout: float = 25.0,
    ) -> httpx.Response:
        await self.ensure_local_session(force=False)
        for attempt in range(2):
            async with self._make_client(use_session=True, timeout=timeout) as client:
                resp = await client.request(method, path, json=json_body, files=files, data=data)
                if resp.headers.get("X-Updated-CSRF-Token"):
                    self._csrf_token = resp.headers["X-Updated-CSRF-Token"]
                if resp.status_code in (401, 403) and attempt == 0:
                    await self.ensure_local_session(force=True)
                    continue
                return resp
        raise RuntimeError("Lokale Protect-Anfrage nach Re-Login fehlgeschlagen.")

    # --- Discovery & Data Normalization ---

    def _detect_doorbell_tone_info(self, raw_cam: dict[str, Any]) -> dict[str, Any]:
        """Inspect raw camera JSON (e.g., G6 Entry) to locate native doorbell ringtone fields."""
        custom_path = (self._cfg().get("custom_doorbell_tone_path") or "").strip()
        paths_to_check = ([custom_path] if custom_path else []) + DOORBELL_TONE_FIELD_CANDIDATES

        for path in paths_to_check:
            val = get_nested(raw_cam, path)
            if val is not None:
                return {
                    "supported": True,
                    "field_path": path,
                    "current_ringtone_id": val if isinstance(val, str) else str(val),
                }

        # Deep heuristic search for any key containing 'ringtone' inside camera object
        found = self._find_key_recursive(raw_cam, "ringtone")
        if found:
            path, val = found
            return {
                "supported": True,
                "field_path": path,
                "current_ringtone_id": val if isinstance(val, str) else None,
            }

        # Check ringSettings list/dict on camera itself (some G6 firmware versions)
        ring_settings = raw_cam.get("ringSettings")
        if isinstance(ring_settings, list) and ring_settings:
            first = ring_settings[0] if isinstance(ring_settings[0], dict) else {}
            if "ringtoneId" in first:
                return {
                    "supported": True,
                    "field_path": "ringSettings[0].ringtoneId",
                    "current_ringtone_id": first.get("ringtoneId"),
                }

        return {
            "supported": False,
            "field_path": custom_path or None,
            "current_ringtone_id": None,
        }

    def _find_key_recursive(
        self,
        obj: Any,
        needle: str,
        prefix: str = "",
        depth: int = 0,
    ) -> tuple[str, Any] | None:
        if depth > 4 or not isinstance(obj, dict):
            return None
        for k, v in obj.items():
            full = f"{prefix}.{k}" if prefix else k
            if needle in k.lower() and not isinstance(v, (dict, list)):
                return full, v
            if isinstance(v, dict):
                sub = self._find_key_recursive(v, needle, full, depth + 1)
                if sub:
                    return sub
        return None

    def _extract_ringtones(
        self,
        bootstrap: dict[str, Any],
        chimes: list[dict[str, Any]],
        file_ringtones: list[dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        """Extract all built-in & custom ringtones, unifying Chime (.mp3) and Doorbell (.ogg) IDs.

        UniFi Protect 6.x/7.x stores separate file IDs per ringtone under `/api/files/ringtones`:
        - `supportedBy: ["chime", "speaker"]` (.mp3) -> used by Smart Chimes (`ringSettings[].ringtoneId`)
        - `supportedBy: ["doorbell"]` (.ogg)         -> used by Doorbells like G6 Entry (`speakerSettings.ringtoneId`)
        While `bootstrap["ringtones"]` stores logical wrapper IDs.
        """
        raw_boot_list: list[dict[str, Any]] = []
        for candidate in (
            bootstrap.get("ringtones"),
            (bootstrap.get("nvr") or {}).get("ringtones"),
            bootstrap.get("audioFiles"),
            (bootstrap.get("nvr") or {}).get("audioFiles"),
        ):
            if isinstance(candidate, list) and candidate:
                raw_boot_list = candidate
                break

        boot_by_name: dict[str, dict[str, Any]] = {}
        for item in raw_boot_list:
            if isinstance(item, dict) and item.get("name"):
                boot_by_name[str(item["name"]).strip().lower()] = item

        # Primary source: `/proxy/protect/api/files/ringtones` (has exact chime + doorbell IDs)
        if file_ringtones:
            grouped: dict[str, dict[str, Any]] = {}
            for item in file_ringtones:
                if not isinstance(item, dict):
                    continue
                fid = str(item.get("id") or "")
                if not fid:
                    continue
                orig_name = str(item.get("originalName") or Path(str(item.get("name") or fid)).stem).strip()
                key = orig_name.lower()
                meta = item.get("metadata") or {}
                supported = [str(s).lower() for s in (meta.get("supportedBy") or [])]
                fname = str(item.get("name") or "").lower()

                rec = grouped.setdefault(
                    key,
                    {
                        "id": "",
                        "name": orig_name,
                        "chime_ringtone_id": None,
                        "doorbell_ringtone_id": None,
                        "bootstrap_ringtone_id": None,
                        "all_ids": [],
                        "supported_by": [],
                        "is_default": False,
                        "is_custom": True,
                        "size": None,
                        "duration_ms": None,
                        "nvr_type": "files_ringtone",
                    },
                )

                if fid not in rec["all_ids"]:
                    rec["all_ids"].append(fid)
                for s in supported:
                    if s not in rec["supported_by"]:
                        rec["supported_by"].append(s)

                if meta.get("isDefault"):
                    rec["is_default"] = True
                    rec["is_custom"] = False

                is_chime = "chime" in supported or (not supported and fname.endswith(".mp3"))
                is_doorbell = "doorbell" in supported or (not supported and fname.endswith(".ogg"))

                if is_chime:
                    rec["chime_ringtone_id"] = fid
                    if item.get("size"):
                        rec["size"] = item.get("size")
                if is_doorbell:
                    rec["doorbell_ringtone_id"] = fid
                    if rec["size"] is None and item.get("size"):
                        rec["size"] = item.get("size")

            # Attach matching bootstrap wrapper IDs and finalize canonical IDs
            result_map: dict[str, dict[str, Any]] = {}
            for key, rec in grouped.items():
                boot_match = boot_by_name.get(key)
                if boot_match and boot_match.get("id"):
                    bid = str(boot_match["id"])
                    rec["bootstrap_ringtone_id"] = bid
                    if bid not in rec["all_ids"]:
                        rec["all_ids"].append(bid)
                    if boot_match.get("isDefault"):
                        rec["is_default"] = True
                        rec["is_custom"] = False

                rec["id"] = rec["chime_ringtone_id"] or rec["doorbell_ringtone_id"] or rec["bootstrap_ringtone_id"] or ""
                if rec["id"]:
                    result_map[rec["id"]] = rec

            # Ensure any ringtoneId referenced by active chimes is present
            known_ids = {rid for r in result_map.values() for rid in r["all_ids"]}
            for chime in chimes:
                for rs in chime.get("ringSettings") or []:
                    rid = rs.get("ringtoneId")
                    if rid and rid not in known_ids:
                        result_map[rid] = {
                            "id": rid,
                            "name": f"Protect Ton ({rid[:8]}…)" if rid != "default" else "Standard (default)",
                            "chime_ringtone_id": rid,
                            "doorbell_ringtone_id": rid,
                            "bootstrap_ringtone_id": None,
                            "all_ids": [rid],
                            "supported_by": ["chime"],
                            "is_default": rid == "default",
                            "is_custom": rid != "default",
                            "size": None,
                            "duration_ms": None,
                            "nvr_type": "referenced",
                        }
                        known_ids.add(rid)

            return sorted(
                result_map.values(),
                key=lambda r: (0 if r.get("is_default") else 1, str(r.get("name", "")).lower()),
            )

        # Fallback when `/api/files/ringtones` is unavailable (older Protect or Integration-API-only mode)
        ringtones: dict[str, dict[str, Any]] = {}
        for item in raw_boot_list:
            if not isinstance(item, dict):
                continue
            rid = str(item.get("id") or item.get("ringtoneId") or "")
            if not rid:
                continue
            ringtones[rid] = {
                "id": rid,
                "name": item.get("name") or item.get("originalName") or rid,
                "chime_ringtone_id": rid,
                "doorbell_ringtone_id": rid,
                "bootstrap_ringtone_id": rid,
                "all_ids": [rid],
                "supported_by": ["chime", "doorbell"],
                "is_default": bool(item.get("isDefault", False)),
                "is_custom": not bool(item.get("isDefault", False)),
                "size": item.get("size"),
                "duration_ms": item.get("duration") or item.get("durationMs"),
                "nvr_type": item.get("type") or item.get("modelKey") or "ringtone",
            }

        for chime in chimes:
            for rs in chime.get("ringSettings") or []:
                rid = rs.get("ringtoneId")
                if rid and rid not in ringtones:
                    ringtones[rid] = {
                        "id": rid,
                        "name": f"Protect Ton ({rid[:8]}…)" if rid != "default" else "Standard (default)",
                        "chime_ringtone_id": rid,
                        "doorbell_ringtone_id": rid,
                        "bootstrap_ringtone_id": None,
                        "all_ids": [rid],
                        "supported_by": ["chime"],
                        "is_default": rid == "default",
                        "is_custom": rid != "default",
                        "size": None,
                        "duration_ms": None,
                        "nvr_type": "referenced",
                    }

        return sorted(
            ringtones.values(),
            key=lambda r: (0 if r.get("is_default") else 1, str(r.get("name", "")).lower()),
        )

    def resolve_ringtone_id(self, ringtone_ref: str, target: str = "chime") -> str:
        """Resolve any tone identifier (chime ID, doorbell ID, bootstrap ID, or name) to the target device's exact ID."""
        if not ringtone_ref:
            return ringtone_ref
        cached = self.store.get_state().get("ringtone_cache") or []
        ref_lower = ringtone_ref.strip().lower()
        for rt in cached:
            all_ids = [str(x) for x in (rt.get("all_ids") or [])]
            if (
                ringtone_ref == rt.get("id")
                or ringtone_ref == rt.get("chime_ringtone_id")
                or ringtone_ref == rt.get("doorbell_ringtone_id")
                or ringtone_ref in all_ids
                or ref_lower == str(rt.get("name") or "").strip().lower()
            ):
                if target == "doorbell" and rt.get("doorbell_ringtone_id"):
                    return str(rt["doorbell_ringtone_id"])
                if target == "chime" and rt.get("chime_ringtone_id"):
                    return str(rt["chime_ringtone_id"])
                return str(rt.get("id") or ringtone_ref)
        return ringtone_ref

    async def discover(self) -> dict[str, Any]:
        """Discover all Chimes, Doorbells (including G6 Entry), and Ringtones from UniFi Protect."""
        cfg = self._cfg()
        has_key = bool(cfg.get("api_key"))
        has_local = bool(cfg.get("username") and cfg.get("password"))

        int_chimes: list[dict[str, Any]] = []
        int_cameras: list[dict[str, Any]] = []
        bootstrap: dict[str, Any] = {}
        errors: list[str] = []

        if has_key:
            try:
                r_chimes = await self.integration_request("GET", "/proxy/protect/integration/v1/chimes")
                if r_chimes.status_code < 400:
                    payload = r_chimes.json()
                    int_chimes = payload if isinstance(payload, list) else payload.get("data", [])
                else:
                    errors.append(f"Integration API /chimes: HTTP {r_chimes.status_code}")
            except Exception as exc:
                errors.append(f"Integration API /chimes: {exc}")

            try:
                r_cams = await self.integration_request("GET", "/proxy/protect/integration/v1/cameras")
                if r_cams.status_code < 400:
                    payload = r_cams.json()
                    int_cameras = payload if isinstance(payload, list) else payload.get("data", [])
                else:
                    errors.append(f"Integration API /cameras: HTTP {r_cams.status_code}")
            except Exception as exc:
                errors.append(f"Integration API /cameras: {exc}")

        if has_local:
            try:
                r_boot = await self.local_request("GET", "/proxy/protect/api/bootstrap")
                if r_boot.status_code < 400:
                    bootstrap = r_boot.json()
                else:
                    errors.append(f"Lokale API /bootstrap: HTTP {r_boot.status_code}")
            except Exception as exc:
                errors.append(f"Lokale API /bootstrap: {exc}")

        # Merge Chimes (prefer Integration API ringSettings + enrich with bootstrap metadata)
        boot_chimes_by_id = {c["id"]: c for c in (bootstrap.get("chimes") or []) if isinstance(c, dict) and c.get("id")}
        int_chimes_by_id = {c["id"]: c for c in int_chimes if isinstance(c, dict) and c.get("id")}
        all_chime_ids = list(dict.fromkeys(list(int_chimes_by_id.keys()) + list(boot_chimes_by_id.keys())))

        chimes: list[dict[str, Any]] = []
        for cid in all_chime_ids:
            ic = int_chimes_by_id.get(cid, {})
            bc = boot_chimes_by_id.get(cid, {})
            ring_settings = ic.get("ringSettings") or bc.get("ringSettings") or []
            camera_ids = ic.get("cameraIds") or bc.get("cameraIds") or [
                rs.get("cameraId") for rs in ring_settings if rs.get("cameraId")
            ]
            chimes.append(
                {
                    "id": cid,
                    "name": ic.get("name") or bc.get("name") or f"Chime {cid[:6]}",
                    "model": bc.get("marketName") or ic.get("type") or bc.get("type") or "UniFi Chime",
                    "state": ic.get("state") or bc.get("state") or "UNKNOWN",
                    "firmware": bc.get("firmwareVersion"),
                    "volume": bc.get("volume"),
                    "repeat_times": bc.get("repeatTimes", 1),
                    "camera_ids": camera_ids,
                    "ring_settings": ring_settings,
                    "source": "integration+local" if (ic and bc) else ("integration" if ic else "local"),
                }
            )

        # Merge Cameras -> filter doorbells / entry devices (G6 Entry, G4 Doorbell, etc.)
        boot_cams_by_id = {c["id"]: c for c in (bootstrap.get("cameras") or []) if isinstance(c, dict) and c.get("id")}
        int_cams_by_id = {c["id"]: c for c in int_cameras if isinstance(c, dict) and c.get("id")}
        all_cam_ids = list(dict.fromkeys(list(boot_cams_by_id.keys()) + list(int_cams_by_id.keys())))

        paired_cam_ids = {cam_id for ch in chimes for cam_id in ch.get("camera_ids", [])}

        doorbells: list[dict[str, Any]] = []
        for cam_id in all_cam_ids:
            bc = boot_cams_by_id.get(cam_id, {})
            ic = int_cams_by_id.get(cam_id, {})
            merged_raw = {**ic, **bc}
            cam_type = str(merged_raw.get("type") or merged_raw.get("marketName") or "")
            is_doorbell = (
                bool((bc.get("featureFlags") or {}).get("isDoorbell"))
                or "doorbell" in cam_type.lower()
                or "entry" in cam_type.lower()
                or cam_id in paired_cam_ids
            )
            if not is_doorbell:
                continue

            tone_info = self._detect_doorbell_tone_info(merged_raw)
            speaker_settings = bc.get("speakerSettings") or {}
            doorbells.append(
                {
                    "id": cam_id,
                    "name": bc.get("name") or ic.get("name") or cam_type or f"Doorbell {cam_id[:6]}",
                    "model": bc.get("marketName") or cam_type or "UniFi Doorbell",
                    "type": cam_type,
                    "state": bc.get("state") or ic.get("state") or "UNKNOWN",
                    "firmware": bc.get("firmwareVersion"),
                    "has_speaker": bool((bc.get("featureFlags") or {}).get("hasSpeaker", True)),
                    "ring_volume": speaker_settings.get("ringVolume"),
                    "speaker_volume": speaker_settings.get("speakerVolume"),
                    "repeat_times": speaker_settings.get("repeatTimes", 1),
                    "tone_control": tone_info,
                }
            )

        file_ringtones: list[dict[str, Any]] = []
        if has_local:
            try:
                r_frt = await self.local_request("GET", "/proxy/protect/api/files/ringtones")
                if r_frt.status_code < 400:
                    frt_json = r_frt.json()
                    if isinstance(frt_json, list):
                        file_ringtones = frt_json
            except Exception:
                pass

        ringtones = self._extract_ringtones(bootstrap, chimes, file_ringtones=file_ringtones)

        # Also probe separate /api/ringtones endpoint if neither files/ringtones nor bootstrap had entries
        if has_local and not file_ringtones and not any(r.get("nvr_type") != "referenced" for r in ringtones):
            try:
                r_rt = await self.local_request("GET", "/proxy/protect/api/ringtones")
                if r_rt.status_code < 400:
                    rt_json = r_rt.json()
                    if isinstance(rt_json, list):
                        ringtones = self._extract_ringtones({"ringtones": rt_json}, chimes)
            except Exception:
                pass

        nvr = bootstrap.get("nvr") or {}
        nvr_info = {
            "name": nvr.get("name") or nvr.get("marketName") or "UniFi Protect",
            "model": nvr.get("marketName") or nvr.get("type"),
            "version": nvr.get("version"),
            "firmware": nvr.get("firmwareVersion"),
        }

        if chimes or doorbells or ringtones:
            self.store.update_protect_cache(chimes, doorbells, ringtones)

        return {
            "connected": bool(chimes or doorbells or (not errors and (has_key or has_local))),
            "nvr": nvr_info,
            "chimes": chimes,
            "doorbells": doorbells,
            "ringtones": ringtones,
            "errors": errors,
        }

    # --- Mutations: Chime Tone & Doorbell Tone ---

    async def set_chime_ring_setting(
        self,
        chime_id: str,
        camera_id: str | None,
        ringtone_id: str,
        volume: int | None = None,
        repeat_times: int | None = None,
    ) -> dict[str, Any]:
        """Update Smart Chime ringtoneId, volume & repeatTimes directly in UniFi Protect."""
        cfg = self._cfg()
        use_integration = bool(cfg.get("api_key"))
        resolved_ringtone_id = self.resolve_ringtone_id(ringtone_id, target="chime")

        # First fetch current chime state so we preserve all other paired doorbells/fields
        current_chime: dict[str, Any] = {}
        if use_integration:
            r_get = await self.integration_request("GET", f"/proxy/protect/integration/v1/chimes/{chime_id}")
            if r_get.status_code < 400:
                current_chime = r_get.json()
        if not current_chime and cfg.get("username") and cfg.get("password"):
            r_get = await self.local_request("GET", f"/proxy/protect/api/chimes/{chime_id}")
            if r_get.status_code < 400:
                current_chime = r_get.json()

        ring_settings: list[dict[str, Any]] = copy.deepcopy(current_chime.get("ringSettings") or [])
        cam_ids: list[str] = list(current_chime.get("cameraIds") or [])

        # Determine target cameraId (default to first paired camera if omitted)
        target_cam = camera_id
        if not target_cam:
            if ring_settings and ring_settings[0].get("cameraId"):
                target_cam = ring_settings[0]["cameraId"]
            elif cam_ids:
                target_cam = cam_ids[0]

        if not target_cam:
            raise ValueError("Keine gekoppelte Türklingel (cameraId) für diesen Chime gefunden.")

        updated = False
        for entry in ring_settings:
            if entry.get("cameraId") == target_cam:
                entry["ringtoneId"] = resolved_ringtone_id
                if volume is not None:
                    entry["volume"] = max(0, min(100, int(volume)))
                if repeat_times is not None:
                    entry["repeatTimes"] = max(1, min(10, int(repeat_times)))
                updated = True
                break

        if not updated:
            ring_settings.append(
                {
                    "cameraId": target_cam,
                    "ringtoneId": resolved_ringtone_id,
                    "volume": max(0, min(100, int(volume if volume is not None else 80))),
                    "repeatTimes": max(1, min(10, int(repeat_times if repeat_times is not None else 1))),
                }
            )
            if target_cam not in cam_ids:
                cam_ids.append(target_cam)

        payload: dict[str, Any] = {"ringSettings": ring_settings}
        if cam_ids:
            payload["cameraIds"] = cam_ids

        # Primary: Official Integration API
        if use_integration:
            resp = await self.integration_request(
                "PATCH",
                f"/proxy/protect/integration/v1/chimes/{chime_id}",
                json_body=payload,
            )
            if resp.status_code < 400:
                self.store.add_log(
                    "info",
                    f"Chime-Ton per offizieller API gesetzt (Chime {chime_id[:6]}, Ton {ringtone_id[:10]})",
                )
                return {"success": True, "method": "integration_api", "data": resp.json()}
            # If integration API rejected, try local fallback if configured
            if not (cfg.get("username") and cfg.get("password")):
                raise RuntimeError(
                    f"Chime PATCH (Integration API) fehlgeschlagen: HTTP {resp.status_code} – {resp.text[:300]}"
                )

        # Fallback: Internal Protect API
        resp = await self.local_request(
            "PATCH",
            f"/proxy/protect/api/chimes/{chime_id}",
            json_body=payload,
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"Chime PATCH (Lokale API) fehlgeschlagen: HTTP {resp.status_code} – {resp.text[:300]}")
        self.store.add_log(
            "info",
            f"Chime-Ton per lokaler Protect-API gesetzt (Chime {chime_id[:6]}, Ton {ringtone_id[:10]})",
        )
        return {"success": True, "method": "local_api", "data": resp.json()}

    async def play_chime_test(
        self,
        chime_id: str,
        ringtone_id: str | None = None,
        volume: int | None = None,
        repeat_times: int = 1,
    ) -> dict[str, Any]:
        """Trigger a test playback on the Smart Chime."""
        payload: dict[str, Any] = {"repeatTimes": max(1, min(5, int(repeat_times)))}
        if ringtone_id:
            payload["ringtoneId"] = self.resolve_ringtone_id(ringtone_id, target="chime")
        if volume is not None:
            payload["volume"] = max(0, min(100, int(volume)))

        resp = await self.local_request(
            "POST",
            f"/proxy/protect/api/chimes/{chime_id}/play-speaker",
            json_body=payload,
        )
        if resp.status_code >= 400:
            # Retry minimal payload (some firmware rejects optional fields)
            resp2 = await self.local_request(
                "POST",
                f"/proxy/protect/api/chimes/{chime_id}/play-speaker",
                json_body={},
            )
            if resp2.status_code >= 400:
                raise RuntimeError(
                    f"Chime-Testton fehlgeschlagen: HTTP {resp.status_code} – {resp.text[:250]}"
                )
        return {"success": True}

    async def set_doorbell_tone(
        self,
        camera_id: str,
        ringtone_id: str | None = None,
        ring_volume: int | None = None,
        repeat_times: int | None = None,
        field_path_override: str | None = None,
    ) -> dict[str, Any]:
        """Update native doorbell/G6 Entry ringtone, ringVolume & repeatTimes directly in UniFi Protect."""
        cfg = self._cfg()
        if not (cfg.get("username") and cfg.get("password")):
            raise ValueError(
                "Für das Ändern des Türklingel-Tons direkt an der G6 Entry wird der lokale Protect-Benutzer benötigt."
            )

        # Fetch raw camera object to inspect exact schema on this Protect version
        r_cam = await self.local_request("GET", f"/proxy/protect/api/cameras/{camera_id}")
        if r_cam.status_code >= 400:
            raise RuntimeError(f"Kamera konnte nicht gelesen werden: HTTP {r_cam.status_code}")
        raw_cam = r_cam.json()

        payload: dict[str, Any] = {}
        if ring_volume is not None or repeat_times is not None:
            speaker = copy.deepcopy(raw_cam.get("speakerSettings") or {})
            if ring_volume is not None:
                speaker["ringVolume"] = max(0, min(100, int(ring_volume)))
            if repeat_times is not None:
                speaker["repeatTimes"] = max(1, min(10, int(repeat_times)))
            payload["speakerSettings"] = speaker

        used_field_path: str | None = None
        resolved_ringtone_id: str | None = None
        if ringtone_id:
            resolved_ringtone_id = self.resolve_ringtone_id(ringtone_id, target="doorbell")
            tone_info = self._detect_doorbell_tone_info(raw_cam)
            field_path = (
                (field_path_override or "").strip()
                or (cfg.get("custom_doorbell_tone_path") or "").strip()
                or tone_info.get("field_path")
            )
            if not field_path:
                raise RuntimeError(
                    "Das exakte Klingelton-Feld für dieses Klingel-Modell wurde noch nicht automatisch erkannt. "
                    "Bitte einmal unter Einstellungen -> 'API-Diagnose starten' klicken, das Feld der G6 Entry ablesen "
                    "und unter 'Erweitert -> G6 Entry Ton-Feldpfad' eintragen."
                )
            used_field_path = field_path

            if field_path == "ringSettings[0].ringtoneId":
                rs = copy.deepcopy(raw_cam.get("ringSettings") or [{}])
                rs[0]["ringtoneId"] = resolved_ringtone_id
                payload["ringSettings"] = rs
            else:
                patch_piece = build_nested_patch(field_path, resolved_ringtone_id)
                for k, v in patch_piece.items():
                    if k in payload and isinstance(payload[k], dict) and isinstance(v, dict):
                        payload[k].update(v)
                    elif isinstance(v, dict) and isinstance(raw_cam.get(k), dict):
                        merged = copy.deepcopy(raw_cam[k])
                        merged.update(v)
                        payload[k] = merged
                    else:
                        payload[k] = v

        if not payload:
            raise ValueError("Weder Ton noch Lautstärke zum Aktualisieren angegeben.")

        resp = await self.local_request(
            "PATCH",
            f"/proxy/protect/api/cameras/{camera_id}",
            json_body=payload,
        )
        if resp.status_code >= 400:
            raise RuntimeError(
                f"Doorbell PATCH fehlgeschlagen (HTTP {resp.status_code}, Feld '{used_field_path}'): {resp.text[:300]}"
            )

        self.store.add_log(
            "info",
            f"G6 Entry / Türklingel aktualisiert (Kamera {camera_id[:6]}, Ton {resolved_ringtone_id or 'unverändert'})",
        )
        return {
            "success": True,
            "field_path": used_field_path,
            "ringtone_id": resolved_ringtone_id,
            "data": resp.json(),
        }

    # --- Upload MP3 Ringtone Directly to UniFi Protect ---

    async def upload_ringtone(self, mp3_path: Path, display_name: str) -> dict[str, Any]:
        """Attempt direct MP3 upload to UniFi Protect with clear diagnostics for fallback."""
        if not mp3_path.exists():
            raise FileNotFoundError("Konvertierte MP3-Datei fehlt.")
        file_bytes = mp3_path.read_bytes()
        if len(file_bytes) > 1024 * 1024:
            raise ValueError("MP3 überschreitet das UniFi-Protect-Limit von 1 MB.")

        cfg = self._cfg()
        custom_ep = (cfg.get("custom_upload_endpoint") or "").strip()
        candidates: list[tuple[str, str]] = []
        if custom_ep:
            candidates.append((custom_ep, "file"))
        candidates.extend(UPLOAD_ENDPOINT_CANDIDATES)

        filename = f"{display_name.replace(' ', '_')}.mp3"
        attempts: list[dict[str, Any]] = []

        for endpoint, field_name in candidates:
            is_integration = "/integration/v1/" in endpoint
            if is_integration and not cfg.get("api_key"):
                continue
            if not is_integration and not (cfg.get("username") and cfg.get("password")):
                continue

            files = {field_name: (filename, file_bytes, "audio/mpeg")}
            form_data = {"name": display_name}
            try:
                if is_integration:
                    resp = await self.integration_request("POST", endpoint, files=files, data=form_data)
                else:
                    resp = await self.local_request("POST", endpoint, files=files, data=form_data, timeout=30.0)

                attempts.append(
                    {
                        "endpoint": endpoint,
                        "status": resp.status_code,
                        "body_preview": resp.text[:200],
                    }
                )
                if resp.status_code < 400:
                    data = {}
                    try:
                        data = resp.json()
                    except Exception:
                        pass
                    ringtone_id = None
                    if isinstance(data, dict):
                        ringtone_id = data.get("id") or data.get("ringtoneId") or data.get("name")
                    self.store.add_log(
                        "info",
                        f"MP3 '{display_name}' direkt nach UniFi Protect hochgeladen ({endpoint})",
                    )
                    return {
                        "success": True,
                        "endpoint": endpoint,
                        "ringtone_id": ringtone_id,
                        "response": data,
                    }
            except Exception as exc:
                attempts.append({"endpoint": endpoint, "error": str(exc)})

        self.store.add_log(
            "warning",
            f"Direkt-Upload für '{display_name}' von Protect abgelehnt – nutze den MP3-Export als Fallback.",
        )
        return {
            "success": False,
            "message": (
                "UniFi Protect hat den automatischen Upload über die bekannten Endpunkte nicht akzeptiert. "
                "Du kannst die bereits fertig konvertierte MP3 direkt hier herunterladen, 1× in Protect "
                "(Settings → System → Audio Files) hochladen und anschließend auf 'Mit Protect synchronisieren' klicken."
            ),
            "attempts": attempts,
        }

    # --- Sanitized Live API Diagnostics ---

    async def run_diagnostics(self) -> dict[str, Any]:
        """Collect sanitized schema & endpoint diagnostics for G6 Entry, Chimes, and Ringtones."""
        cfg = self._cfg()
        report: dict[str, Any] = {
            "protect_host_configured": bool(cfg.get("protect_host")),
            "has_api_key": bool(cfg.get("api_key")),
            "has_local_credentials": bool(cfg.get("username") and cfg.get("password")),
            "integration_api": {},
            "local_api": {},
        }

        if cfg.get("api_key"):
            for name, path in (
                ("chimes", "/proxy/protect/integration/v1/chimes"),
                ("cameras", "/proxy/protect/integration/v1/cameras"),
                ("files_animations", "/proxy/protect/integration/v1/files/animations"),
                ("files_ringtones", "/proxy/protect/integration/v1/files/ringtones"),
            ):
                try:
                    resp = await self.integration_request("GET", path)
                    entry: dict[str, Any] = {"status": resp.status_code}
                    if resp.status_code < 400:
                        body = resp.json()
                        if name == "cameras" and isinstance(body, list):
                            # Focus on doorbells/entry cameras
                            cams = [
                                c for c in body
                                if "entry" in str(c.get("type", "")).lower()
                                or "doorbell" in str(c.get("type", "")).lower()
                            ] or body[:2]
                            entry["sample"] = sanitize_for_diagnostics(cams)
                        else:
                            entry["sample"] = sanitize_for_diagnostics(body)
                    else:
                        entry["error"] = resp.text[:200]
                    report["integration_api"][name] = entry
                except Exception as exc:
                    report["integration_api"][name] = {"error": str(exc)}

        if cfg.get("username") and cfg.get("password"):
            try:
                r_boot = await self.local_request("GET", "/proxy/protect/api/bootstrap")
                if r_boot.status_code < 400:
                    boot = r_boot.json()
                    nvr = boot.get("nvr") or {}
                    doorbell_cams = [
                        c for c in (boot.get("cameras") or [])
                        if (c.get("featureFlags") or {}).get("isDoorbell")
                        or "entry" in str(c.get("type", "")).lower()
                        or "doorbell" in str(c.get("type", "")).lower()
                    ]
                    doorbell_audio_view = []
                    for c in doorbell_cams:
                        interesting = {
                            k: v
                            for k, v in c.items()
                            if any(
                                kw in k.lower()
                                for kw in (
                                    "id",
                                    "name",
                                    "type",
                                    "market",
                                    "firmware",
                                    "ring",
                                    "tone",
                                    "sound",
                                    "audio",
                                    "speaker",
                                    "doorbell",
                                    "chime",
                                    "lcd",
                                    "custom",
                                )
                            )
                        }
                        interesting["_detected_tone_control"] = self._detect_doorbell_tone_info(c)
                        doorbell_audio_view.append(sanitize_for_diagnostics(interesting))

                    report["local_api"]["bootstrap"] = {
                        "status": r_boot.status_code,
                        "top_level_keys": sorted(boot.keys()),
                        "nvr_version": nvr.get("version"),
                        "nvr_model": nvr.get("marketName") or nvr.get("type"),
                        "nvr_audio_keys": [
                            k for k in nvr.keys()
                            if any(kw in k.lower() for kw in ("ring", "tone", "sound", "audio", "doorbell", "chime"))
                        ],
                        "ringtones_count": len(boot.get("ringtones") or []),
                        "ringtones_sample": sanitize_for_diagnostics((boot.get("ringtones") or [])[:15]),
                        "chimes_sample": sanitize_for_diagnostics(boot.get("chimes") or []),
                        "doorbell_cameras_audio_fields": doorbell_audio_view,
                    }
                else:
                    report["local_api"]["bootstrap"] = {
                        "status": r_boot.status_code,
                        "error": r_boot.text[:200],
                    }
            except Exception as exc:
                report["local_api"]["bootstrap"] = {"error": str(exc)}

            for name, path in (
                ("get_ringtones", "/proxy/protect/api/ringtones"),
                ("get_files_ringtones", "/proxy/protect/api/files/ringtones"),
            ):
                try:
                    resp = await self.local_request("GET", path)
                    report["local_api"][name] = {
                        "status": resp.status_code,
                        "sample": sanitize_for_diagnostics(resp.json()) if resp.status_code < 400 else resp.text[:180],
                    }
                except Exception as exc:
                    report["local_api"][name] = {"error": str(exc)}

        return report
