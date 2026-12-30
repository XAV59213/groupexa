/**
 * Panneau latéral Groupexa (réservé aux administrateurs).
 * Web Component ES module sans étape de build, adapté aux thèmes clair/sombre HA.
 */

const TRANSLATIONS_URL = new URL("./translations.json", import.meta.url);
let _translationsPromise = null;

function loadTranslations() {
  if (!_translationsPromise) {
    _translationsPromise = fetch(TRANSLATIONS_URL.href, { cache: "no-cache" })
      .then((res) => (res.ok ? res.json() : {}))
      .catch(() => ({}));
  }
  return _translationsPromise;
}

const COLOR_PALETTE = [
  "#03a9f4",
  "#4caf50",
  "#ff9800",
  "#e91e63",
  "#9c27b0",
  "#009688",
  "#f44336",
  "#3f51b5",
  "#795548",
  "#607d8b",
];

const ICON_PRESETS = [
  "mdi:account-group",
  "mdi:home-heart",
  "mdi:flower",
  "mdi:broom",
  "mdi:account-multiple",
  "mdi:shield-account",
  "mdi:baby-face-outline",
  "mdi:briefcase",
  "mdi:key-variant",
  "mdi:star",
];


const GROUP_TEMPLATES = [
  { id: "family", cat: "people", nameKey: "tpl_family", icon: "mdi:home-heart", color: "#03a9f4", priority: 10, patterns: [/famill|family|parent|enfant|kid|maman|papa/i] },
  { id: "friends", cat: "people", nameKey: "tpl_friends", icon: "mdi:account-multiple", color: "#9c27b0", priority: 40, patterns: [/ami|friend|pote|copain/i] },
  { id: "neighbor", cat: "people", nameKey: "tpl_neighbor", icon: "mdi:home-group", color: "#009688", priority: 50, patterns: [/voisin|neighbor|neighbour/i] },
  { id: "doctor", cat: "people", nameKey: "tpl_doctor", icon: "mdi:stethoscope", color: "#e91e63", priority: 60, patterns: [/docteur|doctor|medecin|médecin|doc\b/i] },
  {
    id: "cleaner", cat: "people", nameKey: "tpl_cleaner", icon: "mdi:broom", color: "#ff9800", priority: 60,
    schedule: { enabled: true, start_date: "", end_date: "", windows: [{ days: [1], start: "09:00", end: "12:00" }] },
    patterns: [/menage|ménage|clean|aide[-_ ]?menag/i],
  },
  { id: "nurse", cat: "people", nameKey: "tpl_nurse", icon: "mdi:medical-bag", color: "#f44336", priority: 60, patterns: [/infirm|nurse|soin/i] },
  {
    id: "gardener", cat: "people", nameKey: "tpl_gardener", icon: "mdi:flower", color: "#4caf50", priority: 60,
    schedule: { enabled: true, start_date: "", end_date: "", windows: [{ days: [3], start: "14:00", end: "17:00" }] },
    patterns: [/jardin|garden|paysag/i],
  },
  {
    id: "guest", cat: "people", nameKey: "tpl_guest", icon: "mdi:key-variant", color: "#3f51b5", priority: 80,
    guestDays: 2,
    patterns: [/invite|invité|guest|visiteur|visitor/i],
  },
  { id: "tablets", cat: "tech", nameKey: "tpl_tablets", icon: "mdi:tablet-dashboard", color: "#607d8b", priority: 30, patterns: [/tablette|tablet|ipad|kiosk|wallpanel|ecran|écran|mural/i] },
  { id: "car", cat: "tech", nameKey: "tpl_car", icon: "mdi:car", color: "#795548", priority: 35, patterns: [/voiture|car\b|tesla|auto\b|vehicule|véhicule|bmw|renault|peugeot|volvo/i] },
  { id: "technical", cat: "tech", nameKey: "tpl_technical", icon: "mdi:robot-outline", color: "#455a64", priority: 90, patterns: [/mqtt|zigbee|z2m|esphome|frigate|node[-_ ]?red|backup|service|api|bot|tech|system|nodered|mosquitto/i] },
  { id: "custom", cat: "custom", nameKey: "tpl_custom", icon: "mdi:account-group", color: "#03a9f4", priority: 100, patterns: [] },
];

function detectTemplateMatches(tpl, users) {
  if (!tpl.patterns || !tpl.patterns.length || !Array.isArray(users)) return [];
  return users
    .filter((u) => !u.is_admin && tpl.patterns.some((re) => re.test(u.name || "")))
    .map((u) => u.id);
}

function gxInitials(name) {
  const parts = String(name || "?").replace(/[^\p{L}\p{N}\s]/gu, " ").trim().split(/\s+/).filter(Boolean);
  if (!parts.length) return "?";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

function renderAvatar(name, picture, size = 26) {
  if (picture) {
    return `<img class="gx-avatar" style="width:${size}px;height:${size}px" src="${escapeHtml(picture)}" alt="${escapeHtml(name)}" />`;
  }
  return `<span class="gx-avatar gx-avatar-txt" style="width:${size}px;height:${size}px;font-size:${Math.max(10, Math.round(size * 0.42))}px">${escapeHtml(gxInitials(name))}</span>`;
}

function cloneSchedule(sched) {
  const s = sched && typeof sched === "object" ? sched : {};
  return {
    enabled: Boolean(s.enabled),
    start_date: s.start_date || "",
    end_date: s.end_date || "",
    windows: Array.isArray(s.windows)
      ? s.windows.map((w) => ({
          days: Array.isArray(w.days) ? [...w.days] : [0, 1, 2, 3, 4],
          start: w.start || "09:00",
          end: w.end || "18:00",
        }))
      : [],
  };
}

function cloneNotifications(n) {
  const o = n && typeof n === "object" ? n : {};
  return {
    on_arrive: Boolean(o.on_arrive),
    on_leave: Boolean(o.on_leave),
    target_groups: new Set(Array.isArray(o.target_groups) ? o.target_groups : []),
    notify_services: new Set(Array.isArray(o.notify_services) ? o.notify_services : []),
    message_arrive: o.message_arrive || "",
    message_leave: o.message_leave || "",
  };
}

function cloneGuest(g) {
  const o = g && typeof g === "object" ? g : {};
  return {
    enabled: Boolean(o.enabled),
    expires_at: o.expires_at ? String(o.expires_at).slice(0, 16) : "",
    auto_delete: o.auto_delete !== false,
  };
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function formatSize(bytes) {
  if (!Number.isFinite(bytes)) return "";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function formatDate(iso, lang) {
  if (!iso) return "";
  try {
    const dt = new Date(iso);
    if (Number.isNaN(dt.getTime())) return iso;
    return new Intl.DateTimeFormat(lang || "en", {
      dateStyle: "short",
      timeStyle: "medium",
    }).format(dt);
  } catch {
    return iso;
  }
}

class GroupexaPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._hass = null;
    this._narrow = false;
    this._panel = null;
    this._i18n = {};
    this._state = null;
    this._loading = true;
    this._busy = false;
    this._activeTab = "home";
    this._historyRange = "24h";
    this._historyData = null;
    this._historyLoading = false;
    this._searchQuery = "";
    this._filterMode = "all";
    this._filterDash = "all";
    this._drag = null;
    this._lastCreatedInvite = null;
    this._wizard = null;
    this._bulk = null;
    this._tourStep = null;
    this._onKeyDownBound = (ev) => this._onKeyDown(ev);
    this._onPointerMoveBound = (ev) => this._onDragMove(ev);
    this._onPointerUpBound = (ev) => this._onDragEnd(ev);
    this._matrixMode = "group";
    this._matrixAxis = "views";
    this._selectedId = null;
    this._draft = null;
    this._dirty = false;
    this._modal = null;
    this._toast = null;
    this._toastTimer = null;
    this._previewUserId = null;
    this._previewData = null;
    this._previewLoading = false;
  }

  disconnectedCallback() {
    if (this._toastTimer) {
      clearTimeout(this._toastTimer);
      this._toastTimer = null;
    }
    this._cleanupDrag();
    window.removeEventListener("keydown", this._onKeyDownBound);
  }

  connectedCallback() {
    window.addEventListener("keydown", this._onKeyDownBound);
    loadTranslations().then((dict) => {
      this._i18n = dict || {};
      this._render();
    });
    this._render();
    if (this._hass && !this._state) {
      this._fetchState();
    }
  }

  set hass(hass) {
    const first = !this._hass;
    const prevLang = this._lang();
    this._hass = hass;
    const menuBtn = this.shadowRoot?.querySelector("ha-menu-button");
    if (menuBtn) {
      menuBtn.hass = hass;
      menuBtn.narrow = this._narrow;
    }
    if (first && this.isConnected) {
      this._fetchState();
    } else if (prevLang !== this._lang()) {
      this._render();
    }
  }

  set narrow(value) {
    const next = Boolean(value);
    if (next === this._narrow) return;
    const input = this.shadowRoot?.getElementById("gx-modal-input");
    const draftName = input ? input.value : null;
    const focused = input && this.shadowRoot.activeElement === input;
    this._narrow = next;
    if (this.isConnected) {
      this._render();
      const restored = this.shadowRoot.getElementById("gx-modal-input");
      if (restored && draftName !== null) {
        restored.value = draftName;
        if (focused) restored.focus();
      }
    }
  }

  set panel(value) {
    this._panel = value;
  }

  _lang() {
    const raw =
      this._hass?.language ||
      this._hass?.locale?.language ||
      navigator.language ||
      "en";
    const code = String(raw).toLowerCase().split("-")[0].split("_")[0];
    return ["fr", "en", "de", "es", "it", "nl"].includes(code) ? code : "en";
  }

  _panelTitle(panel) {
    if (!panel) return "";
    const localized = this._hass?.localize?.(`panel.${panel.title}`);
    return localized || panel.title || panel.url_path;
  }

  _t(key, vars = {}) {
    const lang = this._lang();
    const dict = this._i18n[lang] || this._i18n.en || {};
    let text = dict[key] ?? this._i18n.en?.[key] ?? key;
    for (const [k, v] of Object.entries(vars)) {
      text = text.replaceAll(`{${k}}`, String(v ?? ""));
    }
    return text;
  }

  _showToast(message, isError = false) {
    this._toast = { message, isError };
    if (this._toastTimer) clearTimeout(this._toastTimer);
    this._toastTimer = setTimeout(() => {
      this._toast = null;
      this._render();
    }, 5000);
    this._render();
  }

  async _callWS(payload) {
    if (!this._hass) throw new Error("Home Assistant not ready");
    return await this._hass.callWS(payload);
  }

  async _fetchState() {
    if (!this._hass) return;
    if (this._hass.user && !this._hass.user.is_admin) {
      this._loading = false;
      this._render();
      return;
    }
    this._loading = true;
    this._render();
    try {
      const state = await this._callWS({ type: "groupexa/state" });
      this._applyState(state);
      if (state && state.tour_seen === false && this._tourStep === null) {
        this._tourStep = 0;
      }
      if (this._activeTab === "home") {
        this._fetchHistory(this._historyRange);
      }
    } catch (err) {
      this._showToast(
        this._t("error_generic", { error: err?.message || String(err) }),
        true
      );
    } finally {
      this._loading = false;
      this._render();
    }
  }

  _applyState(state, selectEntryId = null) {
    this._state = state;
    const groups = state?.groups || [];
    if (selectEntryId && groups.some((g) => g.entry_id === selectEntryId)) {
      this._selectedId = selectEntryId;
    } else if (!groups.some((g) => g.entry_id === this._selectedId)) {
      this._selectedId = groups.length ? groups[0].entry_id : null;
    }
    this._resetDraftFromSelected();
  }

  _selectedGroup() {
    return (this._state?.groups || []).find(
      (g) => g.entry_id === this._selectedId
    );
  }

  _resetDraftFromSelected() {
    const group = this._selectedGroup();
    if (!group) {
      this._draft = null;
      this._dirty = false;
      return;
    }
    this._draft = {
      users: new Set(group.users || []),
      persons: new Set(group.persons || []),
      views: new Set(group.views || []),
      items: new Set(group.items || []),
      color: group.color || "#03a9f4",
      icon: group.icon || "mdi:account-group",
      schedule: cloneSchedule(group.schedule),
      notifications: cloneNotifications(group.notifications),
      guest: cloneGuest(group.guest),
      sidebar_managed: Boolean(group.sidebar_managed),
      sidebar_panels: new Set(group.sidebar_panels || []),
      default_panel_managed: Boolean(group.default_panel_managed),
      default_panel: group.default_panel || "",
      priority: Number.isFinite(Number(group.priority)) ? Number(group.priority) : 100,
    };
    this._dirty = false;
  }

  async _handleSync() {
    if (this._busy) return;
    this._busy = true;
    this._render();
    try {
      const res = await this._callWS({ type: "groupexa/sync" });
      this._applyState(res.state);
      const r = res.result || {};
      this._showToast(
        this._t("toast_synced", {
          updated: (r.updated || []).length,
          restored: (r.restored || []).length,
        })
      );
    } catch (err) {
      this._showToast(
        this._t("error_generic", { error: err?.message || String(err) }),
        true
      );
    } finally {
      this._busy = false;
      this._render();
    }
  }

  async _handleSaveGroup() {
    const group = this._selectedGroup();
    if (!group || !this._draft || this._busy) return;
    this._busy = true;
    this._render();
    try {
      const payload = {
        type: "groupexa/group/update",
        entry_id: group.entry_id,
        users: Array.from(this._draft.users),
        persons: Array.from(this._draft.persons),
        views: Array.from(this._draft.views),
        items: Array.from(this._draft.items),
        color: this._draft.color || "#03a9f4",
        icon: this._draft.icon || "mdi:account-group",
        schedule: {
          enabled: Boolean(this._draft.schedule?.enabled),
          start_date: this._draft.schedule?.start_date || null,
          end_date: this._draft.schedule?.end_date || null,
          windows: (this._draft.schedule?.windows || []).map((w) => ({
            days: w.days,
            start: w.start,
            end: w.end,
          })),
        },
        notifications: {
          on_arrive: Boolean(this._draft.notifications?.on_arrive),
          on_leave: Boolean(this._draft.notifications?.on_leave),
          target_groups: Array.from(this._draft.notifications?.target_groups || []),
          notify_services: Array.from(this._draft.notifications?.notify_services || []),
          message_arrive: this._draft.notifications?.message_arrive || "",
          message_leave: this._draft.notifications?.message_leave || "",
        },
        guest: {
          enabled: Boolean(this._draft.guest?.enabled),
          expires_at: this._draft.guest?.expires_at || null,
          auto_delete: this._draft.guest?.auto_delete !== false,
        },
        sidebar_managed: Boolean(this._draft.sidebar_managed),
        sidebar_panels: Array.from(this._draft.sidebar_panels),
        default_panel_managed: Boolean(this._draft.default_panel_managed),
        default_panel: this._draft.default_panel || "",
        priority: Number.isFinite(Number(this._draft.priority))
          ? Number(this._draft.priority)
          : 100,
      };
      if (group.is_admin_group) {
        delete payload.users;
        delete payload.persons;
        delete payload.guest;
      }
      const res = await this._callWS(payload);
      this._applyState(res.state, group.entry_id);
      this._showToast(this._t("toast_saved", { name: group.name }));
    } catch (err) {
      this._showToast(
        this._t("error_generic", { error: err?.message || String(err) }),
        true
      );
    } finally {
      this._busy = false;
      this._render();
    }
  }

  async _fetchPreview(userId) {
    if (!userId || !this._hass) return;
    this._previewUserId = userId;
    this._previewLoading = true;
    this._render();
    try {
      this._previewData = await this._callWS({
        type: "groupexa/preview",
        user_id: userId,
      });
    } catch (err) {
      this._previewData = null;
      this._showToast(
        this._t("error_generic", { error: err?.message || String(err) }),
        true
      );
    } finally {
      this._previewLoading = false;
      this._render();
    }
  }

  _formatExpiresIn(isoStr) {
    if (!isoStr) return "";
    const target = new Date(isoStr).getTime();
    if (Number.isNaN(target)) return "";
    const diffMin = Math.round((target - Date.now()) / 60000);
    if (diffMin <= 0) return this._t("guest_expired");
    const isFr = this._lang() === "fr";
    const days = Math.floor(diffMin / 1440);
    const hours = Math.floor((diffMin % 1440) / 60);
    const mins = diffMin % 60;
    let rel = "";
    if (days > 0) rel = days + (isFr ? " j " : "d ") + hours + "h";
    else if (hours > 0) rel = hours + "h " + mins + "m";
    else rel = mins + " min";
    return this._t("guest_expires_in", { rel: rel.trim() });
  }

  async _handleExport() {
    if (this._busy) return;
    try {
      const data = await this._callWS({ type: "groupexa/export" });
      const blob = new Blob([JSON.stringify(data, null, 2)], {
        type: "application/json",
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "groupexa-export-" + new Date().toISOString().slice(0, 10) + ".json";
      a.click();
      URL.revokeObjectURL(url);
      this._showToast(this._t("toast_exported"));
    } catch (err) {
      this._showToast(
        this._t("error_generic", { error: err?.message || String(err) }),
        true
      );
    }
  }

  async _handleImportFile(file) {
    if (!file || this._busy) return;
    try {
      const text = await file.text();
      const payload = JSON.parse(text);
      const res = await this._callWS({
        type: "groupexa/import",
        payload,
        dry_run: true,
      });
      this._modal = {
        type: "import",
        payload,
        preview: res.preview,
      };
      this._render();
    } catch (err) {
      this._showToast(
        this._t("error_generic", { error: err?.message || String(err) }),
        true
      );
    }
  }

  async _handleModalSubmit() {
    const modal = this._modal;
    if (!modal || this._busy) return;
    // Lire la saisie AVANT tout re-rendu (le re-rendu recrée le champ vide).
    const liveInput = this.shadowRoot?.getElementById("gx-modal-input");
    if (liveInput) modal.draft = liveInput.value;
    this._busy = true;
    this._render();
    try {
      if (modal.type === "create") {
        const name = String(modal.draft ?? "").trim();
        const res = await this._callWS({
          type: "groupexa/group/create",
          name,
        });
        this._modal = null;
        this._applyState(res.state, res.entry_id);
        this._activeTab = "groups";
        this._showToast(this._t("toast_created", { name }));
      } else if (modal.type === "rename") {
        const name = String(modal.draft ?? "").trim();
        const res = await this._callWS({
          type: "groupexa/group/rename",
          entry_id: modal.entry_id,
          name,
        });
        this._modal = null;
        this._applyState(res.state, modal.entry_id);
        this._showToast(this._t("toast_renamed", { name }));
      } else if (modal.type === "delete") {
        const res = await this._callWS({
          type: "groupexa/group/delete",
          entry_id: modal.entry_id,
        });
        this._modal = null;
        this._applyState(res.state);
        this._showToast(this._t("toast_deleted", { name: modal.name }));
      } else if (modal.type === "duplicate") {
        const name = String(modal.draft ?? "").trim();
        const res = await this._callWS({
          type: "groupexa/group/duplicate",
          entry_id: modal.entry_id,
          name,
        });
        this._modal = null;
        this._applyState(res.state, res.entry_id);
        this._showToast(this._t("toast_duplicated", { name }));
      } else if (modal.type === "import") {
        const res = await this._callWS({
          type: "groupexa/import",
          payload: modal.payload,
          dry_run: false,
        });
        this._modal = null;
        this._applyState(res.state);
        const p = res.preview || {};
        this._showToast(
          this._t("toast_imported", {
            created: (p.to_create || []).length,
            updated: (p.to_update || []).length,
          })
        );
      } else if (modal.type === "restore") {
        const res = await this._callWS({
          type: "groupexa/backups/restore",
          filename: modal.filename,
        });
        this._modal = null;
        this._applyState(res.state);
        this._showToast(
          this._t("toast_restored", { dashboard: modal.dashboard })
        );
      }
    } catch (err) {
      this._showToast(
        this._t("error_generic", { error: err?.message || String(err) }),
        true
      );
    } finally {
      this._busy = false;
      this._render();
    }
  }


  async _fetchHistory(range = "24h") {
    if (!this._hass || this._historyLoading) return;
    this._historyRange = range;
    this._historyLoading = true;
    try {
      this._historyData = await this._callWS({ type: "groupexa/history", range });
    } catch (_err) {
      this._historyData = { range, recorder_available: false, series: [] };
    } finally {
      this._historyLoading = false;
      this._render();
    }
  }

  _cleanupDrag() {
    window.removeEventListener("pointermove", this._onPointerMoveBound);
    window.removeEventListener("pointerup", this._onPointerUpBound);
    window.removeEventListener("pointercancel", this._onPointerUpBound);
    if (this._drag?.ghost) this._drag.ghost.remove();
    this._drag = null;
  }

  _startDrag(ev, member, label, fromEntryId) {
    if (ev.button && ev.button !== 0) return;
    ev.preventDefault();
    this._cleanupDrag();
    const ghost = document.createElement("div");
    ghost.textContent = label;
    Object.assign(ghost.style, {
      position: "fixed",
      left: ev.clientX + 12 + "px",
      top: ev.clientY + 12 + "px",
      padding: "6px 12px",
      borderRadius: "999px",
      background: "#03a9f4",
      color: "#fff",
      fontSize: "12px",
      fontWeight: "600",
      pointerEvents: "none",
      zIndex: "9999",
      boxShadow: "0 4px 12px rgba(0,0,0,0.25)",
    });
    document.body.appendChild(ghost);
    this._drag = { member, label, fromEntryId, ghost };
    this.shadowRoot?.querySelector(".drop-remove-zone")?.classList.add("visible");
    window.addEventListener("pointermove", this._onPointerMoveBound);
    window.addEventListener("pointerup", this._onPointerUpBound);
    window.addEventListener("pointercancel", this._onPointerUpBound);
  }

  _onDragMove(ev) {
    if (!this._drag) return;
    this._drag.ghost.style.left = ev.clientX + 12 + "px";
    this._drag.ghost.style.top = ev.clientY + 12 + "px";
    const root = this.shadowRoot;
    if (!root) return;
    root.querySelectorAll("[data-drop-group], [data-drop-remove]").forEach((el) => {
      const r = el.getBoundingClientRect();
      const inside = ev.clientX >= r.left && ev.clientX <= r.right && ev.clientY >= r.top && ev.clientY <= r.bottom;
      el.classList.toggle("drop-over", inside);
    });
  }

  async _onDragEnd(ev) {
    if (!this._drag) return;
    const { member, fromEntryId } = this._drag;
    const root = this.shadowRoot;
    let targetGroupId = undefined;
    if (root) {
      for (const el of root.querySelectorAll("[data-drop-group], [data-drop-remove]")) {
        const r = el.getBoundingClientRect();
        const inside = ev.clientX >= r.left && ev.clientX <= r.right && ev.clientY >= r.top && ev.clientY <= r.bottom;
        el.classList.remove("drop-over");
        if (inside) {
          targetGroupId = el.hasAttribute("data-drop-remove") ? null : el.dataset.dropGroup;
        }
      }
      root.querySelector(".drop-remove-zone")?.classList.remove("visible");
    }
    this._cleanupDrag();
    if (targetGroupId !== undefined && targetGroupId !== fromEntryId) {
      await this._moveMember(member, fromEntryId, targetGroupId);
    }
  }

  async _moveMember(member, fromEntryId, toEntryId) {
    if (this._busy) return;
    this._busy = true;
    this._render();
    try {
      const res = await this._callWS({
        type: "groupexa/member/move",
        member,
        from_entry_id: fromEntryId,
        to_entry_id: toEntryId,
      });
      this._applyState(res.state, this._selectedId);
      this._showToast(this._t("member_moved_toast"));
    } catch (err) {
      this._showToast(this._t("error_generic", { error: err?.message || String(err) }), true);
    } finally {
      this._busy = false;
      this._render();
    }
  }

  _renderPresenceSvg() {
    const data = this._historyData;
    const series = data?.series || [];
    if (!series.length) {
      return `<div class="muted-text">${escapeHtml(this._t("home_chart_empty"))}</div>`;
    }
    const width = 620;
    const height = 160;
    const padL = 28;
    const padR = 12;
    const padT = 14;
    const padB = 24;
    const plotW = width - padL - padR;
    const plotH = height - padT - padB;
    const maxVal = Math.max(1, ...series.flatMap((s) => s.buckets || [0]));

    const lines = series.map((s) => {
      const b = s.buckets || [];
      if (!b.length) return "";
      const pts = b.map((v, i) => {
        const x = padL + (b.length === 1 ? plotW : (i / (b.length - 1)) * plotW);
        const y = padT + plotH - (v / maxVal) * plotH;
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      });
      return `<polyline fill="none" stroke="${escapeHtml(s.color || "#03a9f4")}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round" points="${pts.join(" ")}" />`;
    }).join("");

    const gridYs = [0, Math.ceil(maxVal / 2), maxVal];
    const grid = gridYs.map((v) => {
      const y = padT + plotH - (v / maxVal) * plotH;
      return `<line x1="${padL}" y1="${y.toFixed(1)}" x2="${width - padR}" y2="${y.toFixed(1)}" stroke="rgba(127,127,127,0.2)" stroke-dasharray="3,3" />
              <text x="${padL - 6}" y="${(y + 4).toFixed(1)}" text-anchor="end" font-size="10" fill="currentColor" opacity="0.65">${v}</text>`;
    }).join("");

    const legend = series.map((s) => `
      <span class="chart-leg-item">
        <span class="chart-leg-dot" style="background:${escapeHtml(s.color || "#03a9f4")}"></span>
        ${escapeHtml(s.name)}
      </span>
    `).join("");

    return `
      <div class="svg-wrap">
        <svg viewBox="0 0 ${width} ${height}" class="presence-svg" role="img" aria-label="${escapeHtml(this._t("home_chart_title"))}">
          ${grid}
          ${lines}
          <text x="${padL}" y="${height - 6}" font-size="10" fill="currentColor" opacity="0.65">-${this._historyRange === "7d" ? "7j" : "24h"}</text>
          <text x="${width - padR}" y="${height - 6}" text-anchor="end" font-size="10" fill="currentColor" opacity="0.65">0h</text>
        </svg>
      </div>
      <div class="chart-legend">${legend}</div>
      ${data && data.recorder_available === false ? `<div class="hint" style="margin-top:6px">${escapeHtml(this._t("home_chart_no_recorder"))}</div>` : ""}
    `;
  }

  _renderHomeTab() {
    const groups = this._state?.groups || [];
    const tiles = groups.length
      ? groups.map((g) => {
          const members = g.members || [];
          const avs = members.slice(0, 5).map((m) => `
            <span class="home-ava ${m.state === "home" ? "home" : "away"}" title="${escapeHtml(m.name)}">
              ${renderAvatar(m.name, m.entity_picture, 28)}
            </span>
          `).join("");
          const extra = members.length > 5 ? `<span class="pill">+${members.length - 5}</span>` : "";
          const nextTxt = g.next_change ? `<div class="home-meta">${escapeHtml(this._t("home_next_switch", { when: formatDate(g.next_change, this._lang()) }))}</div>` : "";
          const guestTxt = g.guest?.enabled && g.guest?.expires_at
            ? `<span class="pill ${g.active ? "ok" : "warn"}">${escapeHtml(this._formatExpiresIn(g.guest.expires_at))}</span>`
            : "";
          const repairsTxt = g.repairs_count > 0
            ? `<span class="pill danger">${escapeHtml(this._t("home_repairs_badge", { count: g.repairs_count }))}</span>`
            : "";
          return `
            <div class="home-tile card" style="border-top: 4px solid ${escapeHtml(g.color || "#03a9f4")}">
              <div class="home-tile-head">
                <div class="home-tile-id">
                  <span class="group-badge-icon" style="background:${escapeHtml(g.color || "#03a9f4")}">
                    <ha-icon icon="${escapeHtml(g.icon || "mdi:account-group")}"></ha-icon>
                  </span>
                  <div>
                    <div class="home-tile-name">${escapeHtml(g.name)}</div>
                    <div class="home-meta">${g.present_count}/${g.member_count} · ${escapeHtml(g.active ? this._t("schedule_active") : this._t("schedule_inactive"))}</div>
                  </div>
                </div>
                <button type="button" class="btn small" data-open-group="${escapeHtml(g.entry_id)}">${escapeHtml(this._t("home_open_group"))}</button>
              </div>
              <div class="home-avatars">${avs}${extra}</div>
              <div class="home-pills">${guestTxt}${repairsTxt}</div>
              ${nextTxt}
            </div>
          `;
        }).join("")
      : `<div class="card muted-text">${escapeHtml(this._t("no_groups"))}</div>`;

    return `
      <div class="home-header">
        <div>
          <h2 style="margin:0">${escapeHtml(this._t("home_title"))}</h2>
          <div class="hint" style="margin:2px 0 0">${escapeHtml(this._t("home_subtitle"))}</div>
        </div>
        <div class="home-actions">
          <button type="button" class="btn primary" id="gx-open-wizard">${escapeHtml(this._t("home_new_wizard"))}</button>
          <button type="button" class="btn" id="gx-open-bulk">${escapeHtml(this._t("home_bulk_rules"))}</button>
        </div>
      </div>

      <div class="home-grid">${tiles}</div>

      <section class="card" style="margin-top:16px">
        <div class="chart-head">
          <h3 style="margin:0">${escapeHtml(this._t("home_chart_title"))}</h3>
          <div class="seg-btns">
            <button type="button" class="btn small ${this._historyRange === "24h" ? "primary" : ""}" data-hist-range="24h">${escapeHtml(this._t("home_chart_24h"))}</button>
            <button type="button" class="btn small ${this._historyRange === "7d" ? "primary" : ""}" data-hist-range="7d">${escapeHtml(this._t("home_chart_7d"))}</button>
          </div>
        </div>
        ${this._renderPresenceSvg()}
      </section>
    `;
  }

  _renderDefaultPanelSection() {
    if (!this._draft) return "";
    const panels = this._state?.sidebar_panels || [];
    const options = panels.map((p) => `
      <option value="${escapeHtml(p.url_path)}" ${this._draft.default_panel === p.url_path ? "selected" : ""}>
        ${escapeHtml(this._panelTitle(p))} (${escapeHtml(p.url_path)})
      </option>
    `).join("");

    return `
      <section class="card">
        <h3>${escapeHtml(this._t("section_default_panel"))}</h3>
        <div class="hint">${escapeHtml(this._t("default_panel_hint"))}</div>
        <label class="check-row">
          <input type="checkbox" id="gx-dp-managed" ${this._draft.default_panel_managed ? "checked" : ""} />
          <span class="check-label">${escapeHtml(this._t("default_panel_enable"))}</span>
        </label>
        ${this._draft.default_panel_managed ? `
          <div class="split" style="margin-top:10px">
            <div>
              <label class="field-label" for="gx-dp-select">${escapeHtml(this._t("default_panel_select"))}</label>
              <select id="gx-dp-select" class="text-input">
                <option value="">—</option>
                ${options}
              </select>
            </div>
            <div>
              <label class="field-label" for="gx-dp-priority">${escapeHtml(this._t("default_panel_priority"))}</label>
              <input type="number" id="gx-dp-priority" class="text-input" min="1" max="999" value="${escapeHtml(this._draft.priority ?? 100)}" />
            </div>
          </div>
        ` : ""}
        <div class="info-note" style="margin-top:10px">${escapeHtml(this._t("theme_limit_note"))}</div>
      </section>
    `;
  }

  _renderInvitesSection(selected) {
    const invites = (this._state?.invites || []).filter((inv) => inv.entry_id === selected.entry_id);
    const created = this._lastCreatedInvite && this._lastCreatedInvite.entry_id === selected.entry_id
      ? this._lastCreatedInvite
      : null;
    const fullUrl = created ? (window.location.origin + created.url_path) : "";

    const rows = invites.length
      ? invites.map((inv) => {
          const stKey = inv.used ? "invite_status_used" : inv.revoked ? "invite_status_revoked" : inv.expired ? "invite_status_expired" : "invite_status_active";
          const canRevoke = !inv.used && !inv.revoked && !inv.expired;
          return `
            <div class="invite-row">
              <span><code>${escapeHtml(inv.invite_id)}</code></span>
              <span class="pill ${canRevoke ? "ok" : ""}">${escapeHtml(this._t(stKey))}</span>
              <span class="sub-id">${escapeHtml(formatDate(inv.expires_at, this._lang()))}</span>
              ${canRevoke ? `<button type="button" class="btn small danger" data-revoke-invite="${escapeHtml(inv.invite_id)}">${escapeHtml(this._t("invite_revoke"))}</button>` : ""}
            </div>
          `;
        }).join("")
      : `<div class="muted-text">${escapeHtml(this._t("invites_empty"))}</div>`;

    return `
      <section class="card">
        <h3>${escapeHtml(this._t("section_invites"))}</h3>
        <div class="hint">${escapeHtml(this._t("invites_hint"))}</div>
        <div class="invite-form">
          <label class="field-inline">
            <span>${escapeHtml(this._t("invite_ttl"))}</span>
            <input type="number" id="gx-inv-ttl" class="text-input" style="width:90px" min="1" max="168" value="48" />
          </label>
          <label class="check-row"><input type="checkbox" id="gx-inv-local" checked /> <span class="check-label">${escapeHtml(this._t("invite_local_only"))}</span></label>
          <label class="check-row"><input type="checkbox" id="gx-inv-del" /> <span class="check-label">${escapeHtml(this._t("invite_delete_on_expiry"))}</span></label>
          <button type="button" class="btn primary small" id="gx-inv-create" ${this._busy ? "disabled" : ""}>${escapeHtml(this._t("invite_generate"))}</button>
        </div>
        ${created ? `
          <div class="invite-created">
            <div class="hint" style="margin:0 0 6px">${escapeHtml(this._t("invite_once_warning"))}</div>
            <div class="invite-link-row">
              <input type="text" readonly class="text-input" id="gx-inv-url" value="${escapeHtml(fullUrl)}" />
              <button type="button" class="btn small primary" id="gx-inv-copy">${escapeHtml(this._t("invite_copy"))}</button>
            </div>
          </div>
        ` : ""}
        <div class="invite-list" style="margin-top:10px">${rows}</div>
      </section>
    `;
  }

  _openWizard() {
    this._wizard = {
      step: 1,
      templateId: null,
      name: "",
      icon: "mdi:account-group",
      color: "#03a9f4",
      priority: 100,
      users: new Set(),
      persons: new Set(),
      views: new Set(),
      schedule: cloneSchedule(null),
      guest: cloneGuest(null),
    };
    this._modal = { type: "wizard" };
    this._render();
  }

  _applyWizardTemplate(tplId) {
    const tpl = GROUP_TEMPLATES.find((t) => t.id === tplId);
    if (!tpl || !this._wizard) return;
    const users = this._state?.users || [];
    const matched = detectTemplateMatches(tpl, users);
    this._wizard.templateId = tpl.id;
    this._wizard.name = tpl.id === "custom" ? "" : this._t(tpl.nameKey);
    this._wizard.icon = tpl.icon;
    this._wizard.color = tpl.color;
    this._wizard.priority = tpl.priority;
    this._wizard.users = new Set(matched);
    this._wizard.schedule = cloneSchedule(tpl.schedule || null);
    if (tpl.guestDays) {
      const exp = new Date(Date.now() + tpl.guestDays * 86400000).toISOString().slice(0, 16);
      this._wizard.guest = { enabled: true, expires_at: exp, auto_delete: false };
    } else {
      this._wizard.guest = cloneGuest(null);
    }
    this._wizard.step = 2;
    this._render();
  }

  _openBulkModal() {
    this._bulk = {
      entryIds: new Set((this._state?.groups || []).map((g) => g.entry_id)),
      targetType: "views",
      action: "add",
      values: new Set(),
      plan: null,
    };
    this._modal = { type: "bulk" };
    this._render();
  }


  _tourSteps() {
    return [
      { tab: "home", titleKey: "tour_1_title", bodyKey: "tour_1_body" },
      { tab: "groups", titleKey: "tour_2_title", bodyKey: "tour_2_body" },
      { tab: "matrix", titleKey: "tour_3_title", bodyKey: "tour_3_body" },
      { tab: "preview", titleKey: "tour_4_title", bodyKey: "tour_4_body" },
      { tab: "backups", titleKey: "tour_5_title", bodyKey: "tour_5_body" },
    ];
  }

  _startTour() {
    this._modal = null;
    this._tourStep = 0;
    this._activeTab = "home";
    this._render();
    this._focusDialog();
  }

  async _finishTour() {
    this._tourStep = null;
    this._render();
    try {
      await this._callWS({ type: "groupexa/tour/complete", seen: true });
      if (this._state) this._state.tour_seen = true;
    } catch (_err) {
      // ignore
    }
  }

  _focusDialog() {
    requestAnimationFrame(() => {
      const dlg = this.shadowRoot?.querySelector('[role="dialog"]');
      const focusable = dlg?.querySelector("button, input, select, textarea, [tabindex]:not([tabindex='-1'])");
      if (focusable && typeof focusable.focus === "function") focusable.focus();
    });
  }

  _onKeyDown(ev) {
    const root = this.shadowRoot;
    if (!root) return;
    const dlg = root.querySelector('[role="dialog"]');
    if (!dlg) return;
    if (ev.key === "Escape") {
      ev.preventDefault();
      if (this._tourStep !== null) {
        this._finishTour();
      } else if (this._modal) {
        this._modal = null;
        this._render();
      }
      return;
    }
    if (ev.key === "Tab") {
      const nodes = [...dlg.querySelectorAll("button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex='-1'])")];
      if (!nodes.length) return;
      const first = nodes[0];
      const last = nodes[nodes.length - 1];
      const active = root.activeElement;
      if (ev.shiftKey && (active === first || !dlg.contains(active))) {
        ev.preventDefault();
        last.focus();
      } else if (!ev.shiftKey && active === last) {
        ev.preventDefault();
        first.focus();
      }
    }
  }

  _renderTour() {
    if (this._tourStep === null) return "";
    const steps = this._tourSteps();
    const idx = Math.max(0, Math.min(this._tourStep, steps.length - 1));
    const step = steps[idx];
    const isLast = idx === steps.length - 1;
    return `
      <div class="modal-backdrop" id="gx-tour-backdrop">
        <div class="modal" role="dialog" aria-modal="true" aria-labelledby="gx-tour-title">
          <div class="tour-head">
            <span class="pill ok">${escapeHtml(this._t("tour_step_counter", { current: idx + 1, total: steps.length }))}</span>
            <button type="button" class="btn small" id="gx-tour-skip">${escapeHtml(this._t("tour_skip"))}</button>
          </div>
          <h3 id="gx-tour-title" style="margin:8px 0 6px">${escapeHtml(this._t(step.titleKey))}</h3>
          <p class="tour-body">${escapeHtml(this._t(step.bodyKey))}</p>
          <div class="modal-actions">
            ${idx > 0 ? `<button type="button" class="btn" id="gx-tour-prev">${escapeHtml(this._t("tour_prev"))}</button>` : ""}
            <button type="button" class="btn primary" id="gx-tour-next">${escapeHtml(this._t(isLast ? "tour_finish" : "tour_next"))}</button>
          </div>
        </div>
      </div>
    `;
  }

  _renderGroupsTab() {
    const groups = this._state?.groups || [];
    const users = this._state?.users || [];
    const persons = this._state?.persons || [];
    const dashboards = this._state?.dashboards || [];
    const selected = this._selectedGroup();

    const listHtml = groups.length
      ? groups
          .map((g) => {
            const active = g.entry_id === this._selectedId ? "active" : "";
            return `
              <div class="group-item ${active}" data-select="${escapeHtml(g.entry_id)}"${g.is_admin_group ? "" : ` data-drop-group="${escapeHtml(g.entry_id)}"`}>
                <div class="group-item-main">
                  <div class="group-name-row">
                    <span class="group-badge-icon" style="background:${escapeHtml(g.color || "#03a9f4")}">
                      <ha-icon icon="${escapeHtml(g.icon || "mdi:account-group")}"></ha-icon>
                    </span>
                    <div class="group-name">${escapeHtml(g.name)}</div>
                    ${g.schedule?.enabled ? `<span class="tag ${g.active !== false ? "ok" : "warn"}">${escapeHtml(this._t(g.active !== false ? "schedule_active_badge" : "schedule_inactive_badge"))}</span>` : ""}
                    ${g.guest?.enabled && g.guest?.expires_at ? `<span class="tag warn">${escapeHtml(this._formatExpiresIn(g.guest.expires_at))}</span>` : ""}
                  </div>
                  <div class="group-meta">
                    <span class="pill">${escapeHtml(
                      this._t("members_present", {
                        present: g.present_count,
                        total: g.member_count,
                      })
                    )}</span>
                    <span class="pill muted">${escapeHtml(
                      this._t("views_count", { count: (g.views || []).length })
                    )}</span>
                    ${(g.items || []).length ? `<span class="pill muted">${escapeHtml(this._t("items_count", { count: g.items.length }))}</span>` : ""}
                    <span class="pill ${g.sidebar_managed ? "" : "muted"}">${escapeHtml(
                      g.sidebar_managed
                        ? this._t("sidebar_count", {
                            count: (g.sidebar_panels || []).length,
                          })
                        : this._t("sidebar_unmanaged_pill")
                    )}</span>
                  </div>
                </div>
                <div class="group-actions">
                  <button class="icon-btn" data-duplicate="${escapeHtml(
                    g.entry_id
                  )}" title="${escapeHtml(this._t("btn_duplicate"))}">⧉</button>
                  ${g.is_admin_group ? `<button class="icon-btn" data-admin-delete="1" title="${escapeHtml(this._t("admin_group_delete"))}" aria-label="${escapeHtml(this._t("admin_group_delete"))}" aria-disabled="true" style="opacity:.55">🔒</button>` : `
                  <button class="icon-btn" data-rename="${escapeHtml(
                    g.entry_id
                  )}" title="${escapeHtml(this._t("btn_rename"))}">✎</button>
                  <button class="icon-btn danger" data-delete="${escapeHtml(
                    g.entry_id
                  )}" title="${escapeHtml(this._t("btn_delete"))}">✕</button>
                  `}
                </div>
              </div>
            `;
          })
          .join("")
      : `<div class="empty">${escapeHtml(this._t("no_groups"))}</div>`;

    let editorHtml = `<div class="empty">${escapeHtml(
      this._t("select_group")
    )}</div>`;

    if (selected && this._draft) {
      const q = (this._searchQuery || "").trim().toLowerCase();
      const fm = this._filterMode || "all";
      const matchText = (txt) => !q || String(txt || "").toLowerCase().includes(q);
      const matchManaged = (isChecked) => fm === "all" || (fm === "managed" ? isChecked : !isChecked);

      const otherGroups = groups.filter((g) => g.entry_id !== selected.entry_id && !g.is_admin_group);
      const renderMoveSelect = (memberId) => `
        <select class="move-select" data-move-member="${escapeHtml(memberId)}" aria-label="${escapeHtml(this._t("move_to"))}">
          <option value="">${escapeHtml(this._t("move_to"))}</option>
          ${otherGroups.map((og) => `<option value="${escapeHtml(og.entry_id)}">→ ${escapeHtml(og.name)}</option>`).join("")}
          <option value="__remove__">✕ ${escapeHtml(this._t("move_remove"))}</option>
        </select>
      `;

      const filteredUsers = users.filter((u) => matchText(u.name) && matchManaged(this._draft.users.has(u.id)));
      const usersHtml = filteredUsers.length
        ? filteredUsers
            .map((u) => {
              const checked = this._draft.users.has(u.id) ? "checked" : "";
              const badge = u.is_admin
                ? `<span class="tag">${escapeHtml(this._t("badge_admin"))}</span>`
                : "";
              const drag = checked
                ? `<span class="drag-handle" data-drag-member="${escapeHtml(u.id)}" data-drag-label="${escapeHtml(u.name)}" title="${escapeHtml(this._t("drag_hint"))}" aria-hidden="true">⠿</span>${renderMoveSelect(u.id)}`
                : "";
              return `
                <label class="check-row">
                  ${drag}
                  <input type="checkbox" data-kind="user" value="${escapeHtml(
                    u.id
                  )}" ${checked} />
                  ${renderAvatar(u.name, u.entity_picture, 26)}
                  <span class="check-label">${escapeHtml(u.name)}</span>
                  ${badge}
                </label>
              `;
            })
            .join("")
        : `<div class="muted-text">${escapeHtml(this._t("no_users"))}</div>`;

      const filteredPersons = persons.filter((p) => matchText(p.name) && matchManaged(this._draft.persons.has(p.entity_id)));
      const personsHtml = filteredPersons.length
        ? filteredPersons
            .map((p) => {
              const checked = this._draft.persons.has(p.entity_id)
                ? "checked"
                : "";
              const stateBadge =
                p.state === "home"
                  ? `<span class="tag ok">${escapeHtml(
                      this._t("badge_home")
                    )}</span>`
                  : `<span class="tag muted">${escapeHtml(
                      this._t("badge_away")
                    )}</span>`;
              const noUser = !p.user_id
                ? `<span class="tag warn">${escapeHtml(
                    this._t("badge_no_user")
                  )}</span>`
                : "";
              const drag = checked
                ? `<span class="drag-handle" data-drag-member="${escapeHtml(p.entity_id)}" data-drag-label="${escapeHtml(p.name)}" title="${escapeHtml(this._t("drag_hint"))}" aria-hidden="true">⠿</span>${renderMoveSelect(p.entity_id)}`
                : "";
              return `
                <label class="check-row">
                  ${drag}
                  <input type="checkbox" data-kind="person" value="${escapeHtml(
                    p.entity_id
                  )}" ${checked} />
                  ${renderAvatar(p.name, p.entity_picture, 26)}
                  <span class="check-label">${escapeHtml(p.name)}</span>
                  <span class="sub-id">${escapeHtml(p.entity_id)}</span>
                  ${stateBadge}
                  ${noUser}
                </label>
              `;
            })
            .join("")
        : `<div class="muted-text">${escapeHtml(this._t("no_persons"))}</div>`;

      const hasYaml = dashboards.some((d) => !d.editable);
      const dashboardsHtml = dashboards.length
        ? dashboards
            .map((d) => {
              const modeTag = d.editable
                ? `<span class="tag ok">${escapeHtml(
                    this._t("badge_storage")
                  )}</span>`
                : `<span class="tag warn">${escapeHtml(
                    this._t("badge_yaml")
                  )}</span>`;
              const viewsHtml = d.views.length
                ? d.views
                    .map((v) => {
                      const checked = this._draft.views.has(v.key)
                        ? "checked"
                        : "";
                      const disabled = d.editable ? "" : "disabled";
                      const sections = v.sections || [];
                      const directCards = v.cards || [];
                      const totalItems =
                        sections.length +
                        sections.reduce((acc, s) => acc + (s.cards || []).length, 0) +
                        directCards.length;
                      let treeHtml = "";
                      if (d.editable && totalItems > 0) {
                        const renderItemRow = (item, kindBadge, indent = false) => {
                          const ic = this._draft.items.has(item.key) ? "checked" : "";
                          const man = item.has_manual_visibility
                            ? `<span class="tag warn" title="${escapeHtml(this._t("items_manual_badge"))}">${escapeHtml(this._t("items_manual_badge"))}</span>`
                            : "";
                          return `
                            <label class="check-row item-row ${indent ? "indent" : ""}">
                              <input type="checkbox" data-kind="item" value="${escapeHtml(item.key)}" ${ic} />
                              <span class="tag muted">${escapeHtml(kindBadge)}</span>
                              <span class="check-label">${escapeHtml(item.title)}</span>
                              ${man}
                            </label>
                          `;
                        };
                        const parts = [];
                        for (const s of sections) {
                          parts.push(renderItemRow(s, this._t("items_section_badge"), false));
                          for (const c of s.cards || []) {
                            parts.push(renderItemRow(c, this._t("items_card_badge"), true));
                          }
                        }
                        for (const c of directCards) {
                          parts.push(renderItemRow(c, this._t("items_card_badge"), false));
                        }
                        const hasSelectedItem =
                          sections.some(
                            (s) =>
                              this._draft.items.has(s.key) ||
                              (s.cards || []).some((c) => this._draft.items.has(c.key))
                          ) || directCards.some((c) => this._draft.items.has(c.key));
                        treeHtml = `
                          <details class="items-tree" ${hasSelectedItem ? "open" : ""}>
                            <summary>${escapeHtml(this._t("items_toggle_label", { count: totalItems }))}</summary>
                            <div class="items-list">${parts.join("")}</div>
                          </details>
                        `;
                      }
                      return `
                        <div class="view-block">
                          <label class="check-row ${d.editable ? "" : "disabled"}">
                            <input type="checkbox" data-kind="view" value="${escapeHtml(
                              v.key
                            )}" ${checked} ${disabled} />
                            <span class="check-label">${escapeHtml(v.title)}</span>
                            <span class="sub-id">${escapeHtml(v.ref)}</span>
                          </label>
                          ${treeHtml}
                        </div>
                      `;
                    })
                    .join("")
                : `<div class="muted-text">${escapeHtml(
                    this._t("no_views")
                  )}</div>`;
              return `
                <div class="dash-card ${d.editable ? "" : "yaml"}">
                  <div class="dash-header">
                    <strong>${escapeHtml(d.title)}</strong>
                    <span class="sub-id">${escapeHtml(d.url_path)}</span>
                    ${modeTag}
                  </div>
                  <div class="dash-views">${viewsHtml}</div>
                </div>
              `;
            })
            .join("")
        : `<div class="muted-text">${escapeHtml(
            this._t("no_dashboards")
          )}</div>`;

      const yamlNote = hasYaml
        ? `<div class="hint">${escapeHtml(this._t("yaml_notice"))}</div>`
        : "";

      editorHtml = `
        <div class="editor-head">
          <div class="editor-title-wrap">
            <span class="group-badge-icon lg" style="background:${escapeHtml(this._draft.color || "#03a9f4")}">
              <ha-icon icon="${escapeHtml(this._draft.icon || "mdi:account-group")}"></ha-icon>
            </span>
            <div>
              <h2>${escapeHtml(selected.name)}</h2>
            ${
              this._dirty
                ? `<span class="dirty-badge">${escapeHtml(
                    this._t("unsaved_changes")
                  )}</span>`
                : ""
            }
            </div>
          </div>
          <div class="editor-head-actions">
            <button class="btn primary" id="gx-save" ${
              this._busy ? "disabled" : ""
            }>${escapeHtml(
        this._busy ? this._t("btn_saving") : this._t("btn_save")
      )}</button>
          </div>
        </div>

        <div class="filter-bar card">
          <input type="search" id="gx-search" class="text-input" aria-label="${escapeHtml(this._t("search_placeholder"))}" placeholder="${escapeHtml(this._t("search_placeholder"))}" value="${escapeHtml(this._searchQuery)}" />
          <div class="filter-pills">
            <button type="button" class="btn small ${this._filterMode === "all" ? "primary" : ""}" data-filter-mode="all">${escapeHtml(this._t("filter_all"))}</button>
            <button type="button" class="btn small ${this._filterMode === "managed" ? "primary" : ""}" data-filter-mode="managed">${escapeHtml(this._t("filter_managed"))}</button>
            <button type="button" class="btn small ${this._filterMode === "unmanaged" ? "primary" : ""}" data-filter-mode="unmanaged">${escapeHtml(this._t("filter_unmanaged"))}</button>
          </div>
        </div>

        <section class="card">
          <h3>${escapeHtml(this._t("section_members"))}</h3>
          <div class="hint">${escapeHtml(this._t("drag_hint"))}</div>
          ${selected.is_admin_group ? `
          <div class="admin-group-readonly">
            <p><strong><ha-icon icon="mdi:shield-account" style="vertical-align:middle"></ha-icon> ${escapeHtml(this._t("admin_group_managed"))}</strong></p>
            <div class="check-list">
              ${(selected.users || []).map((id) => {
                const u = users.find((x) => x.id === id);
                const name = u ? u.name : id;
                return `
                  <div class="check-row">
                    ${renderAvatar(name, u?.entity_picture, 26)}
                    <span class="check-label">${escapeHtml(name)}</span>
                  </div>`;
              }).join("")}
            </div>
            <p class="hint">${escapeHtml(this._t("admin_group_hint"))}</p>
          </div>
` : `
          <div class="split">
            <div>
              <h4>${escapeHtml(this._t("section_users"))}</h4>
              <div class="check-list">${usersHtml}</div>
            </div>
            <div>
              <h4>${escapeHtml(this._t("section_persons"))}</h4>
              <div class="check-list">${personsHtml}</div>
            </div>
          </div>
`}
        </section>

        <section class="card">
          <h3>${escapeHtml(this._t("section_views"))}</h3>
          ${yamlNote}
          <div class="dash-grid">${dashboardsHtml}</div>
        </section>

        ${this._renderAppearanceEditorSection()}
        ${(selected.missing_items || []).length ? `<div class="warning">${escapeHtml(this._t("missing_items_warning", { count: selected.missing_items.length }))}</div>` : ""}
        ${this._renderScheduleEditorSection()}
        ${selected.is_admin_group ? "" : this._renderGuestEditorSection()}
        ${this._renderNotificationsEditorSection()}
        ${this._renderSidebarEditorSection()}
        ${this._renderDefaultPanelSection()}
        ${this._renderInvitesSection(selected)}
      `;
    }

    return `
      <div class="layout">
        <aside class="sidebar-list card" aria-label="${escapeHtml(this._t("tab_groups"))}">
          ${listHtml}
          <div class="drop-remove-zone" data-drop-remove="1">${escapeHtml(this._t("drop_remove"))}</div>
          <div class="sidebar-tools">
            <button type="button" class="btn small" id="gx-export">${escapeHtml(this._t("btn_export"))}</button>
            <button type="button" class="btn small" id="gx-import-btn">${escapeHtml(this._t("btn_import"))}</button>
            <input type="file" id="gx-import-file" accept="application/json,.json" style="display:none" />
          </div>
        </aside>
        <div class="editor" role="region" aria-label="${escapeHtml(this._t("tab_groups"))}">${editorHtml}</div>
      </div>
    `;
  }

  _renderHeaderButton(id, icon, label, primary) {
    const disabled = this._busy ? "disabled" : "";
    const safeLabel = escapeHtml(label);
    if (this._narrow) {
      return '<button type="button" class="btn header-icon-btn ' + (primary ? "primary" : "") +
        '" id="' + id + '" title="' + safeLabel + '" aria-label="' + safeLabel + '" ' + disabled + ">" +
        '<ha-icon icon="' + icon + '" aria-hidden="true"></ha-icon></button>';
    }
    return '<button type="button" class="btn ' + (primary ? "primary" : "") +
      '" id="' + id + '" title="' + safeLabel + '" ' + disabled + ">" +
      (primary ? "+ " : "") + safeLabel + "</button>";
  }

  _renderAppearanceEditorSection() {
    const color = this._draft?.color || "#03a9f4";
    const icon = this._draft?.icon || "mdi:account-group";
    const swatches = COLOR_PALETTE.map(
      (c) =>
        `<button type="button" class="swatch-btn ${c.toLowerCase() === color.toLowerCase() ? "selected" : ""}" data-color="${c}" style="background:${c}" title="${c}"></button>`
    ).join("");
    const icons = ICON_PRESETS.map(
      (ic) =>
        `<button type="button" class="icon-choice ${ic === icon ? "selected" : ""}" data-icon="${ic}" title="${ic}"><ha-icon icon="${ic}"></ha-icon></button>`
    ).join("");

    return `
      <section class="card">
        <h3>${escapeHtml(this._t("section_appearance"))}</h3>
        <div class="split">
          <div>
            <h4>${escapeHtml(this._t("appearance_color"))}</h4>
            <div class="palette">
              ${swatches}
              <input type="color" id="gx-color-input" aria-label="${escapeHtml(this._t("appearance_color"))}" value="${escapeHtml(color)}" />
            </div>
          </div>
          <div>
            <h4>${escapeHtml(this._t("appearance_icon"))}</h4>
            <div class="icon-grid">${icons}</div>
            <input type="text" id="gx-icon-input" class="text-input" value="${escapeHtml(icon)}" placeholder="mdi:account-group" />
          </div>
        </div>
      </section>
    `;
  }

  _renderScheduleEditorSection() {
    const sched = this._draft?.schedule || cloneSchedule(null);
    const enabled = Boolean(sched.enabled);
    const windows = sched.windows || [];

    const windowsHtml = windows.length
      ? windows
          .map((w, idx) => {
            const days = new Set(w.days || []);
            const dayBtns = [0, 1, 2, 3, 4, 5, 6]
              .map(
                (d) =>
                  `<button type="button" class="day-btn ${days.has(d) ? "active" : ""}" data-sched-day="${idx}:${d}">${escapeHtml(this._t("day_" + d))}</button>`
              )
              .join("");
            return `
              <div class="sched-window">
                <div class="day-row">${dayBtns}</div>
                <div class="time-row">
                  <input type="time" data-sched-start="${idx}" value="${escapeHtml(w.start || "09:00")}" />
                  <span>→</span>
                  <input type="time" data-sched-end="${idx}" value="${escapeHtml(w.end || "18:00")}" />
                  <button type="button" class="btn small danger" data-sched-del="${idx}">${escapeHtml(this._t("schedule_remove_window"))}</button>
                </div>
              </div>
            `;
          })
          .join("")
      : `<div class="muted-text">${escapeHtml(this._t("schedule_no_windows"))}</div>`;

    const details = enabled
      ? `
        <div class="sched-body">
          <h4>${escapeHtml(this._t("schedule_period"))}</h4>
          <div class="date-row">
            <label>${escapeHtml(this._t("schedule_from"))} <input type="date" id="gx-sched-start-date" value="${escapeHtml(sched.start_date || "")}" /></label>
            <label>${escapeHtml(this._t("schedule_to"))} <input type="date" id="gx-sched-end-date" value="${escapeHtml(sched.end_date || "")}" /></label>
          </div>
          <div class="sched-win-head">
            <h4>${escapeHtml(this._t("schedule_windows"))}</h4>
            <button type="button" class="btn small" id="gx-sched-add">+ ${escapeHtml(this._t("schedule_add_window"))}</button>
          </div>
          <div class="sched-windows">${windowsHtml}</div>
        </div>
      `
      : "";

    return `
      <section class="card">
        <h3>${escapeHtml(this._t("section_schedule"))}</h3>
        <div class="hint">${escapeHtml(this._t("schedule_hint"))}</div>
        <label class="check-row">
          <input type="checkbox" id="gx-sched-enabled" ${enabled ? "checked" : ""} />
          <span class="check-label">${escapeHtml(this._t("schedule_enable"))}</span>
        </label>
        ${details}
      </section>
    `;
  }

  _renderPreviewTab() {
    const users = this._state?.users || [];
    if (!users.length) {
      return `<div class="card"><div class="empty">${escapeHtml(this._t("preview_no_users"))}</div></div>`;
    }
    const currentId = this._previewUserId || users[0].id;
    const userPills = users
      .map(
        (u) => `
        <button type="button" class="preview-user-btn ${u.id === currentId ? "active" : ""}" data-preview-user="${escapeHtml(u.id)}">
          ${renderAvatar(u.name, u.entity_picture, 24)}
          <span>${escapeHtml(u.name)}</span>
          ${u.is_admin ? `<span class="tag">${escapeHtml(this._t("badge_admin"))}</span>` : ""}
        </button>
      `
      )
      .join("");

    let contentHtml = "";
    if (this._previewLoading) {
      contentHtml = `<div class="empty">${escapeHtml(this._t("preview_loading"))}</div>`;
    } else if (this._previewData && this._previewData.user?.id === currentId) {
      const p = this._previewData;
      const adminBanner = p.is_admin
        ? `<div class="admin-banner"><strong>${escapeHtml(this._t("preview_admin_banner"))}</strong></div>`
        : "";
      const groupsHtml = (p.groups || []).length
        ? p.groups
            .map(
              (g) => `
              <span class="preview-group-chip" style="border-color:${escapeHtml(g.color || "#03a9f4")}">
                <span class="group-badge-icon sm" style="background:${escapeHtml(g.color || "#03a9f4")}">
                  <ha-icon icon="${escapeHtml(g.icon || "mdi:account-group")}"></ha-icon>
                </span>
                <span>${escapeHtml(g.name)}</span>
                <span class="tag ${g.active ? "ok" : "warn"}">${escapeHtml(this._t(g.active ? "schedule_active_badge" : "schedule_inactive_badge"))}</span>
              </span>
            `
            )
            .join("")
        : `<div class="muted-text">${escapeHtml(this._t("preview_no_groups"))}</div>`;

      const dashHtml = (p.dashboards || [])
        .map((d) => {
          const views = (d.views || [])
            .map((v) => {
              const items = [
                ...(v.sections || []).flatMap((s) => [
                  { ...s, kind: this._t("items_section_badge") },
                  ...(s.cards || []).map((c) => ({ ...c, kind: this._t("items_card_badge") })),
                ]),
                ...(v.cards || []).map((c) => ({ ...c, kind: this._t("items_card_badge") })),
              ];
              const itemsHtml = items.length
                ? `<div class="preview-items">${items
                    .map(
                      (it) =>
                        `<span class="tag ${it.visible ? "ok" : "muted"}">${it.visible ? "✓" : "✕"} ${escapeHtml(it.kind)}: ${escapeHtml(it.title)}</span>`
                    )
                    .join("")}</div>`
                : "";
              return `
                <div class="preview-view ${v.visible ? "vis" : "hid"}">
                  <div class="preview-view-head">
                    <span>${v.visible ? "✓" : "✕"} <strong>${escapeHtml(v.title)}</strong></span>
                    <span class="tag ${v.visible ? "ok" : "muted"}">${escapeHtml(this._t(v.visible ? "preview_visible" : "preview_hidden"))}</span>
                  </div>
                  ${itemsHtml}
                </div>
              `;
            })
            .join("");
          return `
            <div class="dash-card">
              <div class="dash-header"><strong>${escapeHtml(d.title)}</strong><span class="sub-id">${escapeHtml(d.url_path)}</span></div>
              <div class="dash-views">${views || `<div class="muted-text">${escapeHtml(this._t("no_views"))}</div>`}</div>
            </div>
          `;
        })
        .join("");

      const sb = p.sidebar || { managed: false, panels: [] };
      const sbPanels = (sb.panels || [])
        .map(
          (sp) =>
            `<span class="tag ${sp.visible ? "ok" : "muted"}">${sp.visible ? "✓" : "✕"} ${escapeHtml(this._panelTitle(sp))}</span>`
        )
        .join("");

      contentHtml = `
        ${adminBanner}
        <div class="preview-section">
          <h4>${escapeHtml(this._t("preview_groups_title"))}</h4>
          <div class="preview-groups">${groupsHtml}</div>
        </div>
        <div class="preview-section">
          <h4>${escapeHtml(this._t("preview_views_title"))}</h4>
          <div class="dash-grid">${dashHtml}</div>
        </div>
        <div class="preview-section">
          <h4>${escapeHtml(this._t("preview_sidebar_title"))}</h4>
          ${!sb.managed && !p.is_admin ? `<div class="hint">${escapeHtml(this._t("preview_sidebar_unmanaged"))}</div>` : ""}
          <div class="preview-items">${sbPanels}</div>
        </div>
      `;
    }

    return `
      <div class="card">
        <div class="hint">${escapeHtml(this._t("preview_intro"))}</div>
        <h4>${escapeHtml(this._t("preview_select_user"))}</h4>
        <div class="preview-user-bar">${userPills}</div>
        ${contentHtml}
      </div>
    `;
  }

  _renderGuestEditorSection() {
    const guest = this._draft?.guest || cloneGuest(null);
    const enabled = Boolean(guest.enabled);
    const details = enabled
      ? `
        <div class="sched-body">
          <div class="date-row">
            <label>${escapeHtml(this._t("guest_expires_at"))} <input type="datetime-local" id="gx-guest-expires" value="${escapeHtml(guest.expires_at || "")}" /></label>
          </div>
          <label class="check-row">
            <input type="checkbox" id="gx-guest-autodel" ${guest.auto_delete !== false ? "checked" : ""} />
            <span class="check-label">${escapeHtml(this._t("guest_auto_delete"))}</span>
          </label>
        </div>
      `
      : "";
    return `
      <section class="card">
        <h3>${escapeHtml(this._t("section_guest"))}</h3>
        <div class="hint">${escapeHtml(this._t("guest_hint"))}</div>
        <label class="check-row">
          <input type="checkbox" id="gx-guest-enabled" ${enabled ? "checked" : ""} />
          <span class="check-label">${escapeHtml(this._t("guest_enable"))}</span>
        </label>
        ${details}
      </section>
    `;
  }

  _renderNotificationsEditorSection() {
    const notif = this._draft?.notifications || cloneNotifications(null);
    const groups = this._state?.groups || [];
    const services = this._state?.notify_services || [];
    const enabled = notif.on_arrive || notif.on_leave;

    const targetGroupsHtml = groups
      .map(
        (g) => `
        <label class="check-row">
          <input type="checkbox" data-notif-group="${escapeHtml(g.entry_id)}" ${notif.target_groups.has(g.entry_id) ? "checked" : ""} />
          <span class="check-label">${escapeHtml(g.name)}</span>
        </label>
      `
      )
      .join("");

    const servicesHtml = services.length
      ? services
          .map(
            (s) => `
            <label class="check-row">
              <input type="checkbox" data-notif-svc="${escapeHtml(s)}" ${notif.notify_services.has(s) ? "checked" : ""} />
              <span class="check-label">${escapeHtml(s)}</span>
            </label>
          `
          )
          .join("")
      : "";

    const details = enabled
      ? `
        <div class="sched-body">
          <div class="split">
            <div>
              <h4>${escapeHtml(this._t("notif_target_groups"))}</h4>
              <div class="check-list">${targetGroupsHtml}</div>
            </div>
            ${servicesHtml ? `<div><h4>${escapeHtml(this._t("notif_services"))}</h4><div class="check-list">${servicesHtml}</div></div>` : ""}
          </div>
          <div class="split">
            <div>
              <h4>${escapeHtml(this._t("notif_msg_arrive"))}</h4>
              <input type="text" id="gx-notif-msg-arrive" class="text-input" value="${escapeHtml(notif.message_arrive)}" placeholder="{person} est arrivé(e) ({group})" />
            </div>
            <div>
              <h4>${escapeHtml(this._t("notif_msg_leave"))}</h4>
              <input type="text" id="gx-notif-msg-leave" class="text-input" value="${escapeHtml(notif.message_leave)}" placeholder="{person} est parti(e) ({group})" />
            </div>
          </div>
        </div>
      `
      : "";

    return `
      <section class="card">
        <h3>${escapeHtml(this._t("section_notifications"))}</h3>
        <div class="hint">${escapeHtml(this._t("notif_hint"))}</div>
        <label class="check-row">
          <input type="checkbox" id="gx-notif-arrive" ${notif.on_arrive ? "checked" : ""} />
          <span class="check-label">${escapeHtml(this._t("notif_on_arrive"))}</span>
        </label>
        <label class="check-row">
          <input type="checkbox" id="gx-notif-leave" ${notif.on_leave ? "checked" : ""} />
          <span class="check-label">${escapeHtml(this._t("notif_on_leave"))}</span>
        </label>
        ${details}
      </section>
    `;
  }

  _renderAuditTab() {
    const entries = this._state?.audit || [];
    const content = entries.length
      ? `
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>${escapeHtml(this._t("audit_col_date"))}</th>
                <th>${escapeHtml(this._t("audit_col_actor"))}</th>
                <th>${escapeHtml(this._t("audit_col_action"))}</th>
                <th>${escapeHtml(this._t("audit_col_target"))}</th>
              </tr>
            </thead>
            <tbody>
              ${entries
                .map(
                  (e) => `
                  <tr>
                    <td>${escapeHtml(formatDate(e.timestamp, this._lang()))}</td>
                    <td>${escapeHtml(e.actor_name || "system")}</td>
                    <td><span class="tag">${escapeHtml(e.action)}</span></td>
                    <td>${escapeHtml(e.target || "—")}</td>
                  </tr>
                `
                )
                .join("")}
            </tbody>
          </table>
        </div>
      `
      : `<div class="empty">${escapeHtml(this._t("audit_empty"))}</div>`;
    return `<div class="card"><div class="hint">${escapeHtml(this._t("audit_intro"))}</div>${content}</div>`;
  }

  _renderSidebarEditorSection() {
    const panels = this._state?.sidebar_panels || [];
    const allPanels = panels.filter((p) => !p.require_admin);
    const adminPanels = panels.filter((p) => p.require_admin);
    const managed = Boolean(this._draft?.sidebar_managed);

    const row = (p, adminOnly = false) => {
      const checked = !adminOnly && this._draft.sidebar_panels.has(p.url_path)
        ? "checked"
        : "";
      const iconHtml = p.icon
        ? '<ha-icon icon="' + escapeHtml(p.icon) + '" class="panel-icon"></ha-icon>'
        : "";
      return '<label class="check-row sidebar-check ' + (adminOnly ? "disabled" : "") + '">' +
        '<input type="checkbox" ' + (adminOnly ? "disabled" : 'data-kind="sidebar_panel"') +
        ' value="' + escapeHtml(p.url_path) + '" ' + checked + " />" +
        iconHtml +
        '<span class="sidebar-panel-text"><span class="check-label">' +
        escapeHtml(this._panelTitle(p)) + '</span><span class="sub-id">' +
        escapeHtml(p.url_path) + "</span>" +
        (adminOnly
          ? '<span class="sub-id sidebar-admin-note">' + escapeHtml(this._t("sidebar_admin_only")) + "</span>"
          : "") +
        "</span></label>";
    };

    let bodyHtml = "";
    if (!managed) {
      bodyHtml = '<div class="hint">' + escapeHtml(this._t("sidebar_unmanaged_hint")) + "</div>";
    } else {
      const checks = allPanels.length
        ? '<div class="sidebar-bulk">' +
          '<button type="button" class="btn" id="gx-sidebar-all" ' + (this._busy ? "disabled" : "") + ">" +
          escapeHtml(this._t("sidebar_check_all")) + "</button>" +
          '<button type="button" class="btn" id="gx-sidebar-none" ' + (this._busy ? "disabled" : "") + ">" +
          escapeHtml(this._t("sidebar_uncheck_all")) + "</button></div>" +
          '<div class="check-list">' + allPanels.map((p) => row(p)).join("") + "</div>"
        : '<div class="muted-text">' + escapeHtml(this._t("sidebar_no_panels")) + "</div>";
      const admins = adminPanels.length
        ? '<div class="sidebar-admin check-list">' + adminPanels.map((p) => row(p, true)).join("") + "</div>"
        : "";
      bodyHtml = '<div class="hint">' + escapeHtml(this._t("sidebar_managed_hint")) + "</div>" + checks + admins;
    }

    return '<section class="card">' +
      "<h3>" + escapeHtml(this._t("section_sidebar")) + "</h3>" +
      '<label class="sidebar-switch ' + (managed ? "enabled" : "") + '"><span>' +
      escapeHtml(this._t("sidebar_manage_toggle")) + "</span>" +
      '<input type="checkbox" role="switch" id="gx-sidebar-managed" aria-checked="' + managed + '" ' +
      (managed ? "checked" : "") + " /></label>" +
      '<p class="sidebar-rule">' + escapeHtml(this._t("sidebar_check_rule")) + "</p>" +
      bodyHtml + "</section>";
  }

  _renderMatrixTab() {
    const groups = this._state?.groups || [];
    const users = this._state?.users || [];
    const byGroup = this._matrixMode === "group";
    const isSidebarAxis = this._matrixAxis === "sidebar";
    const cols = byGroup ? groups : users;

    const toolbar = `
      <div class="matrix-toolbar">
        <div class="matrix-group">
          <button class="btn ${!isSidebarAxis ? "primary" : ""}" data-axis="views">${escapeHtml(
            this._t("matrix_axis_views")
          )}</button>
          <button class="btn ${isSidebarAxis ? "primary" : ""}" data-axis="sidebar">${escapeHtml(
            this._t("matrix_axis_sidebar")
          )}</button>
        </div>
        <div class="matrix-group">
          <button class="btn ${byGroup ? "primary" : ""}" data-matrix="group">${escapeHtml(
            this._t("matrix_by_group")
          )}</button>
          <button class="btn ${!byGroup ? "primary" : ""}" data-matrix="user">${escapeHtml(
            this._t("matrix_by_user")
          )}</button>
        </div>
      </div>
    `;

    const headCols = cols
      .map((c) => {
        if (byGroup) {
          return `<th><span class="matrix-head-cell"><span class="group-badge-icon sm" style="background:${escapeHtml(c.color || "#03a9f4")}"><ha-icon icon="${escapeHtml(c.icon || "mdi:account-group")}"></ha-icon></span>${escapeHtml(c.name)}</span></th>`;
        }
        const adminBadge = c.is_admin
          ? ` <span class="tag">${escapeHtml(this._t("badge_admin"))}</span>`
          : "";
        return `<th><span class="matrix-head-cell">${renderAvatar(c.name, c.entity_picture, 22)}${escapeHtml(c.name)}${adminBadge}</span></th>`;
      })
      .join("");

    if (isSidebarAxis) {
      const panels = this._state?.sidebar_panels || [];
      if (!panels.length) {
        return `<div class="card">${toolbar}<div class="empty">${escapeHtml(
          this._t("matrix_sidebar_empty")
        )}</div></div>`;
      }

      const anyGroupManagesSidebar = groups.some((g) => g.sidebar_managed);
      const bodyRows = panels
        .map((panel) => {
          const iconHtml = panel.icon
            ? `<ha-icon icon="${escapeHtml(panel.icon)}" class="panel-icon"></ha-icon> `
            : "";
          const statusClass = panel.require_admin
            ? ""
            : anyGroupManagesSidebar
              ? "ok"
              : "muted";
          const statusText = panel.require_admin
            ? this._t("badge_admin")
            : anyGroupManagesSidebar
              ? this._t("matrix_sidebar_managed")
              : this._t("matrix_sidebar_unmanaged");

          const cells = cols
            .map((c) => {
              let canSee = false;
              if (byGroup) {
                if (panel.require_admin) {
                  canSee = false;
                } else if (!c.sidebar_managed) {
                  canSee = true;
                } else {
                  canSee = (c.sidebar_panels || []).includes(panel.url_path);
                }
              } else {
                if (c.is_admin) {
                  canSee = true;
                } else if (panel.require_admin) {
                  canSee = false;
                } else if (c.sidebar_managed) {
                  canSee = (c.sidebar_visible_panels || []).includes(
                    panel.url_path
                  );
                } else {
                  canSee = true;
                }
              }
              return `<td class="cell-mark ${canSee ? "yes" : "no"}">${
                canSee ? "✓" : "—"
              }</td>`;
            })
            .join("");

          return `
            <tr>
              <td>
                ${iconHtml}<strong>${escapeHtml(this._panelTitle(panel))}</strong>
                <span class="sub-id">${escapeHtml(panel.url_path)}</span>
              </td>
              <td><span class="tag ${statusClass}">${escapeHtml(
                statusText
              )}</span></td>
              ${cells}
            </tr>
          `;
        })
        .join("");

      return `
        <div class="card">
          ${toolbar}
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>${escapeHtml(this._t("matrix_panel_col"))}</th>
                  <th>${escapeHtml(this._t("matrix_status_col"))}</th>
                  ${headCols}
                </tr>
              </thead>
              <tbody>${bodyRows}</tbody>
            </table>
          </div>
        </div>
      `;
    }

    const dashboards = (this._state?.dashboards || []).filter(
      (d) => d.editable
    );
    const rows = [];
    for (const d of dashboards) {
      for (const v of d.views || []) {
        rows.push({ dashboard: d, view: v });
      }
    }

    if (!rows.length) {
      return `<div class="card">${toolbar}<div class="empty">${escapeHtml(
        this._t("matrix_empty")
      )}</div></div>`;
    }

    const bodyRows = rows
      .map(({ dashboard, view }) => {
        const linkedIds = new Set(
          (view.linked_groups || []).map((g) => g.entry_id)
        );
        const managed = linkedIds.size > 0;
        let statusText = this._t("matrix_managed");
        let statusClass = "ok";
        if (!managed) {
          statusClass = "muted";
          if (view.visible_mode === "none") {
            statusText = this._t("matrix_unmanaged_none");
          } else if (view.visible_mode === "users") {
            statusText = this._t("matrix_unmanaged_custom");
          } else {
            statusText = this._t("matrix_unmanaged_all");
          }
        }
        const cells = cols
          .map((c) => {
            let canSee = false;
            if (byGroup) {
              canSee = linkedIds.has(c.entry_id);
            } else if (c.is_admin) {
              canSee = true;
            } else if (view.visible_mode === "all") {
              canSee = true;
            } else if (view.visible_mode === "users") {
              canSee = (view.visible_users || []).includes(c.id);
            }
            return `<td class="cell-mark ${canSee ? "yes" : "no"}">${
              canSee ? "✓" : "—"
            }</td>`;
          })
          .join("");
        return `
          <tr>
            <td>
              <strong>${escapeHtml(view.title)}</strong>
              <span class="sub-id">${escapeHtml(
                `${dashboard.title} · ${view.ref}`
              )}</span>
            </td>
            <td><span class="tag ${statusClass}">${escapeHtml(
          statusText
        )}</span></td>
            ${cells}
          </tr>
        `;
      })
      .join("");

    return `
      <div class="card">
        ${toolbar}
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>${escapeHtml(this._t("matrix_view_col"))}</th>
                <th>${escapeHtml(this._t("matrix_status_col"))}</th>
                ${headCols}
              </tr>
            </thead>
            <tbody>${bodyRows}</tbody>
          </table>
        </div>
      </div>
    `;
  }

  _renderBackupsTab() {
    const backups = this._state?.backups || [];
    const lang = this._lang();
    const content = backups.length
      ? `
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>${escapeHtml(this._t("backups_col_dashboard"))}</th>
                <th>${escapeHtml(this._t("backups_col_date"))}</th>
                <th>${escapeHtml(this._t("backups_col_file"))}</th>
                <th>${escapeHtml(this._t("backups_col_size"))}</th>
                <th>${escapeHtml(this._t("backups_col_action"))}</th>
              </tr>
            </thead>
            <tbody>
              ${backups
                .map(
                  (b) => `
                <tr>
                  <td><span class="tag ${
            b.kind === "sidebar" ? "warn" : "muted"
          }">${escapeHtml(
            b.kind === "sidebar"
              ? this._t("backup_kind_sidebar")
              : this._t("backup_kind_dashboard")
          )}</span> <strong>${escapeHtml(b.dashboard)}</strong></td>
                  <td>${escapeHtml(formatDate(b.saved_at, lang))}</td>
                  <td><code>${escapeHtml(b.filename)}</code></td>
                  <td>${escapeHtml(formatSize(b.size))}</td>
                  <td>
                    <button class="btn" data-restore="${escapeHtml(
                      b.filename
                    )}" data-dashboard="${escapeHtml(
                    b.dashboard
                  )}">${escapeHtml(this._t("btn_restore"))}</button>
                  </td>
                </tr>
              `
                )
                .join("")}
            </tbody>
          </table>
        </div>
      `
      : `<div class="empty">${escapeHtml(this._t("backups_empty"))}</div>`;

    return `
      <div class="card">
        <p class="hint">${escapeHtml(this._t("backups_intro"))}</p>
        ${content}
      </div>
    `;
  }

  _renderModal() {
    const m = this._modal;
    if (!m) return "";
    let title = "";
    let body = "";
    let confirmClass = "primary";

    if (m.type === "create") {
      title = this._t("modal_create_title");
      body = `
        <label class="field-label" for="gx-modal-input">${escapeHtml(
          this._t("modal_create_label")
        )}</label>
        <input id="gx-modal-input" class="text-input" type="text" placeholder="${escapeHtml(
          this._t("modal_create_placeholder")
        )}" value="${escapeHtml(m.draft ?? "")}" autofocus />
      `;
    } else if (m.type === "rename") {
      title = this._t("modal_rename_title");
      body = `
        <label class="field-label" for="gx-modal-input">${escapeHtml(
          this._t("modal_rename_label")
        )}</label>
        <input id="gx-modal-input" class="text-input" type="text" value="${escapeHtml(
          m.draft ?? m.name
        )}" autofocus />
      `;
    } else if (m.type === "duplicate") {
      title = this._t("modal_duplicate_title");
      body = `
        <label class="field-label" for="gx-modal-input">${escapeHtml(this._t("modal_duplicate_label"))}</label>
        <input id="gx-modal-input" class="input" type="text" value="${escapeHtml(m.draft ?? m.name + " (copie)")}" />
      `;
    } else if (m.type === "import") {
      title = this._t("modal_import_title");
      const p = m.preview || {};
      const c = p.to_create || [];
      const u = p.to_update || [];
      const un = p.unchanged || [];
      body =
        c.length || u.length
          ? `
            ${c.length ? `<p><strong>${escapeHtml(this._t("import_preview_create", { count: c.length }))}</strong> ${escapeHtml(c.join(", "))}</p>` : ""}
            ${u.length ? `<p><strong>${escapeHtml(this._t("import_preview_update", { count: u.length }))}</strong> ${escapeHtml(u.join(", "))}</p>` : ""}
            ${un.length ? `<p class="muted-text">${escapeHtml(this._t("import_preview_unchanged", { count: un.length }))}</p>` : ""}
          `
          : `<p class="muted-text">${escapeHtml(this._t("import_preview_empty"))}</p>`;
    } else if (m.type === "wizard" && this._wizard) {
      const w = this._wizard;
      title = this._t("wizard_title");
      const users = this._state?.users || [];
      if (w.step === 1) {
        const renderCat = (cat) => GROUP_TEMPLATES.filter((t) => t.cat === cat).map((tpl) => {
          const matches = detectTemplateMatches(tpl, users);
          return `
            <button type="button" class="tpl-card ${matches.length ? "suggested" : ""}" data-wiz-tpl="${escapeHtml(tpl.id)}">
              <span class="group-badge-icon" style="background:${escapeHtml(tpl.color)}">
                <ha-icon icon="${escapeHtml(tpl.icon)}"></ha-icon>
              </span>
              <span class="tpl-name">${escapeHtml(this._t(tpl.nameKey))}</span>
              ${matches.length ? `<span class="pill ok">${escapeHtml(this._t("wizard_suggested"))} · ${escapeHtml(this._t("wizard_detected_members", { count: matches.length }))}</span>` : ""}
            </button>
          `;
        }).join("");
        body = `
          <div class="hint">${escapeHtml(this._t("wizard_note"))}</div>
          <div class="wiz-step-lbl">${escapeHtml(this._t("wizard_step1"))}</div>
          <h4>${escapeHtml(this._t("wizard_cat_people"))}</h4>
          <div class="tpl-grid">${renderCat("people")}</div>
          <h4 style="margin-top:12px">${escapeHtml(this._t("wizard_cat_tech"))}</h4>
          <div class="tpl-grid">${renderCat("tech")}</div>
          <div style="margin-top:12px">${renderCat("custom")}</div>
        `;
      } else if (w.step === 2) {
        const userChecks = users.filter((u) => !u.is_admin).map((u) => `
          <label class="check-row">
            <input type="checkbox" data-wiz-user="${escapeHtml(u.id)}" ${w.users.has(u.id) ? "checked" : ""} />
            <span class="check-label">${escapeHtml(u.name)}</span>
          </label>
        `).join("");
        const allViews = (this._state?.dashboards || []).filter((d) => d.editable).flatMap((d) => (d.views || []).map((v) => ({ key: v.key, label: d.title + " / " + v.title })));
        const viewChecks = allViews.map((v) => `
          <label class="check-row">
            <input type="checkbox" data-wiz-view="${escapeHtml(v.key)}" ${w.views.has(v.key) ? "checked" : ""} />
            <span class="check-label">${escapeHtml(v.label)}</span>
          </label>
        `).join("");
        body = `
          <div class="wiz-step-lbl">${escapeHtml(this._t("wizard_step2"))}</div>
          <label class="field-label">${escapeHtml(this._t("modal_create_label"))}</label>
          <input type="text" id="gx-wiz-name" class="text-input" value="${escapeHtml(w.name)}" placeholder="${escapeHtml(this._t("modal_create_placeholder"))}" />
          <div class="split" style="margin-top:10px">
            <div><h4>${escapeHtml(this._t("section_users"))}</h4><div class="check-list">${userChecks || "—"}</div></div>
            <div><h4>${escapeHtml(this._t("section_views"))}</h4><div class="check-list">${viewChecks || "—"}</div></div>
          </div>
        `;
      } else {
        body = `
          <div class="wiz-step-lbl">${escapeHtml(this._t("wizard_step3"))}</div>
          <p><strong>${escapeHtml(w.name)}</strong> (${escapeHtml(w.icon)}, ${escapeHtml(w.color)})</p>
          <p>${escapeHtml(this._t("section_users"))}: ${w.users.size} · ${escapeHtml(this._t("section_views"))}: ${w.views.size}</p>
          ${w.schedule?.enabled ? `<p>${escapeHtml(this._t("section_schedule"))}: ✓</p>` : ""}
          ${w.guest?.enabled ? `<p>${escapeHtml(this._t("section_guest"))}: ${escapeHtml(w.guest.expires_at)}</p>` : ""}
        `;
      }
      return `
        <div class="modal-backdrop" id="gx-modal-backdrop">
          <div class="modal modal-wide" role="dialog" aria-modal="true" aria-label="${escapeHtml(title)}">
            <h3>${escapeHtml(title)}</h3>
            <div class="modal-body">${body}</div>
            <div class="modal-actions">
              <button class="btn" id="gx-modal-cancel">${escapeHtml(this._t("btn_cancel"))}</button>
              ${w.step > 1 ? `<button class="btn" id="gx-wiz-back">${escapeHtml(this._t("wizard_back"))}</button>` : ""}
              ${w.step === 2 ? `<button class="btn primary" id="gx-wiz-next">${escapeHtml(this._t("wizard_next"))}</button>` : ""}
              ${w.step === 3 ? `<button class="btn primary" id="gx-wiz-create" ${this._busy ? "disabled" : ""}>${escapeHtml(this._t("wizard_create"))}</button>` : ""}
            </div>
          </div>
        </div>
      `;
    } else if (m.type === "bulk" && this._bulk) {
      const b = this._bulk;
      title = this._t("bulk_title");
      const groupChecks = (this._state?.groups || []).map((g) => `
        <label class="check-row">
          <input type="checkbox" data-bulk-group="${escapeHtml(g.entry_id)}" ${b.entryIds.has(g.entry_id) ? "checked" : ""} />
          <span class="check-label">${escapeHtml(g.name)}</span>
        </label>
      `).join("");
      let valueChoices = [];
      if (b.targetType === "views") {
        valueChoices = (this._state?.dashboards || []).filter((d) => d.editable).flatMap((d) => (d.views || []).map((v) => ({ v: v.key, l: d.title + " / " + v.title })));
      } else if (b.targetType === "sidebar" || b.targetType === "default_panel") {
        valueChoices = (this._state?.sidebar_panels || []).map((p) => ({ v: p.url_path, l: this._panelTitle(p) + " (" + p.url_path + ")" }));
      }
      const valChecks = valueChoices.map((c) => `
        <label class="check-row">
          <input type="checkbox" data-bulk-val="${escapeHtml(c.v)}" ${b.values.has(c.v) ? "checked" : ""} />
          <span class="check-label">${escapeHtml(c.l)}</span>
        </label>
      `).join("");
      const planHtml = b.plan
        ? (b.plan.filter((p) => p.changed).length
            ? b.plan.filter((p) => p.changed).map((p) => `<div class="bulk-diff"><strong>${escapeHtml(p.name)}</strong>: ✓</div>`).join("")
            : `<div class="muted-text">${escapeHtml(this._t("bulk_plan_empty"))}</div>`)
        : "";
      return `
        <div class="modal-backdrop" id="gx-modal-backdrop">
          <div class="modal modal-wide" role="dialog" aria-modal="true" aria-label="${escapeHtml(title)}">
            <h3>${escapeHtml(title)}</h3>
            <div class="modal-body">
              <div class="split">
                <div><h4>${escapeHtml(this._t("bulk_groups"))}</h4><div class="check-list">${groupChecks}</div></div>
                <div>
                  <label class="field-label">${escapeHtml(this._t("bulk_target"))}</label>
                  <select id="gx-bulk-target" class="text-input">
                    <option value="views" ${b.targetType === "views" ? "selected" : ""}>${escapeHtml(this._t("bulk_target_views"))}</option>
                    <option value="sidebar" ${b.targetType === "sidebar" ? "selected" : ""}>${escapeHtml(this._t("bulk_target_sidebar"))}</option>
                    <option value="default_panel" ${b.targetType === "default_panel" ? "selected" : ""}>${escapeHtml(this._t("bulk_target_default_panel"))}</option>
                  </select>
                  <label class="field-label" style="margin-top:8px">${escapeHtml(this._t("bulk_action"))}</label>
                  <select id="gx-bulk-action" class="text-input">
                    <option value="add" ${b.action === "add" ? "selected" : ""}>${escapeHtml(this._t("bulk_action_add"))}</option>
                    <option value="remove" ${b.action === "remove" ? "selected" : ""}>${escapeHtml(this._t("bulk_action_remove"))}</option>
                    <option value="set" ${b.action === "set" ? "selected" : ""}>${escapeHtml(this._t("bulk_action_set"))}</option>
                  </select>
                  <h4 style="margin-top:10px">${escapeHtml(this._t("bulk_values"))}</h4>
                  <div class="check-list" style="max-height:160px;overflow:auto">${valChecks || "—"}</div>
                </div>
              </div>
              ${planHtml ? `<div style="margin-top:12px">${planHtml}</div>` : ""}
            </div>
            <div class="modal-actions">
              <button class="btn" id="gx-modal-cancel">${escapeHtml(this._t("btn_cancel"))}</button>
              <button class="btn" id="gx-bulk-preview">${escapeHtml(this._t("bulk_preview"))}</button>
              <button class="btn primary" id="gx-bulk-apply" ${!b.plan || this._busy ? "disabled" : ""}>${escapeHtml(this._t("bulk_apply"))}</button>
            </div>
          </div>
        </div>
      `;
    } else if (m.type === "delete") {
      title = this._t("modal_delete_title");
      body = `<p>${escapeHtml(
        this._t("modal_delete_body", { name: m.name })
      )}</p>`;
      confirmClass = "danger";
    } else if (m.type === "restore") {
      title = this._t("modal_restore_title");
      body = `<p>${escapeHtml(
        this._t("modal_restore_body", {
          filename: m.filename,
          dashboard: m.dashboard,
        })
      )}</p>`;
      confirmClass = "danger";
    }

    return `
      <div class="modal-backdrop" id="gx-modal-backdrop">
        <div class="modal" role="dialog" aria-modal="true" aria-label="${escapeHtml(title)}">
          <h3>${escapeHtml(title)}</h3>
          <div class="modal-body">${body}</div>
          <div class="modal-actions">
            <button class="btn" id="gx-modal-cancel">${escapeHtml(
              this._t("btn_cancel")
            )}</button>
            <button class="btn ${confirmClass}" id="gx-modal-confirm" ${
      this._busy ? "disabled" : ""
    }>${escapeHtml(this._t("btn_confirm"))}</button>
          </div>
        </div>
      </div>
    `;
  }

  _render() {
    const isAdmin = !this._hass?.user || Boolean(this._hass.user.is_admin);
    let bodyHtml = "";
    if (!isAdmin) {
      bodyHtml = `
        <div class="card empty">
          <h2>${escapeHtml(this._t("admin_only_title"))}</h2>
          <p>${escapeHtml(this._t("admin_only_body"))}</p>
        </div>
      `;
    } else if (this._loading && !this._state) {
      bodyHtml = `<div class="card empty">${escapeHtml(
        this._t("loading")
      )}</div>`;
    } else if (this._activeTab === "home") {
      bodyHtml = this._renderHomeTab();
    } else if (this._activeTab === "matrix") {
      bodyHtml = this._renderMatrixTab();
    } else if (this._activeTab === "preview") {
      bodyHtml = this._renderPreviewTab();
    } else if (this._activeTab === "backups") {
      bodyHtml = this._renderBackupsTab();
    } else if (this._activeTab === "audit") {
      bodyHtml = this._renderAuditTab();
    } else {
      bodyHtml = this._renderGroupsTab();
    }

    const toastHtml = this._toast
      ? `<div class="toast ${
          this._toast.isError ? "error" : "ok"
        }">${escapeHtml(this._toast.message)}</div>`
      : "";

    this.shadowRoot.innerHTML = `
      <style>
        :host {
          display: block;
          width: 100%;
          min-height: 100vh;
          background: var(--primary-background-color, #fafafa);
          color: var(--primary-text-color, #212121);
          font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif);
          box-sizing: border-box;
          --gx-safe-top: max(var(--safe-area-inset-top, 0px), env(safe-area-inset-top, 0px));
          --gx-safe-bottom: max(var(--safe-area-inset-bottom, 0px), env(safe-area-inset-bottom, 0px));
          --gx-safe-left: var(--safe-area-content-inset-left, max(var(--safe-area-inset-left, 0px), env(safe-area-inset-left, 0px)));
          --gx-safe-right: var(--safe-area-content-inset-right, max(var(--safe-area-inset-right, 0px), env(safe-area-inset-right, 0px)));
        }
        * { box-sizing: border-box; }
        .topbar {
          position: -webkit-sticky;
          position: sticky;
          top: 0;
          z-index: 20;
          width: 100%;
          flex-shrink: 0;
          padding-top: var(--gx-safe-top);
          padding-left: var(--gx-safe-left);
          padding-right: var(--gx-safe-right);
          background-color: var(--primary-background-color, #fafafa);
          background-image: linear-gradient(
            var(--app-header-background-color, var(--primary-background-color, #fafafa)),
            var(--app-header-background-color, var(--primary-background-color, #fafafa))
          );
          color: var(--app-header-text-color, var(--primary-text-color, #212121));
          border-bottom: var(--app-header-border-bottom, 1px solid var(--divider-color, rgba(127, 127, 127, 0.25)));
          box-shadow: var(--app-header-box-shadow, none);
          isolation: isolate;
        }
        .app-toolbar {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 8px;
          width: 100%;
          min-height: var(--header-height, 56px);
          padding: 0 16px;
        }
        .topbar.narrow .app-toolbar {
          min-height: 56px;
          height: 56px;
          padding: 0 4px;
          gap: 4px;
        }
        .topbar-left {
          display: flex;
          align-items: center;
          gap: 10px;
          flex: 1 1 auto;
          min-width: 0;
          overflow: hidden;
        }
        .topbar-left ha-menu-button {
          display: flex;
          align-items: center;
          justify-content: center;
          flex: 0 0 48px;
          width: 48px;
          height: 48px;
          color: inherit;
        }
        .topbar-title { flex: 1 1 auto; min-width: 0; overflow: hidden; }
        .topbar h1, .topbar .subtitle {
          display: block;
          overflow: hidden;
          white-space: nowrap;
          text-overflow: ellipsis;
        }
        .topbar h1 { margin: 0; font-size: 20px; font-weight: 500; line-height: 24px; }
        .topbar .subtitle { font-size: 12px; line-height: 16px; opacity: 0.85; }
        .topbar.narrow .subtitle { display: none; }
        .topbar-actions {
          display: flex;
          align-items: center;
          gap: 8px;
          flex: 0 0 auto;
        }
        .topbar.narrow .topbar-actions { gap: 0; }
        .container {
          max-width: 1280px;
          margin: 0 auto;
          padding: 16px calc(20px + var(--gx-safe-right)) calc(40px + var(--gx-safe-bottom)) calc(20px + var(--gx-safe-left));
        }
        .topbar.narrow + .container {
          padding-left: calc(12px + var(--gx-safe-left));
          padding-right: calc(12px + var(--gx-safe-right));
        }
        .warning {
          background: rgba(255, 152, 0, 0.14);
          border-left: 4px solid var(--warning-color, #ff9800);
          border-radius: 8px;
          padding: 10px 14px;
          margin-bottom: 16px;
          font-size: 13px;
          line-height: 1.4;
        }
        .tabs { flex-wrap: wrap; 
          display: flex;
          gap: 6px;
          border-bottom: 1px solid var(--divider-color, #e0e0e0);
          margin-bottom: 16px;
        }
        .tab {
          background: transparent;
          border: none;
          border-bottom: 2px solid transparent;
          padding: 10px 16px;
          cursor: pointer;
          color: var(--secondary-text-color, #666);
          font-size: 14px;
          font-weight: 500;
        }
        .tab.active {
          color: var(--primary-color, #03a9f4);
          border-bottom-color: var(--primary-color, #03a9f4);
        }
        .btn {
          border: 1px solid var(--divider-color, #ccc);
          background: var(--card-background-color, #fff);
          color: var(--primary-text-color, #212121);
          border-radius: 8px;
          padding: 7px 14px;
          font-size: 13px;
          font-weight: 500;
          cursor: pointer;
        }
        .btn:disabled { opacity: 0.5; cursor: not-allowed; }
        .btn.primary {
          background: var(--primary-color, #03a9f4);
          border-color: var(--primary-color, #03a9f4);
          color: #fff;
        }
        .btn.danger {
          background: var(--error-color, #db4437);
          border-color: var(--error-color, #db4437);
          color: #fff;
        }
        .topbar .btn {
          background: rgba(255, 255, 255, 0.16);
          border-color: rgba(255, 255, 255, 0.35);
          color: inherit;
        }
        .topbar .btn.primary {
          background: #fff;
          border-color: #fff;
          color: var(--primary-color, #03a9f4);
        }
        .topbar .btn {
          display: inline-flex;
          align-items: center;
          justify-content: center;
          white-space: nowrap;
        }
        .topbar .header-icon-btn,
        .topbar .header-icon-btn.primary {
          width: 48px;
          height: 48px;
          padding: 0;
          border: 0;
          border-radius: 50%;
          background: transparent;
          color: inherit;
          --mdc-icon-size: 24px;
        }
        .topbar .header-icon-btn:hover { background: rgba(127, 127, 127, 0.15); }
        .topbar button:focus-visible {
          outline: 2px solid currentColor;
          outline-offset: -3px;
        }
        .sidebar-switch {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 12px;
          padding: 12px;
          margin-bottom: 12px;
          border: 1px solid var(--divider-color, #ccc);
          border-radius: 10px;
          background: var(--secondary-background-color, var(--primary-background-color, #fafafa));
          cursor: pointer;
          font-size: 15px;
          font-weight: 600;
          line-height: 1.4;
        }
        .sidebar-switch.enabled { border-color: var(--primary-color, #03a9f4); }
        .sidebar-switch input {
          appearance: none;
          -webkit-appearance: none;
          position: relative;
          flex: 0 0 48px;
          width: 48px;
          height: 28px;
          margin: 0;
          border-radius: 999px;
          background: var(--disabled-color, #888);
          cursor: pointer;
          transition: background 0.15s;
        }
        .sidebar-switch input::after {
          content: "";
          position: absolute;
          top: 3px;
          left: 3px;
          width: 22px;
          height: 22px;
          border-radius: 50%;
          background: #fff;
          box-shadow: 0 1px 3px rgba(0, 0, 0, 0.35);
          transition: transform 0.15s;
        }
        .sidebar-switch input:checked { background: var(--primary-color, #03a9f4); }
        .sidebar-switch input:checked::after { transform: translateX(20px); }
        .sidebar-switch input:focus-visible {
          outline: 3px solid var(--primary-text-color, #212121);
          outline-offset: 3px;
        }
        .sidebar-rule {
          margin: 0 0 10px;
          color: var(--primary-text-color, #212121);
          font-weight: 600;
          font-size: 14px;
          line-height: 1.4;
        }
        .sidebar-bulk { display: flex; flex-wrap: wrap; gap: 8px; margin: 12px 0; }
        .sidebar-check { flex-wrap: nowrap; min-width: 0; }
        .sidebar-check input, .sidebar-check ha-icon { flex-shrink: 0; }
        .sidebar-panel-text { display: flex; flex: 1; align-items: baseline; gap: 2px 8px; flex-wrap: wrap; min-width: 0; overflow-wrap: anywhere; }
        .sidebar-admin { margin-top: 16px; border-top: 1px solid var(--divider-color, #e0e0e0); padding-top: 12px; }
        .sidebar-admin-note { flex-basis: 100%; }
        .editor { min-width: 0; }
        .layout > * { min-width: 0; }
        .card {

          background: var(--card-background-color, #fff);
          border: 1px solid var(--divider-color, #e0e0e0);
          border-radius: 12px;
          padding: 16px;
          margin-bottom: 16px;
        }
        .layout {
          display: grid;
          grid-template-columns: 300px 1fr;
          gap: 16px;
          align-items: start;
        }
        @media (max-width: 860px) {
          .layout { grid-template-columns: 1fr; }
        }
        .group-item {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 8px;
          padding: 10px 12px;
          border-radius: 8px;
          cursor: pointer;
          border: 1px solid transparent;
          margin-bottom: 6px;
        }
        .group-item:hover { background: rgba(127, 127, 127, 0.08); }
        .group-item.active {
          border-color: var(--primary-color, #03a9f4);
          background: rgba(3, 169, 244, 0.1);
        }
        .group-name { font-weight: 600; font-size: 15px; }
        .group-meta { display: flex; gap: 6px; margin-top: 4px; flex-wrap: wrap; }
        .pill, .tag {
          display: inline-block;
          font-size: 11px;
          padding: 2px 8px;
          border-radius: 999px;
          background: rgba(3, 169, 244, 0.15);
          color: var(--primary-text-color);
        }
        .pill.muted, .tag.muted { background: rgba(127, 127, 127, 0.15); color: var(--secondary-text-color); }
        .tag.ok { background: rgba(76, 175, 80, 0.18); color: var(--success-color, #2e7d32); }
        .tag.warn { background: rgba(255, 152, 0, 0.2); color: var(--warning-color, #e65100); }
        .group-actions { display: flex; gap: 4px; }
        .icon-btn {
          border: none;
          background: transparent;
          color: var(--secondary-text-color);
          cursor: pointer;
          padding: 4px 6px;
          border-radius: 6px;
          font-size: 14px;
        }
        .icon-btn:hover { background: rgba(127, 127, 127, 0.15); }
        .icon-btn.danger:hover { color: var(--error-color, #db4437); }
        .editor-head {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 12px;
          margin-bottom: 12px;
        }
        .editor-head h2 { margin: 0; font-size: 20px; }
        .dirty-badge {
          font-size: 12px;
          color: var(--warning-color, #e65100);
          font-weight: 500;
        }
        h3 { margin: 0 0 12px; font-size: 16px; }
        h4 { margin: 0 0 8px; font-size: 13px; color: var(--secondary-text-color); text-transform: uppercase; letter-spacing: 0.04em; }
        .split { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
        @media (max-width: 700px) { .split { grid-template-columns: 1fr; } }
        .check-list { display: flex; flex-direction: column; gap: 6px; }
        .check-row {
          display: flex;
          align-items: center;
          gap: 8px;
          padding: 6px 8px;
          border-radius: 6px;
          cursor: pointer;
          flex-wrap: wrap;
        }
        .check-row:hover { background: rgba(127, 127, 127, 0.07); }
        .check-row.disabled { opacity: 0.6; cursor: not-allowed; }
        .sub-id { font-size: 12px; color: var(--secondary-text-color); }
        .dash-grid { display: flex; flex-direction: column; gap: 12px; }
        .dash-card {
          border: 1px solid var(--divider-color, #e0e0e0);
          border-radius: 10px;
          padding: 12px;
        }
        .dash-card.yaml { opacity: 0.78; }
        .dash-header { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; flex-wrap: wrap; }
        .dash-views { display: flex; flex-direction: column; gap: 4px; padding-left: 4px; }
        .hint, .muted-text { font-size: 13px; color: var(--secondary-text-color); margin: 0 0 12px; }
        .empty { text-align: center; padding: 28px 16px; color: var(--secondary-text-color); }
        .panel-icon { --mdc-icon-size: 18px; vertical-align: middle; color: var(--secondary-text-color); }
        .toggle-row { margin-bottom: 10px; }
        .matrix-group { display: flex; gap: 6px; flex-wrap: wrap; }
        .matrix-toolbar { justify-content: space-between; flex-wrap: wrap; display: flex; gap: 8px; margin-bottom: 12px; }
        .table-wrap { overflow-x: auto; }
        table { width: 100%; border-collapse: collapse; font-size: 13px; }
        th, td {
          text-align: left;
          padding: 9px 10px;
          border-bottom: 1px solid var(--divider-color, #e0e0e0);
        }
        .cell-mark { text-align: center; font-weight: 600; }
        .cell-mark.yes { color: var(--success-color, #2e7d32); }
        .cell-mark.no { color: var(--secondary-text-color); opacity: 0.45; }
        .toast {
          position: fixed;
          bottom: calc(20px + var(--gx-safe-bottom));
          right: calc(20px + var(--gx-safe-right));
          max-width: calc(100% - 32px);
          padding: 12px 16px;
          border-radius: 10px;
          color: #fff;
          background: var(--success-color, #2e7d32);
          box-shadow: 0 4px 16px rgba(0, 0, 0, 0.25);
          z-index: 100;
          font-size: 13px;
        }
        .toast.error { background: var(--error-color, #db4437); }
        .modal-backdrop {
          position: fixed;
          inset: 0;
          background: rgba(0, 0, 0, 0.48);
          display: flex;
          align-items: center;
          justify-content: center;
          z-index: 50;
          padding: 16px;
        }
        .modal {
          background: var(--card-background-color, #fff);
          color: var(--primary-text-color);
          border-radius: 12px;
          padding: 20px;
          width: 100%;
          max-width: 420px;
          box-shadow: 0 12px 32px rgba(0, 0, 0, 0.3);
        }
        .modal h3 { margin-top: 0; }
        .field-label { display: block; font-size: 13px; margin-bottom: 6px; }
        .text-input {
          width: 100%;
          padding: 9px 10px;
          border-radius: 8px;
          border: 1px solid var(--divider-color, #ccc);
          background: var(--primary-background-color, #fafafa);
          color: var(--primary-text-color);
          font-size: 14px;
        }
        .modal-actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 16px; }
        .gx-avatar { border-radius: 50%; object-fit: cover; flex-shrink: 0; display: inline-flex; align-items: center; justify-content: center; }
        .gx-avatar-txt { background: var(--primary-color, #03a9f4); color: #fff; font-weight: 600; }
        .group-name-row, .editor-title-wrap, .matrix-head-cell { display: inline-flex; align-items: center; gap: 8px; flex-wrap: wrap; }
        .group-badge-icon { width: 26px; height: 26px; border-radius: 50%; display: inline-flex; align-items: center; justify-content: center; color: #fff; flex-shrink: 0; --mdc-icon-size: 16px; }
        .group-badge-icon.sm { width: 20px; height: 20px; --mdc-icon-size: 13px; }
        .group-badge-icon.lg { width: 34px; height: 34px; --mdc-icon-size: 20px; }
        .palette { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
        .swatch-btn { width: 26px; height: 26px; border-radius: 50%; border: 2px solid transparent; cursor: pointer; padding: 0; }
        .swatch-btn.selected { border-color: var(--primary-text-color, #000); transform: scale(1.12); }
        .icon-grid { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 8px; }
        .icon-choice { width: 34px; height: 34px; border-radius: 8px; border: 1px solid var(--divider-color, #ccc); background: transparent; color: var(--primary-text-color); cursor: pointer; display: inline-flex; align-items: center; justify-content: center; }
        .icon-choice.selected { border-color: var(--primary-color, #03a9f4); background: rgba(3, 169, 244, 0.14); color: var(--primary-color, #03a9f4); }
        .text-input { width: 100%; max-width: 260px; padding: 7px 10px; border-radius: 8px; border: 1px solid var(--divider-color, #ccc); background: var(--card-background-color, #fff); color: var(--primary-text-color); box-sizing: border-box; }
        .view-block { border-bottom: 1px solid var(--divider-color, rgba(127, 127, 127, 0.15)); padding-bottom: 4px; margin-bottom: 4px; }
        .items-tree { margin: 2px 0 6px 24px; font-size: 13px; }
        .items-tree summary { cursor: pointer; color: var(--secondary-text-color, #666); padding: 2px 0; }
        .items-list { display: flex; flex-direction: column; gap: 2px; padding-top: 4px; }
        .item-row.indent { padding-left: 20px; }
        .sched-body { margin-top: 10px; display: flex; flex-direction: column; gap: 10px; }
        .date-row { display: flex; gap: 14px; flex-wrap: wrap; align-items: center; }
        .date-row input[type="date"], .time-row input[type="time"] { padding: 5px 8px; border-radius: 6px; border: 1px solid var(--divider-color, #ccc); background: var(--card-background-color, #fff); color: var(--primary-text-color); }
        .sched-win-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
        .sched-windows { display: flex; flex-direction: column; gap: 8px; }
        .sched-window { padding: 10px; border-radius: 8px; border: 1px solid var(--divider-color, rgba(127, 127, 127, 0.25)); display: flex; flex-direction: column; gap: 8px; }
        .day-row { display: flex; gap: 4px; flex-wrap: wrap; }
        .day-btn { padding: 4px 8px; border-radius: 6px; border: 1px solid var(--divider-color, #ccc); background: transparent; color: var(--primary-text-color); cursor: pointer; font-size: 12px; }
        .day-btn.active { background: var(--primary-color, #03a9f4); color: #fff; border-color: var(--primary-color, #03a9f4); }
        .time-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
        .btn.small { padding: 4px 10px; font-size: 12px; }
        .preview-user-bar { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 16px; }
        .preview-user-btn { display: inline-flex; align-items: center; gap: 8px; padding: 6px 12px; border-radius: 999px; border: 1px solid var(--divider-color, #ccc); background: transparent; color: var(--primary-text-color); cursor: pointer; }
        .preview-user-btn.active { border-color: var(--primary-color, #03a9f4); background: rgba(3, 169, 244, 0.14); font-weight: 600; }
        .admin-banner { padding: 10px 14px; border-radius: 8px; background: rgba(76, 175, 80, 0.14); border: 1px solid rgba(76, 175, 80, 0.35); margin-bottom: 14px; }
        .preview-section { margin-top: 14px; }
        .preview-groups, .preview-items { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 6px; }
        .preview-group-chip { display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px; border-radius: 999px; border: 1px solid var(--divider-color, #ccc); }
        .preview-view { padding: 6px 8px; border-radius: 6px; margin-bottom: 6px; background: rgba(127, 127, 127, 0.06); }
        .preview-view.hid { opacity: 0.65; }
        .preview-view-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; }

        .home-header { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 14px; }
        .home-actions { display: flex; gap: 8px; flex-wrap: wrap; }
        .home-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 12px; }
        .home-tile { display: flex; flex-direction: column; gap: 10px; }
        .home-tile-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
        .home-tile-id { display: flex; align-items: center; gap: 10px; min-width: 0; }
        .home-tile-name { font-weight: 600; font-size: 15px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
        .home-meta { font-size: 12px; color: var(--secondary-text-color, #666); }
        .home-avatars { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
        .home-ava.away { opacity: 0.45; filter: grayscale(100%); }
        .home-pills { display: flex; gap: 6px; flex-wrap: wrap; }
        .pill.danger { background: rgba(244, 67, 54, 0.16); color: var(--error-color, #c62828); }
        .chart-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 10px; flex-wrap: wrap; }
        .seg-btns { display: flex; gap: 6px; }
        .svg-wrap { width: 100%; overflow-x: auto; }
        .presence-svg { width: 100%; height: auto; max-height: 180px; display: block; }
        .chart-legend { display: flex; gap: 12px; flex-wrap: wrap; margin-top: 8px; font-size: 12px; }
        .chart-leg-item { display: inline-flex; align-items: center; gap: 5px; }
        .chart-leg-dot { width: 10px; height: 10px; border-radius: 50%; display: inline-block; }
        .filter-bar { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; padding: 10px 12px; }
        .filter-bar input { flex: 1; min-width: 180px; }
        .filter-pills { display: flex; gap: 6px; flex-wrap: wrap; }
        .drag-handle { cursor: grab; user-select: none; touch-action: none; padding: 2px 6px; color: var(--secondary-text-color); font-size: 15px; }
        .move-select { font-size: 11px; padding: 2px 6px; border-radius: 6px; border: 1px solid var(--divider-color, #ccc); background: var(--card-background-color, #fff); color: var(--primary-text-color); max-width: 130px; }
        .drop-over { outline: 2px dashed var(--primary-color, #03a9f4) !important; background: rgba(3, 169, 244, 0.12) !important; }
        .drop-remove-zone { display: none; margin-top: 10px; padding: 10px; border-radius: 8px; border: 2px dashed var(--error-color, #e53935); color: var(--error-color, #e53935); text-align: center; font-size: 12px; font-weight: 600; }
        .drop-remove-zone.visible { display: block; }
        .info-note { font-size: 12px; padding: 8px 10px; border-radius: 8px; background: rgba(3, 169, 244, 0.1); color: var(--primary-text-color); }
        .invite-form { display: flex; flex-direction: column; gap: 8px; margin-top: 8px; }
        .field-inline { display: flex; align-items: center; gap: 8px; font-size: 13px; }
        .invite-created { margin-top: 10px; padding: 10px; border-radius: 8px; background: rgba(76, 175, 80, 0.12); border: 1px solid rgba(76, 175, 80, 0.35); }
        .invite-link-row { display: flex; gap: 8px; align-items: center; }
        .invite-list { display: flex; flex-direction: column; gap: 6px; }
        .invite-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 12px; padding: 6px 8px; border-radius: 6px; background: rgba(127, 127, 127, 0.06); }
        .modal-wide { max-width: 640px; width: 92vw; }
        .tpl-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(155px, 1fr)); gap: 8px; }
        .tpl-card { display: flex; flex-direction: column; align-items: flex-start; gap: 6px; padding: 10px; border-radius: 10px; border: 1px solid var(--divider-color, #ccc); background: var(--card-background-color, #fff); color: var(--primary-text-color); cursor: pointer; text-align: left; }
        .tpl-card.suggested { border-color: var(--primary-color, #03a9f4); background: rgba(3, 169, 244, 0.08); }
        .tpl-name { font-size: 13px; font-weight: 600; }
        .wiz-step-lbl { font-size: 12px; font-weight: 600; color: var(--primary-color, #03a9f4); margin-bottom: 8px; }
        .bulk-diff { font-size: 12px; padding: 4px 8px; border-radius: 6px; background: rgba(76, 175, 80, 0.12); margin-bottom: 4px; }


        /* Accessibilité AA, contrastes, focus visible & reduced-motion (0.6.0) */
        :host {
          --gx-accent: #006494;
          --gx-accent-hover: #004e75;
          --gx-muted: #4b5563;
        }
        .topbar { background: var(--gx-accent) !important; color: #fff !important; }
        .topbar .subtitle { color: rgba(255, 255, 255, 0.94) !important; }
        .btn.primary, .hdr-btn.primary { background: var(--gx-accent) !important; color: #fff !important; border-color: var(--gx-accent) !important; }
        .btn.primary:hover, .hdr-btn.primary:hover { background: var(--gx-accent-hover) !important; }
        .hdr-btn { color: #fff !important; background: rgba(0, 0, 0, 0.22) !important; border: 1px solid rgba(255, 255, 255, 0.45) !important; }
        .hdr-btn.primary { background: #ffffff !important; color: var(--gx-accent) !important; border-color: #ffffff !important; font-weight: 700; }
        .tour-q-btn { width: 34px; height: 34px; padding: 0 !important; border-radius: 50% !important; font-weight: 700; font-size: 16px; justify-content: center; }
        .tab.active { color: var(--gx-accent) !important; border-bottom-color: var(--gx-accent) !important; }
        .tab { color: var(--primary-text-color, #1f2937); }
        .hint, .home-meta, .sub-id, .muted-text { color: var(--gx-muted) !important; }
        .gx-avatar-txt { background: var(--gx-accent) !important; color: #fff !important; font-weight: 700; }
        .home-ava.away { opacity: 1 !important; filter: none !important; }
        .home-ava.away .gx-avatar-txt { background: #525b66 !important; color: #fff !important; }
        .pill { background: #e5e7eb; color: #1f2937 !important; font-weight: 600; }
        .pill.ok { background: #dcfce7 !important; color: #14532d !important; }
        .pill.warn { background: #ffedd5 !important; color: #7c2d12 !important; }
        .pill.danger { background: #fee2e2 !important; color: #7f1d1d !important; }
        .tour-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
        .tour-body { font-size: 14px; line-height: 1.5; margin: 6px 0 12px; color: var(--primary-text-color, #1f2937); }
        :focus-visible { outline: 2px solid var(--gx-accent); outline-offset: 2px; }
        @media (prefers-reduced-motion: reduce) {
          *, *::before, *::after { transition: none !important; animation: none !important; }
        }

        .sidebar-tools { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 12px; padding-top: 10px; border-top: 1px solid var(--divider-color, rgba(127, 127, 127, 0.2)); }
      </style>

      <header class="topbar ${(this._narrow ? "narrow" : "")}">
        <div class="app-toolbar">
          <div class="topbar-left">
            ${(this._narrow ? "<ha-menu-button></ha-menu-button>" : "")}
            <div class="topbar-title">
              <h1 title="${(escapeHtml(this._t("title")))}">${(escapeHtml(this._t("title")))}</h1>
              ${(
                this._narrow
                  ? ""
                  : '<div class="subtitle">' + escapeHtml(this._t("subtitle")) + "</div>"
              )}
            </div>
          </div>
          ${(
            isAdmin
              ? '<div class="topbar-actions">' +
                this._renderHeaderButton(
                  "gx-sync",
                  "mdi:sync",
                  this._busy ? this._t("btn_syncing") : this._t("btn_sync"),
                  false
                ) +
                this._renderHeaderButton(
                  "gx-new",
                  "mdi:plus",
                  this._t("btn_new_group"),
                  true
                ) +
                '<button type="button" class="hdr-btn tour-q-btn" id="gx-tour-btn" aria-label="' + escapeHtml(this._t("btn_tour")) + '" title="' + escapeHtml(this._t("btn_tour")) + '">?</button>' +
                "</div>"
              : ""
          )}
        </div>
      </header>

      <main class="container">
        <div class="warning">
          <strong>${escapeHtml(this._t("security_warning_title"))}</strong>
          ${escapeHtml(this._t("security_warning_body"))}
        </div>

        ${
          isAdmin
            ? `
          <div class="tabs" role="tablist" aria-label="Groupexa">
            <button type="button" role="tab" aria-selected="${this._activeTab === "home" ? "true" : "false"}" class="tab ${this._activeTab === "home" ? "active" : ""}" data-tab="home">${escapeHtml(this._t("tab_home"))}</button>
            <button type="button" role="tab" aria-selected="${this._activeTab === "groups" ? "true" : "false"}" class="tab ${this._activeTab === "groups" ? "active" : ""}" data-tab="groups">${escapeHtml(this._t("tab_groups"))}</button>
            <button type="button" role="tab" aria-selected="${this._activeTab === "matrix" ? "true" : "false"}" class="tab ${this._activeTab === "matrix" ? "active" : ""}" data-tab="matrix">${escapeHtml(this._t("tab_matrix"))}</button>
            <button type="button" role="tab" aria-selected="${this._activeTab === "preview" ? "true" : "false"}" class="tab ${this._activeTab === "preview" ? "active" : ""}" data-tab="preview">${escapeHtml(this._t("tab_preview"))}</button>
            <button type="button" role="tab" aria-selected="${this._activeTab === "backups" ? "true" : "false"}" class="tab ${this._activeTab === "backups" ? "active" : ""}" data-tab="backups">${escapeHtml(this._t("tab_backups"))}</button>
            <button type="button" role="tab" aria-selected="${this._activeTab === "audit" ? "true" : "false"}" class="tab ${this._activeTab === "audit" ? "active" : ""}" data-tab="audit">${escapeHtml(this._t("tab_audit"))}</button>
          </div>
        `
            : ""
        }

        ${bodyHtml}
      </main>

      ${this._renderModal()}
      ${this._renderTour()}
      ${toastHtml}
    `;

    const menuBtn = this.shadowRoot.querySelector("ha-menu-button");
    if (menuBtn) {
      menuBtn.hass = this._hass;
      menuBtn.narrow = this._narrow;
    }

    this._bindEvents();
  }

  _bindEvents() {
    const root = this.shadowRoot;

    root.getElementById("gx-sync")?.addEventListener("click", () => {
      this._handleSync();
    });

    root.getElementById("gx-new")?.addEventListener("click", () => {
      this._modal = { type: "create" };
      this._render();
    });

    root.getElementById("gx-save")?.addEventListener("click", () => {
      this._handleSaveGroup();
    });

    root.querySelectorAll("[data-tab]").forEach((el) => {
      el.addEventListener("click", () => {
        this._activeTab = el.dataset.tab;
        if (this._activeTab === "home") {
          this._fetchHistory(this._historyRange);
          return;
        }
        if (this._activeTab === "preview") {
          const users = this._state?.users || [];
          const uid = this._previewUserId || users[0]?.id;
          if (uid) {
            this._fetchPreview(uid);
            return;
          }
        }
        this._render();
      });
    });

    root.querySelectorAll("[data-matrix]").forEach((el) => {
      el.addEventListener("click", () => {
        this._matrixMode = el.dataset.matrix;
        this._render();
      });
    });

    root.querySelectorAll("[data-axis]").forEach((el) => {
      el.addEventListener("click", () => {
        this._matrixAxis = el.dataset.axis;
        this._render();
      });
    });



    // Guided tour controls
    root.getElementById("gx-tour-btn")?.addEventListener("click", () => this._startTour());
    root.getElementById("gx-tour-skip")?.addEventListener("click", () => this._finishTour());
    root.getElementById("gx-tour-prev")?.addEventListener("click", () => {
      if (this._tourStep !== null && this._tourStep > 0) {
        this._tourStep -= 1;
        this._activeTab = this._tourSteps()[this._tourStep].tab;
        this._render();
        this._focusDialog();
      }
    });
    root.getElementById("gx-tour-next")?.addEventListener("click", () => {
      const steps = this._tourSteps();
      if (this._tourStep === null) return;
      if (this._tourStep + 1 >= steps.length) {
        this._finishTour();
      } else {
        this._tourStep += 1;
        this._activeTab = steps[this._tourStep].tab;
        this._render();
        this._focusDialog();
      }
    });

    // Keyboard navigation for tablist (ArrowLeft / ArrowRight)
    const tabBtns = [...root.querySelectorAll('[role="tab"]')];
    tabBtns.forEach((btn, i) => {
      btn.addEventListener("keydown", (ev) => {
        if (ev.key === "ArrowRight" || ev.key === "ArrowLeft") {
          ev.preventDefault();
          const next = tabBtns[(i + (ev.key === "ArrowRight" ? 1 : -1) + tabBtns.length) % tabBtns.length];
          next.click();
          next.focus();
        }
      });
    });

    // Home tab actions
    root.querySelectorAll("[data-open-group]").forEach((el) => {
      el.addEventListener("click", () => {
        this._selectedId = el.dataset.openGroup;
        this._resetDraftFromSelected();
        this._activeTab = "groups";
        this._render();
      });
    });
    root.getElementById("gx-open-wizard")?.addEventListener("click", () => this._openWizard());
    root.getElementById("gx-open-bulk")?.addEventListener("click", () => this._openBulkModal());
    root.querySelectorAll("[data-hist-range]").forEach((el) => {
      el.addEventListener("click", () => this._fetchHistory(el.dataset.histRange));
    });

    // Search & Filters
    root.getElementById("gx-search")?.addEventListener("input", (ev) => {
      this._searchQuery = ev.target.value;
      const pos = ev.target.selectionStart;
      this._render();
      const inp = this.shadowRoot?.getElementById("gx-search");
      if (inp) { inp.focus(); inp.setSelectionRange(pos, pos); }
    });
    root.querySelectorAll("[data-filter-mode]").forEach((el) => {
      el.addEventListener("click", () => {
        this._filterMode = el.dataset.filterMode;
        this._render();
      });
    });

    // Drag & drop + accessible Move to
    root.querySelectorAll("[data-drag-member]").forEach((el) => {
      el.addEventListener("pointerdown", (ev) => {
        if (this._selectedId) {
          this._startDrag(ev, el.dataset.dragMember, el.dataset.dragLabel, this._selectedId);
        }
      });
    });
    root.querySelectorAll("[data-move-member]").forEach((el) => {
      el.addEventListener("click", (ev) => ev.stopPropagation());
      el.addEventListener("pointerdown", (ev) => ev.stopPropagation());
      el.addEventListener("change", (ev) => {
        const val = ev.target.value;
        if (!val || !this._selectedId) return;
        const toId = val === "__remove__" ? null : val;
        this._moveMember(el.dataset.moveMember, this._selectedId, toId);
      });
    });

    // Default panel & priority
    root.getElementById("gx-dp-managed")?.addEventListener("change", (ev) => {
      if (!this._draft) return;
      this._draft.default_panel_managed = Boolean(ev.target.checked);
      this._dirty = true;
      this._render();
    });
    root.getElementById("gx-dp-select")?.addEventListener("change", (ev) => {
      if (!this._draft) return;
      this._draft.default_panel = ev.target.value;
      this._dirty = true;
      this._render();
    });
    root.getElementById("gx-dp-priority")?.addEventListener("input", (ev) => {
      if (!this._draft) return;
      this._draft.priority = Number(ev.target.value) || 100;
      this._dirty = true;
    });

    // Invite links
    root.getElementById("gx-inv-create")?.addEventListener("click", async () => {
      if (!this._selectedId || this._busy) return;
      const ttl = Number(root.getElementById("gx-inv-ttl")?.value) || 48;
      const localOnly = Boolean(root.getElementById("gx-inv-local")?.checked);
      const delOnExp = Boolean(root.getElementById("gx-inv-del")?.checked);
      this._busy = true;
      this._render();
      try {
        const res = await this._callWS({
          type: "groupexa/invite/create",
          entry_id: this._selectedId,
          ttl_hours: ttl,
          local_only: localOnly,
          delete_user_on_expiry: delOnExp,
        });
        this._lastCreatedInvite = res.invite;
        this._applyState(res.state, this._selectedId);
      } catch (err) {
        this._showToast(this._t("error_generic", { error: err?.message || String(err) }), true);
      } finally {
        this._busy = false;
        this._render();
      }
    });
    root.getElementById("gx-inv-copy")?.addEventListener("click", () => {
      const url = root.getElementById("gx-inv-url")?.value || "";
      if (url && navigator.clipboard) {
        navigator.clipboard.writeText(url).catch(() => {});
      }
      this._showToast(this._t("invite_copied"));
    });
    root.querySelectorAll("[data-revoke-invite]").forEach((el) => {
      el.addEventListener("click", async () => {
        if (this._busy) return;
        this._busy = true;
        this._render();
        try {
          const res = await this._callWS({
            type: "groupexa/invite/revoke",
            invite_id: el.dataset.revokeInvite,
          });
          this._applyState(res.state, this._selectedId);
        } catch (err) {
          this._showToast(this._t("error_generic", { error: err?.message || String(err) }), true);
        } finally {
          this._busy = false;
          this._render();
        }
      });
    });

    // Wizard modal events
    root.querySelectorAll("[data-wiz-tpl]").forEach((el) => {
      el.addEventListener("click", () => this._applyWizardTemplate(el.dataset.wizTpl));
    });
    root.getElementById("gx-wiz-name")?.addEventListener("input", (ev) => {
      if (this._wizard) this._wizard.name = ev.target.value;
    });
    root.querySelectorAll("[data-wiz-user]").forEach((el) => {
      el.addEventListener("change", (ev) => {
        if (!this._wizard) return;
        if (ev.target.checked) this._wizard.users.add(el.dataset.wizUser);
        else this._wizard.users.delete(el.dataset.wizUser);
      });
    });
    root.querySelectorAll("[data-wiz-view]").forEach((el) => {
      el.addEventListener("change", (ev) => {
        if (!this._wizard) return;
        if (ev.target.checked) this._wizard.views.add(el.dataset.wizView);
        else this._wizard.views.delete(el.dataset.wizView);
      });
    });
    root.getElementById("gx-wiz-back")?.addEventListener("click", () => {
      if (this._wizard && this._wizard.step > 1) {
        this._wizard.step -= 1;
        this._render();
      }
    });
    root.getElementById("gx-wiz-next")?.addEventListener("click", () => {
      if (this._wizard && this._wizard.name.trim()) {
        this._wizard.step = 3;
        this._render();
      }
    });
    root.getElementById("gx-wiz-create")?.addEventListener("click", async () => {
      if (!this._wizard || this._busy) return;
      const w = this._wizard;
      this._busy = true;
      this._render();
      try {
        const res = await this._callWS({
          type: "groupexa/group/create",
          name: w.name.trim(),
          users: Array.from(w.users),
          persons: Array.from(w.persons),
          views: Array.from(w.views),
          color: w.color,
          icon: w.icon,
          priority: w.priority,
          schedule: w.schedule,
          guest: {
            enabled: Boolean(w.guest?.enabled),
            expires_at: w.guest?.expires_at || null,
            auto_delete: Boolean(w.guest?.auto_delete),
          },
        });
        this._modal = null;
        this._wizard = null;
        this._activeTab = "groups";
        this._applyState(res.state, res.entry_id);
      } catch (err) {
        this._showToast(this._t("error_generic", { error: err?.message || String(err) }), true);
      } finally {
        this._busy = false;
        this._render();
      }
    });

    // Bulk rules modal events
    root.querySelectorAll("[data-bulk-group]").forEach((el) => {
      el.addEventListener("change", (ev) => {
        if (!this._bulk) return;
        if (ev.target.checked) this._bulk.entryIds.add(el.dataset.bulkGroup);
        else this._bulk.entryIds.delete(el.dataset.bulkGroup);
        this._bulk.plan = null;
      });
    });
    root.getElementById("gx-bulk-target")?.addEventListener("change", (ev) => {
      if (!this._bulk) return;
      this._bulk.targetType = ev.target.value;
      this._bulk.values = new Set();
      this._bulk.plan = null;
      this._render();
    });
    root.getElementById("gx-bulk-action")?.addEventListener("change", (ev) => {
      if (!this._bulk) return;
      this._bulk.action = ev.target.value;
      this._bulk.plan = null;
    });
    root.querySelectorAll("[data-bulk-val]").forEach((el) => {
      el.addEventListener("change", (ev) => {
        if (!this._bulk) return;
        if (ev.target.checked) this._bulk.values.add(el.dataset.bulkVal);
        else this._bulk.values.delete(el.dataset.bulkVal);
        this._bulk.plan = null;
      });
    });
    root.getElementById("gx-bulk-preview")?.addEventListener("click", async () => {
      if (!this._bulk || this._busy) return;
      try {
        const res = await this._callWS({
          type: "groupexa/bulk/apply",
          entry_ids: Array.from(this._bulk.entryIds),
          target_type: this._bulk.targetType,
          action: this._bulk.action,
          values: Array.from(this._bulk.values),
          dry_run: true,
        });
        this._bulk.plan = res.plan || [];
        this._render();
      } catch (err) {
        this._showToast(this._t("error_generic", { error: err?.message || String(err) }), true);
      }
    });
    root.getElementById("gx-bulk-apply")?.addEventListener("click", async () => {
      if (!this._bulk || this._busy) return;
      this._busy = true;
      this._render();
      try {
        const res = await this._callWS({
          type: "groupexa/bulk/apply",
          entry_ids: Array.from(this._bulk.entryIds),
          target_type: this._bulk.targetType,
          action: this._bulk.action,
          values: Array.from(this._bulk.values),
          dry_run: false,
        });
        this._modal = null;
        this._bulk = null;
        this._applyState(res.state, this._selectedId);
        this._showToast(this._t("bulk_applied_toast", { count: res.changed_count || 0 }));
      } catch (err) {
        this._showToast(this._t("error_generic", { error: err?.message || String(err) }), true);
      } finally {
        this._busy = false;
        this._render();
      }
    });

    root.getElementById("gx-sidebar-managed")?.addEventListener("change", (ev) => {
      if (!this._draft) return;
      this._draft.sidebar_managed = Boolean(ev.target.checked);
      this._dirty = true;
      this._render();
    });

    for (const [id, check] of [
      ["gx-sidebar-all", true],
      ["gx-sidebar-none", false],
    ]) {
      root.getElementById(id)?.addEventListener("click", () => {
        if (!this._draft || !this._draft.sidebar_managed || this._busy) return;
        const panels = (this._state?.sidebar_panels || []).filter(
          (p) => !p.require_admin
        );
        for (const panel of panels) {
          if (check) this._draft.sidebar_panels.add(panel.url_path);
          else this._draft.sidebar_panels.delete(panel.url_path);
        }
        this._dirty = true;
        this._render();
      });
    }

    root.querySelectorAll("[data-select]").forEach((el) => {
      el.addEventListener("click", (ev) => {
        if (ev.target.closest("button")) return;
        this._selectedId = el.dataset.select;
        this._resetDraftFromSelected();
        this._render();
      });
    });

    root.querySelectorAll("[data-duplicate]").forEach((el) => {
      el.addEventListener("click", (ev) => {
        ev.stopPropagation();
        const g = (this._state?.groups || []).find(
          (x) => x.entry_id === el.dataset.duplicate
        );
        if (g) {
          this._modal = { type: "duplicate", entry_id: g.entry_id, name: g.name };
          this._render();
        }
      });
    });

    root.getElementById("gx-export")?.addEventListener("click", () => {
      this._handleExport();
    });

    root.getElementById("gx-import-btn")?.addEventListener("click", () => {
      root.getElementById("gx-import-file")?.click();
    });

    root.getElementById("gx-import-file")?.addEventListener("change", (ev) => {
      const file = ev.target.files?.[0];
      if (file) this._handleImportFile(file);
      ev.target.value = "";
    });

    root.getElementById("gx-guest-enabled")?.addEventListener("change", (ev) => {
      if (!this._draft) return;
      this._draft.guest.enabled = Boolean(ev.target.checked);
      this._dirty = true;
      this._render();
    });

    root.getElementById("gx-guest-expires")?.addEventListener("change", (ev) => {
      if (!this._draft) return;
      this._draft.guest.expires_at = ev.target.value || "";
      this._dirty = true;
      this._render();
    });

    root.getElementById("gx-guest-autodel")?.addEventListener("change", (ev) => {
      if (!this._draft) return;
      this._draft.guest.auto_delete = Boolean(ev.target.checked);
      this._dirty = true;
      this._render();
    });

    root.getElementById("gx-notif-arrive")?.addEventListener("change", (ev) => {
      if (!this._draft) return;
      this._draft.notifications.on_arrive = Boolean(ev.target.checked);
      this._dirty = true;
      this._render();
    });

    root.getElementById("gx-notif-leave")?.addEventListener("change", (ev) => {
      if (!this._draft) return;
      this._draft.notifications.on_leave = Boolean(ev.target.checked);
      this._dirty = true;
      this._render();
    });

    root.querySelectorAll("[data-notif-group]").forEach((el) => {
      el.addEventListener("change", () => {
        if (!this._draft) return;
        if (el.checked) this._draft.notifications.target_groups.add(el.dataset.notifGroup);
        else this._draft.notifications.target_groups.delete(el.dataset.notifGroup);
        this._dirty = true;
        this._render();
      });
    });

    root.querySelectorAll("[data-notif-svc]").forEach((el) => {
      el.addEventListener("change", () => {
        if (!this._draft) return;
        if (el.checked) this._draft.notifications.notify_services.add(el.dataset.notifSvc);
        else this._draft.notifications.notify_services.delete(el.dataset.notifSvc);
        this._dirty = true;
        this._render();
      });
    });

    root.getElementById("gx-notif-msg-arrive")?.addEventListener("change", (ev) => {
      if (!this._draft) return;
      this._draft.notifications.message_arrive = ev.target.value;
      this._dirty = true;
    });

    root.getElementById("gx-notif-msg-leave")?.addEventListener("change", (ev) => {
      if (!this._draft) return;
      this._draft.notifications.message_leave = ev.target.value;
      this._dirty = true;
    });

    root.querySelectorAll("[data-rename]").forEach((el) => {
      el.addEventListener("click", (ev) => {
        ev.stopPropagation();
        const g = (this._state?.groups || []).find(
          (x) => x.entry_id === el.dataset.rename
        );
        if (g) {
          this._modal = { type: "rename", entry_id: g.entry_id, name: g.name };
          this._render();
        }
      });
    });

    root.querySelectorAll("[data-delete]").forEach((el) => {
      el.addEventListener("click", (ev) => {
        ev.stopPropagation();
        const g = (this._state?.groups || []).find(
          (x) => x.entry_id === el.dataset.delete
        );
        if (g) {
          this._modal = { type: "delete", entry_id: g.entry_id, name: g.name };
          this._render();
        }
      });
    });

    root.querySelectorAll("[data-admin-delete]").forEach((el) => {
      el.addEventListener("click", (ev) => {
        ev.stopPropagation();
        this._showToast(this._t("admin_group_delete"), true);
      });
    });

    root.querySelectorAll("[data-restore]").forEach((el) => {
      el.addEventListener("click", () => {
        this._modal = {
          type: "restore",
          filename: el.dataset.restore,
          dashboard: el.dataset.dashboard,
        };
        this._render();
      });
    });

    root.querySelectorAll("input[type='checkbox'][data-kind]").forEach((el) => {
      el.addEventListener("change", () => {
        if (!this._draft) return;
        const kind = el.dataset.kind;
        const bucket =
          kind === "user"
            ? this._draft.users
            : kind === "person"
              ? this._draft.persons
              : kind === "sidebar_panel"
                ? this._draft.sidebar_panels
                : kind === "item"
                  ? this._draft.items
                  : this._draft.views;
        if (el.checked) bucket.add(el.value);
        else bucket.delete(el.value);
        this._dirty = true;
        this._render();
      });
    });

    root.querySelectorAll("[data-color]").forEach((el) => {
      el.addEventListener("click", () => {
        if (!this._draft) return;
        this._draft.color = el.dataset.color;
        this._dirty = true;
        this._render();
      });
    });

    root.getElementById("gx-color-input")?.addEventListener("input", (ev) => {
      if (!this._draft) return;
      this._draft.color = ev.target.value;
      this._dirty = true;
      this._render();
    });

    root.querySelectorAll("[data-icon]").forEach((el) => {
      el.addEventListener("click", () => {
        if (!this._draft) return;
        this._draft.icon = el.dataset.icon;
        this._dirty = true;
        this._render();
      });
    });

    root.getElementById("gx-icon-input")?.addEventListener("change", (ev) => {
      if (!this._draft) return;
      this._draft.icon = ev.target.value.trim() || "mdi:account-group";
      this._dirty = true;
      this._render();
    });

    root.getElementById("gx-sched-enabled")?.addEventListener("change", (ev) => {
      if (!this._draft) return;
      this._draft.schedule.enabled = Boolean(ev.target.checked);
      this._dirty = true;
      this._render();
    });

    root.getElementById("gx-sched-start-date")?.addEventListener("change", (ev) => {
      if (!this._draft) return;
      this._draft.schedule.start_date = ev.target.value || "";
      this._dirty = true;
      this._render();
    });

    root.getElementById("gx-sched-end-date")?.addEventListener("change", (ev) => {
      if (!this._draft) return;
      this._draft.schedule.end_date = ev.target.value || "";
      this._dirty = true;
      this._render();
    });

    root.getElementById("gx-sched-add")?.addEventListener("click", () => {
      if (!this._draft) return;
      this._draft.schedule.windows.push({
        days: [0, 1, 2, 3, 4],
        start: "09:00",
        end: "18:00",
      });
      this._dirty = true;
      this._render();
    });

    root.querySelectorAll("[data-sched-del]").forEach((el) => {
      el.addEventListener("click", () => {
        if (!this._draft) return;
        const idx = Number(el.dataset.schedDel);
        this._draft.schedule.windows.splice(idx, 1);
        this._dirty = true;
        this._render();
      });
    });

    root.querySelectorAll("[data-sched-day]").forEach((el) => {
      el.addEventListener("click", () => {
        if (!this._draft) return;
        const [iStr, dStr] = el.dataset.schedDay.split(":");
        const win = this._draft.schedule.windows[Number(iStr)];
        if (!win) return;
        const day = Number(dStr);
        const s = new Set(win.days || []);
        if (s.has(day)) s.delete(day);
        else s.add(day);
        win.days = Array.from(s).sort((a, b) => a - b);
        this._dirty = true;
        this._render();
      });
    });

    root.querySelectorAll("[data-sched-start]").forEach((el) => {
      el.addEventListener("change", (ev) => {
        if (!this._draft) return;
        const win = this._draft.schedule.windows[Number(el.dataset.schedStart)];
        if (win) {
          win.start = ev.target.value || "09:00";
          this._dirty = true;
          this._render();
        }
      });
    });

    root.querySelectorAll("[data-sched-end]").forEach((el) => {
      el.addEventListener("change", (ev) => {
        if (!this._draft) return;
        const win = this._draft.schedule.windows[Number(el.dataset.schedEnd)];
        if (win) {
          win.end = ev.target.value || "18:00";
          this._dirty = true;
          this._render();
        }
      });
    });

    root.querySelectorAll("[data-preview-user]").forEach((el) => {
      el.addEventListener("click", () => {
        this._fetchPreview(el.dataset.previewUser);
      });
    });

    root.getElementById("gx-modal-cancel")?.addEventListener("click", () => {
      this._modal = null;
      this._render();
    });

    root.getElementById("gx-modal-backdrop")?.addEventListener("click", (ev) => {
      if (ev.target.id === "gx-modal-backdrop") {
        this._modal = null;
        this._render();
      }
    });

    root.getElementById("gx-modal-confirm")?.addEventListener("click", () => {
      this._handleModalSubmit();
    });

    root.getElementById("gx-modal-input")?.addEventListener("input", (ev) => {
      if (this._modal) this._modal.draft = ev.target.value;
    });

    root.getElementById("gx-modal-input")?.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") {
        ev.preventDefault();
        this._handleModalSubmit();
      }
    });
  }
}

if (!customElements.get("groupexa-panel")) {
  customElements.define("groupexa-panel", GroupexaPanel);
}
