# Changelog

## 1.4.0
- **UniFi Protect Slot-Limit (grafisch & geschützt):**
  - Segmentierter 10-Slot-Balken mit getrennter Anzeige für *Standardtöne*, *eigene Töne* und *freie Slots* (inkl. Ampelwarnung ab 8/10 und Limit-Hinweis bei 10/10) im Tab **🏠 Geräte & Töne**, im **🎚️ Sound-Studio** sowie als kompakter Hinweis im Audio-Editor.
  - Vorab-Warnung und verständliche Fehlermeldung beim Direkt-Upload (`☁️ Zu Protect`), wenn das Protect-Limit erreicht ist.
  - Eigene (nicht-Standard-)Töne können direkt aus der Protect-Übersicht gelöscht werden (`DELETE /api/protect/ringtones/{id}`), inkl. Prüfung und Warnung, falls der Ton noch auf einem Gerät oder in einem Preset genutzt wird.
- **Abspielbare Protect-Töne:**
  - Alle verfügbaren Töne in UniFi Protect im Tab **🏠 Geräte & Töne** besitzen nun einen **`▶`/`⏹`-Button** zur direkten Browser-Vorschau (`GET /api/protect/ringtones/{id}/stream`) sowie einen **`🔔`-Button** zum kurzen Anhören direkt auf dem Smart Chime.
- **Home Assistant Speicher-Visualisierung:**
  - Fortschrittsbalken für freien/belegten Speicher auf der Home-Assistant-Datendisk (`/data`) sowie genaue App-Belegung (Rohdateien, Protect-MP3s, Konfiguration/Verlauf) im **🎚️ Sound-Studio** und als Detailkarte **💾 Speicher & Systemstatus** unter **⚙️ Einstellungen & Diagnose**.
- **Zeitplan- & Preset-Komfort:**
  - **Wochentags-Auswahl (`Mo–So`)** direkt im Zeitplan-Editor (inkl. neuer Schnellvorlage *🛌 Wochenende leise*).
  - **🔮 Zeitplan-Simulator (Trockentest):** Prüft für jedes beliebige Datum & jede Uhrzeit (`POST /api/schedules/simulate`), welcher Zeitplan und welches Preset greifen würden – ohne etwas auf Protect zu ändern.
  - **1-Klick-Snapshot im Preset-Editor:** Button *📥 Aktuellen Protect-Stand übernehmen* kopiert die aktuellen Einstellungen aller Chimes & Türklingeln direkt ins Preset.
  - **JSON Backup Export & Import:** Presets & Zeitpläne jederzeit per Klick sichern und importieren (`GET /api/backup/export`, `POST /api/backup/import`) – garantiert ohne Passwörter oder API-Keys.
- **Zweisprachige Weboberfläche (`DE / EN`):**
  - Sofortiger Sprachumschalter (`DE | EN`) oben in der Topbar und in den Einstellungen – übersetzt die komplette Oberfläche inklusive **📖 Anleitung / 📖 Guide** bei stabilen Home-Assistant-MQTT-Entitätsnamen.

## 1.3.0
- **Bugfixes & Sicherheit:**
  - Direkt-Upload (`POST /proxy/protect/api/files/ringtones`) wertet nun auch Listen-Antworten von Protect 7.x aus und speichert `protect_ringtone_id` zuverlässig (Badge *In Protect hochgeladen*).
  - Erweiterte Diagnose-Schwärzung deckt nun auch `nvrMac`, `apMac`, `bssid`, `connectionHost`, `uri` sowie IPv4-Adressen zuverlässig ab.
  - Passwort-/SSL-Änderungen in den Einstellungen invalidieren die zwischengespeicherte Protect-Session sofort (`reset_session()`).
  - SSRF- & Speicher-Härtung: URL-Downloads prüfen jedes Redirect-Ziel erneut gegen private/interne IPs und streamen Dateien (ebenso wie Uploads) mit hartem Byte-Limit; DNS-Auflösung läuft non-blocking im Threadpool.
  - `settings.json` wird atomar mit restriktiven Dateirechten (`0o600`) geschrieben.
  - Verbesserte Auto-Erkennung für Türklingeln (z. B. G4 Doorbell Pro), bei denen `speakerSettings.ringtoneId` initial `null` ist.
  - Gelöschte Presets/Zeitpläne bereinigen aktive Zustände sauber; MQTT Discovery meldet entfernte Entitäten mit leerer Retained-Payload ab.
- **Performance & Code-Qualität:**
  - Zentrale Versionsquelle (`config.yaml` → `APP_VERSION`), paralleles `discover()` via `asyncio.gather()`, wiederverwendbares `httpx.AsyncClient`-Connection-Pooling, leichtgewichtige Store-Getter und Deduplizierung wiederholter Scheduler-Fehlermeldungen.
  - Strenge Pydantic-Validierung für Presets, Datums-/Zeitformate und präzisere HTTP-Statuscodes (`400`, `404`, `413`, `502`, `504`).
- **Frontend & UX:**
  - Wellenform-Editor unterstützt nun Touch/Pointer Events (iPhone & Tablets) sowie scharfe Retina-Darstellung (`devicePixelRatio`).
  - Behoben: MyInstants-Button blieb nach dem Import auf `Importiere…` stehen; Doppelklick-Schutz für alle Aktionen; Audio-Stopp-Toggle; `Escape`/Backdrop-Schließen für Modals; mobiles Grid ohne horizontalen Überlauf.
  - Neuer Button **↺ Zurück zu Zeitplan** direkt neben dem `(Manuell aktiv)`-Badge und präzise Bezeichnung **Türklingelton (Browser) / Besucherton (iOS-App)**.

## 1.2.1
- **Bugfix (Zeitplan-Überschreibung):** Manuell aktivierte Presets (z. B. ein Test-Preset) oder manuelle Tonwechsel über GUI/MQTT werden nicht mehr nach wenigen Sekunden vom 60-Sekunden-Zeitplan auf das Standard-Preset zurückgesetzt, sondern bleiben aktiv, bis tatsächlich der nächste Zeitplan-Wechsel ansteht (oder man „Jetzt prüfen“ klickt).
- Anzeige-Badge `(Manuell aktiv)` in der Geräte-Übersicht sowie präzisere Bezeichnung **Besucherton / Klingelton an der Türklingel**.

## 1.2.0
- Ausführliche Schritt-für-Schritt-Anleitung mit durchgängig englischen und deutschen UniFi-OS-, UniFi-Protect- und Home-Assistant-Menübezeichnungen in `README.md`, `DOCS.md` sowie als neuer Tab **📖 Anleitung** direkt in der App-Oberfläche.
- **📜 Aktivitätsprotokoll** aus dem Tab *Presets & Zeitpläne* in den Tab **⚙️ Einstellungen & Diagnose** verschoben.

## 1.1.0
- Exakte Dual-ID-Unterstützung über `/proxy/protect/api/files/ringtones` für UniFi Protect 6.x/7.x:
  - Ordnet jedem Klingelton automatisch die jeweilige Chime-ID (`.mp3`, `supportedBy: ["chime", "speaker"]`) und Türklingel-/G6-Entry-ID (`.ogg`, `supportedBy: ["doorbell"]`) zu.
  - Zeigt sowohl beim Smart PoE Chime als auch bei der G6 Entry sofort den aktuell aktiven Klingelton im Dropdown und in Home Assistant MQTT Discovery an.
- Zusätzliche Unterstützung für `repeatTimes` direkt an der G6 Entry (`speakerSettings.repeatTimes`) in Geräte-Karten und Presets.

## 1.0.0
- Initiales Release von **UniFi Chime Studio** als universelle Home Assistant App (Ingress + MQTT Discovery).
- Offizielle UniFi Protect Integration API (`X-API-Key`) für Smart Chimes (`ringSettings`, `ringtoneId`, Lautstärke, Wiederholungen).
- Lokale UniFi Protect Session-API für Ringtone-Liste, G6 Entry / Türklingel-Tonsteuerung, Test-Klingeln, Auto-Upload-Versuch und bereinigte Live-API-Diagnose.
- Integriertes Sound-Studio mit Audio-Upload, URL-/YouTube-Download (`yt-dlp`), MyInstants-Suche, interaktivem Browser-Wellenform-Editor (Trim, Fade, Lautstärke, Normalisierung) und Protect-konformem MP3-Export (< 1 MB Mono).
- Presets und jährlich wiederkehrende Saison-Zeitpläne (Weihnachten, Halloween, Silvester, Nachtruhe).
