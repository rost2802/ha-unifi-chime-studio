/* UniFi Chime Studio - Ingress-safe SPA (relative URLs only) */

const state = {
  overview: null,
  settingsDirty: false,
  quickPlayBtn: null,
  quickPlayOriginalText: "",
  editor: {
    sound: null,
    audioCtx: null,
    audioBuffer: null,
    sourceNode: null,
    dragging: false,
    dragStartSec: 0,
    loadSeq: 0,
  },
  lastDiagJson: "",
};

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function fmtSize(bytes) {
  if (!bytes && bytes !== 0) return "–";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function fmtTime(iso) {
  if (!iso) return "";
  try {
    return new Date(iso).toLocaleString("de-DE", {
      day: "2-digit",
      month: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}

function toast(msg, type = "info", duration = 4200) {
  const container = $("#toast-container");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = msg;
  container.appendChild(el);
  setTimeout(() => el.remove(), duration);
}

async function withBusyButton(btn, busyText, fn) {
  if (!btn) return fn();
  if (btn.disabled) return undefined;
  const origText = btn.textContent;
  btn.disabled = true;
  if (busyText) btn.textContent = busyText;
  try {
    return await fn();
  } finally {
    btn.disabled = false;
    if (busyText) btn.textContent = origText;
  }
}

async function apiFetch(path, options = {}) {
  const resp = await fetch(path, options);
  let data = null;
  const ct = resp.headers.get("content-type") || "";
  if (ct.includes("application/json")) {
    data = await resp.json();
  } else {
    data = await resp.text();
  }
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`;
    if (data && typeof data === "object") {
      if (Array.isArray(data.detail)) {
        detail = data.detail.map((d) => d.msg || JSON.stringify(d)).join(" | ");
      } else if (data.detail) {
        detail = String(data.detail);
      }
    } else if (typeof data === "string" && data.trim()) {
      detail = data.trim();
    }
    throw new Error(detail);
  }
  return data;
}

/* ---------------- Audio Coordination ---------------- */

function stopQuickAudio() {
  const audio = $("#quick-audio-player");
  if (audio) {
    audio.pause();
    audio.currentTime = 0;
  }
  if (state.quickPlayBtn) {
    state.quickPlayBtn.textContent = state.quickPlayOriginalText;
    state.quickPlayBtn = null;
    state.quickPlayOriginalText = "";
  }
}

function toggleQuickAudio(btn, srcUrl) {
  const audio = $("#quick-audio-player");
  if (!audio) return;
  // Clicking the currently playing button stops playback
  if (state.quickPlayBtn === btn && !audio.paused) {
    stopQuickAudio();
    return;
  }
  stopEditorAudio();
  stopQuickAudio();
  state.quickPlayBtn = btn;
  state.quickPlayOriginalText = btn.textContent;
  btn.textContent = btn.classList.contains("btn-preview-url") ? "⏹" : "⏹ Stop";
  audio.src = srcUrl;
  audio.play().catch(() => {
    stopQuickAudio();
    toast("Browser konnte Vorschau nicht abspielen.", "warning");
  });
}

/* ---------------- Tabs & Modals ---------------- */

function switchTab(tabId) {
  $$(".tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabId));
  $$(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${tabId}`));
}

function openModal(id) {
  $(`#${id}`).classList.remove("hidden");
}

function closeModal(id) {
  $(`#${id}`).classList.add("hidden");
  if (id === "modal-editor") {
    state.editor.loadSeq += 1;
    state.editor.dragging = false;
    stopEditorAudio();
  }
}

function closeAllOpenModals() {
  $$(".modal:not(.hidden)").forEach((m) => closeModal(m.id));
}

/* ---------------- Load & Render Overview ---------------- */

async function loadOverview(forceSettingsRender = false) {
  try {
    state.overview = await apiFetch("api/overview");
    renderAll(forceSettingsRender);
  } catch (err) {
    toast(`Laden fehlgeschlagen: ${err.message}`, "error");
  }
}

function renderAll(forceSettingsRender = false) {
  const ov = state.overview;
  if (!ov) return;

  const cfg = ov.settings || {};
  const chimes = (ov.devices && ov.devices.chimes) || [];
  const doorbells = (ov.devices && ov.devices.doorbells) || [];
  const ringtones = ov.ringtones || [];

  // Topbar status pills
  const protectBadge = $("#badge-protect");
  if (!cfg.protect_host) {
    protectBadge.className = "status-pill warn";
    protectBadge.textContent = "Protect: Einrichtung offen";
    $("#setup-banner").classList.remove("hidden");
  } else if (chimes.length || doorbells.length) {
    protectBadge.className = "status-pill ok";
    protectBadge.textContent = `Protect: ${chimes.length} Chime · ${doorbells.length} Klingel`;
    $("#setup-banner").classList.add("hidden");
  } else {
    protectBadge.className = "status-pill neutral";
    protectBadge.textContent = "Protect: Bereit zum Sync";
    $("#setup-banner").classList.add("hidden");
  }

  const mqttBadge = $("#badge-mqtt");
  if (!ov.mqtt || !ov.mqtt.enabled) {
    mqttBadge.className = "status-pill neutral";
    mqttBadge.textContent = "MQTT: Aus";
  } else if (ov.mqtt.connected) {
    mqttBadge.className = "status-pill ok";
    mqttBadge.textContent = "MQTT: Verbunden";
    mqttBadge.title = ov.mqtt.broker || "";
  } else {
    mqttBadge.className = "status-pill warn";
    mqttBadge.textContent = "MQTT: Getrennt";
    mqttBadge.title = ov.mqtt.last_error || ov.mqtt.broker || "";
  }

  renderDevices(chimes, doorbells, ringtones, ov);
  renderSounds(ov.sounds || []);
  renderPresetsAndSchedules(ov);
  if (forceSettingsRender || !state.settingsDirty) {
    renderSettingsForm(cfg);
  }
  renderLogs(ov.logs || []);
}

function ringtoneMatchesId(rt, targetId) {
  if (!targetId) return false;
  if (rt.id === targetId || rt.chime_ringtone_id === targetId || rt.doorbell_ringtone_id === targetId) return true;
  return Array.isArray(rt.all_ids) && rt.all_ids.includes(targetId);
}

function ringtoneOptionsHtml(ringtones, selectedId, target = "chime") {
  if (!ringtones.length) {
    return `<option value="${esc(selectedId || "")}">${esc(selectedId || "Keine Protect-Töne geladen")}</option>`;
  }
  const hasSelected = ringtones.some((r) => ringtoneMatchesId(r, selectedId));
  let html = "";
  if (selectedId && !hasSelected) {
    html += `<option value="${esc(selectedId)}" selected>Aktuell (${esc(selectedId.slice(0, 10))}…)</option>`;
  }
  for (const rt of ringtones) {
    const val = target === "doorbell" ? (rt.doorbell_ringtone_id || rt.id) : (rt.chime_ringtone_id || rt.id);
    const label = `${rt.name}${rt.is_default ? " (Standard)" : ""}`;
    const isSel = ringtoneMatchesId(rt, selectedId);
    html += `<option value="${esc(val)}" ${isSel ? "selected" : ""}>${esc(label)}</option>`;
  }
  return html;
}

function renderDevices(chimes, doorbells, ringtones, ov) {
  // Active preset pill + direct "Zurück zu Zeitplan" button when manual override is active
  const activePreset = (ov.presets || []).find((p) => p.id === ov.active_preset_id);
  const activeSchedule = (ov.schedules || []).find((s) => s.id === ov.active_schedule_id);
  const modeSuffix = ov.manual_override
    ? " (Manuell aktiv)"
    : activeSchedule
      ? ` (${activeSchedule.name})`
      : "";
  const resumeBtn = ov.manual_override
    ? `<button type="button" class="btn btn-secondary btn-sm btn-resume-schedule" title="Manuelle Überschreibung beenden und aktiven Zeitplan bzw. Standard anwenden">↺ Zurück zu Zeitplan</button>`
    : "";
  $("#active-preset-summary").innerHTML = activePreset
    ? `<span class="status-pill ${ov.manual_override ? "warn" : "ok"}">${esc(activePreset.icon || "🎵")} Aktiv: ${esc(activePreset.name)}${esc(modeSuffix)}</span>${resumeBtn}`
    : `<span class="status-pill neutral">Kein aktives Preset</span>${resumeBtn}`;

  // Chimes
  const chimesGrid = $("#chimes-grid");
  if (!chimes.length) {
    chimesGrid.innerHTML = `<div class="empty-state">Noch keine Smart Chimes erkannt. Klicke oben auf <strong>Mit Protect synchronisieren</strong>.</div>`;
  } else {
    chimesGrid.innerHTML = chimes
      .map((ch) => {
        const rs = (ch.ring_settings && ch.ring_settings[0]) || {};
        const curTone = rs.ringtoneId || "";
        const curVol = rs.volume ?? ch.volume ?? 80;
        const curRep = rs.repeatTimes ?? ch.repeat_times ?? 1;
        const camId = rs.cameraId || (ch.camera_ids && ch.camera_ids[0]) || "";
        return `
          <div class="card" data-chime-card="${esc(ch.id)}">
            <div class="device-card-head">
              <div>
                <h4>${esc(ch.name)}</h4>
                <div class="device-meta">${esc(ch.model)}${ch.firmware ? ` · FW ${esc(ch.firmware)}` : ""}</div>
              </div>
              <span class="status-pill ${ch.state === "CONNECTED" ? "ok" : "warn"}">${esc(ch.state)}</span>
            </div>
            <div class="stack">
              <label class="field">
                <span>Klingelton in UniFi Protect</span>
                <select class="chime-tone-select">${ringtoneOptionsHtml(ringtones, curTone)}</select>
              </label>
              <div class="row-2">
                <label class="field">
                  <span>Lautstärke: <strong class="chime-vol-val">${curVol}%</strong></span>
                  <input type="range" class="chime-vol-range" min="0" max="100" value="${curVol}" />
                </label>
                <label class="field">
                  <span>Wiederholungen</span>
                  <input type="number" class="chime-repeat-input" min="1" max="10" value="${curRep}" />
                </label>
              </div>
              <div class="btn-row">
                <button class="btn btn-primary btn-sm btn-apply-chime" data-chime-id="${esc(ch.id)}" data-camera-id="${esc(camId)}">✓ Ton übernehmen</button>
                <button class="btn btn-secondary btn-sm btn-test-chime" data-chime-id="${esc(ch.id)}">🔔 Testen</button>
              </div>
            </div>
          </div>
        `;
      })
      .join("");
  }

  // Doorbells (G6 Entry etc.)
  const dbGrid = $("#doorbells-grid");
  if (!doorbells.length) {
    dbGrid.innerHTML = `<div class="empty-state">Noch keine UniFi Türklingel (z. B. G6 Entry) synchronisiert.</div>`;
  } else {
    dbGrid.innerHTML = doorbells
      .map((db) => {
        const tc = db.tone_control || {};
        const vol = db.ring_volume ?? 50;
        const detectedHint = tc.supported
          ? `<span class="tag">Feld: ${esc(tc.field_path)}</span>`
          : `<span class="tag warn">Ton-Feld via Diagnose prüfbar</span>`;
        return `
          <div class="card" data-doorbell-card="${esc(db.id)}">
            <div class="device-card-head">
              <div>
                <h4>${esc(db.name)} ${detectedHint}</h4>
                <div class="device-meta">${esc(db.model)}${db.firmware ? ` · FW ${esc(db.firmware)}` : ""}</div>
              </div>
              <span class="status-pill ${db.state === "CONNECTED" ? "ok" : "warn"}">${esc(db.state)}</span>
            </div>
            <div class="stack">
              <label class="field">
                <span>Türklingelton (Browser) / Besucherton (iOS-App)</span>
                <select class="db-tone-select">
                  <option value="">— Ton unverändert lassen —</option>
                  ${ringtoneOptionsHtml(ringtones, tc.current_ringtone_id || "", "doorbell")}
                </select>
              </label>
              <div class="row-2">
                <label class="field">
                  <span>Klingel-Lautstärke außen: <strong class="db-vol-val">${vol}%</strong></span>
                  <input type="range" class="db-vol-range" min="0" max="100" value="${vol}" />
                </label>
                <label class="field">
                  <span>Wiederholungen</span>
                  <input type="number" class="db-repeat-input" min="1" max="10" value="${db.repeat_times ?? 1}" />
                </label>
              </div>
              <div class="btn-row">
                <button class="btn btn-primary btn-sm btn-apply-doorbell" data-camera-id="${esc(db.id)}">✓ Direkt in Protect setzen</button>
              </div>
            </div>
          </div>
        `;
      })
      .join("");
  }

  // Protect Ringtones chips
  $("#protect-ringtones-count").textContent = String(ringtones.length);
  const rtList = $("#protect-ringtones-list");
  if (!ringtones.length) {
    rtList.innerHTML = `<span class="muted small">Noch keine Töne aus UniFi Protect geladen.</span>`;
  } else {
    rtList.innerHTML = ringtones
      .map((rt) => {
        const badges = [];
        if (rt.chime_ringtone_id) badges.push("Chime");
        if (rt.doorbell_ringtone_id) badges.push("Türklingel");
        const scope = badges.length ? badges.join(" + ") : rt.id.slice(0, 8);
        return `
        <span class="chip" title="Chime-ID: ${esc(rt.chime_ringtone_id || "-")} | Klingel-ID: ${esc(rt.doorbell_ringtone_id || "-")}">
          ${rt.is_default ? "🔔" : "🎵"} <strong>${esc(rt.name)}</strong>
          <span class="muted small">${esc(scope)}</span>
        </span>
      `;
      })
      .join("");
  }
}

/* ---------------- Sound Library & Studio ---------------- */

function renderSounds(sounds) {
  $("#local-sounds-count").textContent = String(sounds.length);
  const list = $("#local-sounds-list");
  if (!sounds.length) {
    list.innerHTML = `<div class="empty-state">Noch keine Sounds in deiner Bibliothek. Lade oben eine Datei hoch, lade per URL herunter oder suche über MyInstants.</div>`;
    return;
  }

  list.innerHTML = sounds
    .map((s) => {
      const sizeBadge = s.protect_ready
        ? `<span class="tag">Protect-MP3 (${fmtSize(s.size_bytes)})</span>`
        : `<span class="tag warn">&gt; 1 MB (${fmtSize(s.size_bytes)}) – bitte kürzen</span>`;
      const syncedBadge = s.protect_ringtone_id
        ? `<span class="tag info">In Protect hochgeladen</span>`
        : "";
      return `
        <div class="sound-row">
          <div class="sound-info">
            <strong>${esc(s.name)} ${sizeBadge} ${syncedBadge}</strong>
            <span>Dauer: ${Number(s.duration || 0).toFixed(1)}s · Bitrate: ${esc(s.bitrate || "128k")} · Quelle: ${esc(s.source || "upload")}</span>
          </div>
          <div class="btn-row">
            <button class="btn btn-secondary btn-sm btn-play-sound" data-sound-id="${esc(s.id)}">▶ Vorhören</button>
            <button class="btn btn-secondary btn-sm btn-edit-sound" data-sound-id="${esc(s.id)}">✂️ Bearbeiten</button>
            <a class="btn btn-secondary btn-sm" href="api/sounds/${esc(s.id)}/download" download>⬇ MP3</a>
            <button class="btn btn-success btn-sm btn-push-sound" data-sound-id="${esc(s.id)}">☁️ Zu Protect</button>
            <button class="btn btn-danger btn-sm btn-del-sound" data-sound-id="${esc(s.id)}">🗑</button>
          </div>
        </div>
      `;
    })
    .join("");
}

/* ---------------- Waveform Editor (Retina + Pointer/Touch) ---------------- */

function prepareWaveformCanvas() {
  const canvas = $("#waveform-canvas");
  const rect = canvas.getBoundingClientRect();
  const cssW = Math.max(240, Math.round(rect.width || 900));
  const cssH = Math.max(120, Math.round(rect.height || 150));
  const dpr = Math.min(window.devicePixelRatio || 1, 3);
  if (canvas.width !== Math.round(cssW * dpr) || canvas.height !== Math.round(cssH * dpr)) {
    canvas.width = Math.round(cssW * dpr);
    canvas.height = Math.round(cssH * dpr);
  }
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return { canvas, ctx, w: cssW, h: cssH };
}

async function openWaveformEditor(soundId) {
  const sound = (state.overview.sounds || []).find((s) => s.id === soundId);
  if (!sound) return;
  const seq = ++state.editor.loadSeq;
  state.editor.sound = sound;
  state.editor.audioBuffer = null;
  stopQuickAudio();
  stopEditorAudio();

  $("#ed-name").value = sound.name || "";
  $("#ed-start").value = sound.trim_start ?? 0;
  $("#ed-end").value = sound.trim_end ?? sound.duration ?? 5;
  $("#ed-fade-in").value = sound.fade_in ?? 0;
  $("#ed-fade-out").value = sound.fade_out ?? 0.2;
  $("#ed-volume").value = sound.volume_db ?? 0;
  $("#ed-vol-label").textContent = `${Number(sound.volume_db ?? 0).toFixed(1)} dB`;
  $("#ed-normalize").checked = Boolean(sound.normalize);
  $("#btn-ed-download").href = `api/sounds/${sound.id}/download`;
  updateEditorMetaBar(sound);
  openModal("modal-editor");

  const { ctx, w, h } = prepareWaveformCanvas();
  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = "#94a3b8";
  ctx.font = "14px sans-serif";
  ctx.fillText("Lade Wellenform…", 20, h / 2);

  try {
    const resp = await fetch(`api/sounds/${sound.id}/stream?raw=true`);
    if (!resp.ok) {
      throw new Error(`Audio-Stream fehlgeschlagen (HTTP ${resp.status})`);
    }
    const buf = await resp.arrayBuffer();
    if (seq !== state.editor.loadSeq) return;
    if (!state.editor.audioCtx) {
      state.editor.audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    }
    const decoded = await state.editor.audioCtx.decodeAudioData(buf);
    if (seq !== state.editor.loadSeq) return;
    state.editor.audioBuffer = decoded;
    const total = decoded.duration;
    $("#ed-start").max = total.toFixed(2);
    $("#ed-end").max = total.toFixed(2);
    if (Number($("#ed-end").value) > total || Number($("#ed-end").value) <= 0) {
      $("#ed-end").value = Math.min(total, 30).toFixed(2);
    }
    drawWaveform();
  } catch (err) {
    if (seq !== state.editor.loadSeq) return;
    const { ctx: errCtx, w: ew, h: eh } = prepareWaveformCanvas();
    errCtx.clearRect(0, 0, ew, eh);
    errCtx.fillStyle = "#fca5a5";
    errCtx.font = "13px sans-serif";
    errCtx.fillText(`Wellenform konnte nicht geladen werden: ${err.message}`, 16, eh / 2);
  }
}

function updateEditorMetaBar(sound) {
  const ok = sound.protect_ready;
  $("#ed-meta-bar").innerHTML = `
    <span>Original: <strong>${Number(sound.raw_duration || sound.duration || 0).toFixed(2)}s</strong></span>
    <span>Gerenderter Clip: <strong>${Number(sound.duration || 0).toFixed(2)}s</strong> (${fmtSize(sound.size_bytes)}, ${esc(sound.bitrate || "128k")})</span>
    <span class="${ok ? "tag" : "tag warn"}">${ok ? "✓ Protect-kompatibel (< 1 MB)" : "⚠ Zu groß für Protect"}</span>
  `;
}

function drawWaveform() {
  const buf = state.editor.audioBuffer;
  if (!buf) return;

  const { ctx, w, h } = prepareWaveformCanvas();
  ctx.clearRect(0, 0, w, h);

  const data = buf.getChannelData(0);
  const step = Math.max(1, Math.floor(data.length / w));
  const amp = h / 2;

  const total = buf.duration || 1;
  const startSec = Math.max(0, Number($("#ed-start").value) || 0);
  const endSec = Math.min(total, Number($("#ed-end").value) || total);
  const sx = (startSec / total) * w;
  const ex = (endSec / total) * w;

  // Highlight selected trim region
  ctx.fillStyle = "rgba(14, 165, 233, 0.16)";
  ctx.fillRect(sx, 0, Math.max(2, ex - sx), h);

  // Waveform bars
  for (let i = 0; i < w; i += 2) {
    let min = 1.0;
    let max = -1.0;
    const base = i * step;
    for (let j = 0; j < step && base + j < data.length; j++) {
      const datum = data[base + j];
      if (datum < min) min = datum;
      if (datum > max) max = datum;
    }
    const inSel = i >= sx && i <= ex;
    ctx.fillStyle = inSel ? "#38bdf8" : "#475569";
    const yTop = (1 + min) * amp;
    const barH = Math.max(2, (max - min) * amp);
    ctx.fillRect(i, yTop, 1.6, barH);
  }

  // Selection handles
  ctx.strokeStyle = "#10b981";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(sx, 0);
  ctx.lineTo(sx, h);
  ctx.stroke();

  ctx.strokeStyle = "#f59e0b";
  ctx.beginPath();
  ctx.moveTo(ex, 0);
  ctx.lineTo(ex, h);
  ctx.stroke();
}

function stopEditorAudio() {
  if (state.editor.sourceNode) {
    try {
      state.editor.sourceNode.onended = null;
      state.editor.sourceNode.stop();
    } catch {}
    state.editor.sourceNode = null;
  }
}

function previewEditorSelection() {
  stopQuickAudio();
  stopEditorAudio();
  const buf = state.editor.audioBuffer;
  const ac = state.editor.audioCtx;
  if (!buf || !ac) return;
  if (ac.state === "suspended") ac.resume();

  const start = Math.max(0, Number($("#ed-start").value) || 0);
  const end = Math.min(buf.duration, Number($("#ed-end").value) || buf.duration);
  const dur = Math.max(0.1, end - start);
  const fadeIn = Math.min(Number($("#ed-fade-in").value) || 0, dur / 2);
  const fadeOut = Math.min(Number($("#ed-fade-out").value) || 0, dur / 2);
  const db = Number($("#ed-volume").value) || 0;
  const gainLinear = Math.pow(10, db / 20);

  const src = ac.createBufferSource();
  src.buffer = buf;
  const gain = ac.createGain();
  const now = ac.currentTime;

  if (fadeIn > 0) {
    gain.gain.setValueAtTime(0.001, now);
    gain.gain.linearRampToValueAtTime(gainLinear, now + fadeIn);
  } else {
    gain.gain.setValueAtTime(gainLinear, now);
  }
  if (fadeOut > 0) {
    gain.gain.setValueAtTime(gainLinear, now + Math.max(0, dur - fadeOut));
    gain.gain.linearRampToValueAtTime(0.001, now + dur);
  }

  src.connect(gain);
  gain.connect(ac.destination);
  src.onended = () => {
    if (state.editor.sourceNode === src) {
      state.editor.sourceNode = null;
    }
  };
  src.start(now, start, dur);
  state.editor.sourceNode = src;
}

/* ---------------- Presets & Schedules ---------------- */

function renderPresetsAndSchedules(ov) {
  const presets = ov.presets || [];
  const schedules = ov.schedules || [];
  const pList = $("#presets-list");

  if (!presets.length) {
    pList.innerHTML = `<div class="empty-state">Noch keine Presets angelegt. Erstelle z. B. „Standard“ und „Weihnachten“.</div>`;
  } else {
    pList.innerHTML = presets
      .map((p) => {
        const isActive = ov.active_preset_id === p.id;
        return `
          <div class="list-item ${isActive ? "active-item" : ""}">
            <div>
              <strong>${esc(p.icon || "🎵")} ${esc(p.name)}</strong>
              ${p.is_default ? `<span class="tag info">Standard</span>` : ""}
              ${isActive ? `<span class="tag">Aktiv</span>` : ""}
              <div class="muted small">${esc(p.description || "")} · ${(p.chimes || []).length} Chime(s), ${(p.doorbells || []).length} Klingel(n)</div>
            </div>
            <div class="btn-row">
              <button class="btn btn-primary btn-sm btn-apply-preset" data-preset-id="${esc(p.id)}">▶ Aktivieren</button>
              <button class="btn btn-secondary btn-sm btn-edit-preset" data-preset-id="${esc(p.id)}">✎</button>
              <button class="btn btn-danger btn-sm btn-del-preset" data-preset-id="${esc(p.id)}">🗑</button>
            </div>
          </div>
        `;
      })
      .join("");
  }

  const sList = $("#schedules-list");
  if (!schedules.length) {
    sList.innerHTML = `<div class="empty-state">Noch keine Zeitpläne angelegt. Nutze oben eine Schnellvorlage (z. B. Weihnachten) oder „+ Neuer Zeitplan“.</div>`;
  } else {
    sList.innerHTML = schedules
      .map((sc) => {
        const target = presets.find((p) => p.id === sc.preset_id);
        const isActive = ov.active_schedule_id === sc.id;
        const datePart = sc.start_date && sc.end_date ? `${sc.start_date} – ${sc.end_date}` : "Jedes Datum";
        const timePart = sc.start_time && sc.end_time ? ` · ${sc.start_time}–${sc.end_time}` : "";
        return `
          <div class="list-item ${isActive ? "active-item" : ""}">
            <div>
              <strong>${esc(sc.name)}</strong>
              ${isActive ? `<span class="tag">Läuft gerade</span>` : ""}
              ${!sc.enabled ? `<span class="tag warn">Pausiert</span>` : ""}
              <div class="muted small">→ ${esc(target ? `${target.icon || ""} ${target.name}` : "Unbekanntes Preset")} · ${esc(datePart)}${esc(timePart)} · Prio ${sc.priority}</div>
            </div>
            <div class="btn-row">
              <button class="btn btn-secondary btn-sm btn-edit-schedule" data-schedule-id="${esc(sc.id)}">✎</button>
              <button class="btn btn-danger btn-sm btn-del-schedule" data-schedule-id="${esc(sc.id)}">🗑</button>
            </div>
          </div>
        `;
      })
      .join("");
  }
}

function openPresetModal(preset = null) {
  const ov = state.overview || {};
  const chimes = (ov.devices && ov.devices.chimes) || [];
  const doorbells = (ov.devices && ov.devices.doorbells) || [];
  const ringtones = ov.ringtones || [];

  $("#preset-modal-title").textContent = preset ? "Preset bearbeiten" : "Neues Preset";
  $("#pr-id").value = preset ? preset.id : "";
  $("#pr-name").value = preset ? preset.name : "";
  $("#pr-icon").value = preset ? preset.icon || "🎵" : "🎄";
  $("#pr-desc").value = preset ? preset.description || "" : "";
  $("#pr-default").checked = Boolean(preset && preset.is_default);

  const builder = $("#pr-devices-builder");
  let html = "";

  if (!chimes.length && !doorbells.length) {
    html = `<div class="empty-state">Synchronisiere zuerst deine Geräte mit UniFi Protect, um Töne pro Gerät zuzuweisen.</div>`;
  } else {
    for (const ch of chimes) {
      const existing = ((preset && preset.chimes) || []).find((x) => x.chime_id === ch.id) || {};
      const rs = (ch.ring_settings && ch.ring_settings[0]) || {};
      const camId = existing.camera_id || rs.cameraId || (ch.camera_ids && ch.camera_ids[0]) || "";
      html += `
        <div class="card" data-pr-chime="${esc(ch.id)}" data-pr-camera="${esc(camId)}">
          <strong>🔊 Chime: ${esc(ch.name)}</strong>
          <div class="stack mt-sm">
            <label class="field">
              <span>Klingelton</span>
              <select class="pr-chime-tone">
                <option value="">— Nicht ändern —</option>
                ${ringtoneOptionsHtml(ringtones, existing.ringtone_id || "")}
              </select>
            </label>
            <div class="row-2">
              <label class="field">
                <span>Lautstärke (0–100)</span>
                <input type="number" class="pr-chime-vol" min="0" max="100" value="${existing.volume ?? rs.volume ?? 80}" />
              </label>
              <label class="field">
                <span>Wiederholungen</span>
                <input type="number" class="pr-chime-rep" min="1" max="10" value="${existing.repeat_times ?? rs.repeatTimes ?? 1}" />
              </label>
            </div>
          </div>
        </div>
      `;
    }
    for (const db of doorbells) {
      const existing = ((preset && preset.doorbells) || []).find((x) => x.camera_id === db.id) || {};
      html += `
        <div class="card" data-pr-doorbell="${esc(db.id)}">
          <strong>🚪 Türklingel: ${esc(db.name)}</strong>
          <div class="stack mt-sm">
            <label class="field">
              <span>Türklingelton (Browser) / Besucherton (iOS-App) – optional</span>
              <select class="pr-db-tone">
                <option value="">— Nicht ändern —</option>
                ${ringtoneOptionsHtml(ringtones, existing.ringtone_id || "", "doorbell")}
              </select>
            </label>
            <div class="row-2">
              <label class="field">
                <span>Lautstärke außen (0–100, leer = unverändert)</span>
                <input type="number" class="pr-db-vol" min="0" max="100" value="${existing.ring_volume ?? ""}" placeholder="z. B. 30" />
              </label>
              <label class="field">
                <span>Wiederholungen (leer = unverändert)</span>
                <input type="number" class="pr-db-rep" min="1" max="10" value="${existing.repeat_times ?? ""}" placeholder="z. B. 1" />
              </label>
            </div>
          </div>
        </div>
      `;
    }
  }
  builder.innerHTML = html;
  openModal("modal-preset");
}

function openScheduleModal(schedule = null, quickTemplate = null) {
  const presets = (state.overview && state.overview.presets) || [];
  if (!presets.length) {
    toast("Bitte lege zuerst mindestens ein Preset an (links).", "warning");
    return;
  }

  $("#schedule-modal-title").textContent = schedule ? "Zeitplan bearbeiten" : "Neuer Zeitplan";
  $("#sc-preset").innerHTML = presets
    .map((p) => `<option value="${esc(p.id)}">${esc(p.icon || "🎵")} ${esc(p.name)}</option>`)
    .join("");

  const templates = {
    christmas: { name: "Weihnachten", recurring: true, start_date: "12-01", end_date: "12-26", start_time: "", end_time: "", priority: 20 },
    halloween: { name: "Halloween", recurring: true, start_date: "10-31", end_date: "10-31", start_time: "", end_time: "", priority: 25 },
    newyear: { name: "Silvester", recurring: true, start_date: "12-31", end_date: "01-01", start_time: "", end_time: "", priority: 25 },
    quiet: { name: "Nachtruhe", recurring: true, start_date: "", end_date: "", start_time: "22:00", end_time: "07:00", priority: 50 },
  };
  const src = schedule || (quickTemplate ? templates[quickTemplate] : null) || {};

  $("#sc-id").value = schedule ? schedule.id : "";
  $("#sc-name").value = src.name || "";
  if (schedule && schedule.preset_id) $("#sc-preset").value = schedule.preset_id;
  $("#sc-recurring").checked = src.recurring !== false;
  $("#sc-start-date").value = src.start_date || "";
  $("#sc-end-date").value = src.end_date || "";
  $("#sc-start-time").value = src.start_time || "";
  $("#sc-end-time").value = src.end_time || "";
  $("#sc-priority").value = src.priority ?? 20;
  $("#sc-enabled").checked = src.enabled !== false;

  openModal("modal-schedule");
}

/* ---------------- Settings & Logs ---------------- */

function renderSettingsForm(cfg) {
  $("#cfg-protect-host").value = cfg.protect_host || "";
  $("#cfg-verify-ssl").checked = Boolean(cfg.verify_ssl);
  $("#cfg-username").value = cfg.username || "";
  $("#cfg-api-key").value = "";
  $("#cfg-password").value = "";
  $("#cfg-doorbell-path").value = cfg.custom_doorbell_tone_path || "";
  $("#cfg-upload-endpoint").value = cfg.custom_upload_endpoint || "";

  $("#hint-api-key").textContent = cfg.has_api_key ? "Gespeichert" : "Fehlt";
  $("#hint-api-key").className = cfg.has_api_key ? "tag" : "tag warn";
  $("#hint-password").textContent = cfg.has_password ? "Gespeichert" : "Optional";
  $("#hint-password").className = cfg.has_password ? "tag" : "tag info";

  $("#cfg-scheduler-enabled").checked = cfg.scheduler_enabled !== false;
  $("#cfg-timezone").value = cfg.timezone || "Europe/Berlin";
  $("#cfg-mqtt-enabled").checked = cfg.mqtt_enabled !== false;
  $("#cfg-mqtt-auto").checked = cfg.mqtt_auto_supervisor !== false;
  $("#cfg-mqtt-host").value = cfg.mqtt_host || "";
  $("#cfg-mqtt-port").value = cfg.mqtt_port || 1883;
  $("#cfg-mqtt-user").value = cfg.mqtt_username || "";
  $("#cfg-mqtt-pass").value = "";
  $("#hint-mqtt-pw").textContent = cfg.has_mqtt_password ? "Gespeichert" : "";
  $("#mqtt-manual-fields").classList.toggle("hidden", $("#cfg-mqtt-auto").checked);
  state.settingsDirty = false;
}

function renderLogs(logs) {
  const el = $("#logs-list");
  if (!logs.length) {
    el.innerHTML = `<div class="empty-state">Noch keine Einträge.</div>`;
    return;
  }
  el.innerHTML = logs
    .map(
      (l) => `
      <div class="log-row ${esc(l.level || "info")}">
        <strong>${fmtTime(l.timestamp)}</strong> – ${esc(l.message)}
        ${l.details ? `<div class="muted small">${esc(l.details)}</div>` : ""}
      </div>
    `
    )
    .join("");
}

/* ---------------- Actions & Event Wiring ---------------- */

async function saveSettings(andSync = false) {
  const body = {
    protect_host: $("#cfg-protect-host").value.trim(),
    verify_ssl: $("#cfg-verify-ssl").checked,
    username: $("#cfg-username").value.trim(),
    custom_doorbell_tone_path: $("#cfg-doorbell-path").value.trim(),
    custom_upload_endpoint: $("#cfg-upload-endpoint").value.trim(),
    scheduler_enabled: $("#cfg-scheduler-enabled").checked,
    timezone: $("#cfg-timezone").value.trim() || "Europe/Berlin",
    mqtt_enabled: $("#cfg-mqtt-enabled").checked,
    mqtt_auto_supervisor: $("#cfg-mqtt-auto").checked,
    mqtt_host: $("#cfg-mqtt-host").value.trim(),
    mqtt_port: Number($("#cfg-mqtt-port").value) || 1883,
    mqtt_username: $("#cfg-mqtt-user").value.trim(),
  };
  if ($("#cfg-api-key").value.trim()) body.api_key = $("#cfg-api-key").value.trim();
  if ($("#cfg-password").value) body.password = $("#cfg-password").value;
  if ($("#cfg-mqtt-pass").value) body.mqtt_password = $("#cfg-mqtt-pass").value;

  await apiFetch("api/settings", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  state.settingsDirty = false;
  toast("Einstellungen gespeichert.", "success");

  if (andSync) {
    await triggerProtectSync();
  } else {
    await loadOverview(true);
  }
}

async function triggerProtectSync() {
  const btn = $("#btn-sync");
  await withBusyButton(btn, "↻ Synchronisiere…", async () => {
    try {
      const res = await apiFetch("api/protect/sync", { method: "POST" });
      if (res.errors && res.errors.length) {
        toast(`Sync mit Hinweisen: ${res.errors.join(" | ")}`, "warning", 6500);
      } else {
        toast(
          `Verbunden! ${(res.chimes || []).length} Chime(s), ${(res.doorbells || []).length} Klingel(n), ${(res.ringtones || []).length} Töne geladen.`,
          "success"
        );
      }
      await loadOverview();
    } catch (err) {
      toast(`Sync fehlgeschlagen: ${err.message}`, "error", 6000);
    }
  });
}

async function pushSoundToProtect(soundId, triggerBtn = null) {
  await withBusyButton(triggerBtn, "☁️ Lade hoch…", async () => {
    toast("Lade MP3 zu UniFi Protect hoch…", "info", 2500);
    try {
      const res = await apiFetch(`api/sounds/${soundId}/push-protect`, { method: "POST" });
      if (res.success) {
        toast(`MP3 direkt nach UniFi Protect hochgeladen (${res.endpoint})!`, "success", 5000);
        await loadOverview();
      } else {
        toast(res.message || "Direkt-Upload nicht akzeptiert – bitte MP3-Export nutzen.", "warning", 8000);
      }
    } catch (err) {
      toast(`Upload fehlgeschlagen: ${err.message}`, "error", 6000);
    }
  });
}

async function evaluateSchedulesNow(triggerBtn = null) {
  await withBusyButton(triggerBtn, "Prüfe…", async () => {
    try {
      const res = await apiFetch("api/schedules/evaluate?force=true", { method: "POST" });
      if (res.skipped) toast(`Übersprungen (${res.reason})`, "info");
      else toast("Zeitpläne geprüft & passendes Preset angewendet!", "success");
      await loadOverview();
    } catch (err) {
      toast(err.message, "error");
    }
  });
}

document.addEventListener("DOMContentLoaded", () => {
  // Quick audio ended cleanup
  const quickAudio = $("#quick-audio-player");
  if (quickAudio) {
    quickAudio.addEventListener("ended", stopQuickAudio);
    quickAudio.addEventListener("error", stopQuickAudio);
  }

  // Tab navigation & modal close controls
  $$(".tab").forEach((btn) => btn.addEventListener("click", () => switchTab(btn.dataset.tab)));
  $$("[data-goto-tab]").forEach((btn) => btn.addEventListener("click", () => switchTab(btn.dataset.gotoTab)));
  $$("[data-close-modal]").forEach((btn) => btn.addEventListener("click", () => closeModal(btn.dataset.closeModal)));

  // Close modal on backdrop click or Escape key
  $$(".modal").forEach((modal) => {
    modal.addEventListener("click", (e) => {
      if (e.target === modal) closeModal(modal.id);
    });
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeAllOpenModals();
  });

  // Redraw waveform cleanly on window/orientation resize
  window.addEventListener("resize", () => {
    if (!$("#modal-editor").classList.contains("hidden") && state.editor.audioBuffer) {
      drawWaveform();
    }
  });

  $("#btn-sync").addEventListener("click", triggerProtectSync);
  $("#cfg-mqtt-auto").addEventListener("change", () => {
    $("#mqtt-manual-fields").classList.toggle("hidden", $("#cfg-mqtt-auto").checked);
  });

  // Track unsaved edits in Settings form
  $("#form-settings").addEventListener("input", () => {
    state.settingsDirty = true;
  });
  $("#form-settings").addEventListener("change", () => {
    state.settingsDirty = true;
  });

  // Settings form
  $("#form-settings").addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = e.target.querySelector("button[type=submit]");
    await withBusyButton(btn, "Speichere…", async () => {
      try {
        await saveSettings(false);
      } catch (err) {
        toast(err.message, "error");
      }
    });
  });
  $("#btn-test-sync").addEventListener("click", async () => {
    await withBusyButton($("#btn-test-sync"), "Verbinde…", async () => {
      try {
        await saveSettings(true);
      } catch (err) {
        toast(err.message, "error");
      }
    });
  });

  // Diagnostics
  $("#btn-run-diag").addEventListener("click", async () => {
    await withBusyButton($("#btn-run-diag"), "Prüfe…", async () => {
      const out = $("#diag-output");
      out.textContent = "Führe bereinigte Protect API-Diagnose aus…";
      try {
        const diag = await apiFetch("api/protect/diagnostics");
        state.lastDiagJson = JSON.stringify(diag, null, 2);
        out.textContent = state.lastDiagJson;
        $("#btn-copy-diag").classList.remove("hidden");
        toast("API-Diagnose abgeschlossen.", "success");
      } catch (err) {
        out.textContent = `Fehler: ${err.message}`;
        toast(err.message, "error");
      }
    });
  });
  $("#btn-copy-diag").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(state.lastDiagJson);
      toast("Diagnose in Zwischenablage kopiert.", "success");
    } catch {
      toast("Kopieren fehlgeschlagen – bitte Text manuell markieren.", "warning");
    }
  });

  // Upload dropzone
  const dropzone = $("#upload-dropzone");
  const fileInput = $("#upload-file");
  fileInput.addEventListener("change", () => {
    const f = fileInput.files && fileInput.files[0];
    $("#upload-file-label").textContent = f ? `Ausgewählt: ${f.name} (${fmtSize(f.size)})` : "Audiodatei hier ablegen oder klicken";
  });
  dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropzone.classList.add("dragover");
  });
  dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("dragover");
    if (e.dataTransfer.files && e.dataTransfer.files.length) {
      fileInput.files = e.dataTransfer.files;
      fileInput.dispatchEvent(new Event("change"));
    }
  });

  $("#form-upload").addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = fileInput.files && fileInput.files[0];
    if (!f) return toast("Bitte zuerst eine Audiodatei wählen.", "warning");
    const fd = new FormData();
    fd.append("file", f);
    if ($("#upload-title").value.trim()) fd.append("title", $("#upload-title").value.trim());
    const btn = e.target.querySelector("button[type=submit]");
    await withBusyButton(btn, "Konvertiere…", async () => {
      try {
        const created = await apiFetch("api/sounds/upload", { method: "POST", body: fd });
        toast(`'${created.name}' importiert!`, "success");
        e.target.reset();
        $("#upload-file-label").textContent = "Audiodatei hier ablegen oder klicken";
        await loadOverview();
        openWaveformEditor(created.id);
      } catch (err) {
        toast(err.message, "error", 6000);
      }
    });
  });

  // URL / yt-dlp download
  $("#form-url-download").addEventListener("submit", async (e) => {
    e.preventDefault();
    const url = $("#url-input").value.trim();
    const title = $("#url-title").value.trim() || null;
    const btn = e.target.querySelector("button[type=submit]");
    await withBusyButton(btn, "Lade herunter…", async () => {
      try {
        const created = await apiFetch("api/sounds/download-url", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ url, title }),
        });
        toast(`'${created.name}' heruntergeladen & konvertiert!`, "success");
        e.target.reset();
        await loadOverview();
        openWaveformEditor(created.id);
      } catch (err) {
        toast(err.message, "error", 7000);
      }
    });
  });

  // MyInstants search
  $("#form-myinstants").addEventListener("submit", async (e) => {
    e.preventDefault();
    const q = $("#myinstants-query").value.trim();
    const grid = $("#myinstants-results");
    const btn = e.target.querySelector("button[type=submit]");
    await withBusyButton(btn, "Suche…", async () => {
      grid.innerHTML = `<div class="empty-state">Suche auf MyInstants…</div>`;
      try {
        const items = await apiFetch(`api/sounds/myinstants?q=${encodeURIComponent(q)}`);
        if (!items.length) {
          grid.innerHTML = `<div class="empty-state">Keine Treffer für „${esc(q)}“ gefunden.</div>`;
          return;
        }
        grid.innerHTML = items
          .map(
            (item) => `
            <div class="instant-item">
              <div class="instant-title">${esc(item.title)}</div>
              <div class="btn-row">
                <button class="btn btn-secondary btn-sm btn-preview-url" data-url="${esc(item.mp3_url)}">▶</button>
                <button class="btn btn-primary btn-sm btn-import-url" data-url="${esc(item.mp3_url)}" data-title="${esc(item.title)}">+ Ins Studio</button>
              </div>
            </div>
          `
          )
          .join("");
      } catch (err) {
        grid.innerHTML = `<div class="empty-state">${esc(err.message)}</div>`;
      }
    });
  });

  // Live slider value display
  document.body.addEventListener("input", (e) => {
    if (e.target.classList.contains("chime-vol-range")) {
      e.target.closest(".card").querySelector(".chime-vol-val").textContent = `${e.target.value}%`;
    }
    if (e.target.classList.contains("db-vol-range")) {
      e.target.closest(".card").querySelector(".db-vol-val").textContent = `${e.target.value}%`;
    }
  });

  // Delegated clicks across dynamic grids
  document.body.addEventListener("click", async (e) => {
    const t = e.target.closest("button");
    if (!t) return;

    try {
      // Resume active schedule directly from Devices header
      if (t.classList.contains("btn-resume-schedule")) {
        await evaluateSchedulesNow(t);
      }
      // Chime apply
      else if (t.classList.contains("btn-apply-chime")) {
        const card = t.closest("[data-chime-card]");
        const chimeId = t.dataset.chimeId;
        const cameraId = t.dataset.cameraId || null;
        const ringtoneId = card.querySelector(".chime-tone-select").value;
        const volume = Number(card.querySelector(".chime-vol-range").value);
        const repeatTimes = Number(card.querySelector(".chime-repeat-input").value);
        await withBusyButton(t, "Speichere…", async () => {
          await apiFetch(`api/protect/chimes/${chimeId}/tone`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ camera_id: cameraId, ringtone_id: ringtoneId, volume, repeat_times: repeatTimes }),
          });
          toast("Chime-Klingelton direkt in UniFi Protect aktualisiert!", "success");
          await loadOverview();
        });
      }
      // Chime test
      else if (t.classList.contains("btn-test-chime")) {
        const card = t.closest("[data-chime-card]");
        const chimeId = t.dataset.chimeId;
        const ringtoneId = card.querySelector(".chime-tone-select").value || null;
        const volume = Number(card.querySelector(".chime-vol-range").value);
        await withBusyButton(t, "🔔 Klingelt…", async () => {
          await apiFetch(`api/protect/chimes/${chimeId}/test`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ ringtone_id: ringtoneId, volume, repeat_times: 1 }),
          });
          toast("Test-Klingeln ausgelöst!", "success");
        });
      }
      // Doorbell (G6 Entry) apply
      else if (t.classList.contains("btn-apply-doorbell")) {
        const card = t.closest("[data-doorbell-card]");
        const camId = t.dataset.cameraId;
        const ringtoneId = card.querySelector(".db-tone-select").value || null;
        const ringVolume = Number(card.querySelector(".db-vol-range").value);
        const repeatTimes = Number(card.querySelector(".db-repeat-input").value) || 1;
        await withBusyButton(t, "Speichere…", async () => {
          await apiFetch(`api/protect/doorbells/${camId}/tone`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ ringtone_id: ringtoneId, ring_volume: ringVolume, repeat_times: repeatTimes }),
          });
          toast("Türklingel direkt in UniFi Protect aktualisiert!", "success");
          await loadOverview();
        });
      }
      // MyInstants preview / import
      else if (t.classList.contains("btn-preview-url")) {
        toggleQuickAudio(t, t.dataset.url);
      } else if (t.classList.contains("btn-import-url")) {
        await withBusyButton(t, "Importiere…", async () => {
          const created = await apiFetch("api/sounds/download-url", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ url: t.dataset.url, title: t.dataset.title }),
          });
          toast(`'${created.name}' importiert!`, "success");
          await loadOverview();
          openWaveformEditor(created.id);
        });
      }
      // Local sound controls
      else if (t.classList.contains("btn-play-sound")) {
        toggleQuickAudio(t, `api/sounds/${t.dataset.soundId}/stream?t=${Date.now()}`);
      } else if (t.classList.contains("btn-edit-sound")) {
        openWaveformEditor(t.dataset.soundId);
      } else if (t.classList.contains("btn-push-sound")) {
        await pushSoundToProtect(t.dataset.soundId, t);
      } else if (t.classList.contains("btn-del-sound")) {
        if (!confirm("Diesen Sound wirklich aus der Bibliothek löschen?")) return;
        await withBusyButton(t, null, async () => {
          await apiFetch(`api/sounds/${t.dataset.soundId}`, { method: "DELETE" });
          toast("Sound gelöscht.", "info");
          await loadOverview();
        });
      }
      // Presets & Schedules
      else if (t.classList.contains("btn-apply-preset")) {
        await withBusyButton(t, "Aktiviere…", async () => {
          const res = await apiFetch(`api/presets/${t.dataset.presetId}/apply`, { method: "POST" });
          if (res.errors && res.errors.length) {
            toast(`Preset teilweise angewendet: ${res.errors.join(" | ")}`, "warning", 6000);
          } else {
            toast(`Preset '${res.preset.name}' aktiviert!`, "success");
          }
          await loadOverview();
        });
      } else if (t.classList.contains("btn-edit-preset")) {
        const p = (state.overview.presets || []).find((x) => x.id === t.dataset.presetId);
        if (p) openPresetModal(p);
      } else if (t.classList.contains("btn-del-preset")) {
        if (!confirm("Preset wirklich löschen?")) return;
        await withBusyButton(t, null, async () => {
          await apiFetch(`api/presets/${t.dataset.presetId}`, { method: "DELETE" });
          toast("Preset gelöscht.", "info");
          await loadOverview();
        });
      } else if (t.classList.contains("btn-edit-schedule")) {
        const s = (state.overview.schedules || []).find((x) => x.id === t.dataset.scheduleId);
        if (s) openScheduleModal(s);
      } else if (t.classList.contains("btn-del-schedule")) {
        if (!confirm("Zeitplan wirklich löschen?")) return;
        await withBusyButton(t, null, async () => {
          await apiFetch(`api/schedules/${t.dataset.scheduleId}`, { method: "DELETE" });
          toast("Zeitplan gelöscht.", "info");
          await loadOverview();
        });
      } else if (t.dataset.quickSchedule) {
        openScheduleModal(null, t.dataset.quickSchedule);
      }
    } catch (err) {
      toast(err.message, "error", 6500);
    }
  });

  // Editor Pointer Events (mouse + touch on iPhone & tablets)
  const canvas = $("#waveform-canvas");
  const secFromEvent = (ev) => {
    const rect = canvas.getBoundingClientRect();
    const ratio = Math.max(0, Math.min(1, (ev.clientX - rect.left) / rect.width));
    return ratio * (state.editor.audioBuffer ? state.editor.audioBuffer.duration : 1);
  };
  canvas.addEventListener("pointerdown", (ev) => {
    if (!state.editor.audioBuffer) return;
    ev.preventDefault();
    if (canvas.setPointerCapture) {
      try {
        canvas.setPointerCapture(ev.pointerId);
      } catch {}
    }
    state.editor.dragging = true;
    state.editor.dragStartSec = secFromEvent(ev);
    $("#ed-start").value = state.editor.dragStartSec.toFixed(2);
    drawWaveform();
  });
  canvas.addEventListener("pointermove", (ev) => {
    if (!state.editor.dragging || !state.editor.audioBuffer) return;
    ev.preventDefault();
    const cur = secFromEvent(ev);
    const a = Math.min(state.editor.dragStartSec, cur);
    const b = Math.max(state.editor.dragStartSec, cur);
    $("#ed-start").value = a.toFixed(2);
    $("#ed-end").value = Math.max(a + 0.1, b).toFixed(2);
    drawWaveform();
  });
  const endDrag = () => {
    state.editor.dragging = false;
  };
  canvas.addEventListener("pointerup", endDrag);
  canvas.addEventListener("pointercancel", endDrag);

  ["ed-start", "ed-end"].forEach((id) => $(`#${id}`).addEventListener("input", drawWaveform));
  $("#ed-volume").addEventListener("input", () => {
    $("#ed-vol-label").textContent = `${Number($("#ed-volume").value).toFixed(1)} dB`;
  });
  $("#btn-ed-preview").addEventListener("click", previewEditorSelection);
  $("#btn-ed-stop").addEventListener("click", stopEditorAudio);
  $("#btn-ed-save").addEventListener("click", async () => {
    if (!state.editor.sound) return;
    await withBusyButton($("#btn-ed-save"), "Rendere…", async () => {
      try {
        const updated = await apiFetch(`api/sounds/${state.editor.sound.id}/process`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            name: $("#ed-name").value.trim(),
            start_sec: Number($("#ed-start").value) || 0,
            end_sec: Number($("#ed-end").value) || null,
            fade_in: Number($("#ed-fade-in").value) || 0,
            fade_out: Number($("#ed-fade-out").value) || 0,
            volume_db: Number($("#ed-volume").value) || 0,
            normalize: $("#ed-normalize").checked,
          }),
        });
        state.editor.sound = updated;
        updateEditorMetaBar(updated);
        toast("MP3 neu gerendert & gespeichert!", "success");
        await loadOverview();
      } catch (err) {
        toast(err.message, "error");
      }
    });
  });
  $("#btn-ed-push").addEventListener("click", async () => {
    if (!state.editor.sound) return;
    await pushSoundToProtect(state.editor.sound.id, $("#btn-ed-push"));
  });

  // Preset & Schedule modal buttons/forms
  $("#btn-new-preset").addEventListener("click", () => openPresetModal(null));
  $("#btn-new-schedule").addEventListener("click", () => openScheduleModal(null));
  $("#btn-eval-schedules").addEventListener("click", () => evaluateSchedulesNow($("#btn-eval-schedules")));

  $("#form-preset").addEventListener("submit", async (e) => {
    e.preventDefault();
    const chimes = [];
    $$("[data-pr-chime]").forEach((el) => {
      const tone = el.querySelector(".pr-chime-tone").value;
      if (tone) {
        chimes.push({
          chime_id: el.dataset.prChime,
          camera_id: el.dataset.prCamera || null,
          ringtone_id: tone,
          volume: Number(el.querySelector(".pr-chime-vol").value),
          repeat_times: Number(el.querySelector(".pr-chime-rep").value),
        });
      }
    });
    const doorbells = [];
    $$("[data-pr-doorbell]").forEach((el) => {
      const tone = el.querySelector(".pr-db-tone").value || null;
      const volStr = el.querySelector(".pr-db-vol").value;
      const repStr = el.querySelector(".pr-db-rep").value;
      const ring_volume = volStr === "" ? null : Number(volStr);
      const repeat_times = repStr === "" ? null : Number(repStr);
      if (tone || ring_volume !== null || repeat_times !== null) {
        doorbells.push({
          camera_id: el.dataset.prDoorbell,
          ringtone_id: tone,
          ring_volume,
          repeat_times,
        });
      }
    });

    const btn = e.target.querySelector("button[type=submit]");
    await withBusyButton(btn, "Speichere…", async () => {
      try {
        await apiFetch("api/presets", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            id: $("#pr-id").value || null,
            name: $("#pr-name").value.trim(),
            icon: $("#pr-icon").value.trim() || "🎵",
            description: $("#pr-desc").value.trim(),
            is_default: $("#pr-default").checked,
            chimes,
            doorbells,
          }),
        });
        closeModal("modal-preset");
        toast("Preset gespeichert!", "success");
        await loadOverview();
      } catch (err) {
        toast(err.message, "error");
      }
    });
  });

  $("#form-schedule").addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = e.target.querySelector("button[type=submit]");
    await withBusyButton(btn, "Speichere…", async () => {
      try {
        await apiFetch("api/schedules", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            id: $("#sc-id").value || null,
            name: $("#sc-name").value.trim(),
            preset_id: $("#sc-preset").value,
            recurring: $("#sc-recurring").checked,
            start_date: $("#sc-start-date").value.trim(),
            end_date: $("#sc-end-date").value.trim(),
            start_time: $("#sc-start-time").value.trim(),
            end_time: $("#sc-end-time").value.trim(),
            priority: Number($("#sc-priority").value) || 10,
            enabled: $("#sc-enabled").checked,
          }),
        });
        closeModal("modal-schedule");
        toast("Zeitplan gespeichert!", "success");
        await loadOverview();
      } catch (err) {
        toast(err.message, "error");
      }
    });
  });

  loadOverview(true);
});
