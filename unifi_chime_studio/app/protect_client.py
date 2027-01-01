"""Universal UniFi Protect API client supporting BOTH official Integration API and internal Protect API.

- Official Integration API (`X-API-Key`):
  * GET /proxy/protect/integration/v1/chimes
  * PATCH /proxy/protect/integration/v1/chimes/{id}
  * GET /proxy/protect/integration/v1/cameras
- Internal Protect API (local admin login cookie + X-CSRF-Token):
  * GET /proxy/protect/api/bootstrap (discovers ringtones, chimes, and doorbell/G6 Entry tone fields)
  * GET /proxy/protect/api/files/ringtones (exact dual-ID mapping for Chime .mp3 & Doorbell .ogg)
  * PATCH /proxy/protect/api/cameras/{id} (switches doorbell tone & volume directly in UniFi Protect)
  * PATCH /proxy/protect/api/chimes/{id} (fallback if no API key configured)
  * POST /proxy/protect/api/chimes/{id}/play-speaker (test ring)
  * Multi-strategy MP3 ringtone upload directly into UniFi Protect
  * Sanitized live API diagnostics inspector (redacts secrets, MACs, IPs, hosts, RTSP keys)
"""

from __future__ import annotations

import asyncio
import copy
import hashlib
import logging
import re
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx

from .config_store import ConfigStore

logger = logging.getLogger(__name__)

PROTECT_RECOMMENDED_MAX_SLOTS = 10
MAX_AUDIO_CACHE_ENTRIES = 24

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

SENSITIVE_EXACT_KEYS = {
    "password",
    "passwd",
    "token",
    "api_key",
    "apikey",
    "secret",
    "cookie",
    "rtspsstreams",
    "mac",
    "bssid",
    "host",
    "hosts",
    "ip",
    "ips",
    "uri",
    "email",
    "cloudid",
    "username",
    "ssh",
    "lastseen",
    "wifissid",
    "privatekey",
    "serial",
}

SENSITIVE_SUBSTRINGS = (
    "secret",
    "token",
    "password",
    "passwd",
    "privatekey",
    "apikey",
    "api_key",
    "bssid",
    "serial",
    "wifissid",
    "credential",
)

_IPV4_RE = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}$")
_IP_KEY_RE = re.compile(r"(?:^|_)(?:lan|wan|public|local|host|wired|wireless|client)?ips?$")


def _is_sensitive_key(key: str) -> bool:
    kl = str(key).lower()
    if kl in SENSITIVE_EXACT_KEYS:
        return True
    if any(sub in kl for sub in SENSITIVE_SUBSTRINGS):
        return True
    if kl.endswith(("mac", "host", "uri")):
        return True
    return bool(_IP_KEY_RE.search(kl))


def has_nested(data: dict[str, Any], dot_path: str) -> tuple[bool, Any]:
    """Return (exists, value) for a dot-separated path, preserving explicit None values."""
    cur: Any = data
    for part in dot_path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return False, None
        cur = cur[part]
    return True, cur


def get_nested(data: dict[str, Any], dot_path: str) -> Any:
    exists, val = has_nested(data, dot_path)
    return val if exists else None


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
            if _is_sensitive_key(kl) or (isinstance(v, str) and "version" not in kl and _IPV4_RE.match(v.strip())):
                result[k] = "**REDACTED**"
            else:
                result[k] = sanitize_for_diagnostics(v, depth + 1)
        return result
    if isinstance(obj, list):
        return [sanitize_for_diagnostics(item, depth + 1) for item in obj[:25]]
    return obj


def _safe_json(resp: httpx.Response, context: str) -> Any:
    """Parse JSON safely and surface clear diagnostics if Protect returned HTML/text."""
    try:
        return resp.json()
    except Exception as exc:
        preview = (resp.text or "")[:180].strip()
        raise RuntimeError(
            f"Unerwartete Antwort von UniFi Protect ({context}, HTTP {resp.status_code}): {preview or 'kein JSON'}"
        ) from exc


def _extract_uploaded_ringtone_id(data: Any) -> str | None:
    """Extract ringtone ID from either dict or list responses returned by Protect upload endpoints."""
    if isinstance(data, dict):
        rid = data.get("id") or data.get("ringtoneId") or data.get("name")
        return str(rid) if rid else None
    if isinstance(data, list):
        first_id: str | None = None
        for item in data:
            if not isinstance(item, dict):
                continue
            rid = item.get("id") or item.get("ringtoneId")
            if not rid:
                continue
            rid_str = str(rid)
            if first_id is None:
                first_id = rid_str
            meta = item.get("metadata") or {}
            supported = [str(s).lower() for s in (meta.get("supportedBy") or [])]
            fname = str(item.get("name") or rid_str).lower()
            if "chime" in supported or fname.endswith(".mp3"):
                return rid_str
        return first_id
    return None


def _looks_like_audio(resp: httpx.Response) -> str | None:
    """Validate that an HTTP response actually contains audio bytes (not JSON or HTML)."""
    if resp.status_code >= 400 or not resp.content or len(resp.content) < 128:
        return None
    ct = (resp.headers.get("content-type") or "").split(";")[0].strip().lower()
    if ct in ("application/json", "text/html", "text/plain", "application/xml"):
        return None
    head = resp.content[:16].lstrip()
    if head.startswith((b"{", b"[", b"<!", b"<html", b"<HTML")):
        return None
    if resp.content.startswith(b"ID3") or resp.content[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2", b"\xff\xe3"):
        return "audio/mpeg"
    if resp.content.startswith(b"OggS"):
        return "audio/ogg"
    if resp.content.startswith(b"RIFF") and resp.content[8:12] == b"WAVE":
        return "audio/wav"
    if ct.startswith("audio/"):
        return ct
    return None


class UniFiProtectClient:
    """Dual-mode client for UniFi Protect (official Integration API + local session API)."""

    def __init__(self, store: ConfigStore) -> None:
        self.store = store
        self._auth_lock = asyncio.Lock()
        self._cookies: httpx.Cookies = httpx.Cookies()
        self._csrf_token: str = ""
        self._logged_in_host: str = ""
        self._logged_in_user: str = ""
        self._logged_in_pw_hash: str = ""
        self._logged_in_verify_ssl: bool | None = None

        self._integration_client: httpx.AsyncClient | None = None
        self._integration_client_key: tuple[str, bool] | None = None
        self._local_client: httpx.AsyncClient | None = None
        self._local_client_key: tuple[str, bool] | None = None
        self._audio_cache: dict[str, tuple[bytes, str, str]] = {}

    def _cfg(self) -> dict[str, Any]:
        return self.store.get_settings()

    def _host(self) -> str:
        host = (self._cfg().get("protect_host") or "").strip().rstrip("/")
        if not host:
            raise ValueError("Kein UniFi Protect Host konfiguriert. Bitte zuerst unter Einstellungen eintragen.")
        return host

    def _verify_ssl(self) -> bool:
        return bool(self._cfg().get("verify_ssl", False))

    @staticmethod
    def _hash_secret(secret: str) -> str:
        return hashlib.sha256(secret.encode("utf-8")).hexdigest()

    async def _get_integration_client(self) -> httpx.AsyncClient:
        key = (self._host(), self._verify_ssl())
        if self._integration_client is None or self._integration_client_key != key:
            if self._integration_client is not None:
                await self._integration_client.aclose()
            self._integration_client = httpx.AsyncClient(
                base_url=key[0],
                verify=key[1],
                timeout=25.0,
                follow_redirects=True,
            )
            self._integration_client_key = key
        return self._integration_client

    async def _get_local_client(self) -> httpx.AsyncClient:
        key = (self._host(), self._verify_ssl())
        if self._local_client is None or self._local_client_key != key:
            if self._local_client is not None:
                await self._local_client.aclose()
            self._local_client = httpx.AsyncClient(
                base_url=key[0],
                verify=key[1],
                timeout=25.0,
                follow_redirects=True,
            )
            self._local_client_key = key
        return self._local_client

    async def reset_session(self) -> None:
        """Invalidate cached session cookies/CSRF token and close pooled HTTP clients."""
        async with self._auth_lock:
            self._cookies = httpx.Cookies()
            self._csrf_token = ""
            self._logged_in_host = ""
            self._logged_in_user = ""
            self._logged_in_pw_hash = ""
            self._logged_in_verify_ssl = None
            self._audio_cache.clear()
            await self.close()

    async def close(self) -> None:
        """Close pooled httpx.AsyncClient instances cleanly."""
        if self._integration_client is not None:
            await self._integration_client.aclose()
            self._integration_client = None
            self._integration_client_key = None
        if self._local_client is not None:
            await self._local_client.aclose()
            self._local_client = None
            self._local_client_key = None

    # --- Official Integration API (X-API-Key) ---

    async def integration_request(
        self,
        method: str,
        path: str,
        json_body: dict[str, Any] | None = None,
        files: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
        timeout: float = 25.0,
    ) -> httpx.Response:
        api_key = (self._cfg().get("api_key") or "").strip()
        if not api_key:
            raise ValueError("Kein UniFi Protect Integration API-Key konfiguriert.")
        headers = {
            "X-API-Key": api_key,
            "Accept": "application/json",
        }
        client = await self._get_integration_client()
        return await client.request(
            method,
            path,
            json=json_body,
            files=files,
            data=data,
            headers=headers,
            timeout=timeout,
        )

    # --- Internal Protect API (Local UniFi OS Session) ---

    async def ensure_local_session(self, force: bool = False) -> None:
        cfg = self._cfg()
        host = self._host()
        verify_ssl = self._verify_ssl()
        username = (cfg.get("username") or "").strip()
        password = cfg.get("password") or ""
        if not username or not password:
            raise ValueError(
                "Kein lokaler UniFi Protect Benutzer/Passwort konfiguriert "
                "(benötigt für Ringtone-Liste, G6 Entry Tonwechsel & Auto-Upload)."
            )

        pw_hash = self._hash_secret(password)
        async with self._auth_lock:
            if (
                not force
                and self._cookies
                and self._logged_in_host == host
                and self._logged_in_user == username
                and self._logged_in_pw_hash == pw_hash
                and self._logged_in_verify_ssl == verify_ssl
            ):
                return

            # Clear old cookies before re-authenticating
            if self._local_client is not None:
                self._local_client.cookies.clear()
            client = await self._get_local_client()
            resp = await client.post(
                "/api/auth/login",
                json={"username": username, "password": password, "rememberMe": True},
                headers={"Content-Type": "application/json", "Accept": "application/json"},
                timeout=20.0,
            )
            if resp.status_code >= 400:
                raise RuntimeError(
                    f"UniFi OS Login fehlgeschlagen (HTTP {resp.status_code}): "
                    f"Bitte lokalen Benutzer, Passwort und Protect-Admin-Rechte prüfen."
                )
            self._cookies = httpx.Cookies(resp.cookies)
            self._csrf_token = (
                resp.headers.get("X-CSRF-Token")
                or resp.headers.get("x-csrf-token")
                or resp.headers.get("X-Updated-CSRF-Token")
                or ""
            )
            self._logged_in_host = host
            self._logged_in_user = username
            self._logged_in_pw_hash = pw_hash
            self._logged_in_verify_ssl = verify_ssl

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
            client = await self._get_local_client()
            headers: dict[str, str] = {"Accept": "application/json"}
            if self._csrf_token:
                headers["X-CSRF-Token"] = self._csrf_token
            resp = await client.request(
                method,
                path,
                json=json_body,
                files=files,
                data=data,
                headers=headers,
                cookies=self._cookies,
                timeout=timeout,
            )
            if resp.headers.get("X-Updated-CSRF-Token"):
                self._csrf_token = resp.headers["X-Updated-CSRF-Token"]
            if resp.status_code in (401, 403) and attempt == 0:
                await self.ensure_local_session(force=True)
                continue
            return resp
        raise RuntimeError("Lokale Protect-Anfrage nach Re-Login fehlgeschlagen.")

    # --- Discovery & Data Normalization ---

    def _detect_doorbell_tone_info(self, raw_cam: dict[str, Any]) -> dict[str, Any]:
        """Inspect raw camera JSON (e.g., G6 Entry, G4 Doorbell Pro) to locate native ringtone fields."""
        custom_path = (self._cfg().get("custom_doorbell_tone_path") or "").strip()
        paths_to_check = ([custom_path] if custom_path else []) + DOORBELL_TONE_FIELD_CANDIDATES

        nullable_match: str | None = None
        for path in paths_to_check:
            exists, val = has_nested(raw_cam, path)
            if not exists:
                continue
            if val is not None:
                return {
                    "supported": True,
                    "field_path": path,
                    "current_ringtone_id": val if isinstance(val, str) else str(val),
                }
            if nullable_match is None:
                nullable_match = path

        # Deep heuristic search for any key containing 'ringtone' inside camera object
        found = self._find_key_recursive(raw_cam, "ringtone")
        if found:
            path, val = found
            return {
                "supported": True,
                "field_path": path,
                "current_ringtone_id": val if isinstance(val, str) else (str(val) if val is not None else None),
            }

        # Check ringSettings list on camera itself (some firmware versions)
        ring_settings = raw_cam.get("ringSettings")
        if isinstance(ring_settings, list) and ring_settings:
            first = ring_settings[0] if isinstance(ring_settings[0], dict) else {}
            if "ringtoneId" in first:
                return {
                    "supported": True,
                    "field_path": "ringSettings[0].ringtoneId",
                    "current_ringtone_id": first.get("ringtoneId"),
                }

        # Key exists with explicit null value (e.g., G4 Doorbell Pro before custom tone is set)
        if nullable_match:
            return {
                "supported": True,
                "field_path": nullable_match,
                "current_ringtone_id": None,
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
        nullable: tuple[str, Any] | None = None
        for k, v in obj.items():
            full = f"{prefix}.{k}" if prefix else k
            if needle in k.lower() and not isinstance(v, (dict, list)):
                if v is not None:
                    return full, v
                if nullable is None:
                    nullable = (full, None)
            if isinstance(v, dict):
                sub = self._find_key_recursive(v, needle, full, depth + 1)
                if sub:
                    if sub[1] is not None:
                        return sub
                    if nullable is None:
                        nullable = sub
        return nullable

    @staticmethod
    def _merge_referenced_chime_ringtones(
        result_map: dict[str, dict[str, Any]],
        chimes: list[dict[str, Any]],
    ) -> None:
        """Ensure any ringtoneId referenced by active chimes appears even if missing from catalog."""
        known_ids = {rid for r in result_map.values() for rid in (r.get("all_ids") or [r.get("id")])}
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

    @staticmethod
    def _group_file_ringtones(
        file_ringtones: list[dict[str, Any]],
        boot_by_name: dict[str, dict[str, Any]],
    ) -> dict[str, dict[str, Any]]:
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
                    "chime_file_name": None,
                    "doorbell_file_name": None,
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
                if item.get("name"):
                    rec["chime_file_name"] = str(item["name"])
                if item.get("size"):
                    rec["size"] = item.get("size")
            if is_doorbell:
                rec["doorbell_ringtone_id"] = fid
                if item.get("name"):
                    rec["doorbell_file_name"] = str(item["name"])
                if rec["size"] is None and item.get("size"):
                    rec["size"] = item.get("size")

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
        return result_map

    @staticmethod
    def _extract_bootstrap_ringtones(raw_boot_list: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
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
        return ringtones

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

        boot_by_name = {
            str(item["name"]).strip().lower(): item
            for item in raw_boot_list
            if isinstance(item, dict) and item.get("name")
        }

        if file_ringtones:
            result_map = self._group_file_ringtones(file_ringtones, boot_by_name)
        else:
            result_map = self._extract_bootstrap_ringtones(raw_boot_list)

        self._merge_referenced_chime_ringtones(result_map, chimes)
        return sorted(
            result_map.values(),
            key=lambda r: (0 if r.get("is_default") else 1, str(r.get("name", "")).lower()),
        )

    def _find_cached_ringtone(self, ringtone_ref: str) -> dict[str, Any] | None:
        if not ringtone_ref:
            return None
        cached = self.store.get_ringtones()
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
                return rt
        return None

    def resolve_ringtone_id(self, ringtone_ref: str, target: str = "chime") -> str:
        """Resolve any tone identifier (chime ID, doorbell ID, bootstrap ID, or name) to the target device's exact ID."""
        rt = self._find_cached_ringtone(ringtone_ref)
        if not rt:
            return ringtone_ref
        if target == "doorbell" and rt.get("doorbell_ringtone_id"):
            return str(rt["doorbell_ringtone_id"])
        if target == "chime" and rt.get("chime_ringtone_id"):
            return str(rt["chime_ringtone_id"])
        return str(rt.get("id") or ringtone_ref)

    def resolve_ringtone_name(self, ringtone_ref: str) -> str:
        """Return human-readable tone name for activity logs."""
        rt = self._find_cached_ringtone(ringtone_ref)
        if rt and rt.get("name"):
            return str(rt["name"])
        return ringtone_ref[:16] if ringtone_ref else "unbekannt"

    def _device_name(self, kind: str, device_id: str) -> str:
        devices = self.store.get_devices()
        for item in devices.get(kind, []):
            if item.get("id") == device_id and item.get("name"):
                return str(item["name"])
        return device_id[:8]

    async def discover(self) -> dict[str, Any]:
        """Discover all Chimes, Doorbells (including G6 Entry), and Ringtones concurrently."""
        cfg = self._cfg()
        has_key = bool(cfg.get("api_key"))
        has_local = bool(cfg.get("username") and cfg.get("password"))

        int_chimes: list[dict[str, Any]] = []
        int_cameras: list[dict[str, Any]] = []
        bootstrap: dict[str, Any] = {}
        file_ringtones: list[dict[str, Any]] = []
        errors: list[str] = []

        # Warm local session once before parallel local requests
        local_ready = False
        if has_local:
            try:
                await self.ensure_local_session(force=False)
                local_ready = True
            except Exception as exc:
                errors.append(f"Lokale API Login: {exc}")

        async def _fetch_int_chimes() -> list[dict[str, Any]]:
            resp = await self.integration_request("GET", "/proxy/protect/integration/v1/chimes")
            if resp.status_code >= 400:
                raise RuntimeError(f"HTTP {resp.status_code}")
            payload = _safe_json(resp, "/integration/v1/chimes")
            return payload if isinstance(payload, list) else payload.get("data", [])

        async def _fetch_int_cameras() -> list[dict[str, Any]]:
            resp = await self.integration_request("GET", "/proxy/protect/integration/v1/cameras")
            if resp.status_code >= 400:
                raise RuntimeError(f"HTTP {resp.status_code}")
            payload = _safe_json(resp, "/integration/v1/cameras")
            return payload if isinstance(payload, list) else payload.get("data", [])

        async def _fetch_bootstrap() -> dict[str, Any]:
            resp = await self.local_request("GET", "/proxy/protect/api/bootstrap")
            if resp.status_code >= 400:
                raise RuntimeError(f"HTTP {resp.status_code}")
            payload = _safe_json(resp, "/api/bootstrap")
            return payload if isinstance(payload, dict) else {}

        async def _fetch_file_ringtones() -> list[dict[str, Any]]:
            resp = await self.local_request("GET", "/proxy/protect/api/files/ringtones")
            if resp.status_code >= 400:
                return []
            payload = _safe_json(resp, "/api/files/ringtones")
            return payload if isinstance(payload, list) else []

        tasks: list[tuple[str, Any]] = []
        if has_key:
            tasks.append(("int_chimes", _fetch_int_chimes()))
            tasks.append(("int_cameras", _fetch_int_cameras()))
        if local_ready:
            tasks.append(("bootstrap", _fetch_bootstrap()))
            tasks.append(("file_ringtones", _fetch_file_ringtones()))

        if tasks:
            results = await asyncio.gather(*(coro for _, coro in tasks), return_exceptions=True)
            for (name, _), res in zip(tasks, results):
                if isinstance(res, Exception):
                    if name == "int_chimes":
                        errors.append(f"Integration API /chimes: {res}")
                    elif name == "int_cameras":
                        errors.append(f"Integration API /cameras: {res}")
                    elif name == "bootstrap":
                        errors.append(f"Lokale API /bootstrap: {res}")
                    # /api/files/ringtones is optional on older Protect versions
                    continue
                if name == "int_chimes":
                    int_chimes = res
                elif name == "int_cameras":
                    int_cameras = res
                elif name == "bootstrap":
                    bootstrap = res
                elif name == "file_ringtones":
                    file_ringtones = res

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

        ringtones = self._extract_ringtones(bootstrap, chimes, file_ringtones=file_ringtones)

        # Fallback probe on /api/ringtones if neither files/ringtones nor bootstrap returned catalog entries
        if local_ready and not file_ringtones and not any(r.get("nvr_type") != "referenced" for r in ringtones):
            try:
                r_rt = await self.local_request("GET", "/proxy/protect/api/ringtones")
                if r_rt.status_code < 400:
                    rt_json = _safe_json(r_rt, "/api/ringtones")
                    if isinstance(rt_json, list):
                        ringtones = self._extract_ringtones({"ringtones": rt_json}, chimes)
            except Exception as exc:
                logger.debug("Optional /api/ringtones fallback skipped: %s", exc)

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
        tone_label = self.resolve_ringtone_name(resolved_ringtone_id)
        chime_label = self._device_name("chimes", chime_id)

        # First fetch current chime state so we preserve all other paired doorbells/fields
        current_chime: dict[str, Any] = {}
        if use_integration:
            r_get = await self.integration_request("GET", f"/proxy/protect/integration/v1/chimes/{chime_id}")
            if r_get.status_code < 400:
                current_chime = _safe_json(r_get, f"GET chime {chime_id}")
        if not current_chime and cfg.get("username") and cfg.get("password"):
            r_get = await self.local_request("GET", f"/proxy/protect/api/chimes/{chime_id}")
            if r_get.status_code < 400:
                current_chime = _safe_json(r_get, f"GET local chime {chime_id}")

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
                    f"Chime-Ton per offizieller API gesetzt ({chime_label}: '{tone_label}')",
                )
                return {"success": True, "method": "integration_api", "data": _safe_json(resp, "PATCH chime")}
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
            f"Chime-Ton per lokaler Protect-API gesetzt ({chime_label}: '{tone_label}')",
        )
        return {"success": True, "method": "local_api", "data": _safe_json(resp, "PATCH local chime")}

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
        raw_cam = _safe_json(r_cam, f"GET camera {camera_id}")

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

        cam_label = raw_cam.get("name") or self._device_name("doorbells", camera_id)
        tone_label = self.resolve_ringtone_name(resolved_ringtone_id) if resolved_ringtone_id else "unverändert"
        self.store.add_log(
            "info",
            f"Türklingel aktualisiert ({cam_label}: '{tone_label}')",
        )
        return {
            "success": True,
            "field_path": used_field_path,
            "ringtone_id": resolved_ringtone_id,
            "data": _safe_json(resp, "PATCH camera"),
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

        safe_stem = re.sub(r"[^A-Za-z0-9_-]+", "_", display_name or "").strip("_") or "CustomTone"
        filename = f"{safe_stem}.mp3"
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
                    data: Any = {}
                    try:
                        data = resp.json()
                    except Exception as exc:
                        logger.debug("Upload response was not JSON: %s", exc)
                    ringtone_id = _extract_uploaded_ringtone_id(data)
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

        slots = self.store.get_protect_slot_stats(PROTECT_RECOMMENDED_MAX_SLOTS)
        has_400 = any(a.get("status") == 400 for a in attempts)
        if has_400 and slots["total"] >= PROTECT_RECOMMENDED_MAX_SLOTS:
            msg = (
                f"UniFi Protect hat den Upload abgelehnt (HTTP 400) – vermutlich ist das Protect-Limit von "
                f"ca. {PROTECT_RECOMMENDED_MAX_SLOTS} Tönen erreicht (aktuell {slots['total']} Töne: "
                f"{slots['default_count']} Standard + {slots['custom_count']} eigene). "
                "Bitte lösche zuerst einen nicht mehr benötigten eigenen Ton im Tab 'Geräte & Töne' oder in Protect."
            )
        else:
            msg = (
                "UniFi Protect hat den automatischen Upload über die bekannten Endpunkte nicht akzeptiert. "
                "Du kannst die bereits fertig konvertierte MP3 direkt hier herunterladen, 1× in Protect "
                "(Settings → System → Audio Files) hochladen und anschließend auf 'Mit Protect synchronisieren' klicken."
            )

        self.store.add_log(
            "warning",
            f"Direkt-Upload für '{display_name}' von Protect abgelehnt.",
            msg,
        )
        return {
            "success": False,
            "limit_likely_reached": bool(has_400 and slots["total"] >= PROTECT_RECOMMENDED_MAX_SLOTS),
            "protect_slots": slots,
            "message": msg,
            "attempts": attempts,
        }

    # --- Preview & Delete Protect Ringtones ---

    def _find_local_matching_mp3(self, rt: dict[str, Any]) -> tuple[bytes, str, str] | None:
        """If this Protect ringtone matches a sound in the local studio library, serve its MP3 immediately."""
        all_ids = {str(x) for x in (rt.get("all_ids") or [])}
        for key in ("id", "chime_ringtone_id", "doorbell_ringtone_id", "bootstrap_ringtone_id"):
            if rt.get(key):
                all_ids.add(str(rt[key]))
        rt_norm = re.sub(r"[^a-z0-9]+", "", str(rt.get("name") or "").lower())

        for sound in self.store.list_sounds():
            pid = str(sound.get("protect_ringtone_id") or "")
            sname_norm = re.sub(r"[^a-z0-9]+", "", str(sound.get("name") or "").lower())
            if (pid and pid in all_ids) or (rt_norm and sname_norm == rt_norm):
                fname = sound.get("mp3_file")
                if not fname:
                    continue
                target = (self.store.export_audio_dir / Path(fname).name).resolve()
                if str(target).startswith(str(self.store.audio_dir.resolve())) and target.exists():
                    return target.read_bytes(), "audio/mpeg", f"{rt.get('name') or 'tone'}.mp3"
        return None

    async def fetch_ringtone_audio(self, ringtone_ref: str) -> tuple[bytes, str, str]:
        """Fetch audio bytes for a Protect ringtone (local match first, then Protect session proxy)."""
        rt = self._find_cached_ringtone(ringtone_ref)
        if not rt:
            raise FileNotFoundError(f"Protect-Ton '{ringtone_ref}' nicht im Cache gefunden.")

        cache_key = str(rt.get("id") or ringtone_ref)
        if cache_key in self._audio_cache:
            return self._audio_cache[cache_key]

        # 1. Instant local match if uploaded via Chime Studio
        local_match = self._find_local_matching_mp3(rt)
        if local_match:
            return local_match

        cfg = self._cfg()
        if not (cfg.get("username") and cfg.get("password")):
            raise ValueError(
                "Für die Browser-Vorschau von Protect-Tönen wird der lokale Protect-Benutzer benötigt."
            )

        candidates: list[str] = []
        seen_paths: set[str] = set()

        def _add(path: str) -> None:
            if path not in seen_paths:
                seen_paths.add(path)
                candidates.append(path)

        chime_fname = rt.get("chime_file_name")
        chime_id = rt.get("chime_ringtone_id")
        boot_id = rt.get("bootstrap_ringtone_id")
        db_fname = rt.get("doorbell_file_name")
        db_id = rt.get("doorbell_ringtone_id")

        if chime_fname:
            _add(f"/proxy/protect/api/files/ringtones/{quote(str(chime_fname), safe='')}")
        if chime_id:
            _add(f"/proxy/protect/api/files/ringtones/{quote(str(chime_id), safe='')}")
        if boot_id:
            _add(f"/proxy/protect/api/ringtones/{quote(str(boot_id), safe='')}/download")
            _add(f"/proxy/protect/api/ringtones/{quote(str(boot_id), safe='')}")
        if db_fname:
            _add(f"/proxy/protect/api/files/ringtones/{quote(str(db_fname), safe='')}")
        if db_id:
            _add(f"/proxy/protect/api/files/ringtones/{quote(str(db_id), safe='')}")

        for path in candidates:
            try:
                resp = await self.local_request("GET", path, timeout=15.0)
                media_type = _looks_like_audio(resp)
                if media_type:
                    ext = ".ogg" if media_type == "audio/ogg" else ".mp3"
                    safe_name = re.sub(r"[^A-Za-z0-9_-]+", "_", str(rt.get("name") or "tone")).strip("_") or "tone"
                    entry = (resp.content, media_type, f"{safe_name}{ext}")
                    if len(self._audio_cache) >= MAX_AUDIO_CACHE_ENTRIES:
                        self._audio_cache.pop(next(iter(self._audio_cache)))
                    self._audio_cache[cache_key] = entry
                    return entry
            except Exception as exc:
                logger.debug("Ringtone audio probe failed for %s: %s", path, exc)

        raise FileNotFoundError(
            "UniFi Protect liefert für diesen Ton keinen direkten Audio-Download – "
            "nutze den 🔔-Button rechts am Ton, um ihn direkt über deinen Smart Chime anzuhören."
        )

    async def delete_ringtone(self, ringtone_ref: str, force: bool = False) -> dict[str, Any]:
        """Delete a custom (non-default) ringtone directly from UniFi Protect."""
        cfg = self._cfg()
        if not (cfg.get("username") and cfg.get("password")):
            raise ValueError("Zum Löschen von Protect-Tönen wird der lokale Protect-Benutzer benötigt.")

        rt = self._find_cached_ringtone(ringtone_ref)
        if not rt:
            raise FileNotFoundError(f"Protect-Ton '{ringtone_ref}' nicht gefunden.")
        if rt.get("is_default"):
            raise ValueError("Standardtöne von UniFi Protect können nicht gelöscht werden.")

        usage = self.store.find_ringtone_usage(rt)
        in_use_parts: list[str] = []
        if usage["chimes"]:
            in_use_parts.append(f"Chimes: {', '.join(usage['chimes'])}")
        if usage["doorbells"]:
            in_use_parts.append(f"Türklingeln: {', '.join(usage['doorbells'])}")
        if usage["presets"]:
            in_use_parts.append(f"Presets: {', '.join(usage['presets'])}")

        if in_use_parts and not force:
            raise ValueError(
                f"Ton '{rt['name']}' wird noch verwendet ({' | '.join(in_use_parts)}). "
                "Bitte zuerst wechseln oder Löschen ausdrücklich bestätigen."
            )

        candidates: list[str] = []
        boot_id = rt.get("bootstrap_ringtone_id")
        chime_fname = rt.get("chime_file_name")
        chime_id = rt.get("chime_ringtone_id")

        if boot_id:
            candidates.append(f"/proxy/protect/api/ringtones/{quote(str(boot_id), safe='')}")
        if chime_fname:
            candidates.append(
                f"/proxy/protect/api/files/ringtones/{quote(str(chime_fname), safe='')}?ignoreFileExtension=true"
            )
        if chime_id and chime_id != chime_fname:
            candidates.append(
                f"/proxy/protect/api/files/ringtones/{quote(str(chime_id), safe='')}?ignoreFileExtension=true"
            )

        attempts: list[dict[str, Any]] = []
        for path in candidates:
            try:
                resp = await self.local_request("DELETE", path, timeout=20.0)
                attempts.append({"endpoint": path, "status": resp.status_code, "body": resp.text[:160]})
                if resp.status_code < 400:
                    all_ids = {str(x) for x in (rt.get("all_ids") or [])}
                    for key in ("id", "chime_ringtone_id", "doorbell_ringtone_id", "bootstrap_ringtone_id"):
                        if rt.get(key):
                            all_ids.add(str(rt[key]))
                    self._audio_cache.pop(str(rt.get("id") or ""), None)
                    self.store.clear_sound_protect_ref(all_ids)
                    self.store.add_log("info", f"Eigener Ton '{rt['name']}' aus UniFi Protect gelöscht")
                    return {
                        "deleted": True,
                        "name": rt["name"],
                        "endpoint": path,
                        "usage": usage,
                    }
            except Exception as exc:
                attempts.append({"endpoint": path, "error": str(exc)})

        raise RuntimeError(
            f"Ton '{rt['name']}' konnte nicht über die Protect-API gelöscht werden "
            f"(Versuche: {attempts}). Bitte direkt in UniFi Protect unter Einstellungen → System → Audiodateien löschen."
        )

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
                        body = _safe_json(resp, path)
                        if name == "cameras" and isinstance(body, list):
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
                    boot = _safe_json(r_boot, "/api/bootstrap")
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
                            k for k in nvr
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
                        "sample": sanitize_for_diagnostics(_safe_json(resp, path))
                        if resp.status_code < 400
                        else resp.text[:180],
                    }
                except Exception as exc:
                    report["local_api"][name] = {"error": str(exc)}

        return report
