# UniFi Chime Studio – Dokumentation

## Ersteinrichtung

Nach dem Start öffne die App über die Home-Assistant-Seitenleiste (**Chime Studio**) und wechsle in den Tab **Einstellungen & Diagnose**:

1. **UniFi Protect URL / IP:** z. B. `https://192.168.1.1` (SSL-Prüfung bei lokalem selbstsigniertem Zertifikat deaktiviert lassen).
2. **Offizieller Protect Integration API-Key (`X-API-Key`):**
   - Erstellbar in UniFi Protect unter **Settings → Control Plane → Integrations → API Key**.
   - Wird für das offizielle Auslesen & Umschalten von Smart Chimes genutzt.
3. **Lokaler Protect-Benutzer (empfohlen):**
   - Lege auf deiner UniFi Console einen lokalen Benutzer (*Local Access Only*) mit Rolle **Protect Admin** an.
   - Ermöglicht das Auslesen aller hochgeladenen Töne, das direkte Umschalten des Klingeltons an der **G6 Entry** sowie den automatischen MP3-Upload.
4. **MQTT Discovery:**
   - Ist standardmäßig auf automatische Erkennung über den Home Assistant Supervisor (`Mosquitto broker`) gestellt. Keine manuelle Eingabe nötig!

## API-Diagnose (für neue Protect-Versionen / G6 Entry)

Falls Ubiquiti bei einem Protect-Update den Feldnamen für den G6-Entry-Klingelton oder den Upload-Endpunkt ändert:

1. Öffne **Einstellungen & Diagnose → API-Diagnose starten**.
2. Prüfe die angezeigten bereinigten Schlüssel unter `doorbell_cameras_audio_fields`.
3. Bei Bedarf kannst du den exakten Feldpfad direkt unter **Erweiterte Protect-Pfade** hinterlegen – ohne Code-Änderung.
