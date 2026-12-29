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
    this._activeTab = "groups";
    this._matrixMode = "group";
    this._matrixAxis = "views";
    this._selectedId = null;
    this._draft = null;
    this._dirty = false;
    this._modal = null;
    this._toast = null;
    this._toastTimer = null;
  }

  connectedCallback() {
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
    return String(raw).toLowerCase().startsWith("fr") ? "fr" : "en";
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
      sidebar_managed: Boolean(group.sidebar_managed),
      sidebar_panels: new Set(group.sidebar_panels || []),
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
      const res = await this._callWS({
        type: "groupexa/group/update",
        entry_id: group.entry_id,
        users: Array.from(this._draft.users),
        persons: Array.from(this._draft.persons),
        views: Array.from(this._draft.views),
        sidebar_managed: Boolean(this._draft.sidebar_managed),
        sidebar_panels: Array.from(this._draft.sidebar_panels),
      });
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

  async _handleModalSubmit() {
    const modal = this._modal;
    if (!modal || this._busy) return;
    this._busy = true;
    this._render();
    try {
      if (modal.type === "create") {
        const input = this.shadowRoot.getElementById("gx-modal-input");
        const name = (input?.value || "").trim();
        const res = await this._callWS({
          type: "groupexa/group/create",
          name,
        });
        this._modal = null;
        this._applyState(res.state, res.entry_id);
        this._activeTab = "groups";
        this._showToast(this._t("toast_created", { name }));
      } else if (modal.type === "rename") {
        const input = this.shadowRoot.getElementById("gx-modal-input");
        const name = (input?.value || "").trim();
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
              <div class="group-item ${active}" data-select="${escapeHtml(g.entry_id)}">
                <div class="group-item-main">
                  <div class="group-name">${escapeHtml(g.name)}</div>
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
                  <button class="icon-btn" data-rename="${escapeHtml(
                    g.entry_id
                  )}" title="${escapeHtml(this._t("btn_rename"))}">✎</button>
                  <button class="icon-btn danger" data-delete="${escapeHtml(
                    g.entry_id
                  )}" title="${escapeHtml(this._t("btn_delete"))}">✕</button>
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
      const usersHtml = users.length
        ? users
            .map((u) => {
              const checked = this._draft.users.has(u.id) ? "checked" : "";
              const badge = u.is_admin
                ? `<span class="tag">${escapeHtml(this._t("badge_admin"))}</span>`
                : "";
              return `
                <label class="check-row">
                  <input type="checkbox" data-kind="user" value="${escapeHtml(
                    u.id
                  )}" ${checked} />
                  <span class="check-label">${escapeHtml(u.name)}</span>
                  ${badge}
                </label>
              `;
            })
            .join("")
        : `<div class="muted-text">${escapeHtml(this._t("no_users"))}</div>`;

      const personsHtml = persons.length
        ? persons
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
              return `
                <label class="check-row">
                  <input type="checkbox" data-kind="person" value="${escapeHtml(
                    p.entity_id
                  )}" ${checked} />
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
                      return `
                        <label class="check-row ${d.editable ? "" : "disabled"}">
                          <input type="checkbox" data-kind="view" value="${escapeHtml(
                            v.key
                          )}" ${checked} ${disabled} />
                          <span class="check-label">${escapeHtml(v.title)}</span>
                          <span class="sub-id">${escapeHtml(v.ref)}</span>
                        </label>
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
          <div class="editor-head-actions">
            <button class="btn primary" id="gx-save" ${
              this._busy ? "disabled" : ""
            }>${escapeHtml(
        this._busy ? this._t("btn_saving") : this._t("btn_save")
      )}</button>
          </div>
        </div>

        <section class="card">
          <h3>${escapeHtml(this._t("section_members"))}</h3>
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
        </section>

        <section class="card">
          <h3>${escapeHtml(this._t("section_views"))}</h3>
          ${yamlNote}
          <div class="dash-grid">${dashboardsHtml}</div>
        </section>

        ${this._renderSidebarEditorSection()}
      `;
    }

    return `
      <div class="layout">
        <aside class="sidebar-list card">${listHtml}</aside>
        <main class="editor">${editorHtml}</main>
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
        const adminBadge =
          !byGroup && c.is_admin
            ? ` <span class="tag">${escapeHtml(this._t("badge_admin"))}</span>`
            : "";
        return `<th>${escapeHtml(c.name)}${adminBadge}</th>`;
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
        )}" autofocus />
      `;
    } else if (m.type === "rename") {
      title = this._t("modal_rename_title");
      body = `
        <label class="field-label" for="gx-modal-input">${escapeHtml(
          this._t("modal_rename_label")
        )}</label>
        <input id="gx-modal-input" class="text-input" type="text" value="${escapeHtml(
          m.name
        )}" autofocus />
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
        <div class="modal" role="dialog" aria-modal="true">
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
    } else if (this._activeTab === "matrix") {
      bodyHtml = this._renderMatrixTab();
    } else if (this._activeTab === "backups") {
      bodyHtml = this._renderBackupsTab();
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
        .tabs {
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
        .card {CSS
cd /workspace/groupexa && git diff --stat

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
                "</div>"
              : ""
          )}
        </div>
      </header>

      <div class="container">
        <div class="warning">
          <strong>${escapeHtml(this._t("security_warning_title"))}</strong>
          ${escapeHtml(this._t("security_warning_body"))}
        </div>

        ${
          isAdmin
            ? `
          <nav class="tabs">
            <button class="tab ${
              this._activeTab === "groups" ? "active" : ""
            }" data-tab="groups">${escapeHtml(this._t("tab_groups"))}</button>
            <button class="tab ${
              this._activeTab === "matrix" ? "active" : ""
            }" data-tab="matrix">${escapeHtml(this._t("tab_matrix"))}</button>
            <button class="tab ${
              this._activeTab === "backups" ? "active" : ""
            }" data-tab="backups">${escapeHtml(this._t("tab_backups"))}</button>
          </nav>
        `
            : ""
        }

        ${bodyHtml}
      </div>

      ${this._renderModal()}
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
                : this._draft.views;
        if (el.checked) bucket.add(el.value);
        else bucket.delete(el.value);
        this._dirty = true;
        this._render();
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
