# 🔔 UniFi Chime Studio

[![CI Build & Tests](https://github.com/rost2802/ha-unifi-chime-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/rost2802/ha-unifi-chime-studio/actions/workflows/ci.yml)
![Home Assistant App](https://img.shields.io/badge/Home%20Assistant-App%20(Add--on)-0ea5e9?logo=home-assistant)
![UniFi Protect](https://img.shields.io/badge/UniFi%20Protect-Smart%20Chime%20%26%20G6%20Entry-2563eb)
![License: MIT](https://img.shields.io/badge/License-MIT-10b981)

**UniFi Chime Studio** ist eine universelle **Home Assistant App** (ehemals Add-on) mit integrierter Weboberfläche (Ingress), um Klingeltöne für **UniFi Protect Smart Chimes** (PoE & Wi-Fi) und **UniFi Türklingeln** (wie die **G6 Entry**) direkt über UniFi Protect zu verwalten, im Browser zuzuschneiden, per URL oder MyInstants herunterzuladen und vollautomatisch nach Saison-Zeitplänen (z. B. Weihnachten, Halloween, Silvester, Nachtruhe) oder über Home Assistant Automationen (MQTT) umzuschalten – **ganz ohne SSH-Hacks**.

> **Hinweis zu Menübezeichnungen:** Da UniFi OS, UniFi Protect und Home Assistant je nach Einstellung auf **Englisch** oder **Deutsch** laufen, sind in dieser Anleitung alle Menüpfade durchgängig zweisprachig angegeben (**EN** / **DE**).

---

## 📑 Inhaltsverzeichnis

1. [Funktionen im Überblick](#-funktionen-im-überblick)
2. [Kompatibilität & Voraussetzungen](#-kompatibilität--voraussetzungen)
3. [Schritt 1: Vorbereitung in UniFi OS & UniFi Protect](#-schritt-1-vorbereitung-in-unifi-os--unifi-protect)
4. [Schritt 2: Installation in Home Assistant (oder Docker)](#-schritt-2-installation-in-home-assistant-oder-docker)
5. [Schritt 3: Ersteinrichtung in der App-Oberfläche](#-schritt-3-ersteinrichtung-in-der-app-oberfläche)
6. [Geräte & Töne (Smart Chime & G6 Entry)](#-geräte--töne-smart-chime--g6-entry)
7. [Sound-Studio, MP3-Download & Wellenform-Editor](#-sound-studio-mp3-download--wellenform-editor)
8. [Presets & Saison-Zeitpläne](#-presets--saison-zeitpläne)
9. [Home Assistant Integration via MQTT Discovery](#-home-assistant-integration-via-mqtt-discovery)
10. [API-Diagnose, Aktivitätsprotokoll & Fehlerbehebung](#-api-diagnose-aktivitätsprotokoll--fehlerbehebung)
11. [Sicherheit & Datenschutz](#-sicherheit--datenschutz)
12. [Lizenz](#-lizenz)

---

## ✨ Funktionen im Überblick

- **100 % universell & GUI-konfigurierbar:** Keine fest programmierten IPs, Passwörter, API-Keys oder Geräte-IDs. Alles wird nach dem Start bequem über die Weboberfläche konfiguriert und ausschließlich lokal im persistenten Speicher (`/data`) gesichert.
- **Direkte Steuerung über UniFi Protect (ohne SSH & ohne Lautsprecher-Workaround):**
  - **Smart PoE Chime / Wi-Fi Smart Chime:** Umschalten von Klingelton (`ringtoneId`), Lautstärke (`volume`) und Wiederholungen (`repeatTimes`) über die offizielle **UniFi Protect Integration API** (`PATCH /proxy/protect/integration/v1/chimes/{id}`).
  - **Türklingeln (z. B. G6 Entry):** Umschalten des nativen Klingeltons direkt an der Türklingel (`speakerSettings.ringtoneId`), Klingel-Lautstärke (`ringVolume`) und Wiederholungen (`repeatTimes`) über die lokale Protect-API (`PATCH /proxy/protect/api/cameras/{id}`).
  - **Automatische Dual-ID-Erkennung (Protect 6.x / 7.x):** Liest `/proxy/protect/api/files/ringtones` aus und ordnet jedem Klingelton automatisch die `.mp3`-ID für Smart Chimes (`supportedBy: ["chime", "speaker"]`) sowie die `.ogg`-ID für Türklingeln (`supportedBy: ["doorbell"]`) zu.
- **Integriertes Sound-Studio & MP3-Download:**
  - **Datei-Upload:** `MP3`, `WAV`, `M4A`, `OGG`, `FLAC`, `WEBM`.
  - **URL- & YouTube-Download:** Direkte MP3-/Audio-Links sowie YouTube-/Audio-Seiten über `yt-dlp`.
  - **Kostenlose Sound-Suche (MyInstants):** Direkt in der GUI suchen, vorhören und mit einem Klick importieren (ohne Account/API-Key).
  - **Interaktiver Wellenform-Editor im Browser:** Start/Ende direkt in der Wellenform ziehen, Fade-In/Fade-Out, Lautstärke (`dB`), EBU-R128-Normalisierung und Live-Vorschau des Ausschnitts.
  - **Protect-konformer Export & Upload:** Automatische `ffmpeg`-Konvertierung in Mono-MP3 (`44.1 kHz`, automatisch `< 1 MB`), **1-Klick-Download** und **Direkt-Upload** nach UniFi Protect.
- **Presets & automatischer Saison-Zeitplan:**
  - Kombiniere Chime-Ton + Türklingel-Ton + Lautstärken zu Presets (inkl. **1-Klick-Snapshot** des aktuellen Protect-Stands und **JSON-Backup Export/Import** ohne Zugangsdaten).
  - Jährlich wiederkehrende Datumsbereiche (auch jahresübergreifend wie `12-31`–`01-01`), **Wochentage (`Mo–So`)**, Uhrzeitfenster (auch über Mitternacht wie `22:00`–`07:00`), Prioritäten sowie ein **🔮 Zeitplan-Simulator (Trockentest)**.
- **Zweisprachige Weboberfläche (`DE / EN`):**
  - Direkter Sprachumschalter in der Topbar und in den Einstellungen (inkl. kompletter In-App-Anleitung auf Deutsch & Englisch; Home-Assistant-MQTT-Entitätsnamen bleiben stabil).
- **Home Assistant MQTT Discovery:**
  - Automatische Verbindung zum Home Assistant **Mosquitto broker** über den Supervisor-Dienst (`services: mqtt:want`) – keine manuelle MQTT-Konfiguration nötig.
  - Erstellt automatisch `select`-, `switch`-, `button`- und `sensor`-Entitäten für Dashboards und eigene HA-Automationen.
- **Bereinigte API-Diagnose & Aktivitätsprotokoll:**
  - Integriertes Diagnose-Werkzeug und Log direkt im Tab **Einstellungen & Diagnose**.

---

## 🧩 Kompatibilität & Voraussetzungen

### Unterstützte Hardware & Software
| Komponente | Unterstützt / Getestet |
| --- | --- |
| **UniFi OS Konsole** | UDM Pro, UDM SE, UDM Pro Max, UCG Max / Fiber, Cloud Key+, UNVR |
| **UniFi Protect** | v5.3+ / v6.x / v7.x (live getestet mit **Protect `7.4.119`**) |
| **Smart Chimes** | UniFi **Smart PoE Chime** (`UP Chime PoE`), **Wi-Fi Smart Chime** (`UP Chime`) |
| **Türklingeln** | UniFi **G6 Entry** (`UVC G6 Entry`, live getestet mit FW `5.6.31`), **G6 Pro Entry**, weitere Protect-Türklingeln mit `speakerSettings.ringtoneId` |
| **Home Assistant** | Home Assistant OS (HAOS) / Supervised (`amd64` & `aarch64`), optional auch Standalone via Docker |
| **MQTT (optional)** | Offizielle HA-App **Mosquitto broker** (automatisch erkannt) oder eigener externer MQTT-Broker |

### Welche Zugänge werden benötigt?
| Zugang | Wofür benötigt? | Pflicht? |
| --- | --- | --- |
| **UniFi Protect Integration API-Key (`X-API-Key`)** | Offizielle Protect-API für das Auslesen & Umschalten von **Smart Chimes** (`ringSettings`) | Empfohlen |
| **Lokaler Protect-Admin-Benutzer** (*Local Access Only*) | Auslesen aller hochgeladenen Töne (`/api/files/ringtones` mit Dual-IDs), Umschalten der **G6 Entry**, **Test-Klingeln** & **Direkt-Upload** neuer MP3s | Empfohlen für vollen Funktionsumfang |

---

## 🛡️ Schritt 1: Vorbereitung in UniFi OS & UniFi Protect

> **Wichtig:** Öffne deine UniFi-Konsole im Browser immer **direkt über die lokale IP-Adresse** (z. B. `https://192.168.1.1`) – **nicht** über das Cloud-Portal `unifi.ui.com`. Cloud-/SSO-Konten können nicht für lokale API-Aufrufe genutzt werden.

### 1A) Lokalen Protect-Benutzer erstellen *(empfohlen für G6 Entry, Ringtone-Liste & Upload)*

1. Melde dich lokal als Administrator an deiner UniFi-Konsole an (`https://<IP-DEINER-KONSOLE>`).
2. Öffne in der UniFi OS Oberfläche die Benutzerverwaltung:
   - **EN:** `Admins & Users` *(je nach UniFi OS Version auch `Settings` → `Admins & Users`)*
   - **DE:** `Admins & Benutzer` *(bzw. `Einstellungen` → `Admins & Benutzer`)*
3. Klicke auf:
   - **EN:** `Add Admin` *(oder `Create New`)*
   - **DE:** `Admin hinzufügen` *(oder `Neu erstellen`)*
4. Aktiviere die Option für den reinen lokalen Zugriff:
   - **EN:** `Restrict to Local Access Only`
   - **DE:** `Nur auf lokalen Zugriff beschränken`
5. Vergib einen **Benutzernamen** (z. B. `chime-studio`) und ein sicheres **Passwort**.
6. Setze die Berechtigung unter **UniFi Protect** auf Administrator-/Vollzugriff:
   - **EN:** `Role` → `Protect: Full Management` *(oder `Super Admin` / `Custom` mit Protect `Full Management`)*
   - **DE:** `Rolle` → `Protect: Vollständige Verwaltung`
7. Speichere den Benutzer mit **EN:** `Add` / **DE:** `Erstellen`.

### 1B) Offiziellen UniFi Protect Integration API-Key (`X-API-Key`) erstellen

1. Öffne auf deiner lokalen Konsole (`https://<IP-DEINER-KONSOLE>`) die Anwendung **UniFi Protect**.
2. Öffne links unten die Protect-Einstellungen:
   - **EN:** `Settings (⚙️)` → `Control Plane` → `Integrations`
   - **DE:** `Einstellungen (⚙️)` → `Control Plane` *(bzw. `Steuerungsebene`)* → `Integrationen`
   *(Hinweis: Je nach Protect-Version findest du `Integrations` / `Integrationen` auch direkt als eigenen Reiter in den Protect-Einstellungen.)*
3. Gib im Abschnitt **EN:** `API Keys` / **DE:** `API-Schlüssel` einen Namen ein (z. B. `UniFi Chime Studio`) und klicke auf:
   - **EN:** `Create API Key`
   - **DE:** `API-Schlüssel erstellen`
4. **Kopiere den Schlüssel sofort** – UniFi zeigt ihn aus Sicherheitsgründen nur einmalig an.

---

## 📦 Schritt 2: Installation in Home Assistant (oder Docker)

### Option A: Als Home Assistant App *(empfohlen)*

1. Öffne in **Home Assistant** den App Store:
   - **EN:** `Settings` → `Apps` → `Install App` *(vor HA 2026.2: `Add-ons` → `Add-on Store`)*
   - **DE:** `Einstellungen` → `Apps` → `App installieren`
2. Klicke oben rechts auf das **Drei-Punkte-Menü (`⋮`)** → **`Repositories`**.
3. Füge diese Repository-URL hinzu und klicke auf **EN:** `Add` / **DE:** `Hinzufügen`:
   ```text
   https://github.com/rost2802/ha-unifi-chime-studio
   ```
4. Schließe das Fenster (lade die Seite ggf. 1× neu) und wähle unter **UniFi Chime Studio** die App **UniFi Chime Studio** aus.
5. Klicke auf **EN:** `Install` / **DE:** `Installieren`.
   *(Hinweis: Beim ersten Installieren baut Home Assistant das Container-Image lokal inklusive `ffmpeg` und `yt-dlp`. Das dauert ca. 1–2 Minuten.)*
6. Aktiviere auf der App-Seite folgende Schalter:
   - **EN:** `Start on boot` / **DE:** `Beim Systemstart starten`
   - **EN:** `Watchdog` / **DE:** `Watchdog`
   - **EN:** `Show in sidebar` / **DE:** `In der Seitenleiste anzeigen`
7. Klicke auf **EN:** `Start` / **DE:** `Starten` und öffne **Chime Studio** direkt in der Home-Assistant-Seitenleiste.

### Option B: Standalone mit Docker *(alternativ, z. B. Proxmox LXC / NAS)*

```bash
git clone https://github.com/rost2802/ha-unifi-chime-studio.git
cd ha-unifi-chime-studio/unifi_chime_studio
docker build -t unifi-chime-studio .
docker run -d \
  --name unifi-chime-studio \
  --restart unless-stopped \
  -p 8099:8099 \
  -v unifi_chime_data:/data \
  -e TZ=Europe/Berlin \
  unifi-chime-studio
```
Die Weboberfläche ist anschließend unter `http://<SERVER-IP>:8099` erreichbar.

---

## ⚙️ Schritt 3: Ersteinrichtung in der App-Oberfläche

1. Öffne **Chime Studio** in der Home-Assistant-Seitenleiste und wechsle in den Tab **⚙️ Einstellungen & Diagnose**.
2. Fülle den Bereich **UniFi Protect Verbindung** aus:
   - **UniFi Protect URL / IP:** z. B. `https://192.168.1.1`
   - **SSL-Zertifikat prüfen:** **Aus** lassen, falls deine UniFi-Konsole das standardmäßige selbstsignierte Zertifikat verwendet.
   - **Offizieller Protect Integration API-Key (`X-API-Key`):** den Key aus Schritt 1B einfügen.
   - **Lokaler Protect-Benutzername & Passwort:** die Zugangsdaten aus Schritt 1A eintragen.
3. Prüfe den Bereich **Home Assistant MQTT & Zeitplan**:
   - **Automatische Saison-Zeitpläne aktiv:** aktiviert lassen.
   - **Zeitzone:** z. B. `Europe/Berlin`.
   - **MQTT Discovery aktivieren** + **Mosquitto Broker automatisch über Home Assistant Supervisor verbinden:** aktiviert lassen (verbindet sich automatisch mit der HA-App *Mosquitto broker*). Nur bei einem externen MQTT-Broker den Haken entfernen und Host/Port/Login manuell angeben.
4. Klicke auf **🔌 Speichern & Verbindung testen**.
5. Oben rechts sollten nun die Status-Badges auf **Grün** wechseln:
   - `Protect: X Chime · Y Klingel`
   - `MQTT: Verbunden`

---

## 🏠 Geräte & Töne (Smart Chime & G6 Entry)

Im Tab **🏠 Geräte & Töne** siehst du alle automatisch erkannten Geräte:

- **🔊 Smart Chimes (Innen-Gong):**
  - Klingelton aus allen in UniFi Protect verfügbaren Tönen wählen (Standardtöne + eigene Uploads).
  - Lautstärke (`0–100 %`) und Wiederholungen (`1–10`) einstellen.
  - **✓ Ton übernehmen** schreibt die Einstellung direkt in UniFi Protect (`PATCH /proxy/protect/integration/v1/chimes/{id}`).
  - **🔔 Testen** löst sofort ein Test-Klingeln auf dem Chime aus.
- **🚪 Türklingeln (z. B. G6 Entry):**
  - Klingelton direkt an der Türklingel (**EN:** `Doorbell Tone` / **DE Browser:** `Türklingelton` / **DE iOS-App:** `Besucherton`), Außen-Lautstärke (`0–100 %`) und Wiederholungen (`repeatTimes`) setzen.
  - **✓ Direkt in Protect setzen** aktualisiert `speakerSettings.ringtoneId`, `ringVolume` und `repeatTimes` direkt auf der Kamera in UniFi Protect.
- **🎼 Verfügbare Töne in UniFi Protect & Slot-Anzeige:**
  - Grafischer **10-Slot-Balken** zeigt auf einen Blick, wie viele Plätze auf deinem Smart Chime durch Standardtöne und eigene Töne belegt bzw. noch frei sind.
  - Jeder Ton lässt sich direkt über **`▶` im Browser vorhören**, per **`🔔` kurz auf dem Smart Chime testen** und (bei eigenen Tönen) per **`🗑` direkt aus UniFi Protect löschen**.
  - Im Sound-Studio sowie unter *Einstellungen & Diagnose* zeigt ein zusätzlicher **Speicherbalken** den freien Speicher auf der Home-Assistant-Datendisk (`/data`) und die eigene App-Belegung an.

### Technischer Hintergrund: Warum Dual-IDs (`.mp3` & `.ogg`)?
In **UniFi Protect 6.x / 7.x** speichert die Konsole unter `/proxy/protect/api/files/ringtones` für jeden Klingelton zwei getrennte Dateien:
- **`.mp3`** (`supportedBy: ["chime", "speaker"]`) für **Smart Chimes**
- **`.ogg`** (`supportedBy: ["doorbell"]`) für **Türklingeln (z. B. G6 Entry)**

UniFi Chime Studio gruppiert beide automatisch unter ihrem Klartext-Namen (z. B. `Default` oder `all i want for christmas`) und sendet bei jedem Wechsel automatisch die passende ID an das jeweilige Zielgerät.

---

## 🎚️ Sound-Studio, MP3-Download & Wellenform-Editor

Im Tab **🎚️ Sound-Studio & Download** kannst du neue Klingeltöne direkt aus der GUI beschaffen, zuschneiden und für UniFi Protect vorbereiten:

1. **Audio importieren (3 Wege):**
   - **📤 Datei hochladen:** Drag & Drop oder Dateiauswahl (`MP3`, `WAV`, `M4A`, `OGG`, `FLAC`, `WEBM`, bis 50 MB).
   - **🌐 Per URL herunterladen:** Direkten Link zu einer Audiodatei **oder** einen YouTube-/Audio-Link einfügen – `yt-dlp` extrahiert die Tonspur automatisch.
   - **🔎 Kostenlose Sounds suchen (MyInstants):** Suchbegriff eingeben (z. B. `Christmas`, `Jingle Bells`, `Halloween`, `Doorbell`), direkt mit **▶** vorhören und mit **+ Ins Studio** importieren.
2. **✂️ Wellenform-Editor:**
   - Nach dem Import öffnet sich der Editor automatisch (oder jederzeit über **✂️ Bearbeiten** in deiner Bibliothek).
   - **Start & Ende** direkt mit Maus oder Finger (Touch-Unterstützung für Smartphone & Tablet) in der Wellenform ziehen oder exakt in Sekunden eintippen.
   - Optional **Fade-In**, **Fade-Out**, **Lautstärke (`-12 dB` bis `+12 dB`)** und **EBU-R128-Normalisierung** aktivieren.
   - Mit **▶ Ausschnitt vorhören** exakt den gewählten Abschnitt inklusive Fades im Browser anhören.
   - **💾 Rendern & Speichern** konvertiert den Ausschnitt per `ffmpeg` in eine Protect-optimierte **Mono-MP3 (`44.1 kHz`)** und senkt die Bitrate bei Bedarf automatisch (`128k` → `96k` → `64k` → `48k`), damit die Datei zuverlässig **unter dem 1-MB-Limit** von UniFi Protect bleibt.
3. **Nach UniFi Protect übertragen:**
   - **☁️ Zu Protect hochladen:** Versucht den Direkt-Upload über die lokale Protect-API (`/proxy/protect/api/files/ringtones`).
   - **⬇ MP3 (100 % offizieller Fallback):** Lädt die bereits perfekt konvertierte MP3 direkt auf deinen Rechner/dein Handy herunter. Du kannst sie dann 1× im UniFi Protect Web-UI hochladen:
     - **EN:** `Settings (⚙️)` → `System` → `Audio Files` *(oder direkt am Gerät unter `Devices` → `[Türklingel/Chime]` → `Settings` → `Doorbell Tone` / `Chime`)*
     - **DE:** `Einstellungen (⚙️)` → `System` → `Audiodateien` *(bzw. am Gerät unter Browser: `Türklingelton` / iOS-App: `Besucherton`)*
     Danach in Chime Studio oben rechts auf **↻ Mit Protect synchronisieren** klicken – der Ton steht sofort für alle Geräte, Presets, Zeitpläne und MQTT bereit.

---

## 📅 Presets & Saison-Zeitpläne

Im Tab **📅 Presets & Zeitpläne** steuerst du den vollautomatischen Saisonwechsel:

### 1. Presets anlegen
- Lege zuerst ein Preset **`Standard`** an, wähle deine normalen Töne & Lautstärken für Chime und G6 Entry und aktiviere **„Als Standard-Preset verwenden“**. Dieses greift immer automatisch, sobald kein Zeitplan mehr aktiv ist (z. B. ab 27. Dezember wieder zurück auf Standard!).
- Lege anschließend beliebig viele Saison- oder Anlass-Presets an (z. B. **🎄 Weihnachten**, **🎃 Halloween**, **🎆 Silvester**, **🌙 Nachtruhe**).
- *Hinweis:* Beim bloßen Speichern eines Presets wird auf der UniFi-Konsole noch nichts umgestellt – erst durch **▶ Aktivieren**, einen aktiven **Zeitplan** oder eine **HA-Automation via MQTT**.

### 2. Zeitpläne erstellen
- Nutze die **Schnellvorlagen** (*Weihnachten `12-01`–`12-26`*, *Halloween `10-31`*, *Silvester `12-31`–`01-01`*, *Nachtruhe `22:00`–`07:00`*, *Wochenende leise*) oder klicke auf **+ Neuer Zeitplan**.
- **Jährlich wiederkehrend (`MM-TT`):** z. B. `12-01` bis `12-26` gilt jedes Jahr automatisch. Jahreswechsel wie `12-30` bis `01-02` werden korrekt unterstützt.
- **Wochentage (`Mo–So`) & Uhrzeitfenster:** Optional kombinierbar, auch über Mitternacht (z. B. `Sa/So 22:00` bis `09:00`).
- **Priorität & Simulator:** Überschneiden sich zwei Zeitpläne (z. B. *Weihnachten* Priorität `20` und *Nachtruhe* Priorität `50`), gewinnt immer die **höhere Priorität**. Mit dem **🔮 Zeitplan-Simulator** kannst du jedes beliebige Datum trocken vorab prüfen.
- **JSON Backup Export/Import:** Sichere deine Presets & Zeitpläne per **⬇ Backup** (garantiert ohne API-Keys oder Passwörter) und importiere sie jederzeit wieder.
- Der Hintergrund-Scheduler prüft jede Minute automatisch und schaltet nur dann um, wenn sich das Ziel-Preset geändert hat.

---

## 📡 Home Assistant Integration via MQTT Discovery

Sobald MQTT verbunden ist, erscheinen unter **EN:** `Settings` → `Devices & Services` → `MQTT` / **DE:** `Einstellungen` → `Geräte & Dienste` → `MQTT` automatisch folgende Geräte & Entitäten:

| Gerät | Entitätstyp | Beschreibung |
| --- | --- | --- |
| **UniFi Chime Studio** | `select` – **Aktives Preset** | Schaltet jedes angelegte Preset direkt per HA-Automation oder Dashboard um |
| **UniFi Chime Studio** | `switch` – **Zeitpläne aktiv** | Aktiviert/pausiert den automatischen Zeitplan-Scheduler |
| **UniFi Chime Studio** | `sensor` – **Aktiver Zeitplan** | Zeigt den aktuell greifenden Zeitplan (oder `Keiner (Standard)`) |
| **Jeder Smart Chime** | `select` – **Klingelton** | Schaltet den Klingelton dieses Chimes direkt in Protect um |
| **Jeder Smart Chime** | `button` – **Klingelton testen** | Löst ein Test-Klingeln auf diesem Chime aus |
| **Jede Türklingel (G6 Entry)** | `select` – **Türklingel-Ton** | Schaltet den Klingelton direkt an der G6 Entry um |

### Beispiel-Automationen in Home Assistant

#### Beispiel 1: Preset über einen Home Assistant Kalender umschalten
```yaml
alias: "Klingelton an Weihnachten über Kalender umschalten"
triggers:
  - trigger: calendar
    entity_id: calendar.feiertage
    event: start
conditions:
  - condition: template
    value_template: "{{ 'Weihnachten' in trigger.calendar_event.summary }}"
actions:
  - action: select.select_option
    target:
      entity_id: select.unifi_chime_studio_aktives_preset
    data:
      option: "Weihnachten"
```

#### Beispiel 2: Einzelnen Chime-Ton per Dashboard-Button oder Automation wechseln
```yaml
action: select.select_option
target:
  entity_id: select.smart_poe_chime_klingelton
data:
  option: "all i want for christmas"
```

---

## 🩺 API-Diagnose, Aktivitätsprotokoll & Fehlerbehebung

Im Tab **⚙️ Einstellungen & Diagnose** findest du ganz unten zwei Werkzeuge:
- **🩺 UniFi Protect API-Diagnose (bereinigt):** Liest Live-Strukturen deiner Protect-Version aus (Chimes, Kameras/G6 Entry, `ringtones`, `files/ringtones`) und schwärzt automatisch alle Passwörter, Tokens, IPs, MAC-Adressen und RTSP-Streams (`**REDACTED**`).
- **📜 Aktivitätsprotokoll:** Protokolliert alle manuellen und zeitgesteuerten Tonwechsel, Uploads, Synchronisationen und Fehlermeldungen mit Zeitstempel.

### Häufige Probleme & Lösungen

| Problem | Ursache & Lösung |
| --- | --- |
| **Login fehlgeschlagen (`HTTP 401` / `403`)** | Prüfe, ob ein **lokaler** Benutzer (`Restrict to Local Access Only` / `Nur auf lokalen Zugriff beschränken`) genutzt wird – keine UI.com-Cloud-E-Mail – und ob die Protect-Rolle auf `Full Management` / `Vollständige Verwaltung` steht. |
| **SSL-Fehler beim Verbinden** | Deaktiviere *SSL-Zertifikat prüfen* in den Einstellungen (lokale UniFi-Konsolen nutzen ein selbstsigniertes Zertifikat). |
| **Direkt-Upload einer MP3 wird abgelehnt** | Stelle sicher, dass der lokale Protect-Benutzer hinterlegt ist und die MP3 `< 1 MB` groß ist (erkennbar am grünen Badge `Protect-MP3`). Falls Ubiquiti den internen Upload-Pfad in einer neuen Protect-Version ändert, nutze **⬇ MP3** für den 1-Klick-Upload in Protect (`Settings → System → Audio Files` / `Einstellungen → System → Audiodateien`) oder hinterlege den neuen Pfad unter *Erweiterte Protect-Pfade*. |
| **G6 Entry Ton-Feld nicht erkannt** | Starte die **API-Diagnose**, prüfe unter `doorbell_cameras_audio_fields` den Schlüssel für den Klingelton (Standard bei Protect 7.x: `speakerSettings.ringtoneId`) und trage ihn bei Bedarf unter *Erweiterte Protect-Pfade → G6 Entry / Türklingel Ton-Feldpfad* ein. |
| **MQTT zeigt „Getrennt“** | Prüfe in HA unter *Einstellungen → Apps*, ob **Mosquitto broker** läuft. Alternativ *Automatisch über Supervisor verbinden* abwählen und Host/Port/Benutzer/Passwort manuell eintragen. |
| **Klingelton springt nach Lautstärke-Änderung auf Default zurück** | Bekannte Eigenheit einzelner Protect-Firmware-Versionen bei externen Lautstärke-Änderungen über andere Integrationen. Ändere Lautstärke und Ton am besten gemeinsam über Chime Studio (Geräte-Karte oder Preset). |

---

## 🔒 Sicherheit & Datenschutz

- **Lokale Speicherung:** Sämtliche Zugangsdaten (`api_key`, `password`, `mqtt_password`) werden ausschließlich lokal in deinem persistenten Datenvolumen (`/data/settings.json`) gespeichert und niemals an den Browser zurückgesendet oder in Logs ausgegeben.
- **SSRF-Schutz bei URL-Downloads:** Downloads über `/api/sounds/download-url` erlauben ausschließlich öffentliche `http://`- und `https://`-Adressen (lokale/private IPs, `localhost` und `supervisor` sind blockiert) und begrenzen die Dateigröße.
- **Home Assistant Ingress:** Die Weboberfläche nutzt ausschließlich relative Pfade und ist komplett durch die Home-Assistant-Authentifizierung geschützt – kein offener externer Port erforderlich.

---

## 📄 Lizenz

Dieses Projekt steht unter der [MIT-Lizenz](LICENSE).
