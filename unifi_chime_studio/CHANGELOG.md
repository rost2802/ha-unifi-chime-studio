# Changelog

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
