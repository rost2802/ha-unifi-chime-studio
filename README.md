# UniFi Chime Studio

**UniFi Chime Studio** ist eine universelle **Home Assistant App** (Add-on) mit moderner Weboberfläche (Ingress), um Klingeltöne für **UniFi Protect Smart Chimes** (Wi-Fi & PoE) und **UniFi Türklingeln** (wie die **G6 Entry**) bequem zu verwalten, zu bearbeiten und saisonal (z. B. Weihnachten, Halloween, Nachtruhe) automatisch umzuschalten.

## Funktionen

- **100 % universell & GUI-konfigurierbar:** Keine fest hinterlegten IPs, Geräte-IDs oder Passwörter – alle Zugangsdaten werden erst nach der Installation in der Weboberfläche der App eingegeben und ausschließlich lokal in `/data` gespeichert.
- **Automatische Geräteerkennung:** Erkennt alle gekoppelten UniFi Protect Smart Chimes und Türklingeln (inkl. G6 Entry) sowie verfügbare Protect-Töne.
- **Direkte Steuerung über UniFi Protect:**
  - **Smart Chimes:** Offizielle UniFi Protect Integration API (`GET`/`PATCH /proxy/protect/integration/v1/chimes/{id}`) für `ringtoneId`, Lautstärke und Wiederholungen (`repeatTimes`).
  - **Türklingeln (z. B. G6 Entry):** Automatische Erkennung der nativen Protect-Tonfelder (`PATCH /proxy/protect/api/cameras/{id}`) inkl. optionaler Feldpfad-Überschreibung und bereinigter **API-Diagnose**.
- **Integriertes Sound-Studio & MP3-Download:**
  - Eigene Audiodateien hochladen (`MP3`, `WAV`, `M4A`, `OGG`, `FLAC`, `WEBM`).
  - **MP3 / Audio per URL herunterladen** (Direktlinks sowie YouTube-/Audio-Links via `yt-dlp`).
  - **Kostenlose Sound-Suche über MyInstants** direkt in der GUI (ohne Account/API-Key).
  - **Wellenform-Editor im Browser:** Start/Ende zuschneiden, Fade-In/Fade-Out, Lautstärke / EBU-R128-Normalisierung, Live-Vorschau.
  - Automatische `ffmpeg`-Konvertierung in **UniFi-Protect-kompatible Mono-MP3s (< 1 MB)** mit **1-Klick-Download** und **Direkt-Upload-Versuch nach Protect**.
- **Presets & Saison-Zeitpläne:**
  - Beliebige Profile (z. B. Standard, Weihnachten, Halloween, Nachtruhe).
  - Jährlich wiederkehrende Datumsbereiche (auch über den Jahreswechsel wie `12-31`–`01-01`), Uhrzeitfenster & Prioritäten.
- **Home Assistant MQTT Discovery:**
  - Verbindet sich automatisch mit dem Home Assistant `Mosquitto broker` (über Supervisor MQTT Service) oder einem manuellen Broker.
  - Legt automatisch `select`-Entitäten (Klingelton pro Gerät, aktives Preset), `switch` (Zeitpläne aktiv), `button` (Test-Klingeln) und `sensor` (aktiver Zeitplan) für eigene HA-Automationen an.

## Installation in Home Assistant

1. Öffne in Home Assistant **Einstellungen → Apps → App installieren** (Store).
2. Klicke oben rechts auf das Menü (**⋮**) → **Repositories**.
3. Füge diese Repository-URL hinzu:
   ```text
   https://github.com/rost2802/ha-unifi-chime-studio
   ```
4. Installiere **UniFi Chime Studio**, aktiviere **In der Seitenleiste anzeigen** und starte die App.
5. Öffne **Chime Studio** in der Seitenleiste → **Einstellungen & Diagnose**:
   - **UniFi Protect URL/IP** eintragen (z. B. `https://192.168.1.1`).
   - **Protect Integration API Key (`X-API-Key`)** aus *Protect → Settings → Control Plane → Integrations* eintragen.
   - *(Empfohlen für Ringtone-Liste, G6 Entry & Auto-Upload)*: Einen lokalen Protect-Admin-Benutzer (*Local Access Only*) anlegen und in den App-Einstellungen hinterlegen.
   - Auf **Speichern & Verbindung testen** klicken.

## Datenschutz & Sicherheit

- Alle Passwörter und API-Keys werden ausschließlich lokal in deinem Home-Assistant-Datenvolumen (`/data/settings.json`) gespeichert und niemals an Dritte übertragen.
- Die eingebaute **API-Diagnose** entfernt automatisch Passwörter, Tokens, IPs, MAC-Adressen und RTSP-URLs, bevor die Struktur angezeigt wird.

## Lizenz

MIT License
