/**
 * Carte Lovelace custom:groupexa-card + éditeur visuel groupexa-card-editor.
 * Lecture seule via hass.states + API standard history/period (aucune commande WS admin).
 * Modes : "card", "badges", "timeline", "zones".
 * Styles : "classic" (défaut), "glass" (verre dépoli avec repli), "minimal".
 * Langues : fr, en, de, es, it, nl (repli sur en).
 */

const CARD_I18N = {
  fr: {
    name: "Groupexa — Groupes de personnes",
    description: "Affiche les membres de vos groupes (carte, badges, frise du jour ou zones).",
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
    unknown: "Inconnu",
    timeline_loading: "Chargement de la frise du jour…",
    timeline_no_history: "Aucun historique disponible aujourd'hui.",
    timeline_arrived: "Arrivée",
    timeline_left: "Départ",
    zones_empty: "Aucun membre à afficher par zone.",
    editor_groups: "Groupes à afficher",
    editor_no_sensors: "Aucun capteur Groupexa détecté.",
    editor_mode: "Mode d'affichage",
    editor_mode_card: "Carte (avatars + détails)",
    editor_mode_badges: "Badges compacts",
    editor_mode_timeline: "Frise du jour (arrivées / départs)",
    editor_mode_zones: "Zones (maison, travail, absent…)",
    editor_style: "Style de carte",
    editor_style_classic: "Classique (défaut)",
    editor_style_glass: "Verre dépoli (glass)",
    editor_style_minimal: "Minimaliste",
    editor_title: "Titre (optionnel)",
    editor_show_schedule: "Afficher l'état des horaires",
  },
  en: {
    name: "Groupexa — People groups",
    description: "Shows members of your Groupexa groups (card, badges, day timeline or zones).",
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
    unknown: "Unknown",
    timeline_loading: "Loading today's timeline…",
    timeline_no_history: "No history available today.",
    timeline_arrived: "Arrived",
    timeline_left: "Left",
    zones_empty: "No members to display by zone.",
    editor_groups: "Groups to display",
    editor_no_sensors: "No Groupexa sensor found.",
    editor_mode: "Display mode",
    editor_mode_card: "Card (avatars + details)",
    editor_mode_badges: "Compact badges",
    editor_mode_timeline: "Day timeline (arrivals / departures)",
    editor_mode_zones: "Zones (home, work, away…)",
    editor_style: "Card style",
    editor_style_classic: "Classic (default)",
    editor_style_glass: "Frosted glass",
    editor_style_minimal: "Minimal",
    editor_title: "Title (optional)",
    editor_show_schedule: "Show schedule status",
  },
  de: {
    name: "Groupexa — Personengruppen",
    description: "Zeigt Mitglieder deiner Groupexa-Gruppen (Karte, Badges, Tagesverlauf oder Zonen).",
    present: "{present}/{total} anwesend",
    no_entities: "Wähle mindestens einen Groupexa-Sensor in der Kartenkonfiguration aus.",
    entity_missing: "Entität nicht gefunden: {entity}",
    no_members: "Keine Mitglieder in dieser Gruppe.",
    active: "Aktiv",
    inactive: "Inaktiv (außerhalb des Zeitplans)",
    guest_expires_in: "Läuft ab in {rel}",
    guest_expired: "Abgelaufen",
    home: "Zu Hause",
    away: "Abwesend",
    unknown: "Unbekannt",
    timeline_loading: "Heutiger Verlauf wird geladen…",
    timeline_no_history: "Heute kein Verlauf verfügbar.",
    timeline_arrived: "Ankunft",
    timeline_left: "Abgang",
    zones_empty: "Keine Mitglieder nach Zonen anzuzeigen.",
    editor_groups: "Anzuzeigende Gruppen",
    editor_no_sensors: "Kein Groupexa-Sensor gefunden.",
    editor_mode: "Anzeigemodus",
    editor_mode_card: "Karte (Avatare + Details)",
    editor_mode_badges: "Kompakte Badges",
    editor_mode_timeline: "Tagesverlauf (Ankünfte / Abgänge)",
    editor_mode_zones: "Zonen (Zu Hause, Arbeit, Abwesend…)",
    editor_style: "Kartenstil",
    editor_style_classic: "Klassisch (Standard)",
    editor_style_glass: "Milchglas (Glass)",
    editor_style_minimal: "Minimalistisch",
    editor_title: "Titel (optional)",
    editor_show_schedule: "Zeitplanstatus anzeigen",
  },
  es: {
    name: "Groupexa — Grupos de personas",
    description: "Muestra los miembros de tus grupos Groupexa (tarjeta, insignias, línea temporal o zonas).",
    present: "{present}/{total} presente(s)",
    no_entities: "Selecciona al menos un sensor Groupexa en la configuración de la tarjeta.",
    entity_missing: "Entidad no encontrada: {entity}",
    no_members: "No hay miembros en este grupo.",
    active: "Activo",
    inactive: "Inactivo (fuera de horario)",
    guest_expires_in: "Vence en {rel}",
    guest_expired: "Vencido",
    home: "En casa",
    away: "Ausente",
    unknown: "Desconocido",
    timeline_loading: "Cargando la línea temporal de hoy…",
    timeline_no_history: "No hay historial disponible hoy.",
    timeline_arrived: "Llegada",
    timeline_left: "Salida",
    zones_empty: "No hay miembros para mostrar por zona.",
    editor_groups: "Grupos a mostrar",
    editor_no_sensors: "No se encontró ningún sensor Groupexa.",
    editor_mode: "Modo de visualización",
    editor_mode_card: "Tarjeta (avatares + detalles)",
    editor_mode_badges: "Insignias compactas",
    editor_mode_timeline: "Línea temporal del día (llegadas / salidas)",
    editor_mode_zones: "Zonas (casa, trabajo, ausente…)",
    editor_style: "Estilo de tarjeta",
    editor_style_classic: "Clásico (predeterminado)",
    editor_style_glass: "Cristal esmerilado (glass)",
    editor_style_minimal: "Minimalista",
    editor_title: "Título (opcional)",
    editor_show_schedule: "Mostrar estado del horario",
  },
  it: {
    name: "Groupexa — Gruppi di persone",
    description: "Mostra i membri dei tuoi gruppi Groupexa (scheda, badge, cronologia giornaliera o zone).",
    present: "{present}/{total} presente/i",
    no_entities: "Seleziona almeno un sensore Groupexa nella configurazione della scheda.",
    entity_missing: "Entità non trovata: {entity}",
    no_members: "Nessun membro in questo gruppo.",
    active: "Attivo",
    inactive: "Inattivo (fuori orario)",
    guest_expires_in: "Scade tra {rel}",
    guest_expired: "Scaduto",
    home: "A casa",
    away: "Assente",
    unknown: "Sconosciuto",
    timeline_loading: "Caricamento della cronologia di oggi…",
    timeline_no_history: "Nessuna cronologia disponibile oggi.",
    timeline_arrived: "Arrivo",
    timeline_left: "Uscita",
    zones_empty: "Nessun membro da mostrare per zona.",
    editor_groups: "Gruppi da mostrare",
    editor_no_sensors: "Nessun sensore Groupexa trovato.",
    editor_mode: "Modalità di visualizzazione",
    editor_mode_card: "Scheda (avatar + dettagli)",
    editor_mode_badges: "Badge compatti",
    editor_mode_timeline: "Cronologia del giorno (arrivi / uscite)",
    editor_mode_zones: "Zone (casa, lavoro, assente…)",
    editor_style: "Stile scheda",
    editor_style_classic: "Classico (predefinito)",
    editor_style_glass: "Vetro satinato (glass)",
    editor_style_minimal: "Minimalista",
    editor_title: "Titolo (opzionale)",
    editor_show_schedule: "Mostra stato orario",
  },
  nl: {
    name: "Groupexa — Personengroepen",
    description: "Toont leden van je Groupexa-groepen (kaart, badges, dagtijdlijn of zones).",
    present: "{present}/{total} aanwezig",
    no_entities: "Selecteer minstens één Groupexa-sensor in de kaartconfiguratie.",
    entity_missing: "Entiteit niet gevonden: {entity}",
    no_members: "Geen leden in deze groep.",
    active: "Actief",
    inactive: "Inactief (buiten schema)",
    guest_expires_in: "Vervalt over {rel}",
    guest_expired: "Vervallen",
    home: "Thuis",
    away: "Afwezig",
    unknown: "Onbekend",
    timeline_loading: "Tijdlijn van vandaag laden…",
    timeline_no_history: "Geen geschiedenis beschikbaar vandaag.",
    timeline_arrived: "Aankomst",
    timeline_left: "Vertrek",
    zones_empty: "Geen leden om per zone te tonen.",
    editor_groups: "Weer te geven groepen",
    editor_no_sensors: "Geen Groupexa-sensor gevonden.",
    editor_mode: "Weergavemodus",
    editor_mode_card: "Kaart (avatars + details)",
    editor_mode_badges: "Compacte badges",
    editor_mode_timeline: "Dagtijdlijn (aankomsten / vertrekken)",
    editor_mode_zones: "Zones (thuis, werk, afwezig…)",
    editor_style: "Kaartstijl",
    editor_style_classic: "Klassiek (standaard)",
    editor_style_glass: "Matglas (glass)",
    editor_style_minimal: "Minimalistisch",
    editor_title: "Titel (optioneel)",
    editor_show_schedule: "Schemastatus tonen",
  },
};

const VALID_MODES = new Set(["card", "badges", "timeline", "zones"]);
const VALID_STYLES = new Set(["classic", "glass", "minimal"]);
const SUPPORTED_LANGS = new Set(["fr", "en", "de", "es", "it", "nl"]);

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
  const code = String(raw).toLowerCase().split("-")[0].split("_")[0];
  return SUPPORTED_LANGS.has(code) ? code : "en";
}

function gxT(hass, key, vars = {}) {
  const lang = gxLang(hass);
  let text = CARD_I18N[lang]?.[key] ?? CARD_I18N.en[key] ?? key;
  for (const [k, v] of Object.entries(vars)) {
    text = text.replaceAll("{" + k + "}", String(v ?? ""));
  }
  return text;
}

function gxDarkerAccent(hex) {
  const raw = String(hex || "").trim();
  if (!/^#[0-9a-fA-F]{6}$/.test(raw)) return "#0277bd";
  let r = parseInt(raw.slice(1, 3), 16);
  let g = parseInt(raw.slice(3, 5), 16);
  let b = parseInt(raw.slice(5, 7), 16);
  // Assure un contraste >= 4.5:1 avec du texte blanc (#fff)
  const lum = (rr, gg, bb) => {
    const f = (c) => {
      const s = c / 255;
      return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
    };
    return 0.2126 * f(rr) + 0.7152 * f(gg) + 0.0722 * f(bb);
  };
  let factor = 1;
  while (factor > 0.35 && (1.05 / (lum(r * factor, g * factor, b * factor) + 0.05)) < 4.6) {
    factor -= 0.08;
  }
  const toHex = (n) => Math.max(0, Math.min(255, Math.round(n))).toString(16).padStart(2, "0");
  return "#" + toHex(r * factor) + toHex(g * factor) + toHex(b * factor);
}

function gxFormatExpiresIn(hass, isoStr) {
  if (!isoStr) return "";
  const target = new Date(isoStr).getTime();
  if (Number.isNaN(target)) return "";
  const diffMin = Math.round((target - Date.now()) / 60000);
  if (diffMin <= 0) return gxT(hass, "guest_expired");
  const lang = gxLang(hass);
  const days = Math.floor(diffMin / 1440);
  const hours = Math.floor((diffMin % 1440) / 60);
  const mins = diffMin % 60;
  let rel = "";
  const dUnit = lang === "fr" ? " j " : lang === "de" ? " T " : lang === "it" ? " g " : "d ";
  if (days > 0) rel = days + dUnit + hours + "h";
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
      color: st.attributes.color || "#0277bd",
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

function gxFormatHourMin(ts) {
  const d = new Date(ts);
  return String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0");
}

function gxZoneMeta(hass, stateKey) {
  if (stateKey === "home") {
    return { key: "home", label: gxT(hass, "home"), icon: "mdi:home", order: 0 };
  }
  if (stateKey === "not_home") {
    return { key: "not_home", label: gxT(hass, "away"), icon: "mdi:home-export-outline", order: 99 };
  }
  if (!stateKey || stateKey === "unknown" || stateKey === "unavailable") {
    return { key: "unknown", label: gxT(hass, "unknown"), icon: "mdi:help-circle-outline", order: 100 };
  }
  const states = hass?.states || {};
  for (const [eid, st] of Object.entries(states)) {
    if (!eid.startsWith("zone.")) continue;
    const fname = st?.attributes?.friendly_name || "";
    if (fname.toLowerCase() === String(stateKey).toLowerCase()) {
      return { key: fname, label: fname, icon: st?.attributes?.icon || "mdi:map-marker", order: 10 };
    }
  }
  return { key: stateKey, label: stateKey, icon: "mdi:map-marker", order: 20 };
}

class GroupexaCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._hass = null;
    this._lastSig = "";
    this._timelineData = null;
    this._timelineLoading = false;
    this._timelineFetchedAt = 0;
    this._timelineKey = "";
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
      style: "classic",
      show_schedule: true,
    };
  }

  disconnectedCallback() {
    this._timelineLoading = false;
  }

  setConfig(config) {
    if (!config || typeof config !== "object") {
      throw new Error("Invalid configuration");
    }
    this._config = {
      mode: VALID_MODES.has(config.mode) ? config.mode : "card",
      style: VALID_STYLES.has(config.style) ? config.style : "classic",
      show_schedule: config.show_schedule !== false,
      title: config.title || "",
      entity: config.entity || "",
      entities: Array.isArray(config.entities) ? [...config.entities] : [],
    };
    this._lastSig = "";
    this._timelineFetchedAt = 0;
    this._render();
  }

  _computeSignature(hass) {
    const entities = gxNormalizeEntities(this._config);
    const parts = [gxLang(hass), this._config.mode, this._config.style];
    const personIds = new Set();
    for (const eid of entities) {
      const st = hass?.states?.[eid];
      if (!st) {
        parts.push(eid + ":missing");
        continue;
      }
      parts.push(eid + ":" + st.state + ":" + (st.last_updated || ""));
      const a = st.attributes || {};
      if (Array.isArray(a.members_detail)) {
        for (const m of a.members_detail) {
          const pid = m.type === "person" ? m.id : m.person;
          if (pid) personIds.add(pid);
        }
      }
    }
    for (const pid of [...personIds].sort()) {
      const ps = hass?.states?.[pid];
      parts.push(pid + ":" + (ps ? ps.state + ":" + (ps.last_updated || "") : "none"));
    }
    return parts.join("|");
  }

  shouldUpdate(hass) {
    const sig = this._computeSignature(hass);
    if (sig === this._lastSig) return false;
    this._lastSig = sig;
    return true;
  }

  set hass(hass) {
    const changed = this.shouldUpdate(hass);
    this._hass = hass;
    if (!changed) return;
    if (this._config.mode === "timeline") {
      this._maybeFetchTimeline();
    }
    this._render();
  }

  getCardSize() {
    const count = gxNormalizeEntities(this._config).length || 1;
    if (this._config.mode === "badges") return 1;
    return Math.max(2, count * 2);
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
          person_id: personId || (String(m.id).startsWith("person.") ? m.id : null),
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
        person_id: id.startsWith("person.") ? id : null,
        name: names[i] || ps?.attributes?.friendly_name || id,
        state: ps?.state ?? (presentSet.has(id) ? "home" : "not_home"),
        home: ps ? ps.state === "home" : presentSet.has(id),
        entity_picture: ps?.attributes?.entity_picture || null,
      };
    });
  }

  _collectPersonIds(entities) {
    const seen = new Set();
    for (const eid of entities) {
      const st = this._hass?.states?.[eid];
      if (!st) continue;
      for (const m of this._membersFromState(st)) {
        if (m.person_id) seen.add(m.person_id);
      }
    }
    return [...seen];
  }

  async _maybeFetchTimeline() {
    if (!this._hass || this._timelineLoading) return;
    const entities = gxNormalizeEntities(this._config);
    const personIds = this._collectPersonIds(entities);
    const key = personIds.join(",");
    const now = Date.now();
    if (key === this._timelineKey && now - this._timelineFetchedAt < 60000) return;
    if (!personIds.length || typeof this._hass.callApi !== "function") {
      this._timelineData = {};
      this._timelineKey = key;
      this._timelineFetchedAt = now;
      return;
    }
    this._timelineLoading = true;
    this._timelineKey = key;
    try {
      const dayStart = new Date();
      dayStart.setHours(0, 0, 0, 0);
      const url =
        "history/period/" +
        encodeURIComponent(dayStart.toISOString()) +
        "?filter_entity_id=" +
        encodeURIComponent(personIds.join(",")) +
        "&minimal_response&no_attributes";
      const rows = await this._hass.callApi("GET", url);
      const map = {};
      if (Array.isArray(rows)) {
        for (const series of rows) {
          if (!Array.isArray(series) || !series.length) continue;
          const eid = series[0].entity_id;
          if (!eid) continue;
          map[eid] = series
            .map((pt) => ({ state: pt.state, ts: new Date(pt.last_changed || pt.last_updated).getTime() }))
            .filter((p) => !Number.isNaN(p.ts));
        }
      }
      this._timelineData = map;
      this._timelineFetchedAt = Date.now();
    } catch (_err) {
      this._timelineData = {};
      this._timelineFetchedAt = Date.now();
    } finally {
      this._timelineLoading = false;
      this._render();
    }
  }

  _renderTimeline(entities) {
    const hass = this._hass;
    const dayStart = new Date();
    dayStart.setHours(0, 0, 0, 0);
    const startMs = dayStart.getTime();
    const nowMs = Date.now();
    const spanMs = Math.max(60000, nowMs - startMs);

    const rows = [];
    const seen = new Set();
    for (const eid of entities) {
      const st = hass?.states?.[eid];
      if (!st) continue;
      const color = gxDarkerAccent(st.attributes?.color || "#0277bd");
      for (const m of this._membersFromState(st)) {
        const key = m.person_id || m.id;
        if (seen.has(key)) continue;
        seen.add(key);
        const pts = (this._timelineData && m.person_id && this._timelineData[m.person_id]) || [];
        const segments = [];
        const events = [];
        if (pts.length) {
          for (let i = 0; i < pts.length; i++) {
            const cur = pts[i];
            const nextTs = i + 1 < pts.length ? pts[i + 1].ts : nowMs;
            const segStart = Math.max(startMs, cur.ts);
            const segEnd = Math.min(nowMs, nextTs);
            if (segEnd > segStart) {
              segments.push({
                left: ((segStart - startMs) / spanMs) * 100,
                width: Math.max(0.8, ((segEnd - segStart) / spanMs) * 100),
                home: cur.state === "home",
                state: cur.state,
              });
            }
            if (i > 0 && cur.state !== pts[i - 1].state && cur.ts >= startMs) {
              events.push({
                ts: cur.ts,
                label: cur.state === "home" ? gxT(hass, "timeline_arrived") : gxT(hass, "timeline_left"),
                home: cur.state === "home",
              });
            }
          }
        } else {
          segments.push({ left: 0, width: 100, home: m.home, state: m.state });
        }
        rows.push({ member: m, color, segments, events });
      }
    }

    if (this._timelineLoading && !this._timelineData) {
      return `<div class="empty">${gxEsc(gxT(hass, "timeline_loading"))}</div>`;
    }
    if (!rows.length) {
      return `<div class="empty">${gxEsc(gxT(hass, "timeline_no_history"))}</div>`;
    }

    const midLabel = gxFormatHourMin(startMs + spanMs / 2);
    const nowLabel = gxFormatHourMin(nowMs);
    return `
      <div class="tl-axis"><span>00:00</span><span>${gxEsc(midLabel)}</span><span>${gxEsc(nowLabel)}</span></div>
      <div class="tl-list">
        ${rows.map(({ member, color, segments, events }) => `
          <div class="tl-row">
            <div class="tl-who">
              ${member.entity_picture
                ? `<img class="tl-ava" src="${gxEsc(member.entity_picture)}" alt="${gxEsc(member.name)}" />`
                : `<span class="tl-ava" style="background:${gxEsc(color)}">${gxEsc(gxInitials(member.name))}</span>`}
              <span class="tl-name">${gxEsc(member.name)}</span>
            </div>
            <div class="tl-bar-wrap">
              <div class="tl-bar">
                ${segments.map((s) => `
                  <div class="tl-seg ${s.home ? "home" : "away"}"
                       style="left:${s.left.toFixed(2)}%;width:${s.width.toFixed(2)}%;${s.home ? `background:${gxEsc(color)};` : ""}"
                       title="${gxEsc(s.state)}"></div>
                `).join("")}
              </div>
              ${events.length ? `
                <div class="tl-events">
                  ${events.slice(-4).map((ev) => `
                    <span class="tl-ev ${ev.home ? "in" : "out"}">${gxEsc(ev.label)} ${gxEsc(gxFormatHourMin(ev.ts))}</span>
                  `).join("")}
                </div>` : ""}
            </div>
          </div>
        `).join("")}
      </div>
    `;
  }

  _renderZones(entities) {
    const hass = this._hass;
    const byZone = new Map();
    const seen = new Set();

    for (const eid of entities) {
      const st = hass?.states?.[eid];
      if (!st) continue;
      const color = gxDarkerAccent(st.attributes?.color || "#0277bd");
      for (const m of this._membersFromState(st)) {
        const key = m.person_id || m.id;
        if (seen.has(key)) continue;
        seen.add(key);
        const zm = gxZoneMeta(hass, m.state);
        if (!byZone.has(zm.key)) {
          byZone.set(zm.key, { ...zm, members: [] });
        }
        byZone.get(zm.key).members.push({ ...m, color });
      }
    }

    const zones = [...byZone.values()].sort((a, b) => a.order - b.order || a.label.localeCompare(b.label));
    if (!zones.length) {
      return `<div class="empty">${gxEsc(gxT(hass, "zones_empty"))}</div>`;
    }

    return `
      <div class="zones-grid">
        ${zones.map((z) => `
          <div class="zone-card ${z.key === "home" ? "is-home" : ""}">
            <div class="zone-head">
              <span class="zone-icon" aria-hidden="true"><ha-icon icon="${gxEsc(z.icon)}"></ha-icon></span>
              <span class="zone-title">${gxEsc(z.label)}</span>
              <span class="counter">${z.members.length}</span>
            </div>
            <div class="avatars">
              ${z.members.map((m) => `
                <div class="member ${m.home ? "home" : "away"}" style="--gx-color:${gxEsc(m.color)}" title="${gxEsc(m.name)}">
                  <div class="avatar-wrap">
                    ${m.entity_picture
                      ? `<img class="avatar" src="${gxEsc(m.entity_picture)}" alt="${gxEsc(m.name)}" />`
                      : `<div class="avatar">${gxEsc(gxInitials(m.name))}</div>`}
                    <span class="dot" aria-hidden="true"></span>
                  </div>
                  <div class="member-name">${gxEsc(m.name)}</div>
                </div>
              `).join("")}
            </div>
          </div>
        `).join("")}
      </div>
    `;
  }

  _render() {
    if (!this.shadowRoot) return;
    const hass = this._hass;
    const entities = gxNormalizeEntities(this._config);
    const mode = this._config.mode || "card";
    const cardStyle = this._config.style || "classic";
    const showSchedule = this._config.show_schedule !== false;
    const title = this._config.title || "";

    const style = `
      <style>
        :host { display: block; }
        ha-card {
          display: block;
          padding: 14px 16px;
          background: var(--ha-card-background, var(--card-background-color, #fff));
          color: var(--primary-text-color, #1f2937);
          border-radius: var(--ha-card-border-radius, 12px);
          box-shadow: var(--ha-card-box-shadow, 0 2px 6px rgba(0, 0, 0, 0.08));
          border: 1px solid var(--ha-card-border-color, var(--divider-color, rgba(127, 127, 127, 0.18)));
          transition: background-color 160ms ease, box-shadow 160ms ease;
        }
        /* Style: glass (verre dépoli avec repli propre) */
        ha-card.style-glass {
          background: color-mix(in srgb, var(--ha-card-background, var(--card-background-color, #fff)) 72%, transparent);
          -webkit-backdrop-filter: blur(14px) saturate(140%);
          backdrop-filter: blur(14px) saturate(140%);
          border: 1px solid color-mix(in srgb, var(--primary-text-color, #1f2937) 14%, transparent);
          box-shadow: var(--ha-card-box-shadow, 0 8px 24px rgba(0, 0, 0, 0.12));
        }
        @supports not (backdrop-filter: blur(1px)) {
          ha-card.style-glass {
            background: var(--ha-card-background, var(--card-background-color, #fff));
          }
        }
        ha-card.style-glass .group-block,
        ha-card.style-glass .zone-card,
        ha-card.style-glass .badge-chip {
          background: color-mix(in srgb, var(--secondary-background-color, #f4f6f9) 55%, transparent);
          border-color: color-mix(in srgb, var(--primary-text-color, #1f2937) 14%, transparent);
        }
        /* Style: minimal */
        ha-card.style-minimal {
          background: transparent;
          box-shadow: none;
          border: none;
          padding: 8px 4px;
        }
        ha-card.style-minimal .group-block,
        ha-card.style-minimal .zone-card {
          background: transparent;
          border: none;
          border-bottom: 1px solid var(--divider-color, rgba(127, 127, 127, 0.24));
          border-left: 3px solid var(--gx-color, #0277bd);
          border-radius: 4px;
          padding: 8px 10px;
        }
        ha-card.style-minimal .badge-chip {
          background: transparent;
          border: 1px solid var(--divider-color, rgba(127, 127, 127, 0.35));
        }
        .card-title { font-size: 16px; font-weight: 600; margin: 0 0 12px; color: var(--primary-text-color, #1f2937); }
        .empty { font-size: 13px; color: var(--secondary-text-color, #4b5563); padding: 8px 0; }
        .groups-stack { display: flex; flex-direction: column; gap: 14px; }
        .group-block {
          border: 1px solid var(--divider-color, rgba(127, 127, 127, 0.22));
          border-left: 4px solid var(--gx-color, #0277bd);
          border-radius: calc(var(--ha-card-border-radius, 12px) - 2px);
          padding: 12px;
          background: var(--secondary-background-color, rgba(127, 127, 127, 0.05));
        }
        .group-block.inactive { opacity: 0.85; }
        .group-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 10px; flex-wrap: wrap; }
        .group-id { display: flex; align-items: center; gap: 10px; min-width: 0; }
        .group-icon {
          width: 34px; height: 34px; border-radius: 50%;
          display: inline-flex; align-items: center; justify-content: center;
          color: #fff; background: var(--gx-color, #0277bd); flex-shrink: 0; --mdc-icon-size: 20px;
        }
        .group-name { font-size: 15px; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
        .group-right { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
        .counter { font-size: 12px; font-weight: 600; padding: 3px 9px; border-radius: 999px; background: rgba(127, 127, 127, 0.16); color: var(--primary-text-color, #1f2937); }
        .sched-pill { font-size: 11px; font-weight: 600; padding: 2px 8px; border-radius: 999px; }
        .sched-pill.on { background: rgba(46, 125, 50, 0.16); color: var(--success-color, #1b5e20); }
        .sched-pill.off { background: rgba(230, 81, 0, 0.16); color: var(--warning-color, #bf360c); }
        .avatars { display: flex; flex-wrap: wrap; gap: 10px; }
        .member { display: flex; flex-direction: column; align-items: center; width: 60px; gap: 4px; }
        .avatar-wrap { position: relative; width: 44px; height: 44px; }
        .avatar {
          width: 44px; height: 44px; border-radius: 50%; object-fit: cover;
          display: flex; align-items: center; justify-content: center;
          font-size: 14px; font-weight: 700; color: #fff;
          background: var(--gx-color, #0277bd); border: 2px solid var(--gx-color, #0277bd); box-sizing: border-box;
        }
        .member.away .avatar { background: #525b66; border-color: #525b66; filter: grayscale(100%); opacity: 0.85; }
        .dot {
          position: absolute; right: 0; bottom: 0; width: 12px; height: 12px; border-radius: 50%;
          border: 2px solid var(--ha-card-background, var(--card-background-color, #fff));
          background: #6b7280; box-sizing: border-box;
        }
        .member.home .dot { background: var(--success-color, #2e7d32); }
        .member-name { font-size: 11px; text-align: center; max-width: 60px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--primary-text-color, #1f2937); }
        .member.away .member-name { color: var(--secondary-text-color, #4b5563); }
        .badges-row { display: flex; flex-wrap: wrap; gap: 8px; }
        .badge-chip {
          display: inline-flex; align-items: center; gap: 7px; padding: 6px 11px 6px 7px;
          border-radius: 999px; border: 1px solid var(--divider-color, rgba(127, 127, 127, 0.25));
          background: var(--secondary-background-color, rgba(127, 127, 127, 0.06)); font-size: 13px;
        }
        .badge-chip.inactive { opacity: 0.82; }
        .badge-ico { width: 24px; height: 24px; border-radius: 50%; display: inline-flex; align-items: center; justify-content: center; color: #fff; background: var(--gx-color, #0277bd); --mdc-icon-size: 15px; }
        .badge-cnt { font-weight: 700; color: var(--primary-text-color, #1f2937); }
        .tl-axis { display: flex; justify-content: space-between; font-size: 11px; color: var(--secondary-text-color, #4b5563); margin-bottom: 8px; padding-left: 116px; }
        .tl-list { display: flex; flex-direction: column; gap: 10px; }
        .tl-row { display: flex; align-items: flex-start; gap: 10px; }
        .tl-who { width: 106px; flex-shrink: 0; display: flex; align-items: center; gap: 6px; min-width: 0; }
        .tl-ava { width: 26px; height: 26px; border-radius: 50%; object-fit: cover; display: inline-flex; align-items: center; justify-content: center; color: #fff; font-size: 11px; font-weight: 700; flex-shrink: 0; }
        .tl-name { font-size: 12px; font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
        .tl-bar-wrap { flex: 1; min-width: 0; }
        .tl-bar { position: relative; height: 14px; border-radius: 7px; background: rgba(127, 127, 127, 0.18); overflow: hidden; }
        .tl-seg { position: absolute; top: 0; bottom: 0; }
        .tl-seg.away { background: rgba(127, 127, 127, 0.34); }
        .tl-events { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 4px; }
        .tl-ev { font-size: 11px; font-weight: 500; padding: 1px 6px; border-radius: 999px; }
        .tl-ev.in { background: rgba(46, 125, 50, 0.16); color: var(--success-color, #1b5e20); }
        .tl-ev.out { background: rgba(127, 127, 127, 0.18); color: var(--primary-text-color, #1f2937); }
        .zones-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(190px, 1fr)); gap: 10px; }
        .zone-card { border: 1px solid var(--divider-color, rgba(127, 127, 127, 0.22)); border-radius: calc(var(--ha-card-border-radius, 12px) - 2px); padding: 10px 12px; background: var(--secondary-background-color, rgba(127, 127, 127, 0.05)); }
        .zone-card.is-home { border-color: rgba(46, 125, 50, 0.5); }
        .zone-head { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; }
        .zone-icon { color: var(--primary-color, #0277bd); --mdc-icon-size: 18px; display: inline-flex; }
        .zone-title { font-size: 14px; font-weight: 600; flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
        :focus-visible { outline: 2px solid var(--primary-color, #0277bd); outline-offset: 2px; }
        @media (prefers-reduced-motion: reduce) {
          *, *::before, *::after { transition: none !important; animation: none !important; }
        }
        @media (max-width: 480px) {
          .tl-axis { padding-left: 88px; }
          .tl-who { width: 78px; }
        }
      </style>
    `;

    let body = "";
    if (!entities.length) {
      body = `<div class="empty">${gxEsc(gxT(hass, "no_entities"))}</div>`;
    } else if (mode === "timeline") {
      body = this._renderTimeline(entities);
    } else if (mode === "zones") {
      body = this._renderZones(entities);
    } else if (mode === "badges") {
      const chips = entities.map((eid) => {
        const st = hass?.states?.[eid];
        if (!st) return `<span class="badge-chip">${gxEsc(gxT(hass, "entity_missing", { entity: eid }))}</span>`;
        const a = st.attributes || {};
        const color = gxDarkerAccent(a.color || "#0277bd");
        const icon = a.icon || "mdi:account-group";
        const name = a.group || a.friendly_name || eid;
        const members = this._membersFromState(st);
        const present = members.filter((m) => m.home).length;
        const total = members.length;
        const active = a.active !== false;
        return `
          <div class="badge-chip ${active ? "" : "inactive"}" style="--gx-color:${gxEsc(color)}">
            <span class="badge-ico" aria-hidden="true"><ha-icon icon="${gxEsc(icon)}"></ha-icon></span>
            <span>${gxEsc(name)}</span>
            <span class="badge-cnt">${present}/${total}</span>
          </div>`;
      });
      body = `<div class="badges-row">${chips.join("")}</div>`;
    } else {
      const blocks = entities.map((eid) => {
        const st = hass?.states?.[eid];
        if (!st) return `<div class="empty">${gxEsc(gxT(hass, "entity_missing", { entity: eid }))}</div>`;
        const a = st.attributes || {};
        const color = gxDarkerAccent(a.color || "#0277bd");
        const icon = a.icon || "mdi:account-group";
        const name = a.group || a.friendly_name || eid;
        const members = this._membersFromState(st);
        const present = members.filter((m) => m.home).length;
        const total = members.length;
        const active = a.active !== false;
        const hasSchedule = Boolean(a.schedule_enabled);
        const guestExpires = a.guest_expires_at;
        const guestExpired =
          Boolean(guestExpires) && new Date(guestExpires).getTime() <= Date.now();
        const guestPill = a.guest_enabled && guestExpires
          ? `<span class="sched-pill ${guestExpired ? "off" : "on"}">${gxEsc(gxFormatExpiresIn(hass, guestExpires))}</span>`
          : "";
        const schedPill = showSchedule && hasSchedule
          ? `<span class="sched-pill ${active ? "on" : "off"}">${gxEsc(gxT(hass, active ? "active" : "inactive"))}</span>`
          : "";
        const avatars = members.length
          ? `<div class="avatars">${members.map((m) => `
              <div class="member ${m.home ? "home" : "away"}" title="${gxEsc(m.name)} — ${gxEsc(gxT(hass, m.home ? "home" : "away"))}">
                <div class="avatar-wrap">
                  ${m.entity_picture
                    ? `<img class="avatar" src="${gxEsc(m.entity_picture)}" alt="${gxEsc(m.name)}" />`
                    : `<div class="avatar">${gxEsc(gxInitials(m.name))}</div>`}
                  <span class="dot" aria-hidden="true"></span>
                </div>
                <div class="member-name">${gxEsc(m.name)}</div>
              </div>`).join("")}</div>`
          : `<div class="empty">${gxEsc(gxT(hass, "no_members"))}</div>`;
        return `
          <div class="group-block ${active ? "" : "inactive"}" style="--gx-color:${gxEsc(color)}">
            <div class="group-head">
              <div class="group-id">
                <span class="group-icon" aria-hidden="true"><ha-icon icon="${gxEsc(icon)}"></ha-icon></span>
                <span class="group-name">${gxEsc(name)}</span>
              </div>
              <div class="group-right">
                ${guestPill}
                ${schedPill}
                <span class="counter">${gxEsc(gxT(hass, "present", { present, total }))}</span>
              </div>
            </div>
            ${avatars}
          </div>`;
      });
      body = `<div class="groups-stack">${blocks.join("")}</div>`;
    }

    this.shadowRoot.innerHTML = `
      ${style}
      <ha-card class="style-${gxEsc(cardStyle)}" role="region" aria-label="${gxEsc(title || gxT(hass, "name"))}">
        ${title ? `<div class="card-title">${gxEsc(title)}</div>` : ""}
        ${body}
      </ha-card>
    `;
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
      mode: VALID_MODES.has(config?.mode) ? config.mode : "card",
      style: VALID_STYLES.has(config?.style) ? config.style : "classic",
      show_schedule: config?.show_schedule !== false,
      title: config?.title || "",
      entities: gxNormalizeEntities(config),
    };
    this._render();
  }

  set hass(hass) {
    const prevLang = this._hass ? gxLang(this._hass) : null;
    this._hass = hass;
    if (prevLang === null || prevLang !== gxLang(hass)) {
      this._render();
    }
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

    this.shadowRoot.innerHTML = `
      <style>
        .ed { display: flex; flex-direction: column; gap: 12px; font-family: inherit; }
        label.field { display: flex; flex-direction: column; gap: 4px; font-size: 13px; }
        input[type="text"], select {
          padding: 7px 9px; border-radius: 6px;
          border: 1px solid var(--divider-color, #ccc);
          background: var(--card-background-color, #fff);
          color: var(--primary-text-color, #212121);
        }
        :focus-visible { outline: 2px solid var(--primary-color, #0277bd); outline-offset: 2px; }
        .list { display: flex; flex-direction: column; gap: 6px; }
        .item { display: flex; align-items: center; gap: 8px; font-size: 13px; }
        .sw { width: 12px; height: 12px; border-radius: 50%; display: inline-block; }
      </style>
      <div class="ed">
        <label class="field">
          <span>${gxEsc(gxT(hass, "editor_title"))}</span>
          <input type="text" id="ed-title" value="${gxEsc(this._config.title || "")}" />
        </label>
        <label class="field">
          <span>${gxEsc(gxT(hass, "editor_mode"))}</span>
          <select id="ed-mode">
            <option value="card" ${this._config.mode === "card" ? "selected" : ""}>${gxEsc(gxT(hass, "editor_mode_card"))}</option>
            <option value="badges" ${this._config.mode === "badges" ? "selected" : ""}>${gxEsc(gxT(hass, "editor_mode_badges"))}</option>
            <option value="timeline" ${this._config.mode === "timeline" ? "selected" : ""}>${gxEsc(gxT(hass, "editor_mode_timeline"))}</option>
            <option value="zones" ${this._config.mode === "zones" ? "selected" : ""}>${gxEsc(gxT(hass, "editor_mode_zones"))}</option>
          </select>
        </label>
        <label class="field">
          <span>${gxEsc(gxT(hass, "editor_style"))}</span>
          <select id="ed-style">
            <option value="classic" ${this._config.style === "classic" ? "selected" : ""}>${gxEsc(gxT(hass, "editor_style_classic"))}</option>
            <option value="glass" ${this._config.style === "glass" ? "selected" : ""}>${gxEsc(gxT(hass, "editor_style_glass"))}</option>
            <option value="minimal" ${this._config.style === "minimal" ? "selected" : ""}>${gxEsc(gxT(hass, "editor_style_minimal"))}</option>
          </select>
        </label>
        <label class="item">
          <input type="checkbox" id="ed-sched" ${this._config.show_schedule !== false ? "checked" : ""} />
          <span>${gxEsc(gxT(hass, "editor_show_schedule"))}</span>
        </label>
        <div class="field">
          <span>${gxEsc(gxT(hass, "editor_groups"))}</span>
          <div class="list">
            ${sensors.length
              ? sensors.map((s) => `
                <label class="item">
                  <input type="checkbox" data-eid="${gxEsc(s.entity_id)}" ${selected.has(s.entity_id) ? "checked" : ""} />
                  <span class="sw" style="background:${gxEsc(s.color)}" aria-hidden="true"></span>
                  <span>${gxEsc(s.group)}</span>
                </label>`).join("")
              : `<em>${gxEsc(gxT(hass, "editor_no_sensors"))}</em>`}
          </div>
        </div>
      </div>
    `;

    this.shadowRoot.getElementById("ed-title")?.addEventListener("input", (e) => {
      this._emit({ ...this._config, title: e.target.value });
    });
    this.shadowRoot.getElementById("ed-mode")?.addEventListener("change", (e) => {
      this._emit({ ...this._config, mode: e.target.value });
    });
    this.shadowRoot.getElementById("ed-style")?.addEventListener("change", (e) => {
      this._emit({ ...this._config, style: e.target.value });
    });
    this.shadowRoot.getElementById("ed-sched")?.addEventListener("change", (e) => {
      this._emit({ ...this._config, show_schedule: e.target.checked });
    });
    for (const cb of this.shadowRoot.querySelectorAll("input[data-eid]")) {
      cb.addEventListener("change", (e) => {
        const eid = e.target.dataset.eid;
        const next = new Set(this._config.entities || []);
        if (e.target.checked) next.add(eid);
        else next.delete(eid);
        this._emit({ ...this._config, entities: [...next] });
      });
    }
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
    description: "Groupes de personnes Groupexa (carte, badges, frise, zones — classic, glass, minimal)",
    preview: true,
  });
}
