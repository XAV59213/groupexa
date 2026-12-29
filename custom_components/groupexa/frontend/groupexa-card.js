/**
 * Carte Lovelace custom:groupexa-card + éditeur visuel groupexa-card-editor.
 * Lecture seule via hass.states (aucune commande WS admin : utilisable par tous).
 * Modes : "card" (avatars membres couleur/grisé, compteur, icône, couleur) et "badges" (compact).
 */

const CARD_I18N = {
  fr: {
    name: "Groupexa — Groupes de personnes",
    description: "Affiche les membres présents de vos groupes Groupexa (mode carte ou badges).",
    present: "{present}/{total} présent(s)",
    no_entities: "Sélectionnez au moins un capteur Groupexa dans la configuration de la carte.",
    entity_missing: "Entité introuvable : {entity}",
    no_members: "Aucun membre dans ce groupe.",
    active: "Actif",
    inactive: "Inactif (hors horaire)",
    guest_expires_in: "Expire dans {rel}",
    guest_expired: "Expiré",
    home: "À la maison",
    away: "Absent",
    editor_groups: "Groupes à afficher",
    editor_no_sensors: "Aucun capteur Groupexa détecté.",
    editor_mode: "Mode d'affichage",
    editor_mode_card: "Carte (avatars + détails)",
    editor_mode_badges: "Badges compacts",
    editor_title: "Titre (optionnel)",
    editor_show_schedule: "Afficher l'état des horaires",
  },
  en: {
    name: "Groupexa — People groups",
    description: "Shows present members of your Groupexa groups (card or badges mode).",
    present: "{present}/{total} present",
    no_entities: "Select at least one Groupexa sensor in the card configuration.",
    entity_missing: "Entity not found: {entity}",
    no_members: "No members in this group.",
    active: "Active",
    inactive: "Inactive (outside schedule)",
    guest_expires_in: "Expires in {rel}",
    guest_expired: "Expired",
    home: "Home",
    away: "Away",
    editor_groups: "Groups to display",
    editor_no_sensors: "No Groupexa sensor found.",
    editor_mode: "Display mode",
    editor_mode_card: "Card (avatars + details)",
    editor_mode_badges: "Compact badges",
    editor_title: "Title (optional)",
    editor_show_schedule: "Show schedule status",
  },
};

function gxEsc(v) {
  return String(v ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function gxLang(hass) {
  const raw = hass?.language || hass?.locale?.language || navigator.language || "en";
  return String(raw).toLowerCase().startsWith("fr") ? "fr" : "en";
}

function gxT(hass, key, vars = {}) {
  const lang = gxLang(hass);
  let text = CARD_I18N[lang]?.[key] ?? CARD_I18N.en[key] ?? key;
  for (const [k, v] of Object.entries(vars)) {
    text = text.replaceAll("{" + k + "}", String(v ?? ""));
  }
  return text;
}

function gxFormatExpiresIn(hass, isoStr) {
  if (!isoStr) return "";
  const target = new Date(isoStr).getTime();
  if (Number.isNaN(target)) return "";
  const diffMin = Math.round((target - Date.now()) / 60000);
  if (diffMin <= 0) return gxT(hass, "guest_expired");
  const isFr = gxLang(hass) === "fr";
  const days = Math.floor(diffMin / 1440);
  const hours = Math.floor((diffMin % 1440) / 60);
  const mins = diffMin % 60;
  let rel = "";
  if (days > 0) rel = days + (isFr ? " j " : "d ") + hours + "h";
  else if (hours > 0) rel = hours + "h " + mins + "m";
  else rel = mins + " min";
  return gxT(hass, "guest_expires_in", { rel: rel.trim() });
}

function gxInitials(name) {
  const parts = String(name || "?").replace(/[^\p{L}\p{N}\s]/gu, " ").trim().split(/\s+/).filter(Boolean);
  if (!parts.length) return "?";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

function gxFindGroupexaSensors(hass) {
  if (!hass?.states) return [];
  return Object.entries(hass.states)
    .filter(([eid, st]) => {
      if (!eid.startsWith("sensor.")) return false;
      const a = st?.attributes || {};
      return (
        typeof a.group === "string" &&
        (Array.isArray(a.members_detail) || typeof a.member_count === "number")
      );
    })
    .sort((a, b) =>
      String(a[1].attributes.group || a[0]).localeCompare(
        String(b[1].attributes.group || b[0])
      )
    )
    .map(([eid, st]) => ({
      entity_id: eid,
      group: st.attributes.group || st.attributes.friendly_name || eid,
      color: st.attributes.color || "#03a9f4",
      icon: st.attributes.icon || "mdi:account-group",
    }));
}

function gxNormalizeEntities(config) {
  const out = [];
  if (typeof config?.entity === "string" && config.entity.trim()) {
    out.push(config.entity.trim());
  }
  if (Array.isArray(config?.entities)) {
    for (const item of config.entities) {
      const eid = typeof item === "string" ? item : item?.entity;
      if (typeof eid === "string" && eid.trim() && !out.includes(eid.trim())) {
        out.push(eid.trim());
      }
    }
  }
  return out;
}

class GroupexaCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._hass = null;
  }

  static getConfigElement() {
    return document.createElement("groupexa-card-editor");
  }

  static getStubConfig(hass) {
    const sensors = gxFindGroupexaSensors(hass);
    return {
      type: "custom:groupexa-card",
      entities: sensors.length ? [sensors[0].entity_id] : [],
      mode: "card",
      show_schedule: true,
    };
  }

  setConfig(config) {
    if (!config || typeof config !== "object") {
      throw new Error("Invalid configuration");
    }
    this._config = {
      mode: config.mode === "badges" ? "badges" : "card",
      show_schedule: config.show_schedule !== false,
      title: config.title || "",
      entity: config.entity || "",
      entities: Array.isArray(config.entities) ? [...config.entities] : [],
    };
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  getCardSize() {
    const count = gxNormalizeEntities(this._config).length || 1;
    return this._config.mode === "badges" ? 1 : Math.max(2, count * 2);
  }

  _membersFromState(stateObj) {
    const attrs = stateObj.attributes || {};
    if (Array.isArray(attrs.members_detail)) {
      return attrs.members_detail.map((m) => {
        let pic = m.entity_picture || null;
        let state = m.state;
        const personId = m.type === "person" ? m.id : m.person;
        if (personId && this._hass?.states?.[personId]) {
          const ps = this._hass.states[personId];
          state = ps.state;
          pic = ps.attributes?.entity_picture || pic;
        }
        return {
          id: m.id,
          name: m.name || m.id,
          state,
          home: state === "home",
          entity_picture: pic,
        };
      });
    }
    const ids = Array.isArray(attrs.members) ? attrs.members : [];
    const names = Array.isArray(attrs.member_names) ? attrs.member_names : [];
    const presentSet = new Set(Array.isArray(attrs.present) ? attrs.present : []);
    return ids.map((id, i) => {
      const ps = id.startsWith("person.") ? this._hass?.states?.[id] : null;
      return {
        id,
        name: names[i] || ps?.attributes?.friendly_name || id,
        state: ps?.state ?? (presentSet.has(id) ? "home" : "not_home"),
        home: ps ? ps.state === "home" : presentSet.has(id),
        entity_picture: ps?.attributes?.entity_picture || null,
      };
    });
  }

  _render() {
    if (!this.shadowRoot) return;
    const hass = this._hass;
    const entities = gxNormalizeEntities(this._config);
    const mode = this._config.mode || "card";
    const showSchedule = this._config.show_schedule !== false;
    const title = this._config.title || "";

    const style = `
      <style>
        :host { display: block; }
        ha-card {
          display: block;
          padding: 14px 16px;
          background: var(--ha-card-background, var(--card-background-color, #fff));
          color: var(--primary-text-color, #212121);
          border-radius: var(--ha-card-border-radius, 12px);
        }
        .card-title {
          font-size: 16px;
          font-weight: 600;
          margin: 0 0 12px;
        }
        .empty {
          font-size: 13px;
          color: var(--secondary-text-color, #666);
          padding: 8px 0;
        }
        .groups-stack {
          display: flex;
          flex-direction: column;
          gap: 14px;
        }
        .group-block {
          border: 1px solid var(--divider-color, rgba(127, 127, 127, 0.22));
          border-left: 4px solid var(--gx-color, #03a9f4);
          border-radius: 10px;
          padding: 12px;
          background: var(--secondary-background-color, rgba(127, 127, 127, 0.04));
        }
        .group-block.inactive {
          opacity: 0.72;
        }
        .group-head {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 10px;
          margin-bottom: 10px;
          flex-wrap: wrap;
        }
        .group-id {
          display: flex;
          align-items: center;
          gap: 10px;
          min-width: 0;
        }
        .group-icon {
          width: 34px;
          height: 34px;
          border-radius: 50%;
          display: inline-flex;
          align-items: center;
          justify-content: center;
          color: #fff;
          background: var(--gx-color, #03a9f4);
          flex-shrink: 0;
          --mdc-icon-size: 20px;
        }
        .group-name {
          font-size: 15px;
          font-weight: 600;
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
        }
        .group-right {
          display: flex;
          align-items: center;
          gap: 6px;
          flex-wrap: wrap;
        }
        .counter {
          font-size: 12px;
          font-weight: 600;
          padding: 3px 9px;
          border-radius: 999px;
          background: rgba(127, 127, 127, 0.14);
        }
        .sched-pill {
          font-size: 11px;
          font-weight: 500;
          padding: 2px 8px;
          border-radius: 999px;
        }
        .sched-pill.on {
          background: rgba(76, 175, 80, 0.18);
          color: var(--success-color, #2e7d32);
        }
        .sched-pill.off {
          background: rgba(255, 152, 0, 0.22);
          color: var(--warning-color, #e65100);
        }
        .avatars {
          display: flex;
          flex-wrap: wrap;
          gap: 10px;
        }
        .member {
          display: flex;
          flex-direction: column;
          align-items: center;
          width: 60px;
          gap: 4px;
        }
        .avatar-wrap {
          position: relative;
          width: 44px;
          height: 44px;
        }
        .avatar {
          width: 44px;
          height: 44px;
          border-radius: 50%;
          object-fit: cover;
          display: flex;
          align-items: center;
          justify-content: center;
          font-size: 14px;
          font-weight: 600;
          color: #fff;
          background: var(--gx-color, #03a9f4);
          border: 2px solid var(--gx-color, #03a9f4);
          box-sizing: border-box;
        }
        .member.away .avatar {
          filter: grayscale(100%);
          opacity: 0.48;
          border-color: var(--divider-color, #999);
        }
        .dot {
          position: absolute;
          right: 0;
          bottom: 0;
          width: 12px;
          height: 12px;
          border-radius: 50%;
          border: 2px solid var(--ha-card-background, var(--card-background-color, #fff));
          background: var(--disabled-color, #9e9e9e);
          box-sizing: border-box;
        }
        .member.home .dot {
          background: var(--success-color, #4caf50);
        }
        .member-name {
          font-size: 11px;
          text-align: center;
          max-width: 60px;
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
          color: var(--primary-text-color);
        }
        .member.away .member-name {
          color: var(--secondary-text-color, #888);
        }
        .badges-row {
          display: flex;
          flex-wrap: wrap;
          gap: 8px;
        }
        .badge-chip {
          display: inline-flex;
          align-items: center;
          gap: 7px;
          padding: 6px 11px 6px 7px;
          border-radius: 999px;
          border: 1px solid var(--divider-color, rgba(127, 127, 127, 0.25));
          background: var(--secondary-background-color, rgba(127, 127, 127, 0.06));
          font-size: 13px;
        }
        .badge-chip.inactive {
          opacity: 0.62;
          border-style: dashed;
        }
        .badge-icon {
          width: 24px;
          height: 24px;
          border-radius: 50%;
          display: inline-flex;
          align-items: center;
          justify-content: center;
          color: #fff;
          background: var(--gx-color, #03a9f4);
          --mdc-icon-size: 15px;
        }
        .badge-count {
          font-weight: 700;
          color: var(--gx-color, #03a9f4);
        }
      </style>
    `;

    if (!entities.length) {
      this.shadowRoot.innerHTML =
        style +
        '<ha-card>' +
        (title ? '<div class="card-title">' + gxEsc(title) + "</div>" : "") +
        '<div class="empty">' +
        gxEsc(gxT(hass, "no_entities")) +
        "</div></ha-card>";
      return;
    }

    if (mode === "badges") {
      const chips = entities
        .map((eid) => {
          const st = hass?.states?.[eid];
          if (!st) {
            return '<div class="badge-chip">' + gxEsc(gxT(hass, "entity_missing", { entity: eid })) + "</div>";
          }
          const a = st.attributes || {};
          const color = a.color || "#03a9f4";
          const icon = a.icon || "mdi:account-group";
          const name = a.group || a.friendly_name || eid;
          const total = Number(a.member_count ?? (a.members || []).length ?? 0);
          const present = Number(st.state) || 0;
          const active = a.active !== false;
          const schedOff = showSchedule && a.schedule_enabled && !active;
          const guestTxt = a.guest_enabled && a.guest_expires_at ? gxFormatExpiresIn(hass, a.guest_expires_at) : "";
          return (
            '<div class="badge-chip ' + (active ? "" : "inactive") + '" style="--gx-color:' + gxEsc(color) + '">' +
            '<span class="badge-icon"><ha-icon icon="' + gxEsc(icon) + '"></ha-icon></span>' +
            "<span>" + gxEsc(name) + "</span>" +
            '<span class="badge-count">' + gxEsc(present + "/" + total) + "</span>" +
            (guestTxt ? '<span class="sched-pill off">' + gxEsc(guestTxt) + "</span>" : "") +
            (schedOff ? '<span class="sched-pill off">' + gxEsc(gxT(hass, "inactive")) + "</span>" : "") +
            "</div>"
          );
        })
        .join("");

      this.shadowRoot.innerHTML =
        style +
        "<ha-card>" +
        (title ? '<div class="card-title">' + gxEsc(title) + "</div>" : "") +
        '<div class="badges-row">' + chips + "</div></ha-card>";
      return;
    }

    const blocks = entities
      .map((eid) => {
        const st = hass?.states?.[eid];
        if (!st) {
          return '<div class="empty">' + gxEsc(gxT(hass, "entity_missing", { entity: eid })) + "</div>";
        }
        const a = st.attributes || {};
        const color = a.color || "#03a9f4";
        const icon = a.icon || "mdi:account-group";
        const name = a.group || a.friendly_name || eid;
        const members = this._membersFromState(st);
        const present = members.filter((m) => m.home).length;
        const total = members.length || Number(a.member_count ?? 0);
        const active = a.active !== false;
        const guestTxt = a.guest_enabled && a.guest_expires_at ? gxFormatExpiresIn(hass, a.guest_expires_at) : "";
        const guestBadge = guestTxt
          ? '<span class="sched-pill off">' + gxEsc(guestTxt) + "</span>"
          : "";
        const schedBadge =
          (showSchedule && a.schedule_enabled
            ? '<span class="sched-pill ' + (active ? "on" : "off") + '">' +
              gxEsc(gxT(hass, active ? "active" : "inactive")) +
              "</span>"
            : "") + guestBadge;

        const avatarsHtml = members.length
          ? '<div class="avatars">' +
            members
              .map((m) => {
                const statusTitle = m.name + " — " + gxT(hass, m.home ? "home" : "away");
                const avatarEl = m.entity_picture
                  ? '<img class="avatar" src="' + gxEsc(m.entity_picture) + '" alt="' + gxEsc(m.name) + '" />'
                  : '<div class="avatar">' + gxEsc(gxInitials(m.name)) + "</div>";
                return (
                  '<div class="member ' + (m.home ? "home" : "away") + '" title="' + gxEsc(statusTitle) + '">' +
                  '<div class="avatar-wrap">' + avatarEl + '<span class="dot"></span></div>' +
                  '<div class="member-name">' + gxEsc(m.name) + "</div></div>"
                );
              })
              .join("") +
            "</div>"
          : '<div class="empty">' + gxEsc(gxT(hass, "no_members")) + "</div>";

        return (
          '<div class="group-block ' + (active ? "" : "inactive") + '" style="--gx-color:' + gxEsc(color) + '">' +
          '<div class="group-head">' +
          '<div class="group-id">' +
          '<span class="group-icon"><ha-icon icon="' + gxEsc(icon) + '"></ha-icon></span>' +
          '<span class="group-name">' + gxEsc(name) + "</span>" +
          "</div>" +
          '<div class="group-right">' +
          schedBadge +
          '<span class="counter">' + gxEsc(gxT(hass, "present", { present, total })) + "</span>" +
          "</div></div>" +
          avatarsHtml +
          "</div>"
        );
      })
      .join("");

    this.shadowRoot.innerHTML =
      style +
      "<ha-card>" +
      (title ? '<div class="card-title">' + gxEsc(title) + "</div>" : "") +
      '<div class="groups-stack">' + blocks + "</div></ha-card>";
  }
}

class GroupexaCardEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._hass = null;
  }

  setConfig(config) {
    this._config = {
      type: "custom:groupexa-card",
      mode: config?.mode === "badges" ? "badges" : "card",
      show_schedule: config?.show_schedule !== false,
      title: config?.title || "",
      entities: gxNormalizeEntities(config),
    };
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  _emit(next) {
    this._config = next;
    this.dispatchEvent(
      new CustomEvent("config-changed", {
        detail: { config: next },
        bubbles: true,
        composed: true,
      })
    );
  }

  _render() {
    if (!this.shadowRoot) return;
    const hass = this._hass;
    const sensors = gxFindGroupexaSensors(hass);
    const selected = new Set(this._config.entities || []);

    const listHtml = sensors.length
      ? sensors
          .map(
            (s) =>
              '<label class="row">' +
              '<input type="checkbox" data-eid="' + gxEsc(s.entity_id) + '" ' +
              (selected.has(s.entity_id) ? "checked" : "") + " />" +
              '<span class="swatch" style="background:' + gxEsc(s.color) + '"></span>' +
              '<ha-icon icon="' + gxEsc(s.icon) + '"></ha-icon>' +
              "<span>" + gxEsc(s.group) + '</span><span class="sub">' + gxEsc(s.entity_id) + "</span></label>"
          )
          .join("")
      : '<div class="sub">' + gxEsc(gxT(hass, "editor_no_sensors")) + "</div>";

    this.shadowRoot.innerHTML = `
      <style>
        :host { display: block; font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif); }
        .field { margin-bottom: 14px; }
        .label { display: block; font-size: 13px; font-weight: 600; margin-bottom: 6px; }
        .list { display: flex; flex-direction: column; gap: 6px; }
        .row { display: flex; align-items: center; gap: 8px; padding: 6px 8px; border-radius: 6px; cursor: pointer; }
        .row:hover { background: rgba(127, 127, 127, 0.08); }
        .swatch { width: 12px; height: 12px; border-radius: 50%; flex-shrink: 0; }
        .sub { font-size: 12px; color: var(--secondary-text-color, #888); }
        select, input[type="text"] {
          width: 100%;
          padding: 8px 10px;
          border-radius: 8px;
          border: 1px solid var(--divider-color, #ccc);
          background: var(--card-background-color, #fff);
          color: var(--primary-text-color, #212121);
          box-sizing: border-box;
        }
      </style>
      <div class="field">
        <span class="label">${gxEsc(gxT(hass, "editor_groups"))}</span>
        <div class="list">${listHtml}</div>
      </div>
      <div class="field">
        <label class="label" for="gx-ed-mode">${gxEsc(gxT(hass, "editor_mode"))}</label>
        <select id="gx-ed-mode">
          <option value="card" ${this._config.mode === "card" ? "selected" : ""}>${gxEsc(gxT(hass, "editor_mode_card"))}</option>
          <option value="badges" ${this._config.mode === "badges" ? "selected" : ""}>${gxEsc(gxT(hass, "editor_mode_badges"))}</option>
        </select>
      </div>
      <div class="field">
        <label class="label" for="gx-ed-title">${gxEsc(gxT(hass, "editor_title"))}</label>
        <input id="gx-ed-title" type="text" value="${gxEsc(this._config.title || "")}" />
      </div>
      <label class="row">
        <input id="gx-ed-sched" type="checkbox" ${this._config.show_schedule !== false ? "checked" : ""} />
        <span>${gxEsc(gxT(hass, "editor_show_schedule"))}</span>
      </label>
    `;

    this.shadowRoot.querySelectorAll("input[data-eid]").forEach((el) => {
      el.addEventListener("change", () => {
        const next = new Set(this._config.entities || []);
        if (el.checked) next.add(el.dataset.eid);
        else next.delete(el.dataset.eid);
        this._emit({ ...this._config, entities: Array.from(next) });
      });
    });

    this.shadowRoot.getElementById("gx-ed-mode")?.addEventListener("change", (ev) => {
      this._emit({ ...this._config, mode: ev.target.value });
    });

    this.shadowRoot.getElementById("gx-ed-title")?.addEventListener("input", (ev) => {
      this._emit({ ...this._config, title: ev.target.value });
    });

    this.shadowRoot.getElementById("gx-ed-sched")?.addEventListener("change", (ev) => {
      this._emit({ ...this._config, show_schedule: Boolean(ev.target.checked) });
    });
  }
}

if (!customElements.get("groupexa-card")) {
  customElements.define("groupexa-card", GroupexaCard);
}
if (!customElements.get("groupexa-card-editor")) {
  customElements.define("groupexa-card-editor", GroupexaCardEditor);
}

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "groupexa-card")) {
  window.customCards.push({
    type: "groupexa-card",
    name: "Groupexa",
    description: CARD_I18N[gxLang(null)].description,
    preview: true,
  });
}
