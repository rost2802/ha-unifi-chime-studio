/* UniFi Chime Studio - Ingress-safe SPA (relative URLs only, DE/EN i18n) */

const state = {
  lang: "de",
  overview: null,
  settingsDirty: false,
  quickPlayBtn: null,
  quickPlayOriginalText: "",
  quickPlayObjectUrl: null,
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

/* ---------------- Internationalization (DE / EN) ---------------- */

function getDict() {
  const catalog = window.UCS_I18N || {};
  return catalog[state.lang] || catalog.de || {};
}

function t(key, vars = {}) {
  const dict = getDict();
  const fallback = (window.UCS_I18N && window.UCS_I18N.de) || {};
  let val = dict[key] !== undefined ? dict[key] : fallback[key];
  if (val === undefined) return key;
  if (typeof val !== "string") return val;
  return val.replace(/\{(\w+)\}/g, (_m, k) => (vars[k] !== undefined ? String(vars[k]) : `{${k}}`));
}

function applyLanguage(lang, persist = false) {
  const normalized = lang === "en" ? "en" : "de";
  state.lang = normalized;
  document.documentElement.lang = normalized;
  try {
    localStorage.setItem("ucs_lang", normalized);
  } catch {}

  $$(".lang-btn").forEach((b) => b.classList.toggle("active", b.dataset.lang === normalized));
  const langSelect = $("#cfg-language");
  if (langSelect) langSelect.value = normalized;

  $$("[data-i18n]").forEach((el) => {
    const key = el.dataset.i18n;
    if (key) el.textContent = t(key);
  });
  $$("[data-i18n-ph]").forEach((el) => {
    const key = el.dataset.i18nPh;
    if (key) el.placeholder = t(key);
  });
  $$("[data-i18n-title]").forEach((el) => {
    const key = el.dataset.i18nTitle;
    if (key) el.title = t(key);
  });

  const guideEl = $("#guide-content");
  if (guideEl) guideEl.innerHTML = t("guide_html");

  if (state.overview) {
    renderAll(false);
  }

  if (persist) {
    apiFetch("api/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ language: normalized }),
    }).catch(() => {});
  }
}

/* ---------------- Formatting & Helpers ---------------- */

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
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  return `${(bytes / (1024 * 1024 * 1024)).toFixed(2)} GB`;
}

function fmtTime(iso) {
  if (!iso) return "";
  try {
    return new Date(iso).toLocaleString(state.lang === "en" ? "en-US" : "de-DE", {
      day: "2-digit",
      month: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}

function formatWeekdays(weekdays) {
  if (!Array.isArray(weekdays) || !weekdays.length) return "";
  const names = t("weekdays_short");
  const sorted = [...new Set(weekdays.map((d) => Number(d)).filter((d) => d >= 0 && d <= 6))].sort((a, b) => a - b);
  if (!sorted.length || sorted.length === 7) return "";
  if (sorted.join(",") === "0,1,2,3,4") return `${names[0]}–${names[4]}`;
  if (sorted.join(",") === "5,6") return `${names[5]}, ${names[6]}`;
  return sorted.map((d) => names[d]).join(", ");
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
  if (state.quickPlayObjectUrl) {
    URL.revokeObjectURL(state.quickPlayObjectUrl);
    state.quickPlayObjectUrl = null;
  }
  if (state.quickPlayBtn) {
    state.quickPlayBtn.textContent = state.quickPlayOriginalText;
    const card = state.quickPlayBtn.closest(".tone-card");
    if (card) card.classList.remove("playing");
    state.quickPlayBtn = null;
    state.quickPlayOriginalText = "";
  }
}

function toggleQuickAudio(btn, srcUrl) {
  const audio = $("#quick-audio-player");
  if (!audio) return;
  if (state.quickPlayBtn === btn && !audio.paused) {
    stopQuickAudio();
    return;
  }
  stopEditorAudio();
  stopQuickAudio();
  state.quickPlayBtn = btn;
  state.quickPlayOriginalText = btn.textContent;
  const isCompactBtn = btn.classList.contains("btn-preview-url") || btn.classList.contains("btn-play-protect-tone");
  btn.textContent = isCompactBtn ? "⏹" : t("btn_stop");
  const card = btn.closest(".tone-card");
  if (card) card.classList.add("playing");
  audio.src = srcUrl;
  audio.play().catch(() => {
    stopQuickAudio();
    toast(t("toast_audio_preview_fail"), "warning");
  });
}

async function toggleProtectToneAudio(btn, ringtoneId) {
  const audio = $("#quick-audio-player");
  if (!audio) return;
  if (state.quickPlayBtn === btn && !audio.paused) {
    stopQuickAudio();
    return;
  }
  stopEditorAudio();
  stopQuickAudio();

  await withBusyButton(btn, "…", async () => {
    const resp = await fetch(`api/protect/ringtones/${encodeURIComponent(ringtoneId)}/stream`);
    if (!resp.ok) {
      let detail = `HTTP ${resp.status}`;
      try {
        const ct = resp.headers.get("content-type") || "";
        if (ct.includes("application/json")) {
          const j = await resp.json();
          if (j && j.detail) detail = j.detail;
        }
      } catch {}
      toast(detail, "warning", 6500);
      return;
    }
    const blob = await resp.blob();
    const objUrl = URL.createObjectURL(blob);
    state.quickPlayObjectUrl = objUrl;
    state.quickPlayBtn = btn;
    state.quickPlayOriginalText = "▶";
    const card = btn.closest(".tone-card");
    if (card) card.classList.add("playing");
    audio.src = objUrl;
    try {
      await audio.play();
    } catch {
      stopQuickAudio();
      toast(t("toast_protect_preview_fail"), "warning");
    }
  });
  if (state.quickPlayBtn === btn && !audio.paused) {
    btn.textContent = "⏹";
  }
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
    const serverLang = state.overview && state.overview.settings && state.overview.settings.language;
    if (forceSettingsRender && serverLang && serverLang !== state.lang) {
      applyLanguage(serverLang, false);
    }
    renderAll(forceSettingsRender);
  } catch (err) {
    toast(t("toast_load_failed", { msg: err.message }), "error");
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
    protectBadge.textContent = t("badge_protect_setup");
    $("#setup-banner").classList.remove("hidden");
  } else if (chimes.length || doorbells.length) {
    protectBadge.className = "status-pill ok";
    protectBadge.textContent = t("badge_protect_counts", { chimes: chimes.length, doorbells: doorbells.length });
    $("#setup-banner").classList.add("hidden");
  } else {
    protectBadge.className = "status-pill neutral";
    protectBadge.textContent = t("badge_protect_ready");
    $("#setup-banner").classList.add("hidden");
  }

  const mqttBadge = $("#badge-mqtt");
  if (!ov.mqtt || !ov.mqtt.enabled) {
    mqttBadge.className = "status-pill neutral";
    mqttBadge.textContent = t("badge_mqtt_off");
  } else if (ov.mqtt.connected) {
    mqttBadge.className = "status-pill ok";
    mqttBadge.textContent = t("badge_mqtt_connected");
    mqttBadge.title = ov.mqtt.broker || "";
  } else {
    mqttBadge.className = "status-pill warn";
    mqttBadge.textContent = t("badge_mqtt_disconnected");
    mqttBadge.title = ov.mqtt.last_error || ov.mqtt.broker || "";
  }

  renderDevices(chimes, doorbells, ringtones, ov);
  renderSounds(ov.sounds || [], ov.protect_slots, ov.storage);
  renderPresetsAndSchedules(ov);
  if (forceSettingsRender || !state.settingsDirty) {
    renderSettingsForm(cfg);
  }
  renderStorageDetail(ov.storage);
  renderLogs(ov.logs || []);
}

/* ---------------- Visual Meters (Protect Slots & HA Storage) ---------------- */

function renderProtectSlotsHtml(slots) {
  if (!slots) {
    return `<div class="muted small">${esc(t("slots_not_synced"))}</div>`;
  }
  const total = Number(slots.total || 0);
  const defCount = Number(slots.default_count || 0);
  const customCount = Number(slots.custom_count || 0);
  const maxSlots = Math.max(10, Number(slots.max_slots || 10));
  const freeSlots = Math.max(0, maxSlots - total);
  const status = slots.status || "ok";

  const tagClass = status === "full" ? "tag danger" : status === "warn" ? "tag warn" : "tag";
  const tagText = status === "full"
    ? t("slots_full", { total, max: maxSlots })
    : t("slots_free_badge", { free: freeSlots, total, max: maxSlots });
  const customToneClass = status === "full" ? "full" : status === "warn" ? "warn" : "";

  const segments = [];
  for (let i = 0; i < maxSlots; i++) {
    if (i < defCount) {
      segments.push(`<span class="slot-seg default" title="${esc(t("slots_seg_default", { i: i + 1, max: maxSlots }))}"></span>`);
    } else if (i < total) {
      segments.push(`<span class="slot-seg custom ${customToneClass}" title="${esc(t("slots_seg_custom", { i: i + 1, max: maxSlots }))}"></span>`);
    } else {
      segments.push(`<span class="slot-seg" title="${esc(t("slots_seg_free", { i: i + 1, max: maxSlots }))}"></span>`);
    }
  }

  return `
    <div class="meter-head">
      <strong>${esc(t("slots_title"))}</strong>
      <span class="${tagClass}">${esc(tagText)}</span>
    </div>
    <div class="slot-bar" style="--slot-count: ${maxSlots}">
      ${segments.join("")}
    </div>
    <div class="slot-legend">
      <span class="legend-item"><span class="legend-dot default"></span>${esc(t("slots_legend_default"))} <strong>${defCount}</strong></span>
      <span class="legend-item"><span class="legend-dot ${customToneClass || "custom"}"></span>${esc(t("slots_legend_custom"))} <strong>${customCount}</strong></span>
      <span class="legend-item"><span class="legend-dot"></span>${esc(t("slots_legend_free"))} <strong>${freeSlots}</strong></span>
    </div>
  `;
}

function renderStorageMeterHtml(storage, detailed = false) {
  if (!storage) {
    return `<div class="muted small">${esc(t("storage_unavailable"))}</div>`;
  }
  const pct = Math.max(0, Math.min(100, Number(storage.disk_used_percent || 0)));
  const st = storage.status || "ok";
  const fillClass = st === "critical" ? "critical" : st === "warn" ? "warn" : "";
  const tagClass = st === "critical" ? "tag danger" : st === "warn" ? "tag warn" : "tag";

  const breakdownHtml = detailed
    ? `
      <div class="storage-breakdown">
        <div class="storage-stat">
          <span>${esc(t("storage_stat_app", { count: storage.sound_count || 0 }))}</span>
          <strong>${fmtSize(storage.app_total_bytes)}</strong>
        </div>
        <div class="storage-stat">
          <span>${esc(t("storage_stat_raw"))}</span>
          <strong>${fmtSize(storage.raw_audio_bytes)}</strong>
        </div>
        <div class="storage-stat">
          <span>${esc(t("storage_stat_exports"))}</span>
          <strong>${fmtSize(storage.export_mp3_bytes)}</strong>
        </div>
        <div class="storage-stat">
          <span>${esc(t("storage_stat_config"))}</span>
          <strong>${fmtSize(storage.config_state_bytes)}</strong>
        </div>
      </div>
    `
    : "";

  return `
    <div class="meter-head">
      <strong>${esc(t("storage_title"))} (<code>/data</code>)</strong>
      <span class="${tagClass}">${esc(t("storage_free_badge", { free: fmtSize(storage.disk_free_bytes), pct: pct.toFixed(1) }))}</span>
    </div>
    <div class="disk-bar-track">
      <div class="disk-bar-fill ${fillClass}" style="width: ${pct}%"></div>
    </div>
    <div class="slot-legend">
      <span>${esc(t("storage_total"))} <strong>${fmtSize(storage.disk_total_bytes)}</strong></span>
      <span>${esc(t("storage_used"))} <strong>${fmtSize(storage.disk_used_bytes)}</strong></span>
      <span>${esc(t("storage_app"))} <strong>${fmtSize(storage.app_total_bytes)}</strong> (${esc(t("storage_sounds_count", { count: storage.sound_count || 0 }))})</span>
    </div>
    ${breakdownHtml}
  `;
}

function renderStorageDetail(storage) {
  const el = $("#settings-storage-card");
  if (el) el.innerHTML = renderStorageMeterHtml(storage, true);
}

/* ---------------- Devices & Protect Tones ---------------- */

function ringtoneMatchesId(rt, targetId) {
  if (!targetId) return false;
  if (rt.id === targetId || rt.chime_ringtone_id === targetId || rt.doorbell_ringtone_id === targetId) return true;
  return Array.isArray(rt.all_ids) && rt.all_ids.includes(targetId);
}

function ringtoneOptionsHtml(ringtones, selectedId, target = "chime") {
  if (!ringtones.length) {
    return `<option value="${esc(selectedId || "")}">${esc(selectedId || t("tone_none_loaded"))}</option>`;
  }
  const hasSelected = ringtones.some((r) => ringtoneMatchesId(r, selectedId));
  let html = "";
  if (selectedId && !hasSelected) {
    html += `<option value="${esc(selectedId)}" selected>${esc(t("tone_current_unknown", { id: selectedId.slice(0, 10) }))}</option>`;
  }
  for (const rt of ringtones) {
    const val = target === "doorbell" ? (rt.doorbell_ringtone_id || rt.id) : (rt.chime_ringtone_id || rt.id);
    const label = `${rt.name}${rt.is_default ? t("tone_default_suffix") : ""}`;
    const isSel = ringtoneMatchesId(rt, selectedId);
    html += `<option value="${esc(val)}" ${isSel ? "selected" : ""}>${esc(label)}</option>`;
  }
  return html;
}

function renderDevices(chimes, doorbells, ringtones, ov) {
  const activePreset = (ov.presets || []).find((p) => p.id === ov.active_preset_id);
  const activeSchedule = (ov.schedules || []).find((s) => s.id === ov.active_schedule_id);
  const modeSuffix = ov.manual_override
    ? t("active_preset_manual")
    : activeSchedule
      ? ` (${activeSchedule.name})`
      : "";
  const resumeBtn = ov.manual_override
    ? `<button type="button" class="btn btn-secondary btn-sm btn-resume-schedule" title="${esc(t("btn_resume_schedule_title"))}">${esc(t("btn_resume_schedule"))}</button>`
    : "";
  $("#active-preset-summary").innerHTML = activePreset
    ? `<span class="status-pill ${ov.manual_override ? "warn" : "ok"}">${esc(activePreset.icon || "🎵")} ${esc(t("active_preset_label", { name: activePreset.name }))}${esc(modeSuffix)}</span>${resumeBtn}`
    : `<span class="status-pill neutral">${esc(t("active_preset_none"))}</span>${resumeBtn}`;

  // Chimes
  const chimesGrid = $("#chimes-grid");
  if (!chimes.length) {
    chimesGrid.innerHTML = `<div class="empty-state">${t("chimes_empty")}</div>`;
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
                <span>${esc(t("chime_tone_label"))}</span>
                <select class="chime-tone-select">${ringtoneOptionsHtml(ringtones, curTone)}</select>
              </label>
              <div class="row-2">
                <label class="field">
                  <span>${esc(t("volume_label"))} <strong class="chime-vol-val">${curVol}%</strong></span>
                  <input type="range" class="chime-vol-range" min="0" max="100" value="${curVol}" />
                </label>
                <label class="field">
                  <span>${esc(t("repeats_label"))}</span>
                  <input type="number" class="chime-repeat-input" min="1" max="10" value="${curRep}" />
                </label>
              </div>
              <div class="btn-row">
                <button class="btn btn-primary btn-sm btn-apply-chime" data-chime-id="${esc(ch.id)}" data-camera-id="${esc(camId)}">${esc(t("btn_apply_chime"))}</button>
                <button class="btn btn-secondary btn-sm btn-test-chime" data-chime-id="${esc(ch.id)}">${esc(t("btn_test_chime"))}</button>
              </div>
            </div>
          </div>
        `;
      })
      .join("");
  }

  // Doorbells
  const dbGrid = $("#doorbells-grid");
  if (!doorbells.length) {
    dbGrid.innerHTML = `<div class="empty-state">${esc(t("doorbells_empty"))}</div>`;
  } else {
    dbGrid.innerHTML = doorbells
      .map((db) => {
        const tc = db.tone_control || {};
        const vol = db.ring_volume ?? 50;
        const detectedHint = tc.supported
          ? `<span class="tag">${esc(t("doorbell_field_tag", { path: tc.field_path }))}</span>`
          : `<span class="tag warn">${esc(t("doorbell_field_diag"))}</span>`;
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
                <span>${esc(t("doorbell_tone_label"))}</span>
                <select class="db-tone-select">
                  <option value="">${esc(t("tone_unchanged"))}</option>
                  ${ringtoneOptionsHtml(ringtones, tc.current_ringtone_id || "", "doorbell")}
                </select>
              </label>
              <div class="row-2">
                <label class="field">
                  <span>${esc(t("doorbell_volume_label"))} <strong class="db-vol-val">${vol}%</strong></span>
                  <input type="range" class="db-vol-range" min="0" max="100" value="${vol}" />
                </label>
                <label class="field">
                  <span>${esc(t("repeats_label"))}</span>
                  <input type="number" class="db-repeat-input" min="1" max="10" value="${db.repeat_times ?? 1}" />
                </label>
              </div>
              <div class="btn-row">
                <button class="btn btn-primary btn-sm btn-apply-doorbell" data-camera-id="${esc(db.id)}">${esc(t("btn_apply_doorbell"))}</button>
              </div>
            </div>
          </div>
        `;
      })
      .join("");
  }

  // Protect Ringtones slot meter & playable cards
  $("#protect-ringtones-count").textContent = String(ringtones.length);
  const devSlots = $("#devices-protect-slots");
  if (devSlots) devSlots.innerHTML = renderProtectSlotsHtml(ov.protect_slots);

  const firstChime = chimes[0] || null;
  const rtList = $("#protect-ringtones-list");
  if (!ringtones.length) {
    rtList.innerHTML = `<div class="empty-state">${esc(t("ringtones_empty"))}</div>`;
  } else {
    rtList.innerHTML = ringtones
      .map((rt) => {
        const badges = [];
        if (rt.chime_ringtone_id) badges.push(t("tone_scope_chime"));
        if (rt.doorbell_ringtone_id) badges.push(t("tone_scope_doorbell"));
        const scope = badges.length ? badges.join(" + ") : rt.id.slice(0, 8);
        const sizeTxt = rt.size ? ` · ${fmtSize(rt.size)}` : "";
        const kindTxt = rt.is_default ? t("tone_kind_default") : t("tone_kind_custom");
        const chimeTestBtn = firstChime
          ? `<button type="button" class="btn btn-secondary btn-icon btn-chime-preview-tone" data-ringtone-id="${esc(rt.chime_ringtone_id || rt.id)}" data-ringtone-name="${esc(rt.name)}" data-chime-id="${esc(firstChime.id)}" data-chime-name="${esc(firstChime.name)}" title="${esc(t("btn_play_chime_title", { name: firstChime.name }))}">🔔</button>`
          : "";
        const deleteBtn = !rt.is_default
          ? `<button type="button" class="btn btn-danger btn-icon btn-del-protect-tone" data-ringtone-id="${esc(rt.id)}" data-ringtone-name="${esc(rt.name)}" title="${esc(t("btn_del_protect_title"))}">🗑</button>`
          : "";
        return `
        <div class="tone-card" title="Chime-ID: ${esc(rt.chime_ringtone_id || "-")} | Doorbell-ID: ${esc(rt.doorbell_ringtone_id || "-")}">
          <div class="tone-main">
            <div class="tone-name">${rt.is_default ? "🔔" : "🎵"} ${esc(rt.name)}</div>
            <div class="tone-meta">${esc(kindTxt)} · ${esc(scope)}${esc(sizeTxt)}</div>
          </div>
          <div class="tone-actions">
            <button type="button" class="btn btn-secondary btn-icon btn-play-protect-tone" data-ringtone-id="${esc(rt.id)}" title="${esc(t("btn_play_browser_title"))}">▶</button>
            ${chimeTestBtn}
            ${deleteBtn}
          </div>
        </div>
      `;
      })
      .join("");
  }
}

/* ---------------- Sound Library & Studio ---------------- */

function renderSounds(sounds, protectSlots = null, storage = null) {
  const studioSlots = $("#studio-protect-slots");
  if (studioSlots) studioSlots.innerHTML = renderProtectSlotsHtml(protectSlots);
  const studioStorage = $("#studio-storage-meter");
  if (studioStorage) studioStorage.innerHTML = renderStorageMeterHtml(storage, false);

  $("#local-sounds-count").textContent = String(sounds.length);
  const list = $("#local-sounds-list");
  if (!sounds.length) {
    list.innerHTML = `<div class="empty-state">${esc(t("library_empty"))}</div>`;
    return;
  }

  list.innerHTML = sounds
    .map((s) => {
      const sizeBadge = s.protect_ready
        ? `<span class="tag">${esc(t("sound_protect_ok", { size: fmtSize(s.size_bytes) }))}</span>`
        : `<span class="tag warn">${esc(t("sound_protect_big", { size: fmtSize(s.size_bytes) }))}</span>`;
      const syncedBadge = s.protect_ringtone_id
        ? `<span class="tag info">${esc(t("sound_synced"))}</span>`
        : "";
      return `
        <div class="sound-row">
          <div class="sound-info">
            <strong>${esc(s.name)} ${sizeBadge} ${syncedBadge}</strong>
            <span>${esc(t("sound_meta", { dur: Number(s.duration || 0).toFixed(1), br: s.bitrate || "128k", src: s.source || "upload" }))}</span>
          </div>
          <div class="btn-row">
            <button class="btn btn-secondary btn-sm btn-play-sound" data-sound-id="${esc(s.id)}">${esc(t("btn_preview"))}</button>
            <button class="btn btn-secondary btn-sm btn-edit-sound" data-sound-id="${esc(s.id)}">${esc(t("btn_edit"))}</button>
            <a class="btn btn-secondary btn-sm" href="api/sounds/${esc(s.id)}/download" download>${esc(t("btn_mp3"))}</a>
            <button class="btn btn-success btn-sm btn-push-sound" data-sound-id="${esc(s.id)}">${esc(t("btn_push_protect"))}</button>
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
  ctx.fillText(t("ed_loading_wave"), 20, h / 2);

  try {
    const resp = await fetch(`api/sounds/${sound.id}/stream?raw=true`);
    if (!resp.ok) {
      throw new Error(`HTTP ${resp.status}`);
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
    errCtx.fillText(t("ed_wave_error", { msg: err.message }), 16, eh / 2);
  }
}

function updateEditorMetaBar(sound) {
  const ok = sound.protect_ready;
  const slots = state.overview && state.overview.protect_slots;
  const slotBadge = slots
    ? `<span class="${slots.status === "full" ? "tag danger" : slots.status === "warn" ? "tag warn" : "tag info"}">${esc(t("ed_meta_slots", { total: slots.total, max: slots.max_slots }))}</span>`
    : "";
  $("#ed-meta-bar").innerHTML = `
    <span>${esc(t("ed_meta_orig"))} <strong>${Number(sound.raw_duration || sound.duration || 0).toFixed(2)}s</strong></span>
    <span>${esc(t("ed_meta_clip"))} <strong>${Number(sound.duration || 0).toFixed(2)}s</strong> (${fmtSize(sound.size_bytes)}, ${esc(sound.bitrate || "128k")})</span>
    <span class="${ok ? "tag" : "tag warn"}">${esc(ok ? t("ed_meta_ok") : t("ed_meta_big"))}</span>
    ${slotBadge}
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

  ctx.fillStyle = "rgba(14, 165, 233, 0.16)";
  ctx.fillRect(sx, 0, Math.max(2, ex - sx), h);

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
    pList.innerHTML = `<div class="empty-state">${esc(t("presets_empty"))}</div>`;
  } else {
    pList.innerHTML = presets
      .map((p) => {
        const isActive = ov.active_preset_id === p.id;
        return `
          <div class="list-item ${isActive ? "active-item" : ""}">
            <div>
              <strong>${esc(p.icon || "🎵")} ${esc(p.name)}</strong>
              ${p.is_default ? `<span class="tag info">${esc(t("tag_default"))}</span>` : ""}
              ${isActive ? `<span class="tag">${esc(t("tag_active"))}</span>` : ""}
              <div class="muted small">${esc(p.description || "")}${p.description ? " · " : ""}${esc(t("preset_devices_summary", { chimes: (p.chimes || []).length, doorbells: (p.doorbells || []).length }))}</div>
            </div>
            <div class="btn-row">
              <button class="btn btn-primary btn-sm btn-apply-preset" data-preset-id="${esc(p.id)}">${esc(t("btn_activate"))}</button>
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
    sList.innerHTML = `<div class="empty-state">${esc(t("schedules_empty"))}</div>`;
  } else {
    sList.innerHTML = schedules
      .map((sc) => {
        const target = presets.find((p) => p.id === sc.preset_id);
        const isActive = ov.active_schedule_id === sc.id;
        const datePart = sc.start_date && sc.end_date ? `${sc.start_date} – ${sc.end_date}` : t("schedule_every_date");
        const timePart = sc.start_time && sc.end_time ? ` · ${sc.start_time}–${sc.end_time}` : "";
        const dayPart = formatWeekdays(sc.weekdays);
        const daySuffix = dayPart ? ` · ${dayPart}` : "";
        return `
          <div class="list-item ${isActive ? "active-item" : ""}">
            <div>
              <strong>${esc(sc.name)}</strong>
              ${isActive ? `<span class="tag">${esc(t("tag_running"))}</span>` : ""}
              ${!sc.enabled ? `<span class="tag warn">${esc(t("tag_paused"))}</span>` : ""}
              <div class="muted small">→ ${esc(target ? `${target.icon || ""} ${target.name}` : t("schedule_unknown_preset"))} · ${esc(datePart)}${esc(daySuffix)}${esc(timePart)} · ${esc(t("schedule_prio", { p: sc.priority }))}</div>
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

  $("#preset-modal-title").textContent = preset ? t("pr_modal_edit") : t("pr_modal_new");
  $("#pr-id").value = preset ? preset.id : "";
  $("#pr-name").value = preset ? preset.name : "";
  $("#pr-icon").value = preset ? preset.icon || "🎵" : "🎄";
  $("#pr-desc").value = preset ? preset.description || "" : "";
  $("#pr-default").checked = Boolean(preset && preset.is_default);

  const builder = $("#pr-devices-builder");
  let html = "";

  if (!chimes.length && !doorbells.length) {
    html = `<div class="empty-state">${esc(t("pr_no_devices"))}</div>`;
  } else {
    for (const ch of chimes) {
      const existing = ((preset && preset.chimes) || []).find((x) => x.chime_id === ch.id) || {};
      const rs = (ch.ring_settings && ch.ring_settings[0]) || {};
      const camId = existing.camera_id || rs.cameraId || (ch.camera_ids && ch.camera_ids[0]) || "";
      html += `
        <div class="card" data-pr-chime="${esc(ch.id)}" data-pr-camera="${esc(camId)}">
          <strong>${esc(t("pr_chime_title", { name: ch.name }))}</strong>
          <div class="stack mt-sm">
            <label class="field">
              <span>${esc(t("pr_chime_tone"))}</span>
              <select class="pr-chime-tone">
                <option value="">${esc(t("tone_no_change"))}</option>
                ${ringtoneOptionsHtml(ringtones, existing.ringtone_id || "")}
              </select>
            </label>
            <div class="row-2">
              <label class="field">
                <span>${esc(t("pr_chime_vol"))}</span>
                <input type="number" class="pr-chime-vol" min="0" max="100" value="${existing.volume ?? rs.volume ?? 80}" />
              </label>
              <label class="field">
                <span>${esc(t("repeats_label"))}</span>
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
          <strong>${esc(t("pr_doorbell_title", { name: db.name }))}</strong>
          <div class="stack mt-sm">
            <label class="field">
              <span>${esc(t("pr_doorbell_tone"))}</span>
              <select class="pr-db-tone">
                <option value="">${esc(t("tone_no_change"))}</option>
                ${ringtoneOptionsHtml(ringtones, existing.ringtone_id || "", "doorbell")}
              </select>
            </label>
            <div class="row-2">
              <label class="field">
                <span>${esc(t("pr_doorbell_vol"))}</span>
                <input type="number" class="pr-db-vol" min="0" max="100" value="${existing.ring_volume ?? ""}" placeholder="${esc(t("pr_placeholder_vol"))}" />
              </label>
              <label class="field">
                <span>${esc(t("pr_doorbell_rep"))}</span>
                <input type="number" class="pr-db-rep" min="1" max="10" value="${existing.repeat_times ?? ""}" placeholder="${esc(t("pr_placeholder_rep"))}" />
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

function applyCurrentProtectSnapshotToPresetModal() {
  const ov = state.overview || {};
  const chimes = (ov.devices && ov.devices.chimes) || [];
  const doorbells = (ov.devices && ov.devices.doorbells) || [];
  const ringtones = ov.ringtones || [];

  $$("[data-pr-chime]").forEach((el) => {
    const ch = chimes.find((c) => c.id === el.dataset.prChime);
    if (!ch) return;
    const rs = (ch.ring_settings && ch.ring_settings[0]) || {};
    const curTone = rs.ringtoneId || "";
    const sel = el.querySelector(".pr-chime-tone");
    sel.innerHTML = `<option value="">${esc(t("tone_no_change"))}</option>${ringtoneOptionsHtml(ringtones, curTone, "chime")}`;
    el.querySelector(".pr-chime-vol").value = rs.volume ?? ch.volume ?? 80;
    el.querySelector(".pr-chime-rep").value = rs.repeatTimes ?? ch.repeat_times ?? 1;
  });

  $$("[data-pr-doorbell]").forEach((el) => {
    const db = doorbells.find((d) => d.id === el.dataset.prDoorbell);
    if (!db) return;
    const tc = db.tone_control || {};
    const sel = el.querySelector(".pr-db-tone");
    sel.innerHTML = `<option value="">${esc(t("tone_no_change"))}</option>${ringtoneOptionsHtml(ringtones, tc.current_ringtone_id || "", "doorbell")}`;
    el.querySelector(".pr-db-vol").value = db.ring_volume ?? "";
    el.querySelector(".pr-db-rep").value = db.repeat_times ?? 1;
  });

  toast(t("toast_snapshot_applied"), "success");
}

function renderWeekdayPicker(selectedDays = []) {
  const group = $("#sc-weekdays-group");
  if (!group) return;
  const selected = new Set((selectedDays || []).map((d) => Number(d)));
  const names = t("weekdays_short");
  group.innerHTML = names
    .map((label, idx) => {
      const isChecked = selected.has(idx);
      return `
        <label class="weekday-chip ${isChecked ? "selected" : ""}">
          <input type="checkbox" class="sc-weekday-cb" value="${idx}" ${isChecked ? "checked" : ""} />
          <span>${esc(label)}</span>
        </label>
      `;
    })
    .join("");
}

function openScheduleModal(schedule = null, quickTemplate = null) {
  const presets = (state.overview && state.overview.presets) || [];
  if (!presets.length) {
    toast(t("toast_need_preset_first"), "warning");
    return;
  }

  $("#schedule-modal-title").textContent = schedule ? t("sc_modal_edit") : t("sc_modal_new");
  $("#sc-preset").innerHTML = presets
    .map((p) => `<option value="${esc(p.id)}">${esc(p.icon || "🎵")} ${esc(p.name)}</option>`)
    .join("");

  const isEn = state.lang === "en";
  const templates = {
    christmas: { name: isEn ? "Christmas" : "Weihnachten", recurring: true, start_date: "12-01", end_date: "12-26", start_time: "", end_time: "", weekdays: [], priority: 20 },
    halloween: { name: "Halloween", recurring: true, start_date: "10-31", end_date: "10-31", start_time: "", end_time: "", weekdays: [], priority: 25 },
    newyear: { name: isEn ? "New Year" : "Silvester", recurring: true, start_date: "12-31", end_date: "01-01", start_time: "", end_time: "", weekdays: [], priority: 25 },
    quiet: { name: isEn ? "Quiet Hours" : "Nachtruhe", recurring: true, start_date: "", end_date: "", start_time: "22:00", end_time: "07:00", weekdays: [], priority: 50 },
    weekend_quiet: { name: isEn ? "Weekend Quiet" : "Wochenende leise", recurring: true, start_date: "", end_date: "", start_time: "22:00", end_time: "09:00", weekdays: [5, 6], priority: 55 },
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
  renderWeekdayPicker(src.weekdays || []);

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

  $("#hint-api-key").textContent = cfg.has_api_key ? t("tag_saved") : t("tag_missing");
  $("#hint-api-key").className = cfg.has_api_key ? "tag" : "tag warn";
  $("#hint-password").textContent = cfg.has_password ? t("tag_saved") : t("tag_optional");
  $("#hint-password").className = cfg.has_password ? "tag" : "tag info";

  $("#cfg-language").value = cfg.language === "en" ? "en" : "de";
  $("#cfg-scheduler-enabled").checked = cfg.scheduler_enabled !== false;
  $("#cfg-timezone").value = cfg.timezone || "Europe/Berlin";
  $("#cfg-mqtt-enabled").checked = cfg.mqtt_enabled !== false;
  $("#cfg-mqtt-auto").checked = cfg.mqtt_auto_supervisor !== false;
  $("#cfg-mqtt-host").value = cfg.mqtt_host || "";
  $("#cfg-mqtt-port").value = cfg.mqtt_port || 1883;
  $("#cfg-mqtt-user").value = cfg.mqtt_username || "";
  $("#cfg-mqtt-pass").value = "";
  $("#hint-mqtt-pw").textContent = cfg.has_mqtt_password ? t("tag_saved") : "";
  $("#mqtt-manual-fields").classList.toggle("hidden", $("#cfg-mqtt-auto").checked);
  state.settingsDirty = false;
}

function renderLogs(logs) {
  const el = $("#logs-list");
  if (!logs.length) {
    el.innerHTML = `<div class="empty-state">${esc(t("logs_empty"))}</div>`;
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
  const chosenLang = $("#cfg-language").value === "en" ? "en" : "de";
  const body = {
    protect_host: $("#cfg-protect-host").value.trim(),
    verify_ssl: $("#cfg-verify-ssl").checked,
    username: $("#cfg-username").value.trim(),
    custom_doorbell_tone_path: $("#cfg-doorbell-path").value.trim(),
    custom_upload_endpoint: $("#cfg-upload-endpoint").value.trim(),
    scheduler_enabled: $("#cfg-scheduler-enabled").checked,
    timezone: $("#cfg-timezone").value.trim() || "Europe/Berlin",
    language: chosenLang,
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
  if (chosenLang !== state.lang) applyLanguage(chosenLang, false);
  toast(t("toast_settings_saved"), "success");

  if (andSync) {
    await triggerProtectSync();
  } else {
    await loadOverview(true);
  }
}

async function triggerProtectSync() {
  const btn = $("#btn-sync");
  await withBusyButton(btn, t("btn_syncing"), async () => {
    try {
      const res = await apiFetch("api/protect/sync", { method: "POST" });
      if (res.errors && res.errors.length) {
        toast(t("toast_sync_warn", { msg: res.errors.join(" | ") }), "warning", 6500);
      } else {
        toast(
          t("toast_sync_ok", {
            chimes: (res.chimes || []).length,
            doorbells: (res.doorbells || []).length,
            ringtones: (res.ringtones || []).length,
          }),
          "success"
        );
      }
      await loadOverview();
    } catch (err) {
      toast(t("toast_sync_fail", { msg: err.message }), "error", 6000);
    }
  });
}

async function pushSoundToProtect(soundId, triggerBtn = null) {
  const slots = state.overview && state.overview.protect_slots;
  if (slots && slots.is_full) {
    const proceed = confirm(
      t("confirm_push_full", {
        total: slots.total,
        max: slots.max_slots,
        def: slots.default_count,
        custom: slots.custom_count,
      })
    );
    if (!proceed) return;
  }
  await withBusyButton(triggerBtn, t("btn_pushing"), async () => {
    toast(t("toast_pushing_mp3"), "info", 2500);
    try {
      const res = await apiFetch(`api/sounds/${soundId}/push-protect`, { method: "POST" });
      if (res.success) {
        toast(t("toast_push_ok", { ep: res.endpoint }), "success", 5000);
        await loadOverview();
      } else {
        toast(res.message || t("toast_push_fallback"), "warning", 9000);
      }
    } catch (err) {
      toast(t("toast_push_fail", { msg: err.message }), "error", 6000);
    }
  });
}

async function evaluateSchedulesNow(triggerBtn = null) {
  await withBusyButton(triggerBtn, t("btn_evaluating"), async () => {
    try {
      const res = await apiFetch("api/schedules/evaluate?force=true", { method: "POST" });
      if (res.skipped) toast(t("toast_eval_skipped", { reason: res.reason }), "info");
      else toast(t("toast_eval_ok"), "success");
      await loadOverview();
    } catch (err) {
      toast(err.message, "error");
    }
  });
}

function initSimulatorDefaultTime() {
  const input = $("#sim-datetime");
  if (!input || input.value) return;
  const now = new Date();
  const pad = (n) => String(n).padStart(2, "0");
  input.value = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}T${pad(now.getHours())}:${pad(now.getMinutes())}`;
}

document.addEventListener("DOMContentLoaded", () => {
  // Initial language from localStorage (overridden by server setting once overview loads)
  let savedLang = "de";
  try {
    savedLang = localStorage.getItem("ucs_lang") || "de";
  } catch {}
  applyLanguage(savedLang, false);
  initSimulatorDefaultTime();

  // Language switcher in topbar
  $$(".lang-btn").forEach((btn) =>
    btn.addEventListener("click", () => applyLanguage(btn.dataset.lang, true))
  );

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

  $$(".modal").forEach((modal) => {
    modal.addEventListener("click", (e) => {
      if (e.target === modal) closeModal(modal.id);
    });
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeAllOpenModals();
  });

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
    await withBusyButton(btn, t("btn_saving"), async () => {
      try {
        await saveSettings(false);
      } catch (err) {
        toast(err.message, "error");
      }
    });
  });
  $("#btn-test-sync").addEventListener("click", async () => {
    await withBusyButton($("#btn-test-sync"), t("btn_connecting"), async () => {
      try {
        await saveSettings(true);
      } catch (err) {
        toast(err.message, "error");
      }
    });
  });

  // Diagnostics
  $("#btn-run-diag").addEventListener("click", async () => {
    await withBusyButton($("#btn-run-diag"), t("btn_evaluating"), async () => {
      const out = $("#diag-output");
      out.textContent = t("diag_running");
      try {
        const diag = await apiFetch("api/protect/diagnostics");
        state.lastDiagJson = JSON.stringify(diag, null, 2);
        out.textContent = state.lastDiagJson;
        $("#btn-copy-diag").classList.remove("hidden");
        toast(t("toast_diag_ok"), "success");
      } catch (err) {
        out.textContent = `${err.message}`;
        toast(err.message, "error");
      }
    });
  });
  $("#btn-copy-diag").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(state.lastDiagJson);
      toast(t("toast_copy_ok"), "success");
    } catch {
      toast(t("toast_copy_fail"), "warning");
    }
  });

  // Upload dropzone
  const dropzone = $("#upload-dropzone");
  const fileInput = $("#upload-file");
  fileInput.addEventListener("change", () => {
    const f = fileInput.files && fileInput.files[0];
    $("#upload-file-label").textContent = f
      ? t("upload_selected", { name: f.name, size: fmtSize(f.size) })
      : t("upload_dropzone");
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
    if (!f) return toast(t("toast_pick_file"), "warning");
    const fd = new FormData();
    fd.append("file", f);
    if ($("#upload-title").value.trim()) fd.append("title", $("#upload-title").value.trim());
    const btn = e.target.querySelector("button[type=submit]");
    await withBusyButton(btn, t("btn_uploading"), async () => {
      try {
        const created = await apiFetch("api/sounds/upload", { method: "POST", body: fd });
        toast(t("toast_uploaded", { name: created.name }), "success");
        e.target.reset();
        $("#upload-file-label").textContent = t("upload_dropzone");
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
    await withBusyButton(btn, t("btn_url_downloading"), async () => {
      try {
        const created = await apiFetch("api/sounds/download-url", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ url, title }),
        });
        toast(t("toast_downloaded", { name: created.name }), "success");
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
    await withBusyButton(btn, t("btn_searching"), async () => {
      grid.innerHTML = `<div class="empty-state">${esc(t("myinstants_loading"))}</div>`;
      try {
        const items = await apiFetch(`api/sounds/myinstants?q=${encodeURIComponent(q)}`);
        if (!items.length) {
          grid.innerHTML = `<div class="empty-state">${esc(t("myinstants_no_hits", { q }))}</div>`;
          return;
        }
        grid.innerHTML = items
          .map(
            (item) => `
            <div class="instant-item">
              <div class="instant-title">${esc(item.title)}</div>
              <div class="btn-row">
                <button class="btn btn-secondary btn-sm btn-preview-url" data-url="${esc(item.mp3_url)}">▶</button>
                <button class="btn btn-primary btn-sm btn-import-url" data-url="${esc(item.mp3_url)}" data-title="${esc(item.title)}">${esc(t("btn_import_studio"))}</button>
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

  // Backup Import (JSON)
  const importFileInput = $("#backup-import-file");
  $("#btn-backup-import").addEventListener("click", () => importFileInput.click());
  importFileInput.addEventListener("change", async () => {
    const f = importFileInput.files && importFileInput.files[0];
    importFileInput.value = "";
    if (!f) return;
    try {
      const parsed = JSON.parse(await f.text());
      const presets = Array.isArray(parsed.presets) ? parsed.presets : [];
      const schedules = Array.isArray(parsed.schedules) ? parsed.schedules : [];
      if (!presets.length && !schedules.length) {
        throw new Error("Empty backup");
      }
      if (!confirm(t("confirm_import_backup", { p: presets.length, s: schedules.length }))) return;
      const res = await apiFetch("api/backup/import", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ presets, schedules, mode: "merge" }),
      });
      toast(
        t("toast_backup_imported", { p: res.imported_presets || 0, s: res.imported_schedules || 0 }),
        "success",
        5000
      );
      await loadOverview();
    } catch (err) {
      toast(t("toast_backup_invalid", { msg: err.message }), "error", 6500);
    }
  });

  // Schedule Dry-Run Simulator
  $("#form-simulate").addEventListener("submit", async (e) => {
    e.preventDefault();
    const ts = $("#sim-datetime").value;
    if (!ts) return;
    const out = $("#sim-result");
    await withBusyButton($("#btn-run-sim"), t("btn_evaluating"), async () => {
      try {
        const res = await apiFetch("api/schedules/simulate", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ timestamp: ts }),
        });
        out.classList.remove("hidden");
        if (res.winning_schedule && res.target_preset) {
          const others = (res.matching_schedules || []).slice(1);
          const othersHtml = others.length
            ? `<div class="muted small mt-sm">${esc(t("sim_result_beats", { others: others.map((o) => `${o.name} (Prio ${o.priority})`).join(", ") }))}</div>`
            : "";
          out.innerHTML =
            t("sim_result_schedule", {
              schedule: esc(res.winning_schedule.name),
              prio: esc(res.winning_schedule.priority),
              icon: esc(res.target_preset.icon || "🎵"),
              preset: esc(res.target_preset.name),
            }) + othersHtml;
        } else if (res.target_preset) {
          out.innerHTML = t("sim_result_default", {
            icon: esc(res.target_preset.icon || "🎵"),
            preset: esc(res.target_preset.name),
          });
        } else {
          out.textContent = t("sim_result_none");
        }
      } catch (err) {
        toast(err.message, "error");
      }
    });
  });

  // Weekday chip toggle visual state
  document.body.addEventListener("change", (e) => {
    if (e.target.classList.contains("sc-weekday-cb")) {
      e.target.closest(".weekday-chip").classList.toggle("selected", e.target.checked);
    }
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
    const tBtn = e.target.closest("button");
    if (!tBtn) return;

    try {
      if (tBtn.classList.contains("btn-resume-schedule")) {
        await evaluateSchedulesNow(tBtn);
      } else if (tBtn.classList.contains("btn-apply-chime")) {
        const card = tBtn.closest("[data-chime-card]");
        const chimeId = tBtn.dataset.chimeId;
        const cameraId = tBtn.dataset.cameraId || null;
        const ringtoneId = card.querySelector(".chime-tone-select").value;
        const volume = Number(card.querySelector(".chime-vol-range").value);
        const repeatTimes = Number(card.querySelector(".chime-repeat-input").value);
        await withBusyButton(tBtn, t("btn_saving"), async () => {
          await apiFetch(`api/protect/chimes/${chimeId}/tone`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ camera_id: cameraId, ringtone_id: ringtoneId, volume, repeat_times: repeatTimes }),
          });
          toast(t("toast_chime_updated"), "success");
          await loadOverview();
        });
      } else if (tBtn.classList.contains("btn-test-chime")) {
        const card = tBtn.closest("[data-chime-card]");
        const chimeId = tBtn.dataset.chimeId;
        const ringtoneId = card.querySelector(".chime-tone-select").value || null;
        const volume = Number(card.querySelector(".chime-vol-range").value);
        await withBusyButton(tBtn, "🔔 …", async () => {
          await apiFetch(`api/protect/chimes/${chimeId}/test`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ ringtone_id: ringtoneId, volume, repeat_times: 1 }),
          });
          toast(t("toast_chime_tested"), "success");
        });
      } else if (tBtn.classList.contains("btn-apply-doorbell")) {
        const card = tBtn.closest("[data-doorbell-card]");
        const camId = tBtn.dataset.cameraId;
        const ringtoneId = card.querySelector(".db-tone-select").value || null;
        const ringVolume = Number(card.querySelector(".db-vol-range").value);
        const repeatTimes = Number(card.querySelector(".db-repeat-input").value) || 1;
        await withBusyButton(tBtn, t("btn_saving"), async () => {
          await apiFetch(`api/protect/doorbells/${camId}/tone`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ ringtone_id: ringtoneId, ring_volume: ringVolume, repeat_times: repeatTimes }),
          });
          toast(t("toast_doorbell_updated"), "success");
          await loadOverview();
        });
      } else if (tBtn.classList.contains("btn-play-protect-tone")) {
        await toggleProtectToneAudio(tBtn, tBtn.dataset.ringtoneId);
      } else if (tBtn.classList.contains("btn-chime-preview-tone")) {
        const chimeId = tBtn.dataset.chimeId;
        const chimeName = tBtn.dataset.chimeName || "Smart Chime";
        const rtId = tBtn.dataset.ringtoneId;
        const rtName = tBtn.dataset.ringtoneName || "Tone";
        await withBusyButton(tBtn, "…", async () => {
          await apiFetch(`api/protect/chimes/${chimeId}/test`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ ringtone_id: rtId, repeat_times: 1 }),
          });
          toast(t("toast_chime_preview", { tone: rtName, chime: chimeName }), "success");
        });
      } else if (tBtn.classList.contains("btn-del-protect-tone")) {
        const rtId = tBtn.dataset.ringtoneId;
        const rtName = tBtn.dataset.ringtoneName || rtId;
        if (!confirm(t("confirm_del_protect_tone", { name: rtName }))) return;
        await withBusyButton(tBtn, "…", async () => {
          try {
            await apiFetch(`api/protect/ringtones/${encodeURIComponent(rtId)}`, { method: "DELETE" });
            toast(t("toast_protect_tone_deleted", { name: rtName }), "info");
            await loadOverview();
          } catch (err) {
            if (err.message && err.message.includes("wird noch verwendet")) {
              if (!confirm(t("confirm_force_del_protect_tone", { msg: err.message }))) return;
              await apiFetch(`api/protect/ringtones/${encodeURIComponent(rtId)}?force=true`, { method: "DELETE" });
              toast(t("toast_protect_tone_forced", { name: rtName }), "warning");
              await loadOverview();
            } else {
              throw err;
            }
          }
        });
      } else if (tBtn.classList.contains("btn-preview-url")) {
        toggleQuickAudio(tBtn, tBtn.dataset.url);
      } else if (tBtn.classList.contains("btn-import-url")) {
        await withBusyButton(tBtn, t("btn_importing"), async () => {
          const created = await apiFetch("api/sounds/download-url", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ url: tBtn.dataset.url, title: tBtn.dataset.title }),
          });
          toast(t("toast_uploaded", { name: created.name }), "success");
          await loadOverview();
          openWaveformEditor(created.id);
        });
      } else if (tBtn.classList.contains("btn-play-sound")) {
        toggleQuickAudio(tBtn, `api/sounds/${tBtn.dataset.soundId}/stream?t=${Date.now()}`);
      } else if (tBtn.classList.contains("btn-edit-sound")) {
        openWaveformEditor(tBtn.dataset.soundId);
      } else if (tBtn.classList.contains("btn-push-sound")) {
        await pushSoundToProtect(tBtn.dataset.soundId, tBtn);
      } else if (tBtn.classList.contains("btn-del-sound")) {
        if (!confirm(t("confirm_del_sound"))) return;
        await withBusyButton(tBtn, null, async () => {
          await apiFetch(`api/sounds/${tBtn.dataset.soundId}`, { method: "DELETE" });
          toast(t("toast_sound_deleted"), "info");
          await loadOverview();
        });
      } else if (tBtn.classList.contains("btn-apply-preset")) {
        await withBusyButton(tBtn, t("btn_activating"), async () => {
          const res = await apiFetch(`api/presets/${tBtn.dataset.presetId}/apply`, { method: "POST" });
          if (res.errors && res.errors.length) {
            toast(t("toast_preset_partial", { msg: res.errors.join(" | ") }), "warning", 6000);
          } else {
            toast(t("toast_preset_applied", { name: res.preset.name }), "success");
          }
          await loadOverview();
        });
      } else if (tBtn.classList.contains("btn-edit-preset")) {
        const p = (state.overview.presets || []).find((x) => x.id === tBtn.dataset.presetId);
        if (p) openPresetModal(p);
      } else if (tBtn.classList.contains("btn-del-preset")) {
        if (!confirm(t("confirm_del_preset"))) return;
        await withBusyButton(tBtn, null, async () => {
          await apiFetch(`api/presets/${tBtn.dataset.presetId}`, { method: "DELETE" });
          toast(t("toast_preset_deleted"), "info");
          await loadOverview();
        });
      } else if (tBtn.classList.contains("btn-edit-schedule")) {
        const s = (state.overview.schedules || []).find((x) => x.id === tBtn.dataset.scheduleId);
        if (s) openScheduleModal(s);
      } else if (tBtn.classList.contains("btn-del-schedule")) {
        if (!confirm(t("confirm_del_schedule"))) return;
        await withBusyButton(tBtn, null, async () => {
          await apiFetch(`api/schedules/${tBtn.dataset.scheduleId}`, { method: "DELETE" });
          toast(t("toast_schedule_deleted"), "info");
          await loadOverview();
        });
      } else if (tBtn.dataset.quickSchedule) {
        openScheduleModal(null, tBtn.dataset.quickSchedule);
      }
    } catch (err) {
      toast(err.message, "error", 6500);
    }
  });

  // Editor Pointer Events (mouse + touch)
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
    await withBusyButton($("#btn-ed-save"), t("ed_btn_saving"), async () => {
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
        toast(t("toast_rendered"), "success");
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
  $("#btn-pr-snapshot").addEventListener("click", applyCurrentProtectSnapshotToPresetModal);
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
    await withBusyButton(btn, t("btn_saving"), async () => {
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
        toast(t("toast_preset_saved"), "success");
        await loadOverview();
      } catch (err) {
        toast(err.message, "error");
      }
    });
  });

  $("#form-schedule").addEventListener("submit", async (e) => {
    e.preventDefault();
    const weekdays = $$(".sc-weekday-cb:checked").map((cb) => Number(cb.value));
    const btn = e.target.querySelector("button[type=submit]");
    await withBusyButton(btn, t("btn_saving"), async () => {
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
            weekdays,
            priority: Number($("#sc-priority").value) || 10,
            enabled: $("#sc-enabled").checked,
          }),
        });
        closeModal("modal-schedule");
        toast(t("toast_schedule_saved"), "success");
        await loadOverview();
      } catch (err) {
        toast(err.message, "error");
      }
    });
  });

  loadOverview(true);
});
