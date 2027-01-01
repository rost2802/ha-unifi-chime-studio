# UniFi Chime Studio – Ausführliche Anleitung

Mit **UniFi Chime Studio** verwaltest, bearbeitest und automatisierst du Klingeltöne für deine **UniFi Protect Smart Chimes** (PoE & Wi-Fi) und **UniFi Türklingeln** (wie die **G6 Entry**) direkt über UniFi Protect – ohne SSH-Eingriffe und inklusive **Home Assistant MQTT Discovery**.

> Alle Menüpfade sind zweisprachig angegeben (**EN** = englische Oberfläche / **DE** = deutsche Oberfläche).

---

## 1. Vorbereitung in UniFi OS & UniFi Protect

Melde dich im Browser immer **direkt über die lokale IP-Adresse** deiner UniFi-Konsole an (z. B. `https://192.168.1.1`) – **nicht** über das Cloud-Portal `unifi.ui.com`.

### A) Lokalen Protect-Benutzer anlegen *(empfohlen für G6 Entry, Ringtone-Liste & Upload)*
1. Öffne deine UniFi OS Konsole (`https://<IP-DEINER-KONSOLE>`).
2. Navigiere zu:
   - **EN:** `Admins & Users` *(bzw. `Settings` → `Admins & Users`)*
   - **DE:** `Admins & Benutzer` *(bzw. `Einstellungen` → `Admins & Benutzer`)*
3. Klicke auf **EN:** `Add Admin` / `Create New` bzw. **DE:** `Admin hinzufügen` / `Neu erstellen`.
4. Aktiviere **EN:** `Restrict to Local Access Only` / **DE:** `Nur auf lokalen Zugriff beschränken`.
   *(Wichtig: Ubiquiti-Cloud-Konten/SSO funktionieren für lokale API-Anfragen nicht.)*
5. Vergib einen **Benutzernamen** (z. B. `chime-studio`) und ein sicheres **Passwort**.
6. Stelle unter **UniFi Protect** die Berechtigung auf:
   - **EN:** `Full Management` (Admin)
   - **DE:** `Vollständige Verwaltung` (Admin)
7. Speichere mit **EN:** `Add` / **DE:** `Erstellen`.

### B) Offiziellen Protect Integration API-Key (`X-API-Key`) erstellen *(für Smart Chimes)*
1. Öffne auf der lokalen Konsole die Anwendung **UniFi Protect**.
2. Gehe links unten zu:
   - **EN:** `Settings (⚙️)` → `Control Plane` → `Integrations`
   - **DE:** `Einstellungen (⚙️)` → `Control Plane` *(Steuerungsebene)* → `Integrationen`
3. Vergib unter **EN:** `API Keys` / **DE:** `API-Schlüssel` einen Namen (z. B. `UniFi Chime Studio`) und klicke auf **EN:** `Create API Key` / **DE:** `API-Schlüssel erstellen`.
4. **Kopiere den Schlüssel sofort** – er wird nur einmal angezeigt.

---

## 2. App starten & verbinden

1. Aktiviere auf der App-Übersichtsseite in Home Assistant:
   - **EN:** `Start on boot` / **DE:** `Beim Systemstart starten`
   - **EN:** `Watchdog` / **DE:** `Watchdog`
   - **EN:** `Show in sidebar` / **DE:** `In der Seitenleiste anzeigen`
2. Starte die App und öffne **Chime Studio** in der Home-Assistant-Seitenleiste.
3. Öffne den Tab **⚙️ Einstellungen & Diagnose** und trage ein:
   - **UniFi Protect URL / IP:** z. B. `https://192.168.1.1`
   - **SSL-Zertifikat prüfen:** bei lokalem Standard-Zertifikat **deaktiviert** lassen.
   - **Offizieller Protect Integration API-Key (`X-API-Key`):** Schlüssel aus Schritt 1B.
   - **Lokaler Protect-Benutzername & Passwort:** Zugangsdaten aus Schritt 1A.
   - **MQTT:** *Mosquitto Broker automatisch über Home Assistant Supervisor verbinden* aktiv lassen (erkennt die HA-App **Mosquitto broker** automatisch).
4. Klicke auf **🔌 Speichern & Verbindung testen**.

---

## 3. Geräte & Töne (Smart Chime & G6 Entry)

Im Tab **🏠 Geräte & Töne** werden alle Chimes, Türklingeln und Protect-Töne automatisch aufgelistet:

- **Smart Chimes:** Klingelton, Lautstärke (`0–100 %`), Wiederholungen (`1–10`) direkt umschalten oder mit **🔔 Testen** sofort anhören.
- **Türklingeln (z. B. G6 Entry):** Klingelton außen (`speakerSettings.ringtoneId` – in UniFi Protect je nach Oberfläche **EN:** `Doorbell Tone` / **DE Browser:** `Türklingelton` / **DE iOS-App:** `Besucherton`), Lautstärke (`ringVolume`) und Wiederholungen (`repeatTimes`) direkt in UniFi Protect ändern.
- **Verfügbare Protect-Töne & Slot-Anzeige:** Segmentierter 10-Slot-Balken (Standardtöne vs. eigene Töne vs. freie Plätze), direkte **▶ Browser-Vorschau**, **🔔 Chime-Testwiedergabe** sowie **🗑 Löschen** eigener Protect-Töne direkt aus der Oberfläche.
- **Dual-ID-Unterstützung (Protect 6.x / 7.x):** UniFi Protect legt pro Ton unter `/api/files/ringtones` eine `.mp3` (Chime) und eine `.ogg` (Türklingel) ab. Chime Studio ordnet beide automatisch dem richtigen Gerät zu.

---

## 4. Sound-Studio, MP3-Download & Protect-Upload

Im Tab **🎚️ Sound-Studio & Download**:

1. **Importieren:**
   - **📤 Datei hochladen:** `MP3`, `WAV`, `M4A`, `OGG`, `FLAC`, `WEBM`.
   - **🌐 Per URL herunterladen:** Direkte MP3-Links oder YouTube-/Audio-URLs via `yt-dlp`.
   - **🔎 MyInstants-Suche:** Kostenlose Sounds ohne Account suchen, vorhören und importieren.
2. **✂️ Bearbeiten (Wellenform-Editor):**
   - Start/Ende direkt in der Wellenform ziehen, Fade-In/Out, Lautstärke (`dB`) und EBU-R128-Normalisierung setzen und live vorhören.
   - **💾 Rendern & Speichern** erzeugt automatisch eine Protect-konforme **Mono-MP3 (< 1 MB)**.
3. **Nach Protect übertragen:**
   - **☁️ Zu Protect** lädt die MP3 direkt hoch.
   - **⬇ MP3** lädt die fertige Datei als Fallback herunter – einfach 1× in UniFi Protect unter **EN:** `Settings → System → Audio Files` / **DE:** `Einstellungen → System → Audiodateien` (bzw. am Gerät unter **EN:** `Doorbell Tone` / **DE Browser:** `Türklingelton` / **DE iOS-App:** `Besucherton`) hochladen und in Chime Studio auf **↻ Mit Protect synchronisieren** klicken.

---

## 5. Presets, Saison-Zeitpläne, Simulator & Home Assistant MQTT

- **Standard-Preset & 1-Klick-Snapshot:** Lege im Tab **📅 Presets & Zeitpläne** ein Preset `Standard` an (Tipp: per **📥 Aktuellen Protect-Stand übernehmen**) und aktiviere *Als Standard-Preset verwenden* – darauf schaltet die App nach Ablauf eines Saison-Zeitplans automatisch zurück.
- **Saison- & Wochentags-Zeitpläne:** Jährlich wiederkehrende Datumsbereiche (`MM-TT`, z. B. Weihnachten `12-01`–`12-26`, Silvester `12-31`–`01-01`), optionale **Wochentage (`Mo–So`)** sowie Uhrzeiten (z. B. Nachtruhe `22:00`–`07:00`). Bei Überschneidungen gewinnt die **höhere Priorität**.
- **Zeitplan-Simulator & JSON-Backup:** Prüfe beliebige Daten & Uhrzeiten trocken im **🔮 Zeitplan-Simulator** und sichere/importiere deine Presets & Zeitpläne per **⬇ Backup** / **⬆ Import** (ohne Passwörter).
- **Zweisprachige Oberfläche (`DE / EN`):** Oben rechts oder unter *Einstellungen* jederzeit zwischen Deutsch und Englisch umschalten (inkl. In-App-Anleitung; MQTT-Entitätsnamen in Home Assistant bleiben stabil).
- **Home Assistant MQTT Discovery:** Unter **EN:** `Settings → Devices & Services → MQTT` / **DE:** `Einstellungen → Geräte & Dienste → MQTT` legt die App automatisch `select`-Entitäten (*Aktives Preset*, *Klingelton* pro Chime, *Türklingel-Ton* pro G6 Entry), einen `switch` (*Zeitpläne aktiv*), einen `button` (*Klingelton testen*) und einen `sensor` (*Aktiver Zeitplan*) an. Damit kannst du Presets auch jederzeit aus eigenen HA-Automationen heraus per `select.select_option` umschalten.

---

## 6. Einstellungen, API-Diagnose & Aktivitätsprotokoll

Im Tab **⚙️ Einstellungen & Diagnose** findest du:
- **💾 Speicher & Systemstatus:** Zeigt freien/belegten Speicher auf der Home-Assistant-Datendisk (`/data`) sowie den Speicherverbrauch von Chime Studio (Rohdateien, fertige MP3s, Konfiguration).
- **🩺 API-Diagnose starten:** Zeigt die bereinigte Protect-API-Struktur (Passwörter, Tokens, IPs, MAC-Adressen und RTSP-URLs werden automatisch durch `**REDACTED**` ersetzt).
- **📜 Aktivitätsprotokoll:** Zeigt alle durchgeführten Tonwechsel, Zeitplan-Ausführungen, Uploads und eventuelle Hinweise/Fehler.
- **Erweiterte Protect-Pfade:** Ermöglicht bei Bedarf das manuelle Überschreiben des Türklingel-Tonfelds (Standard: automatische Erkennung, z. B. `speakerSettings.ringtoneId`) oder des Upload-Endpunkts.

---

## 7. App-Optionen (HA Konfiguration)

Die Grundoptionen in Home Assistant dienen nur als Start-Vorgaben – alle sensiblen Zugangsdaten werden ausschließlich in der App-Weboberfläche verwaltet:

| Option | Beschreibung | Standard |
| --- | --- | --- |
| `timezone` | Zeitzone für Saison-Zeitpläne und Nachtruhe | `Europe/Berlin` |
| `mqtt_enabled` | Aktiviert Home Assistant MQTT Discovery | `true` |
| `mqtt_auto_supervisor` | Nutzt automatisch die HA-App *Mosquitto broker* | `true` |
| `scheduler_enabled` | Aktiviert automatische Zeitpläne beim Start | `true` |
