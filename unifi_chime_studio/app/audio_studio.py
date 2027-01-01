"""Audio Studio: upload, URL/yt-dlp download, MyInstants search, ffmpeg trim/fade/MP3 export."""

from __future__ import annotations

import asyncio
import html
import ipaddress
import json
import re
import socket
import subprocess
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus, urljoin, urlparse

import httpx

from .config_store import ConfigStore


ALLOWED_EXTENSIONS = {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".webm", ".aac", ".opus"}
MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # 50 MB source limit
PROTECT_MAX_BYTES = 950 * 1024       # Stay safely under UniFi Protect's 1 MB MP3 limit
MAX_REDIRECTS = 5


def sanitize_protect_name(raw_name: str) -> str:
    """UniFi Protect works most reliably with alphanumeric names starting with a capital letter."""
    cleaned = re.sub(r"[^A-Za-z0-9 _-]+", "", raw_name or "").strip()
    cleaned = re.sub(r"\s+", " ", cleaned)[:40]
    if not cleaned:
        cleaned = "CustomTone"
    if not cleaned[0].isalpha():
        cleaned = "Tone " + cleaned
    return cleaned[0].upper() + cleaned[1:]


def safe_filename_stem(raw_name: str) -> str:
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", sanitize_protect_name(raw_name)).strip("_")
    return stem or "CustomTone"


def validate_external_url(url: str) -> str:
    """SSRF protection: only allow public http/https URLs (non-private, non-loopback)."""
    parsed = urlparse((url or "").strip())
    if parsed.scheme not in ("http", "https"):
        raise ValueError("Nur http:// und https:// URLs sind erlaubt.")
    if not parsed.hostname:
        raise ValueError("Ungültige URL ohne Hostnamen.")
    host = parsed.hostname.lower()
    if host in ("localhost", "supervisor", "hassio", "homeassistant") or host.endswith(".local"):
        raise ValueError("Lokale/interne Hostnamen sind für URL-Downloads nicht erlaubt.")
    try:
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80))
        for info in infos:
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                raise ValueError("Private oder interne IP-Adressen sind für URL-Downloads blockiert.")
    except socket.gaierror as exc:
        raise ValueError(f"Host konnte nicht aufgelöst werden: {host}") from exc
    return parsed.geturl()


async def validate_external_url_async(url: str) -> str:
    """Run DNS-based SSRF check off the asyncio event loop."""
    return await asyncio.to_thread(validate_external_url, url)


def probe_audio(file_path: Path) -> dict[str, Any]:
    """Read duration, codec, channels, sample_rate via ffprobe."""
    cmd = [
        "ffprobe",
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(file_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=20, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"ffprobe fehlgeschlagen: {res.stderr.strip()}")
    data = json.loads(res.stdout or "{}")
    fmt = data.get("format", {})
    streams = [s for s in data.get("streams", []) if s.get("codec_type") == "audio"]
    audio_stream = streams[0] if streams else {}
    duration = float(fmt.get("duration") or audio_stream.get("duration") or 0.0)
    return {
        "duration": round(duration, 3),
        "size_bytes": file_path.stat().st_size if file_path.exists() else 0,
        "codec": audio_stream.get("codec_name", "unknown"),
        "sample_rate": int(audio_stream.get("sample_rate") or 0),
        "channels": int(audio_stream.get("channels") or 0),
    }


def render_protect_mp3(
    source_path: Path,
    output_path: Path,
    start_sec: float = 0.0,
    end_sec: float | None = None,
    fade_in: float = 0.0,
    fade_out: float = 0.0,
    volume_db: float = 0.0,
    normalize: bool = False,
) -> dict[str, Any]:
    """Trim, fade, optionally normalize, and encode as UniFi Protect-ready mono MP3 (< 950 KB)."""
    meta = probe_audio(source_path)
    total_dur = max(meta["duration"], 0.1)
    start = max(0.0, min(float(start_sec or 0.0), max(total_dur - 0.1, 0.0)))
    end = total_dur if end_sec is None or float(end_sec) <= 0 else min(float(end_sec), total_dur)
    if end <= start + 0.1:
        end = min(total_dur, start + 0.5)
    clip_dur = max(0.1, end - start)

    filters: list[str] = []
    if normalize:
        filters.append("loudnorm=I=-14:TP=-1.5:LRA=11")
    if abs(float(volume_db or 0.0)) > 0.05:
        filters.append(f"volume={float(volume_db):.1f}dB")
    if fade_in and float(fade_in) > 0:
        fi = min(float(fade_in), clip_dur / 2.0)
        filters.append(f"afade=t=in:st=0:d={fi:.2f}")
    if fade_out and float(fade_out) > 0:
        fo = min(float(fade_out), clip_dur / 2.0)
        fo_start = max(0.0, clip_dur - fo)
        filters.append(f"afade=t=out:st={fo_start:.2f}:d={fo:.2f}")

    # Try descending bitrates so the rendered MP3 stays safely below Protect's 1 MB upload cap
    chosen_bitrate = "128k"
    for bitrate in ("128k", "96k", "64k", "48k", "32k"):
        chosen_bitrate = bitrate
        cmd = [
            "ffmpeg",
            "-y",
            "-ss",
            f"{start:.3f}",
            "-t",
            f"{clip_dur:.3f}",
            "-i",
            str(source_path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "44100",
            "-c:a",
            "libmp3lame",
            "-b:a",
            bitrate,
        ]
        if filters:
            cmd.extend(["-af", ",".join(filters)])
        cmd.append(str(output_path))

        res = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
        if res.returncode != 0:
            raise RuntimeError(f"ffmpeg Konvertierung fehlgeschlagen: {res.stderr[-400:]}")
        if output_path.stat().st_size <= PROTECT_MAX_BYTES:
            break

    out_meta = probe_audio(output_path)
    out_meta["bitrate"] = chosen_bitrate
    out_meta["protect_ready"] = out_meta["size_bytes"] <= 1024 * 1024
    return out_meta


class AudioStudio:
    """Manages local sound library, uploads, URL/yt-dlp downloads, and MyInstants search."""

    def __init__(self, store: ConfigStore) -> None:
        self.store = store

    def _sound_paths(self, sound_id: str, ext: str = ".mp3") -> tuple[Path, Path]:
        clean_id = re.sub(r"[^A-Za-z0-9_-]", "", sound_id)
        if not clean_id:
            raise ValueError("Ungültige Sound-ID.")
        return (
            self.store.raw_audio_dir / f"{clean_id}{ext}",
            self.store.export_audio_dir / f"{clean_id}.mp3",
        )

    def get_audio_file(self, sound_id: str, raw: bool = False) -> Path:
        sound = self.store.get_sound(sound_id)
        if not sound:
            raise FileNotFoundError("Sound nicht gefunden.")
        key = "raw_file" if raw else "mp3_file"
        filename = sound.get(key) or sound.get("mp3_file")
        if not filename:
            raise FileNotFoundError("Audiodatei fehlt.")
        base = self.store.raw_audio_dir if raw and sound.get("raw_file") else self.store.export_audio_dir
        target = (base / Path(filename).name).resolve()
        if not str(target).startswith(str(self.store.audio_dir.resolve())) or not target.exists():
            raise FileNotFoundError("Audiodatei nicht auf Datenträger vorhanden.")
        return target

    async def save_upload(
        self,
        filename: str,
        content: bytes,
        title: str | None = None,
        source: str = "upload",
        source_url: str = "",
    ) -> dict[str, Any]:
        if len(content) == 0:
            raise ValueError("Leere Datei.")
        if len(content) > MAX_UPLOAD_BYTES:
            raise ValueError("Datei überschreitet das Limit von 50 MB.")

        ext = Path(filename or "audio.mp3").suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            ext = ".mp3"

        sound_id = str(uuid.uuid4())[:12]
        raw_path, mp3_path = self._sound_paths(sound_id, ext)
        raw_path.write_bytes(content)

        display_name = sanitize_protect_name(title or Path(filename).stem)
        try:
            raw_meta = await asyncio.to_thread(probe_audio, raw_path)
            # Default initial render: cap at 30s if long, user can trim freely in waveform editor
            initial_end = min(raw_meta["duration"], 30.0) if raw_meta["duration"] > 30.0 else raw_meta["duration"]
            mp3_meta = await asyncio.to_thread(
                render_protect_mp3,
                raw_path,
                mp3_path,
                0.0,
                initial_end,
            )
        except Exception:
            raw_path.unlink(missing_ok=True)
            mp3_path.unlink(missing_ok=True)
            raise

        record = {
            "id": sound_id,
            "name": display_name,
            "source": source,
            "source_url": source_url,
            "raw_file": raw_path.name,
            "mp3_file": mp3_path.name,
            "raw_duration": raw_meta["duration"],
            "duration": mp3_meta["duration"],
            "size_bytes": mp3_meta["size_bytes"],
            "bitrate": mp3_meta["bitrate"],
            "protect_ready": mp3_meta["protect_ready"],
            "trim_start": 0.0,
            "trim_end": round(initial_end, 3),
            "fade_in": 0.0,
            "fade_out": 0.0,
            "volume_db": 0.0,
            "normalize": False,
            "protect_ringtone_id": None,
        }
        self.store.upsert_sound(record)
        self.store.add_log("info", f"Sound '{display_name}' hinzugefügt ({source})")
        return record

    async def process_sound(
        self,
        sound_id: str,
        name: str | None = None,
        start_sec: float = 0.0,
        end_sec: float | None = None,
        fade_in: float = 0.0,
        fade_out: float = 0.0,
        volume_db: float = 0.0,
        normalize: bool = False,
    ) -> dict[str, Any]:
        sound = self.store.get_sound(sound_id)
        if not sound:
            raise FileNotFoundError("Sound nicht gefunden.")
        raw_path = self.get_audio_file(sound_id, raw=True)
        _, mp3_path = self._sound_paths(sound_id, ".mp3")

        mp3_meta = await asyncio.to_thread(
            render_protect_mp3,
            raw_path,
            mp3_path,
            start_sec,
            end_sec,
            fade_in,
            fade_out,
            volume_db,
            normalize,
        )
        if name:
            sound["name"] = sanitize_protect_name(name)
        sound["mp3_file"] = mp3_path.name
        sound["duration"] = mp3_meta["duration"]
        sound["size_bytes"] = mp3_meta["size_bytes"]
        sound["bitrate"] = mp3_meta["bitrate"]
        sound["protect_ready"] = mp3_meta["protect_ready"]
        sound["trim_start"] = round(float(start_sec or 0.0), 3)
        sound["trim_end"] = round(float(end_sec if end_sec else sound["raw_duration"]), 3)
        sound["fade_in"] = round(float(fade_in or 0.0), 2)
        sound["fade_out"] = round(float(fade_out or 0.0), 2)
        sound["volume_db"] = round(float(volume_db or 0.0), 1)
        sound["normalize"] = bool(normalize)
        self.store.upsert_sound(sound)
        self.store.add_log(
            "info",
            f"Sound '{sound['name']}' bearbeitet ({sound['duration']:.1f}s, {sound['size_bytes'] // 1024} KB)",
        )
        return sound

    async def _download_direct_safe(self, clean_url: str) -> tuple[bytes, str]:
        """Stream a direct audio file while re-validating every redirect target against SSRF."""
        current_url = clean_url
        headers = {"User-Agent": "UniFiChimeStudio/1.3"}
        async with httpx.AsyncClient(follow_redirects=False, timeout=30.0) as client:
            for _ in range(MAX_REDIRECTS + 1):
                async with client.stream("GET", current_url, headers=headers) as resp:
                    if resp.status_code in (301, 302, 303, 307, 308):
                        loc = resp.headers.get("location")
                        if not loc:
                            raise ValueError("Ungültige Weiterleitung ohne Ziel-URL.")
                        next_url = urljoin(current_url, loc)
                        current_url = await validate_external_url_async(next_url)
                        continue

                    resp.raise_for_status()
                    content_len = resp.headers.get("content-length")
                    if content_len and content_len.isdigit() and int(content_len) > MAX_UPLOAD_BYTES:
                        raise ValueError("Heruntergeladene Datei ist größer als 50 MB.")

                    buf = bytearray()
                    async for chunk in resp.aiter_bytes(chunk_size=65536):
                        buf.extend(chunk)
                        if len(buf) > MAX_UPLOAD_BYTES:
                            raise ValueError("Heruntergeladene Datei ist größer als 50 MB.")
                    return bytes(buf), current_url

        raise ValueError("Zu viele Weiterleitungen beim Herunterladen der Audiodatei.")

    async def download_from_url(self, url: str, title: str | None = None) -> dict[str, Any]:
        """Download direct audio file or extract audio via yt-dlp (YouTube, SoundCloud, etc.)."""
        clean_url = await validate_external_url_async(url)
        parsed = urlparse(clean_url)
        path_ext = Path(parsed.path).suffix.lower()

        # Fast path: direct audio file link (with SSRF-checked redirects + streaming size cap)
        if path_ext in ALLOWED_EXTENSIONS:
            content, final_url = await self._download_direct_safe(clean_url)
            fname = Path(urlparse(final_url).path).name or Path(parsed.path).name or "download.mp3"
            return await self.save_upload(
                filename=fname,
                content=content,
                title=title or Path(fname).stem,
                source="url",
                source_url=clean_url,
            )

        # yt-dlp path for YouTube / audio pages
        tmp_id = str(uuid.uuid4())[:10]
        tmp_template = str(self.store.raw_audio_dir / f"ytdl_{tmp_id}.%(ext)s")

        def _run_ytdlp() -> tuple[Path, str]:
            cmd = [
                "yt-dlp",
                "--no-playlist",
                "--proto",
                "http,https",
                "--max-filesize",
                "45M",
                "--extract-audio",
                "--audio-format",
                "mp3",
                "--audio-quality",
                "192K",
                "--print",
                "after_move:title",
                "--print",
                "after_move:filepath",
                "-o",
                tmp_template,
                clean_url,
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=90, check=False)
            if res.returncode != 0:
                err_tail = (res.stderr or res.stdout or "Unbekannter yt-dlp Fehler").strip()[-400:]
                raise RuntimeError(f"yt-dlp Download fehlgeschlagen: {err_tail}")
            lines = [line.strip() for line in res.stdout.splitlines() if line.strip()]
            if len(lines) < 2:
                matches = list(self.store.raw_audio_dir.glob(f"ytdl_{tmp_id}.*"))
                if not matches:
                    raise RuntimeError("yt-dlp hat keine Audiodatei erzeugt.")
                return matches[0], title or matches[0].stem
            dl_title = lines[-2]
            dl_path = Path(lines[-1])
            return dl_path, title or dl_title

        dl_path, resolved_title = await asyncio.to_thread(_run_ytdlp)
        try:
            content = dl_path.read_bytes()
        finally:
            dl_path.unlink(missing_ok=True)
            for leftover in self.store.raw_audio_dir.glob(f"ytdl_{tmp_id}.*"):
                leftover.unlink(missing_ok=True)

        return await self.save_upload(
            filename=dl_path.name,
            content=content,
            title=resolved_title,
            source="yt-dlp",
            source_url=clean_url,
        )

    async def search_myinstants(self, query: str, limit: int = 24) -> list[dict[str, Any]]:
        """Search MyInstants public soundboard without requiring an API key."""
        q = (query or "").strip()
        if not q:
            search_url = "https://www.myinstants.com/en/index/de/"
        else:
            search_url = f"https://www.myinstants.com/en/search/?name={quote_plus(q)}"

        async with httpx.AsyncClient(follow_redirects=True, timeout=15.0) as client:
            resp = await client.get(
                search_url,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
                    ),
                    "Accept-Language": "de-DE,de;q=0.9,en;q=0.8",
                },
            )
            resp.raise_for_status()
            body = resp.text

        # Parse play('/media/sounds/...mp3', ...) buttons + title links
        results: list[dict[str, Any]] = []
        seen: set[str] = set()
        pattern = re.compile(
            r"play\(\s*'(/media/sounds/[^']+\.mp3)'[^)]*\)[^>]*title=\"([^\"]+)\"",
            re.IGNORECASE,
        )
        for match in pattern.finditer(body):
            rel_mp3 = match.group(1)
            raw_title = html.unescape(match.group(2))
            raw_title = re.sub(r"^Play\s+", "", raw_title, flags=re.IGNORECASE)
            raw_title = re.sub(r"\s+sound$", "", raw_title, flags=re.IGNORECASE).strip()
            full_url = urljoin("https://www.myinstants.com", rel_mp3)
            if full_url in seen:
                continue
            seen.add(full_url)
            results.append(
                {
                    "title": raw_title or Path(rel_mp3).stem,
                    "mp3_url": full_url,
                    "source": "myinstants",
                }
            )
            if len(results) >= limit:
                break

        # Fallback regex if HTML attribute order differs
        if not results:
            fallback = re.compile(r"(/media/sounds/[A-Za-z0-9._%-]+\.mp3)")
            for match in fallback.finditer(body):
                rel_mp3 = match.group(1)
                full_url = urljoin("https://www.myinstants.com", rel_mp3)
                if full_url in seen:
                    continue
                seen.add(full_url)
                results.append(
                    {
                        "title": Path(rel_mp3).stem.replace("-", " ").replace("_", " ").title(),
                        "mp3_url": full_url,
                        "source": "myinstants",
                    }
                )
                if len(results) >= limit:
                    break

        return results

    def delete_sound(self, sound_id: str) -> bool:
        removed = self.store.delete_sound(sound_id)
        if not removed:
            return False
        for key, base in (("raw_file", self.store.raw_audio_dir), ("mp3_file", self.store.export_audio_dir)):
            fname = removed.get(key)
            if fname:
                (base / Path(fname).name).unlink(missing_ok=True)
        self.store.add_log("info", f"Sound '{removed.get('name')}' gelöscht")
        return True
