/* UniFi Chime Studio - Complete DE / EN internationalization & in-app guide */

window.UCS_I18N = {
  de: {
    subtitle: "Klingeltöne, Audio-Studio & Saison-Zeitpläne für UniFi Protect",
    btn_sync: "↻ Mit Protect synchronisieren",
    btn_syncing: "↻ Synchronisiere…",
    btn_sync_title: "Geräte und Klingeltöne aus UniFi Protect abrufen",
    badge_protect_disconnected: "Protect: Nicht verbunden",
    badge_protect_setup: "Protect: Einrichtung offen",
    badge_protect_ready: "Protect: Bereit zum Sync",
    badge_protect_counts: "Protect: {chimes} Chime · {doorbells} Klingel",
    badge_mqtt_off: "MQTT: Aus",
    badge_mqtt_connected: "MQTT: Verbunden",
    badge_mqtt_disconnected: "MQTT: Getrennt",

    banner_title: "Willkommen bei UniFi Chime Studio!",
    banner_desc: "Bitte hinterlege zuerst unter Einstellungen deine UniFi Protect Adresse sowie deinen API-Key (und optional deinen lokalen Protect-Benutzer für G6 Entry & Auto-Upload).",
    banner_cta: "Jetzt einrichten →",

    tab_devices: "🏠 Geräte & Töne",
    tab_studio: "🎚️ Sound-Studio & Download",
    tab_schedules: "📅 Presets & Zeitpläne",
    tab_settings: "⚙️ Einstellungen & Diagnose",
    tab_guide: "📖 Anleitung",

    // Tab 1: Devices
    devices_title: "Erkannte UniFi Protect Geräte",
    devices_desc: "Schalte Klingeltöne direkt in UniFi Protect für Smart Chimes und Türklingeln (z. B. G6 Entry) um.",
    devices_chimes_title: "🔊 Smart Chimes (Innen-Gong)",
    devices_doorbells_title: "🚪 Türklingeln (z. B. G6 Entry)",
    devices_ringtones_title: "🎼 Verfügbare Töne in UniFi Protect",
    active_preset_none: "Kein aktives Preset",
    active_preset_label: "Aktiv: {name}",
    active_preset_manual: " (Manuell aktiv)",
    btn_resume_schedule: "↺ Zurück zu Zeitplan",
    btn_resume_schedule_title: "Manuelle Überschreibung beenden und aktiven Zeitplan bzw. Standard anwenden",
    chimes_empty: "Noch keine Smart Chimes erkannt. Klicke oben auf <strong>Mit Protect synchronisieren</strong>.",
    doorbells_empty: "Noch keine UniFi Türklingel (z. B. G6 Entry) synchronisiert.",
    ringtones_empty: "Noch keine Töne aus UniFi Protect geladen.",
    chime_tone_label: "Klingelton in UniFi Protect",
    doorbell_tone_label: "Türklingelton (Browser) / Besucherton (iOS-App)",
    tone_unchanged: "— Ton unverändert lassen —",
    tone_no_change: "— Nicht ändern —",
    tone_none_loaded: "Keine Protect-Töne geladen",
    tone_current_unknown: "Aktuell ({id}…)",
    tone_default_suffix: " (Standard)",
    volume_label: "Lautstärke:",
    doorbell_volume_label: "Klingel-Lautstärke außen:",
    repeats_label: "Wiederholungen",
    btn_apply_chime: "✓ Ton übernehmen",
    btn_test_chime: "🔔 Testen",
    btn_apply_doorbell: "✓ Direkt in Protect setzen",
    doorbell_field_tag: "Feld: {path}",
    doorbell_field_diag: "Ton-Feld via Diagnose prüfbar",
    tone_kind_default: "Standard",
    tone_kind_custom: "Eigen",
    tone_scope_chime: "Chime",
    tone_scope_doorbell: "Türklingel",
    btn_play_browser_title: "Im Browser vorhören",
    btn_play_chime_title: "Kurz auf '{name}' abspielen",
    btn_del_protect_title: "Eigenen Ton aus UniFi Protect löschen",

    // Meters
    slots_not_synced: "Protect-Slot-Status noch nicht synchronisiert.",
    slots_title: "🔔 UniFi Protect Ton-Slots (Smart Chime Limit)",
    slots_full: "Limit erreicht ({total}/{max})",
    slots_free_badge: "Noch {free} frei ({total}/{max})",
    slots_legend_default: "Standard:",
    slots_legend_custom: "Eigene:",
    slots_legend_free: "Frei:",
    slots_seg_default: "Standardton ({i}/{max})",
    slots_seg_custom: "Eigener Ton ({i}/{max})",
    slots_seg_free: "Freier Slot ({i}/{max})",
    storage_unavailable: "Speicherdaten nicht verfügbar.",
    storage_title: "💾 Home Assistant Speicher",
    storage_free_badge: "{free} frei ({pct}% belegt)",
    storage_total: "Gesamt:",
    storage_used: "Belegt:",
    storage_app: "Chime Studio App:",
    storage_sounds_count: "{count} Sounds",
    storage_stat_app: "Chime Studio gesamt ({count} Sounds)",
    storage_stat_raw: "Originaldateien (raw)",
    storage_stat_exports: "Protect-MP3s (exports)",
    storage_stat_config: "Konfiguration & Verlauf",

    // Tab 2: Studio
    upload_title: "📤 Datei hochladen",
    upload_desc: "MP3, WAV, M4A, OGG, FLAC oder WEBM – wird automatisch für UniFi Protect (< 1 MB Mono MP3) aufbereitet.",
    upload_dropzone: "Audiodatei hier ablegen oder klicken",
    upload_selected: "Ausgewählt: {name} ({size})",
    upload_name_ph: "Optionaler Name (z. B. Jingle Bells)",
    btn_upload: "Hochladen & konvertieren",
    btn_uploading: "Konvertiere…",

    url_title: "🌐 MP3 / Audio per URL herunterladen",
    url_desc: "Direkter MP3-Link oder YouTube-/Audio-URL (via yt-dlp). Danach direkt im Editor zuschneiden.",
    url_input_ph: "https://… (MP3-Link oder YouTube-URL)",
    url_title_ph: "Optionaler Titel (sonst automatisch)",
    btn_url_download: "Herunterladen & importieren",
    btn_url_downloading: "Lade herunter…",

    myinstants_title: "🔎 Kostenlose Sounds suchen (MyInstants)",
    myinstants_desc: "Kein Account nötig – direkt im Browser vorhören und mit einem Klick ins Studio importieren.",
    myinstants_ph: "z. B. Christmas, Jingle Bells, Doorbell, Halloween…",
    btn_search: "Suchen",
    btn_searching: "Suche…",
    myinstants_empty: "Gib einen Suchbegriff ein (z. B. „Christmas“ oder „Doorbell“) und klicke auf Suchen.",
    myinstants_loading: "Suche auf MyInstants…",
    myinstants_no_hits: "Keine Treffer für „{q}“ gefunden.",
    btn_import_studio: "+ Ins Studio",
    btn_importing: "Importiere…",

    library_title: "🎧 Meine Sound-Bibliothek",
    library_desc: "Zuschneiden, Fades setzen, als fertige Protect-MP3 herunterladen oder direkt an UniFi Protect senden.",
    library_empty: "Noch keine Sounds in deiner Bibliothek. Lade oben eine Datei hoch, lade per URL herunter oder suche über MyInstants.",
    sound_protect_ok: "Protect-MP3 ({size})",
    sound_protect_big: "> 1 MB ({size}) – bitte kürzen",
    sound_synced: "In Protect hochgeladen",
    sound_meta: "Dauer: {dur}s · Bitrate: {br} · Quelle: {src}",
    btn_preview: "▶ Vorhören",
    btn_stop: "⏹ Stop",
    btn_edit: "✂️ Bearbeiten",
    btn_mp3: "⬇ MP3",
    btn_push_protect: "☁️ Zu Protect",
    btn_pushing: "☁️ Lade hoch…",

    // Tab 3: Presets & Schedules
    presets_title: "🎛️ Klingelton-Presets",
    presets_desc: "Kombiniere Chime-Ton + Türklingel-Ton + Lautstärke als umschaltbares Profil (auch per HA-Automation via MQTT wählbar).",
    btn_new_preset: "+ Neues Preset",
    btn_backup_export: "⬇ Backup",
    btn_backup_import: "⬆ Import",
    presets_empty: "Noch keine Presets angelegt. Erstelle z. B. „Standard“ und „Weihnachten“.",
    tag_default: "Standard",
    tag_active: "Aktiv",
    tag_running: "Läuft gerade",
    tag_paused: "Pausiert",
    preset_devices_summary: "{chimes} Chime(s), {doorbells} Klingel(n)",
    btn_activate: "▶ Aktivieren",
    btn_activating: "Aktiviere…",

    schedules_title: "📅 Saison-Zeitpläne & Ruhezeiten",
    schedules_desc: "Automatischer Wechsel nach Datumsbereich (jährlich wiederkehrend), Wochentagen oder Uhrzeit.",
    btn_eval_now: "Jetzt prüfen",
    btn_evaluating: "Prüfe…",
    btn_new_schedule: "+ Neuer Zeitplan",
    quick_templates_label: "Schnellvorlagen:",
    tpl_christmas: "🎄 Weihnachten (01.12.–26.12.)",
    tpl_halloween: "🎃 Halloween (31.10.)",
    tpl_newyear: "🎆 Silvester (31.12.–01.01.)",
    tpl_quiet: "🌙 Nachtruhe (22:00–07:00)",
    tpl_weekend_quiet: "🛌 Wochenende leise (Sa/So 22:00–09:00)",
    schedules_empty: "Noch keine Zeitpläne angelegt. Nutze oben eine Schnellvorlage (z. B. Weihnachten) oder „+ Neuer Zeitplan“.",
    schedule_every_date: "Jedes Datum",
    schedule_unknown_preset: "Unbekanntes Preset",
    schedule_prio: "Prio {p}",
    weekdays_short: ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"],
    weekdays_all: "Alle Tage",

    // Simulator
    sim_title: "🔮 Zeitplan-Simulator (Trockentest)",
    sim_desc: "Prüfe für ein beliebiges Datum & Uhrzeit, welcher Zeitplan und welches Preset greifen würden – ohne etwas in Protect zu ändern.",
    btn_simulate: "Simulieren",
    sim_result_schedule: "Es greift Zeitplan <strong>{schedule}</strong> (Prio {prio}) → Preset <strong>{icon} {preset}</strong>.",
    sim_result_beats: "Überstimmt: {others}",
    sim_result_default: "Kein Zeitplan aktiv → Rückfall auf Standard-Preset <strong>{icon} {preset}</strong>.",
    sim_result_none: "Kein Zeitplan und kein Standard-Preset definiert – es würde nichts umgeschaltet.",

    // Tab 4: Settings & Diagnostics
    settings_protect_title: "🛡️ UniFi Protect Verbindung",
    settings_protect_desc: "Alle Zugangsdaten werden ausschließlich lokal im Home-Assistant-Speicher (/data) abgelegt.",
    settings_host_label: "UniFi Protect URL / IP",
    settings_verify_ssl: "SSL-Zertifikat prüfen (bei lokaler UDM Pro meist deaktiviert lassen)",
    settings_apikey_label: "Offizieller Protect Integration API-Key (X-API-Key)",
    settings_apikey_ph: "Neuen API-Key eingeben (leer lassen zum Beibehalten)",
    settings_apikey_help: "UniFi Protect: Settings → Control Plane → Integrations → API Keys (DE: Einstellungen → Control Plane → Integrationen → API-Schlüssel).",
    settings_user_label: "Lokaler Protect-Benutzername (empfohlen für G6 Entry, Ringtone-Liste & Auto-Upload)",
    settings_user_ph: "z. B. chime-studio (Restrict to Local Access Only)",
    settings_user_help: "UniFi OS: Admins & Users → Add Admin → Restrict to Local Access Only (DE: Admins & Benutzer → Admin hinzufügen → Nur auf lokalen Zugriff beschränken), Protect-Rolle Full Management / Vollständige Verwaltung.",
    settings_pass_label: "Lokales Protect-Passwort",
    settings_pass_ph: "Passwort eingeben (leer lassen zum Beibehalten)",
    settings_advanced_summary: "Erweiterte Protect-Pfade (optional / Überschreibung)",
    settings_doorbell_path: "G6 Entry / Türklingel Ton-Feldpfad (leer = automatische Erkennung)",
    settings_upload_endpoint: "Eigener Upload-Endpoint (leer = automatische Erkennung)",

    settings_mqtt_title: "📡 Home Assistant MQTT, Zeitplan & Sprache",
    settings_mqtt_desc: "Erstellt automatisch Auswahl-Entitäten (select, switch, button) in Home Assistant via MQTT Discovery.",
    settings_language_label: "Sprache der Weboberfläche (MQTT-Entitätsnamen in HA bleiben stabil)",
    settings_scheduler_enabled: "Automatische Saison-Zeitpläne aktiv",
    settings_timezone_label: "Zeitzone",
    settings_mqtt_enabled: "MQTT Discovery aktivieren",
    settings_mqtt_auto: "Mosquitto Broker automatisch über Home Assistant Supervisor verbinden (empfohlen)",
    settings_mqtt_host: "MQTT Host",
    settings_mqtt_port: "Port",
    settings_mqtt_user: "MQTT Benutzer",
    settings_mqtt_pass: "MQTT Passwort",
    settings_mqtt_pass_ph: "leer lassen zum Beibehalten",
    btn_save_settings: "💾 Einstellungen speichern",
    btn_saving: "Speichere…",
    btn_save_and_test: "🔌 Speichern & Verbindung testen",
    btn_connecting: "Verbinde…",
    tag_saved: "Gespeichert",
    tag_missing: "Fehlt",
    tag_optional: "Optional",

    settings_storage_title: "💾 Speicher & Systemstatus",
    settings_storage_desc: "Übersicht über freien Speicherplatz auf deiner Home-Assistant-Datendisk (/data) sowie die Belegung von UniFi Chime Studio.",
    diag_title: "🩺 UniFi Protect API-Diagnose (bereinigt)",
    diag_desc: "Prüft deine Protect-Version, Chime-Felder, G6-Entry-Audiofelder und verfügbare Ringtone-Endpoints. Passwörter, Tokens, IPs und MAC-Adressen werden automatisch unkenntlich gemacht.",
    btn_run_diag: "🔍 API-Diagnose starten",
    btn_copy_diag: "📋 Kopieren",
    diag_idle: "Noch nicht ausgeführt.",
    diag_running: "Führe bereinigte Protect API-Diagnose aus…",
    logs_title: "📜 Aktivitätsprotokoll",
    logs_desc: "Zeigt die letzten Aktionen, automatischen Zeitplan-Wechsel, Protect-Uploads und eventuelle Fehlermeldungen.",
    logs_empty: "Noch keine Einträge.",

    // Modals
    ed_title: "✂️ Audio-Editor & Protect-Konverter",
    ed_name_label: "Ton-Name (für Protect & Bibliothek)",
    ed_hint: "Tipp: Ziehe mit Maus oder Finger im Wellenform-Diagramm, um Start und Ende auszuwählen.",
    ed_start: "Start (Sek.)",
    ed_end: "Ende (Sek.)",
    ed_fade_in: "Fade-In (Sek.)",
    ed_fade_out: "Fade-Out (Sek.)",
    ed_volume_label: "Lautstärke-Anpassung:",
    ed_normalize: "Lautstärke automatisch normalisieren (EBU R128)",
    ed_btn_preview: "▶ Ausschnitt vorhören",
    ed_btn_save: "💾 Rendern & Speichern",
    ed_btn_saving: "Rendere…",
    ed_btn_download: "⬇ MP3 laden",
    ed_btn_push: "☁️ Zu Protect hochladen",
    ed_loading_wave: "Lade Wellenform…",
    ed_wave_error: "Wellenform konnte nicht geladen werden: {msg}",
    ed_meta_orig: "Original:",
    ed_meta_clip: "Gerenderter Clip:",
    ed_meta_ok: "✓ Protect-kompatibel (< 1 MB)",
    ed_meta_big: "⚠ Zu groß für Protect",
    ed_meta_slots: "Protect-Slots: {total}/{max}",

    pr_modal_new: "Neues Preset",
    pr_modal_edit: "Preset bearbeiten",
    pr_name_label: "Preset-Name",
    pr_name_ph: "z. B. Weihnachten",
    pr_icon_label: "Icon / Emoji",
    pr_desc_label: "Beschreibung (optional)",
    pr_desc_ph: "Weihnachtlicher Klingelton für Advent & Feiertage",
    pr_default_label: "Als Standard-Preset verwenden (greift immer, wenn kein Zeitplan aktiv ist)",
    btn_snapshot_protect: "📥 Aktuellen Protect-Stand übernehmen",
    pr_no_devices: "Synchronisiere zuerst deine Geräte mit UniFi Protect, um Töne pro Gerät zuzuweisen.",
    pr_chime_title: "🔊 Chime: {name}",
    pr_chime_tone: "Klingelton",
    pr_chime_vol: "Lautstärke (0–100)",
    pr_doorbell_title: "🚪 Türklingel: {name}",
    pr_doorbell_tone: "Türklingelton (Browser) / Besucherton (iOS-App) – optional",
    pr_doorbell_vol: "Lautstärke außen (0–100, leer = unverändert)",
    pr_doorbell_rep: "Wiederholungen (leer = unverändert)",
    pr_placeholder_vol: "z. B. 30",
    pr_placeholder_rep: "z. B. 1",
    btn_cancel: "Abbrechen",
    btn_save_preset: "Preset speichern",

    sc_modal_new: "Neuer Zeitplan",
    sc_modal_edit: "Zeitplan bearbeiten",
    sc_name_label: "Name",
    sc_name_ph: "z. B. Weihnachten",
    sc_preset_label: "Ziel-Preset",
    sc_recurring_label: "Jährlich wiederkehrend (MM-TT, z. B. 12-01 bis 12-26)",
    sc_start_date: "Startdatum (MM-TT oder JJJJ-MM-TT, leer = immer)",
    sc_end_date: "Enddatum (MM-TT oder JJJJ-MM-TT, leer = immer)",
    sc_start_time: "Start-Uhrzeit (optional, z. B. 22:00)",
    sc_end_time: "End-Uhrzeit (optional, z. B. 07:00)",
    sc_weekdays_label: "Wochentage (leer = jeder Tag)",
    sc_priority_label: "Priorität (höher gewinnt bei Überschneidung)",
    sc_enabled_label: "Zeitplan aktiviert",
    btn_save_schedule: "Zeitplan speichern",

    // Toasts & Confirms
    toast_load_failed: "Laden fehlgeschlagen: {msg}",
    toast_audio_preview_fail: "Browser konnte Vorschau nicht abspielen.",
    toast_protect_preview_fail: "Browser konnte den Protect-Ton nicht abspielen.",
    toast_settings_saved: "Einstellungen gespeichert.",
    toast_sync_warn: "Sync mit Hinweisen: {msg}",
    toast_sync_ok: "Verbunden! {chimes} Chime(s), {doorbells} Klingel(n), {ringtones} Töne geladen.",
    toast_sync_fail: "Sync fehlgeschlagen: {msg}",
    toast_pushing_mp3: "Lade MP3 zu UniFi Protect hoch…",
    toast_push_ok: "MP3 direkt nach UniFi Protect hochgeladen ({ep})!",
    toast_push_fallback: "Direkt-Upload nicht akzeptiert – bitte MP3-Export nutzen.",
    toast_push_fail: "Upload fehlgeschlagen: {msg}",
    toast_eval_skipped: "Übersprungen ({reason})",
    toast_eval_ok: "Zeitpläne geprüft & passendes Preset angewendet!",
    toast_diag_ok: "API-Diagnose abgeschlossen.",
    toast_copy_ok: "Diagnose in Zwischenablage kopiert.",
    toast_copy_fail: "Kopieren fehlgeschlagen – bitte Text manuell markieren.",
    toast_pick_file: "Bitte zuerst eine Audiodatei wählen.",
    toast_uploaded: "'{name}' importiert!",
    toast_downloaded: "'{name}' heruntergeladen & konvertiert!",
    toast_chime_updated: "Chime-Klingelton direkt in UniFi Protect aktualisiert!",
    toast_chime_tested: "Test-Klingeln ausgelöst!",
    toast_chime_preview: "Spiele '{tone}' kurz auf '{chime}' ab!",
    toast_doorbell_updated: "Türklingel direkt in UniFi Protect aktualisiert!",
    toast_protect_tone_deleted: "Ton '{name}' aus UniFi Protect gelöscht.",
    toast_protect_tone_forced: "Ton '{name}' zwangsweise aus UniFi Protect gelöscht.",
    toast_sound_deleted: "Sound gelöscht.",
    toast_preset_partial: "Preset teilweise angewendet: {msg}",
    toast_preset_applied: "Preset '{name}' aktiviert!",
    toast_preset_saved: "Preset gespeichert!",
    toast_preset_deleted: "Preset gelöscht.",
    toast_schedule_saved: "Zeitplan gespeichert!",
    toast_schedule_deleted: "Zeitplan gelöscht.",
    toast_need_preset_first: "Bitte lege zuerst mindestens ein Preset an (links).",
    toast_rendered: "MP3 neu gerendert & gespeichert!",
    toast_snapshot_applied: "Aktuelle Protect-Einstellungen ins Preset übernommen!",
    toast_backup_imported: "Backup importiert: {p} Preset(s), {s} Zeitplan/Zeitpläne.",
    toast_backup_invalid: "Ungültige Backup-JSON-Datei: {msg}",
    confirm_push_full: "UniFi Protect hat bereits {total} / {max} Töne gespeichert ({def} Standard + {custom} eigene). Das Smart-Chime-Limit ist voraussichtlich erreicht und Protect könnte den Upload ablehnen.\n\nTrotzdem versuchen hochzuladen? (Tipp: Im Tab 'Geräte & Töne' kannst du alte eigene Töne direkt löschen.)",
    confirm_del_protect_tone: "Eigenen Ton „{name}“ wirklich aus UniFi Protect löschen?",
    confirm_force_del_protect_tone: "{msg}\n\nTrotzdem zwangsweise aus UniFi Protect löschen?",
    confirm_del_sound: "Diesen Sound wirklich aus der Bibliothek löschen?",
    confirm_del_preset: "Preset wirklich löschen?",
    confirm_del_schedule: "Zeitplan wirklich löschen?",
    confirm_import_backup: "Backup enthält {p} Preset(s) und {s} Zeitplan/Zeitpläne.\n\nMit bestehenden Einträgen zusammenführen (Merge)?",

    guide_html: `
      <div class="section-header">
        <div>
          <h2>📖 Ausführliche Anleitung – UniFi Chime Studio</h2>
          <p class="muted">Schritt-für-Schritt-Einrichtung für UniFi Protect (englische &amp; deutsche Menübezeichnungen), Sound-Studio, Saison-Zeitpläne und Home Assistant MQTT.</p>
        </div>
      </div>

      <div class="guide-grid">
        <div class="card stack">
          <h3>1️⃣ Vorbereitung in UniFi OS &amp; UniFi Protect</h3>
          <p class="muted small">Wichtig: Melde dich immer direkt über die <strong>lokale IP-Adresse</strong> deiner UniFi-Konsole an (z. B. <code>https://192.168.1.1</code>), <strong>nicht</strong> über <code>unifi.ui.com</code>.</p>

          <div class="guide-box">
            <strong>A) Lokalen Protect-Benutzer anlegen (für G6 Entry, Ringtone-Liste, Vorschau &amp; Upload)</strong>
            <ol class="guide-steps">
              <li>Öffne die UniFi OS Konsole (<code>https://&lt;KONSOLE-IP&gt;</code>).</li>
              <li>Navigiere zu <span class="menu-path">EN: Admins &amp; Users</span> / <span class="menu-path">DE: Admins &amp; Benutzer</span> (je nach Version auch unter <span class="menu-path">Settings → Admins &amp; Users</span> / <span class="menu-path">Einstellungen → Admins &amp; Benutzer</span>).</li>
              <li>Klicke auf <span class="menu-path">EN: Add Admin / Create New</span> / <span class="menu-path">DE: Admin hinzufügen / Neu erstellen</span>.</li>
              <li>Aktiviere <span class="menu-path">EN: Restrict to Local Access Only</span> / <span class="menu-path">DE: Nur auf lokalen Zugriff beschränken</span> (Cloud-Konten/SSO funktionieren für lokale API-Aufrufe nicht).</li>
              <li>Vergib Benutzername (z. B. <code>chime-studio</code>) und Passwort.</li>
              <li>Setze die Berechtigung für <strong>UniFi Protect</strong> auf <span class="menu-path">EN: Full Management (Admin)</span> / <span class="menu-path">DE: Vollständige Verwaltung (Admin)</span> und speichere.</li>
            </ol>
          </div>

          <div class="guide-box">
            <strong>B) Offiziellen Protect Integration API-Key erstellen (für Smart Chimes)</strong>
            <ol class="guide-steps">
              <li>Öffne auf deiner lokalen Konsole die App <strong>UniFi Protect</strong>.</li>
              <li>Gehe links unten auf <span class="menu-path">EN: Settings (⚙️) → Control Plane → Integrations</span> / <span class="menu-path">DE: Einstellungen (⚙️) → Control Plane (Steuerungsebene) → Integrationen</span>.</li>
              <li>Vergib im Bereich <span class="menu-path">EN: API Keys</span> / <span class="menu-path">DE: API-Schlüssel</span> einen Namen (z. B. <code>Chime Studio</code>) und klicke auf <span class="menu-path">EN: Create API Key</span> / <span class="menu-path">DE: API-Schlüssel erstellen</span>.</li>
              <li><strong>Sofort kopieren</strong> – der Schlüssel wird aus Sicherheitsgründen nur einmal angezeigt.</li>
            </ol>
          </div>
        </div>

        <div class="card stack">
          <h3>2️⃣ Einrichtung in UniFi Chime Studio</h3>
          <ol class="guide-steps">
            <li>Wechsle oben in den Tab <strong>⚙️ Einstellungen &amp; Diagnose</strong>.</li>
            <li>Trage die lokale Adresse deiner Konsole ein (z. B. <code>https://192.168.1.1</code>).</li>
            <li>Lasse <em>SSL-Zertifikat prüfen</em> deaktiviert, solange deine UniFi-Konsole ihr Standard-Zertifikat nutzt.</li>
            <li>Trage den <strong>API-Key (<code>X-API-Key</code>)</strong> sowie den <strong>lokalen Protect-Benutzernamen &amp; das Passwort</strong> ein.</li>
            <li>Für Home Assistant MQTT belasse <em>Mosquitto Broker automatisch über Supervisor verbinden</em> aktiv (funktioniert sofort mit der offiziellen HA-App <em>Mosquitto broker</em>).</li>
            <li>Klicke auf <strong>🔌 Speichern &amp; Verbindung testen</strong>.</li>
          </ol>

          <div class="guide-box">
            <strong>Wie erkennt die App Chime &amp; Türklingel automatisch?</strong>
            <p class="muted small">UniFi Protect (ab v6/v7) speichert für jeden Klingelton unter <code>/api/files/ringtones</code> <strong>zwei Dateien</strong>: eine <code>.mp3</code>-Datei für Smart Chimes und eine <code>.ogg</code>-Datei für Türklingeln wie die <strong>G6 Entry</strong>. Chime Studio ordnet diese Dual-IDs automatisch zu – und zeigt dir zusätzlich das <strong>10-Slot-Limit</strong> des Smart Chimes grafisch an.</p>
          </div>
        </div>

        <div class="card stack">
          <h3>3️⃣ Sound-Studio, Download &amp; Protect-Upload</h3>
          <ol class="guide-steps">
            <li><strong>Ton importieren:</strong> Im Tab <strong>🎚️ Sound-Studio &amp; Download</strong> kannst du eigene Dateien (<code>MP3</code>, <code>WAV</code>, <code>M4A</code>, <code>OGG</code>, <code>FLAC</code>) hochladen, eine direkte MP3-/YouTube-URL per <code>yt-dlp</code> laden oder direkt über <strong>MyInstants</strong> kostenlose Sounds suchen &amp; vorhören.</li>
            <li><strong>Zuschneiden &amp; Optimieren:</strong> Klicke auf <strong>✂️ Bearbeiten</strong>. Markiere Start/Ende mit Maus oder Finger direkt in der Wellenform, setze Fade-In/Out oder Loudness-Normalisierung und klicke auf <strong>💾 Rendern &amp; Speichern</strong> (erzeugt eine Protect-konforme <strong>Mono-MP3 &lt; 1 MB</strong>).</li>
            <li><strong>Nach UniFi Protect übertragen:</strong> Klicke auf <strong>☁️ Zu Protect</strong>. Achte dabei auf den <strong>10-Slot-Balken</strong> (4 Standard + bis zu 6 eigene Töne auf Smart Chimes). Ungenutzte eigene Töne kannst du im Tab <strong>🏠 Geräte &amp; Töne</strong> direkt per <strong>🗑</strong> löschen und per <strong>▶</strong> / <strong>🔔</strong> vorhören.</li>
            <li><strong>Fallback (manueller Upload in Protect):</strong> Klicke auf <strong>⬇ MP3</strong>, lade die fertige MP3 einmalig in UniFi Protect unter <span class="menu-path">EN: Settings → System → Audio Files</span> / <span class="menu-path">DE: Einstellungen → System → Audiodateien</span> (bzw. am Gerät unter <span class="menu-path">EN: Doorbell Tone</span> / <span class="menu-path">DE Browser: Türklingelton</span> / <span class="menu-path">DE iOS-App: Besucherton</span>) hoch und klicke auf <strong>↻ Mit Protect synchronisieren</strong>.</li>
          </ol>
        </div>

        <div class="card stack">
          <h3>4️⃣ Presets, Saison-Zeitpläne, Simulator &amp; HA MQTT</h3>
          <ol class="guide-steps">
            <li><strong>Standard-Preset anlegen:</strong> Erstelle im Tab <strong>📅 Presets &amp; Zeitpläne</strong> zuerst ein Preset <em>Standard</em> (Tipp: per <strong>📥 Aktuellen Protect-Stand übernehmen</strong>) und aktiviere <strong>Als Standard-Preset verwenden</strong>.</li>
            <li><strong>Saison- &amp; Wochentags-Zeitpläne:</strong> Nutze eine Schnellvorlage oder wähle Datumsbereich, Uhrzeitfenster und optional gezielte <strong>Wochentage (Mo–So)</strong>. Höhere Priorität gewinnt bei Überschneidungen.</li>
            <li><strong>Zeitplan-Simulator &amp; Backup:</strong> Teste beliebige Daten/Uhrzeiten trocken im <strong>🔮 Zeitplan-Simulator</strong> und sichere deine Presets &amp; Zeitpläne jederzeit per <strong>⬇ Backup</strong> (ohne Passwörter).</li>
            <li><strong>Automationen in Home Assistant (via MQTT):</strong> Jedes Preset und jedes Gerät erscheint automatisch unter <span class="menu-path">EN: Settings → Devices &amp; Services → MQTT</span> / <span class="menu-path">DE: Einstellungen → Geräte &amp; Dienste → MQTT</span> als Gerät <strong>UniFi Chime Studio</strong>.</li>
          </ol>
          <pre class="code-box">action: select.select_option
target:
  entity_id: select.unifi_chime_studio_aktives_preset
data:
  option: "Weihnachten"</pre>
        </div>
      </div>

      <div class="card mt-lg stack">
        <h3>5️⃣ Fehlerbehebung &amp; API-Diagnose</h3>
        <ul class="guide-steps">
          <li><strong>Verbindung / Login schlägt fehl (HTTP 401/403):</strong> Prüfe, ob ein <em>lokaler</em> Benutzer (<span class="menu-path">Restrict to Local Access Only</span> / <span class="menu-path">Nur auf lokalen Zugriff beschränken</span>) verwendet wird und ob die Rolle für Protect auf <span class="menu-path">Full Management</span> / <span class="menu-path">Vollständige Verwaltung</span> steht.</li>
          <li><strong>Upload schlägt mit HTTP 400 fehl:</strong> Prüfe den <strong>10-Slot-Balken</strong> – wahrscheinlich sind alle Protect-Slots belegt. Lösche einfach einen nicht mehr benötigten eigenen Ton im Tab <strong>🏠 Geräte &amp; Töne</strong>.</li>
          <li><strong>Töne fehlen oder Klingel reagiert nicht:</strong> Öffne <strong>⚙️ Einstellungen &amp; Diagnose</strong>, prüfe das <strong>📜 Aktivitätsprotokoll</strong> und starte <strong>🔍 API-Diagnose starten</strong> (Passwörter, Tokens, IPs und MAC-Adressen werden automatisch als <code>**REDACTED**</code> geschwärzt).</li>
          <li><strong>MQTT getrennt:</strong> Prüfe, ob die HA-App <em>Mosquitto broker</em> gestartet ist, oder gib unter <em>Einstellungen</em> die MQTT-Daten manuell ein.</li>
        </ul>
      </div>
    `,
  },

  en: {
    subtitle: "Ringtones, Audio Studio & Seasonal Schedules for UniFi Protect",
    btn_sync: "↻ Sync with Protect",
    btn_syncing: "↻ Syncing…",
    btn_sync_title: "Fetch devices and ringtones from UniFi Protect",
    badge_protect_disconnected: "Protect: Disconnected",
    badge_protect_setup: "Protect: Setup needed",
    badge_protect_ready: "Protect: Ready to sync",
    badge_protect_counts: "Protect: {chimes} Chime · {doorbells} Doorbell",
    badge_mqtt_off: "MQTT: Off",
    badge_mqtt_connected: "MQTT: Connected",
    badge_mqtt_disconnected: "MQTT: Disconnected",

    banner_title: "Welcome to UniFi Chime Studio!",
    banner_desc: "Please enter your UniFi Protect address and API key under Settings first (plus optional local Protect credentials for G6 Entry, previews & direct uploads).",
    banner_cta: "Set up now →",

    tab_devices: "🏠 Devices & Tones",
    tab_studio: "🎚️ Sound Studio & Download",
    tab_schedules: "📅 Presets & Schedules",
    tab_settings: "⚙️ Settings & Diagnostics",
    tab_guide: "📖 Guide",

    // Tab 1: Devices
    devices_title: "Discovered UniFi Protect Devices",
    devices_desc: "Switch ringtones directly inside UniFi Protect for Smart Chimes and doorbells (such as G6 Entry).",
    devices_chimes_title: "🔊 Smart Chimes (Indoor Chime)",
    devices_doorbells_title: "🚪 Doorbells (e.g. G6 Entry)",
    devices_ringtones_title: "🎼 Available Tones in UniFi Protect",
    active_preset_none: "No active preset",
    active_preset_label: "Active: {name}",
    active_preset_manual: " (Manual override)",
    btn_resume_schedule: "↺ Resume schedule",
    btn_resume_schedule_title: "Clear manual override and apply the current schedule or default preset",
    chimes_empty: "No Smart Chimes discovered yet. Click <strong>Sync with Protect</strong> above.",
    doorbells_empty: "No UniFi Doorbell (e.g. G6 Entry) synced yet.",
    ringtones_empty: "No ringtones loaded from UniFi Protect yet.",
    chime_tone_label: "Ringtone in UniFi Protect",
    doorbell_tone_label: "Doorbell Tone (Web / iOS App)",
    tone_unchanged: "— Leave tone unchanged —",
    tone_no_change: "— Do not change —",
    tone_none_loaded: "No Protect tones loaded",
    tone_current_unknown: "Current ({id}…)",
    tone_default_suffix: " (Default)",
    volume_label: "Volume:",
    doorbell_volume_label: "Outdoor chime volume:",
    repeats_label: "Repeats",
    btn_apply_chime: "✓ Apply tone",
    btn_test_chime: "🔔 Test",
    btn_apply_doorbell: "✓ Apply in Protect",
    doorbell_field_tag: "Field: {path}",
    doorbell_field_diag: "Inspect tone field via Diagnostics",
    tone_kind_default: "Built-in",
    tone_kind_custom: "Custom",
    tone_scope_chime: "Chime",
    tone_scope_doorbell: "Doorbell",
    btn_play_browser_title: "Preview in browser",
    btn_play_chime_title: "Play briefly on '{name}'",
    btn_del_protect_title: "Delete custom tone from UniFi Protect",

    // Meters
    slots_not_synced: "Protect slot usage not synced yet.",
    slots_title: "🔔 UniFi Protect Tone Slots (Smart Chime Limit)",
    slots_full: "Limit reached ({total}/{max})",
    slots_free_badge: "{free} free ({total}/{max})",
    slots_legend_default: "Built-in:",
    slots_legend_custom: "Custom:",
    slots_legend_free: "Free:",
    slots_seg_default: "Built-in tone ({i}/{max})",
    slots_seg_custom: "Custom tone ({i}/{max})",
    slots_seg_free: "Free slot ({i}/{max})",
    storage_unavailable: "Storage data unavailable.",
    storage_title: "💾 Home Assistant Storage",
    storage_free_badge: "{free} free ({pct}% used)",
    storage_total: "Total:",
    storage_used: "Used:",
    storage_app: "Chime Studio App:",
    storage_sounds_count: "{count} sounds",
    storage_stat_app: "Chime Studio total ({count} sounds)",
    storage_stat_raw: "Original uploads (raw)",
    storage_stat_exports: "Protect MP3s (exports)",
    storage_stat_config: "Config & history",

    // Tab 2: Studio
    upload_title: "📤 Upload audio file",
    upload_desc: "MP3, WAV, M4A, OGG, FLAC, or WEBM – automatically converted for UniFi Protect (< 1 MB Mono MP3).",
    upload_dropzone: "Drop audio file here or click to browse",
    upload_selected: "Selected: {name} ({size})",
    upload_name_ph: "Optional name (e.g. Jingle Bells)",
    btn_upload: "Upload & convert",
    btn_uploading: "Converting…",

    url_title: "🌐 Download MP3 / audio from URL",
    url_desc: "Direct MP3 link or YouTube/audio URL (via yt-dlp). Trim immediately in the editor afterwards.",
    url_input_ph: "https://… (MP3 link or YouTube URL)",
    url_title_ph: "Optional title (auto-detected otherwise)",
    btn_url_download: "Download & import",
    btn_url_downloading: "Downloading…",

    myinstants_title: "🔎 Search free sounds (MyInstants)",
    myinstants_desc: "No account required – preview right in the browser and import with one click.",
    myinstants_ph: "e.g. Christmas, Jingle Bells, Doorbell, Halloween…",
    btn_search: "Search",
    btn_searching: "Searching…",
    myinstants_empty: "Enter a keyword (e.g. “Christmas” or “Doorbell”) and click Search.",
    myinstants_loading: "Searching MyInstants…",
    myinstants_no_hits: "No matches found for “{q}”.",
    btn_import_studio: "+ To Studio",
    btn_importing: "Importing…",

    library_title: "🎧 My Sound Library",
    library_desc: "Trim, add fades, download as a ready Protect MP3, or upload straight to UniFi Protect.",
    library_empty: "No sounds in your library yet. Upload a file, download from a URL, or search MyInstants above.",
    sound_protect_ok: "Protect MP3 ({size})",
    sound_protect_big: "> 1 MB ({size}) – please trim",
    sound_synced: "Uploaded to Protect",
    sound_meta: "Duration: {dur}s · Bitrate: {br} · Source: {src}",
    btn_preview: "▶ Preview",
    btn_stop: "⏹ Stop",
    btn_edit: "✂️ Edit",
    btn_mp3: "⬇ MP3",
    btn_push_protect: "☁️ To Protect",
    btn_pushing: "☁️ Uploading…",

    // Tab 3: Presets & Schedules
    presets_title: "🎛️ Ringtone Presets",
    presets_desc: "Combine Chime tone + Doorbell tone + volumes into switchable profiles (also selectable via HA MQTT automations).",
    btn_new_preset: "+ New Preset",
    btn_backup_export: "⬇ Backup",
    btn_backup_import: "⬆ Import",
    presets_empty: "No presets created yet. Create e.g. “Standard” and “Christmas”.",
    tag_default: "Default",
    tag_active: "Active",
    tag_running: "Running now",
    tag_paused: "Paused",
    preset_devices_summary: "{chimes} chime(s), {doorbells} doorbell(s)",
    btn_activate: "▶ Activate",
    btn_activating: "Activating…",

    schedules_title: "📅 Seasonal Schedules & Quiet Hours",
    schedules_desc: "Automatic switching by date range (annual recurring), weekdays, or time of day.",
    btn_eval_now: "Evaluate now",
    btn_evaluating: "Checking…",
    btn_new_schedule: "+ New Schedule",
    quick_templates_label: "Quick templates:",
    tpl_christmas: "🎄 Christmas (Dec 1–26)",
    tpl_halloween: "🎃 Halloween (Oct 31)",
    tpl_newyear: "🎆 New Year (Dec 31–Jan 1)",
    tpl_quiet: "🌙 Quiet Hours (22:00–07:00)",
    tpl_weekend_quiet: "🛌 Weekend Quiet (Sat/Sun 22:00–09:00)",
    schedules_empty: "No schedules created yet. Pick a quick template above or click “+ New Schedule”.",
    schedule_every_date: "Every date",
    schedule_unknown_preset: "Unknown preset",
    schedule_prio: "Prio {p}",
    weekdays_short: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
    weekdays_all: "Every day",

    // Simulator
    sim_title: "🔮 Schedule Simulator (Dry Run)",
    sim_desc: "Check any date & time to see which schedule and preset would take effect – without changing anything in Protect.",
    btn_simulate: "Simulate",
    sim_result_schedule: "Schedule <strong>{schedule}</strong> (Prio {prio}) wins → Preset <strong>{icon} {preset}</strong>.",
    sim_result_beats: "Overrides: {others}",
    sim_result_default: "No schedule matches → Falls back to default preset <strong>{icon} {preset}</strong>.",
    sim_result_none: "No matching schedule and no default preset configured – nothing would change.",

    // Tab 4: Settings & Diagnostics
    settings_protect_title: "🛡️ UniFi Protect Connection",
    settings_protect_desc: "All credentials are stored strictly locally inside Home Assistant's persistent /data storage.",
    settings_host_label: "UniFi Protect URL / IP",
    settings_verify_ssl: "Verify SSL certificate (usually keep disabled for local UDM Pro)",
    settings_apikey_label: "Official Protect Integration API Key (X-API-Key)",
    settings_apikey_ph: "Enter new API key (leave empty to keep current)",
    settings_apikey_help: "UniFi Protect: Settings → Control Plane → Integrations → API Keys.",
    settings_user_label: "Local Protect Username (recommended for G6 Entry, ringtone list & auto-upload)",
    settings_user_ph: "e.g. chime-studio (Restrict to Local Access Only)",
    settings_user_help: "UniFi OS: Admins & Users → Add Admin → Restrict to Local Access Only, Protect role Full Management.",
    settings_pass_label: "Local Protect Password",
    settings_pass_ph: "Enter password (leave empty to keep current)",
    settings_advanced_summary: "Advanced Protect Paths (optional overrides)",
    settings_doorbell_path: "Doorbell / G6 Entry tone field path (blank = auto-detect)",
    settings_upload_endpoint: "Custom upload endpoint (blank = auto-detect)",

    settings_mqtt_title: "📡 Home Assistant MQTT, Scheduler & Language",
    settings_mqtt_desc: "Automatically creates select, switch, button, and sensor entities in Home Assistant via MQTT Discovery.",
    settings_language_label: "Interface Language (HA MQTT entity names stay stable)",
    settings_scheduler_enabled: "Automatic seasonal schedules enabled",
    settings_timezone_label: "Timezone",
    settings_mqtt_enabled: "Enable MQTT Discovery",
    settings_mqtt_auto: "Auto-connect to Mosquitto Broker via Home Assistant Supervisor (recommended)",
    settings_mqtt_host: "MQTT Host",
    settings_mqtt_port: "Port",
    settings_mqtt_user: "MQTT Username",
    settings_mqtt_pass: "MQTT Password",
    settings_mqtt_pass_ph: "leave empty to keep current",
    btn_save_settings: "💾 Save settings",
    btn_saving: "Saving…",
    btn_save_and_test: "🔌 Save & test connection",
    btn_connecting: "Connecting…",
    tag_saved: "Saved",
    tag_missing: "Missing",
    tag_optional: "Optional",

    settings_storage_title: "💾 Storage & System Status",
    settings_storage_desc: "Free disk space on your Home Assistant data partition (/data) and storage footprint of UniFi Chime Studio.",
    diag_title: "🩺 UniFi Protect API Diagnostics (Sanitized)",
    diag_desc: "Inspects your Protect version, Chime fields, doorbell audio fields, and ringtone endpoints. Passwords, tokens, IPs, and MAC addresses are automatically redacted.",
    btn_run_diag: "🔍 Run API diagnostics",
    btn_copy_diag: "📋 Copy",
    diag_idle: "Not executed yet.",
    diag_running: "Running sanitized Protect API diagnostics…",
    logs_title: "📜 Activity Log",
    logs_desc: "Shows recent actions, automatic schedule transitions, Protect uploads, and warnings or errors.",
    logs_empty: "No entries yet.",

    // Modals
    ed_title: "✂️ Audio Editor & Protect Converter",
    ed_name_label: "Tone Name (for Protect & Library)",
    ed_hint: "Tip: Drag with mouse or finger across the waveform to select start and end points.",
    ed_start: "Start (sec)",
    ed_end: "End (sec)",
    ed_fade_in: "Fade-In (sec)",
    ed_fade_out: "Fade-Out (sec)",
    ed_volume_label: "Volume adjustment:",
    ed_normalize: "Normalize loudness automatically (EBU R128)",
    ed_btn_preview: "▶ Preview selection",
    ed_btn_save: "💾 Render & Save",
    ed_btn_saving: "Rendering…",
    ed_btn_download: "⬇ Download MP3",
    ed_btn_push: "☁️ Upload to Protect",
    ed_loading_wave: "Loading waveform…",
    ed_wave_error: "Could not load waveform: {msg}",
    ed_meta_orig: "Original:",
    ed_meta_clip: "Rendered clip:",
    ed_meta_ok: "✓ Protect-ready (< 1 MB)",
    ed_meta_big: "⚠ Too large for Protect",
    ed_meta_slots: "Protect slots: {total}/{max}",

    pr_modal_new: "New Preset",
    pr_modal_edit: "Edit Preset",
    pr_name_label: "Preset Name",
    pr_name_ph: "e.g. Christmas",
    pr_icon_label: "Icon / Emoji",
    pr_desc_label: "Description (optional)",
    pr_desc_ph: "Festive ringtone for Advent & holidays",
    pr_default_label: "Use as default preset (applies whenever no schedule is active)",
    btn_snapshot_protect: "📥 Copy current Protect settings",
    pr_no_devices: "Sync your devices with UniFi Protect first to assign tones per device.",
    pr_chime_title: "🔊 Chime: {name}",
    pr_chime_tone: "Ringtone",
    pr_chime_vol: "Volume (0–100)",
    pr_doorbell_title: "🚪 Doorbell: {name}",
    pr_doorbell_tone: "Doorbell Tone – optional",
    pr_doorbell_vol: "Outdoor volume (0–100, blank = unchanged)",
    pr_doorbell_rep: "Repeats (blank = unchanged)",
    pr_placeholder_vol: "e.g. 30",
    pr_placeholder_rep: "e.g. 1",
    btn_cancel: "Cancel",
    btn_save_preset: "Save preset",

    sc_modal_new: "New Schedule",
    sc_modal_edit: "Edit Schedule",
    sc_name_label: "Name",
    sc_name_ph: "e.g. Christmas",
    sc_preset_label: "Target Preset",
    sc_recurring_label: "Repeat every year (MM-DD, e.g. 12-01 to 12-26)",
    sc_start_date: "Start date (MM-DD or YYYY-MM-DD, blank = always)",
    sc_end_date: "End date (MM-DD or YYYY-MM-DD, blank = always)",
    sc_start_time: "Start time (optional, e.g. 22:00)",
    sc_end_time: "End time (optional, e.g. 07:00)",
    sc_weekdays_label: "Weekdays (blank = every day)",
    sc_priority_label: "Priority (higher wins on overlap)",
    sc_enabled_label: "Schedule enabled",
    btn_save_schedule: "Save schedule",

    // Toasts & Confirms
    toast_load_failed: "Failed to load: {msg}",
    toast_audio_preview_fail: "Browser could not play preview.",
    toast_protect_preview_fail: "Browser could not play the Protect tone.",
    toast_settings_saved: "Settings saved.",
    toast_sync_warn: "Synced with warnings: {msg}",
    toast_sync_ok: "Connected! Loaded {chimes} chime(s), {doorbells} doorbell(s), {ringtones} tone(s).",
    toast_sync_fail: "Sync failed: {msg}",
    toast_pushing_mp3: "Uploading MP3 to UniFi Protect…",
    toast_push_ok: "MP3 uploaded directly to UniFi Protect ({ep})!",
    toast_push_fallback: "Direct upload rejected – please use MP3 download.",
    toast_push_fail: "Upload failed: {msg}",
    toast_eval_skipped: "Skipped ({reason})",
    toast_eval_ok: "Schedules evaluated & matching preset applied!",
    toast_diag_ok: "API diagnostics complete.",
    toast_copy_ok: "Diagnostics copied to clipboard.",
    toast_copy_fail: "Copy failed – please select and copy manually.",
    toast_pick_file: "Please choose an audio file first.",
    toast_uploaded: "Imported '{name}'!",
    toast_downloaded: "Downloaded & converted '{name}'!",
    toast_chime_updated: "Chime ringtone updated directly in UniFi Protect!",
    toast_chime_tested: "Test ring triggered!",
    toast_chime_preview: "Playing '{tone}' briefly on '{chime}'!",
    toast_doorbell_updated: "Doorbell updated directly in UniFi Protect!",
    toast_protect_tone_deleted: "Deleted tone '{name}' from UniFi Protect.",
    toast_protect_tone_forced: "Force-deleted tone '{name}' from UniFi Protect.",
    toast_sound_deleted: "Sound deleted.",
    toast_preset_partial: "Preset partially applied: {msg}",
    toast_preset_applied: "Activated preset '{name}'!",
    toast_preset_saved: "Preset saved!",
    toast_preset_deleted: "Preset deleted.",
    toast_schedule_saved: "Schedule saved!",
    toast_schedule_deleted: "Schedule deleted.",
    toast_need_preset_first: "Please create at least one preset first (on the left).",
    toast_rendered: "MP3 re-rendered & saved!",
    toast_snapshot_applied: "Loaded current Protect settings into preset!",
    toast_backup_imported: "Backup imported: {p} preset(s), {s} schedule(s).",
    toast_backup_invalid: "Invalid backup JSON file: {msg}",
    confirm_push_full: "UniFi Protect already stores {total} / {max} tones ({def} built-in + {custom} custom). The Smart Chime slot limit is likely full and Protect may reject the upload.\n\nTry uploading anyway? (Tip: You can delete unused custom tones under 'Devices & Tones'.)",
    confirm_del_protect_tone: "Really delete custom tone “{name}” from UniFi Protect?",
    confirm_force_del_protect_tone: "{msg}\n\nForce-delete from UniFi Protect anyway?",
    confirm_del_sound: "Really delete this sound from your local library?",
    confirm_del_preset: "Really delete this preset?",
    confirm_del_schedule: "Really delete this schedule?",
    confirm_import_backup: "Backup contains {p} preset(s) and {s} schedule(s).\n\nMerge with your existing presets & schedules?",

    guide_html: `
      <div class="section-header">
        <div>
          <h2>📖 Detailed Setup Guide – UniFi Chime Studio</h2>
          <p class="muted">Step-by-step instructions for UniFi Protect (EN &amp; DE menu labels), Sound Studio, seasonal schedules, and Home Assistant MQTT.</p>
        </div>
      </div>

      <div class="guide-grid">
        <div class="card stack">
          <h3>1️⃣ Prepare UniFi OS &amp; UniFi Protect</h3>
          <p class="muted small">Important: Always open your UniFi console via its <strong>local IP address</strong> (e.g. <code>https://192.168.1.1</code>), <strong>not</strong> via <code>unifi.ui.com</code>.</p>

          <div class="guide-box">
            <strong>A) Create a Local Protect Admin (for Doorbells, Ringtone List, Previews &amp; Uploads)</strong>
            <ol class="guide-steps">
              <li>Sign in to your local UniFi OS console (<code>https://&lt;CONSOLE-IP&gt;</code>).</li>
              <li>Open <span class="menu-path">EN: Admins &amp; Users</span> / <span class="menu-path">DE: Admins &amp; Benutzer</span>.</li>
              <li>Click <span class="menu-path">EN: Add Admin / Create New</span> / <span class="menu-path">DE: Admin hinzufügen / Neu erstellen</span>.</li>
              <li>Enable <span class="menu-path">EN: Restrict to Local Access Only</span> / <span class="menu-path">DE: Nur auf lokalen Zugriff beschränken</span> (Ubiquiti SSO/Cloud accounts do not work for local API sessions).</li>
              <li>Set a username (e.g. <code>chime-studio</code>) and strong password.</li>
              <li>Grant <strong>UniFi Protect</strong> permission <span class="menu-path">EN: Full Management (Admin)</span> / <span class="menu-path">DE: Vollständige Verwaltung</span> and save.</li>
            </ol>
          </div>

          <div class="guide-box">
            <strong>B) Create an Official Protect Integration API Key (for Smart Chimes)</strong>
            <ol class="guide-steps">
              <li>Open <strong>UniFi Protect</strong> on your local console.</li>
              <li>Go to <span class="menu-path">EN: Settings (⚙️) → Control Plane → Integrations</span> / <span class="menu-path">DE: Einstellungen (⚙️) → Control Plane → Integrationen</span>.</li>
              <li>Under <span class="menu-path">EN: API Keys</span> / <span class="menu-path">DE: API-Schlüssel</span>, enter a name (e.g. <code>Chime Studio</code>) and click <span class="menu-path">EN: Create API Key</span>.</li>
              <li><strong>Copy the key immediately</strong> – UniFi only shows it once.</li>
            </ol>
          </div>
        </div>

        <div class="card stack">
          <h3>2️⃣ Configure UniFi Chime Studio</h3>
          <ol class="guide-steps">
            <li>Open the <strong>⚙️ Settings &amp; Diagnostics</strong> tab.</li>
            <li>Enter your console's local URL (e.g. <code>https://192.168.1.1</code>).</li>
            <li>Leave <em>Verify SSL certificate</em> disabled if your console uses its default self-signed certificate.</li>
            <li>Enter your <strong>API Key (<code>X-API-Key</code>)</strong> and your <strong>local Protect username &amp; password</strong>.</li>
            <li>Keep <em>Auto-connect to Mosquitto Broker via Supervisor</em> enabled to connect automatically to Home Assistant's Mosquitto app.</li>
            <li>Click <strong>🔌 Save &amp; test connection</strong>.</li>
          </ol>

          <div class="guide-box">
            <strong>Automatic Dual-ID Mapping (Protect 6.x / 7.x)</strong>
            <p class="muted small">UniFi Protect stores <strong>two files</strong> per ringtone under <code>/api/files/ringtones</code>: an <code>.mp3</code> for Smart Chimes and an <code>.ogg</code> for doorbells like the <strong>G6 Entry</strong>. Chime Studio pairs both automatically and visualizes the Smart Chime's <strong>10-slot limit</strong>.</p>
          </div>
        </div>

        <div class="card stack">
          <h3>3️⃣ Sound Studio, Download &amp; Protect Upload</h3>
          <ol class="guide-steps">
            <li><strong>Import audio:</strong> Under <strong>🎚️ Sound Studio &amp; Download</strong>, upload local audio files (<code>MP3</code>, <code>WAV</code>, <code>M4A</code>, <code>OGG</code>, <code>FLAC</code>), download from a direct MP3 or YouTube URL via <code>yt-dlp</code>, or search free clips on <strong>MyInstants</strong>.</li>
            <li><strong>Trim &amp; optimize:</strong> Click <strong>✂️ Edit</strong>. Drag with mouse or finger across the waveform, add fades or EBU R128 loudness normalization, and click <strong>💾 Render &amp; Save</strong> (automatically produces a Protect-ready <strong>Mono MP3 &lt; 1 MB</strong>).</li>
            <li><strong>Send to UniFi Protect:</strong> Click <strong>☁️ To Protect</strong>. Keep an eye on the <strong>10-slot bar</strong> (4 built-in + up to 6 custom slots on Smart Chimes). You can preview Protect tones with <strong>▶</strong> / <strong>🔔</strong> and remove old custom ones with <strong>🗑</strong> under <strong>🏠 Devices &amp; Tones</strong>.</li>
            <li><strong>Manual fallback:</strong> Click <strong>⬇ MP3</strong>, upload once in UniFi Protect under <span class="menu-path">EN: Settings → System → Audio Files</span> / <span class="menu-path">DE: Einstellungen → System → Audiodateien</span>, then click <strong>↻ Sync with Protect</strong>.</li>
          </ol>
        </div>

        <div class="card stack">
          <h3>4️⃣ Presets, Schedules, Simulator &amp; HA MQTT</h3>
          <ol class="guide-steps">
            <li><strong>Default preset:</strong> Under <strong>📅 Presets &amp; Schedules</strong>, create a <em>Standard</em> preset (tip: use <strong>📥 Copy current Protect settings</strong>) and check <strong>Use as default preset</strong>.</li>
            <li><strong>Seasonal &amp; weekday rules:</strong> Use quick templates or set date ranges, overnight quiet hours, and optional <strong>weekdays (Mon–Sun)</strong>. Higher priority wins on overlaps.</li>
            <li><strong>Dry-run simulator &amp; JSON backup:</strong> Test any date/time in the <strong>🔮 Schedule Simulator</strong> and export/import your presets &amp; schedules anytime via <strong>⬇ Backup</strong> (credentials are never exported).</li>
            <li><strong>Home Assistant automations (via MQTT):</strong> Devices &amp; entities appear automatically under <span class="menu-path">EN: Settings → Devices &amp; Services → MQTT</span>.</li>
          </ol>
          <pre class="code-box">action: select.select_option
target:
  entity_id: select.unifi_chime_studio_aktives_preset
data:
  option: "Christmas"</pre>
        </div>
      </div>

      <div class="card mt-lg stack">
        <h3>5️⃣ Troubleshooting &amp; API Diagnostics</h3>
        <ul class="guide-steps">
          <li><strong>Login failed (HTTP 401/403):</strong> Verify that you use a <em>local</em> account (<span class="menu-path">Restrict to Local Access Only</span>) with Protect role <span class="menu-path">Full Management</span>.</li>
          <li><strong>Upload fails with HTTP 400:</strong> Check the <strong>10-slot bar</strong> – your Protect ringtone slots are likely full. Delete an unused custom tone under <strong>🏠 Devices &amp; Tones</strong> first.</li>
          <li><strong>Missing tones or doorbell issues:</strong> Check the <strong>📜 Activity Log</strong> under <strong>⚙️ Settings &amp; Diagnostics</strong> and run <strong>🔍 Run API diagnostics</strong> (passwords, tokens, IPs, and MACs are automatically replaced with <code>**REDACTED**</code>).</li>
          <li><strong>MQTT disconnected:</strong> Ensure the <em>Mosquitto broker</em> HA App is running, or disable Supervisor auto-connect and enter your broker details manually.</li>
        </ul>
      </div>
    `,
  },
};
