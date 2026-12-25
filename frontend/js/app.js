// Dashboardens logik: inloggning, översikt, realtid via WebSocket,
// grafer, larm, sensorer och inställningar.
//
// Flödet: hämta /api/overview en gång, lyssna sedan på händelser från
// /api/ws och uppdatera bara det som ändrats. Tappas anslutningen
// återansluter sidan själv och hämtar en ny översikt.

import { LineChart } from "./chart.js";
import { ApiError, ago, api, clear, duration, fmt, h, num } from "./util.js";

const $ = (id) => document.getElementById(id);

const ROLE_RANK = { viewer: 1, operator: 2, admin: 3 };
const METRIC_LABEL = { temp_c: "Temperatur", rh_pct: "Luftfuktighet", offline: "Anslutning", sensor: "Sensor" };
const STATE_PILL = { online: "pill-ok", unknown: "pill-unknown", offline: "pill-offline" };
const SEVERITY_PILL = { ok: "pill-ok", warning: "pill-warning", critical: "pill-critical" };
const REFRESH_MS = { "1h": 10000, "6h": 30000, "24h": 60000, "7d": 300000, "30d": 600000 };
const THRESHOLD_FIELDS = [
  ["low_crit", "Kritisk låg"],
  ["low_warn", "Varning låg"],
  ["high_warn", "Varning hög"],
  ["high_crit", "Kritisk hög"],
  ["hysteresis", "Hysteres"],
];

const state = {
  user: null,
  nodes: new Map(),
  alarms: new Map(),
  room: null,
  thresholds: null,
  mqttConnected: false,
  nodeTimeout: 60,
  serverOffset: 0,
  wsOpen: false,
  ws: null,
  wsDelay: 1000,
  range: localStorage.getItem("ssrms-range") || "24h",
  nodeFilter: "",
  lastChartLoad: 0,
  chartData: null,
  history: null,
  tab: "overview",
  colors: new Map(),
  thresholdsDirty: false,
};

const charts = {};

const now = () => Date.now() / 1000 + state.serverOffset;
const can = (role) => state.user && ROLE_RANK[state.user.role] >= ROLE_RANK[role];

// Färgen följer noden, inte dess plats i listan. En nod behåller sin
// färg även om andra noder försvinner.
function colorFor(nodeId) {
  if (!state.colors.has(nodeId)) state.colors.set(nodeId, Math.min(state.colors.size, 7) + 1);
  return `var(--series-${state.colors.get(nodeId)})`;
}
function resolvedColor(nodeId) {
  const slot = colorFor(nodeId).slice(4, -1);
  return getComputedStyle(document.documentElement).getPropertyValue(slot).trim();
}

function toast(message) {
  const el = $("toast");
  el.textContent = message;
  el.hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => (el.hidden = true), 3500);
}

function pill(cls, text) {
  return h("span", { class: `pill ${cls}`, text });
}

function simBadge() {
  return h("span", { class: "badge-sim", title: "Data från simulatorn", text: "SIMULERAD" });
}

// Tema

function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  $("theme-toggle").textContent = theme === "dark" ? "Ljust läge" : "Mörkt läge";
  // Grafens färger hämtas om eftersom seriefärgerna har egna steg i mörkt läge.
  if (state.chartData) renderCharts();
}

function initTheme() {
  const stored = localStorage.getItem("ssrms-theme");
  const system = window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  applyTheme(stored || system);
  $("theme-toggle").addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    localStorage.setItem("ssrms-theme", next);
    applyTheme(next);
  });
}

// Inloggning

function showLogin(message) {
  state.user = null;
  if (state.ws) {
    const ws = state.ws;
    state.ws = null;
    ws.close();
  }
  $("app-view").hidden = true;
  $("login-view").hidden = false;
  const error = $("login-error");
  error.hidden = !message;
  error.textContent = message || "";
  $("login-form").username.focus();
}

async function onLogin(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const button = form.querySelector("button");
  button.disabled = true;
  try {
    state.user = await api.login(form.username.value.trim(), form.password.value);
    form.password.value = "";
    await startApp();
  } catch (err) {
    showLogin(err instanceof ApiError ? err.message : "Kunde inte nå servern");
  } finally {
    button.disabled = false;
  }
}

async function logout() {
  try {
    await api.logout();
  } finally {
    state.alarms.clear();
    state.nodes.clear();
    state.history = null;
    showLogin();
  }
}

function handleError(err) {
  if (err instanceof ApiError && err.status === 401) {
    showLogin("Sessionen har gått ut. Logga in igen.");
    return true;
  }
  toast(err instanceof ApiError ? err.message : "Kunde inte nå servern");
  return false;
}

// Översikt

async function loadOverview() {
  const data = await api.overview();
  state.serverOffset = data.server_time - Date.now() / 1000;
  state.mqttConnected = data.mqtt_connected;
  state.nodeTimeout = data.node_timeout_s;
  state.room = data.room;
  state.nodes = new Map(data.nodes.map((n) => [n.node_id, n]));
  state.alarms = new Map(data.alarms.map((a) => [a.id, a]));
  [...state.nodes.keys()].sort().forEach(colorFor);
  setThresholds(data.thresholds);
  renderAll();
}

function renderAll() {
  renderConnection();
  renderRoom();
  renderNodes();
  renderActiveAlarms();
  renderSensors();
  renderNodeFilter();
  renderSimBanner();
}

function renderConnection() {
  const el = $("conn-pill");
  if (!state.wsOpen) {
    el.className = "pill pill-unknown";
    el.textContent = "Återansluter";
  } else if (!state.mqttConnected) {
    el.className = "pill pill-warning";
    el.textContent = "Servern saknar MQTT";
  } else {
    el.className = "pill pill-ok";
    el.textContent = "Live";
  }
}

function renderRoom() {
  const room = state.room;
  const card = $("room-card");
  if (!room) return;
  card.dataset.status = room.status;
  const icon = { ok: "✓", warning: "!", critical: "✕", unknown: "?" }[room.status];
  const explain = {
    ok: "Alla värden inom gränserna.",
    warning: "Minst ett värde eller en nod kräver uppmärksamhet.",
    critical: "Minst ett värde har passerat en kritisk gräns.",
    unknown: "Ingen nod skickar data just nu. Statusen går inte att bedöma.",
  }[room.status];
  clear(
    card,
    h("span", { class: "muted small", text: "Rummets status" }),
    h("div", { class: "room-label" }, h("span", { class: "room-icon", "aria-hidden": "true", text: icon }), room.label),
    h("p", { class: "muted small", text: explain }),
    room.simulated ? h("div", {}, simBadge(), " ", h("span", { class: "muted small", text: "Bedömt på simulerad data" })) : null,
    h(
      "dl",
      { class: "room-facts" },
      h("div", {}, h("dt", { text: "Noder online" }), h("dd", { text: `${room.nodes_online} av ${room.nodes_total}` })),
      h("div", {}, h("dt", { text: "Aktiva larm" }), h("dd", { text: String(room.active_alarms) })),
    ),
  );
}

function valueBlock(value, unit, caption, current) {
  if (value == null || !current) {
    return h("div", {}, h("div", { class: "value-unknown", text: "Okänd" }), h("div", { class: "value-caption", text: caption }));
  }
  return h(
    "div",
    {},
    h("div", { class: "value-big" }, num(value, unit === "%" ? 0 : 1), h("span", { class: "unit", text: unit })),
    h("div", { class: "value-caption", text: caption }),
  );
}

function renderNodes() {
  const container = $("node-cards");
  const nodes = [...state.nodes.values()].sort((a, b) => a.node_id.localeCompare(b.node_id));
  if (!nodes.length) {
    clear(container, h("article", { class: "card empty", text: "Inga noder har hört av sig ännu. Starta en nod eller simulatorn." }));
    return;
  }
  const t = now();
  clear(
    container,
    nodes.map((n) => {
      const current = n.values_current;
      const lastKnown =
        !current && n.last_temp_c != null
          ? h("div", { class: "muted small", text: `Senast kända: ${num(n.last_temp_c, 1)} °C, ${num(n.last_rh_pct, 0)} %` })
          : null;
      return h(
        "article",
        { class: "card node-card", dataset: { level: n.level, state: n.state } },
        h(
          "div",
          { class: "node-card-head" },
          h(
            "span",
            { class: "node-name" },
            h("i", { class: `swatch${n.simulated ? " swatch-dashed" : ""}`, vars: { "--swatch": colorFor(n.node_id) } }),
            n.node_id,
          ),
          pill(STATE_PILL[n.state], n.state_label),
        ),
        h(
          "div",
          { class: "node-values" },
          valueBlock(n.last_temp_c, "°C", "Temperatur", current),
          valueBlock(n.last_rh_pct, "%", "Luftfuktighet", current),
        ),
        current && n.dew_point_c != null
          ? h("div", { class: "node-dew muted small", text: `Daggpunkt ${num(n.dew_point_c, 1)} °C` })
          : null,
        !n.sensor_ok ? pill("pill-warning", "Sensorfel") : null,
        lastKnown,
        h(
          "div",
          { class: "node-meta" },
          h("span", { text: `Senast ${ago(n.last_seen, t)}` }),
          n.rssi_dbm != null ? h("span", { text: `${n.rssi_dbm} dBm` }) : null,
          n.simulated ? simBadge() : null,
        ),
      );
    }),
  );
}

function renderSimBanner() {
  $("sim-banner").hidden = ![...state.nodes.values()].some((n) => n.simulated);
}

// Larm

function alarmRow(a) {
  const canAck = can("operator") && !a.acked_at;
  const status = a.acked_at ? pill("pill-acked", `Kvitterat av ${a.acked_by}`) : null;
  return h(
    "li",
    { class: "alarm" },
    pill(SEVERITY_PILL[a.severity], a.severity_label),
    h(
      "div",
      { class: "alarm-text" },
      h("div", { class: "alarm-title" }, `${a.node_id} · ${METRIC_LABEL[a.metric] || a.metric} `, a.simulated ? simBadge() : null),
      h("div", { text: a.message }),
      h("div", { class: "alarm-sub", text: `Sedan ${fmt.dateTime(a.raised_at)} (${ago(a.raised_at, now())})` }),
    ),
    canAck
      ? h("button", { class: "btn btn-small", type: "button", onclick: () => ackAlarm(a.id), text: "Kvittera" })
      : status,
  );
}

function renderActiveAlarms() {
  const alarms = [...state.alarms.values()].sort(
    (a, b) => (b.severity === "critical") - (a.severity === "critical") || b.raised_at - a.raised_at,
  );
  $("active-count").textContent = alarms.length ? `${alarms.length} st` : "";
  const container = $("active-alarms");
  if (!alarms.length) {
    clear(container, h("p", { class: "empty", text: "Inga aktiva larm." }));
    return;
  }
  clear(container, h("ul", { class: "alarm-list" }, alarms.map(alarmRow)));
}

async function ackAlarm(id) {
  try {
    const alarm = await api.ack(id);
    upsertAlarm(alarm);
    toast("Larmet kvitterat");
  } catch (err) {
    handleError(err);
  }
}

function upsertAlarm(alarm) {
  if (alarm.active) state.alarms.set(alarm.id, alarm);
  else state.alarms.delete(alarm.id);
  if (state.history) {
    const i = state.history.findIndex((a) => a.id === alarm.id);
    if (i >= 0) state.history[i] = alarm;
    else state.history.unshift(alarm);
  }
  renderActiveAlarms();
  if (state.tab === "alarms") renderHistory();
}

async function loadHistory() {
  try {
    state.history = await api.alarms(200);
    renderHistory();
  } catch (err) {
    handleError(err);
  }
}

// Nedladdningslänken följer valt intervall och vald nod.
function updateCsvLink() {
  const params = new URLSearchParams({ range: state.range });
  if (state.nodeFilter) params.set("node_id", state.nodeFilter);
  $("csv-link").href = `/api/readings.csv?${params}`;
}

// Högsta värdet under larmet för höga gränser, lägsta för låga.
function peakText(a) {
  const unit = { temp_c: "°C", rh_pct: "%" }[a.metric];
  return unit && a.peak_value != null ? `${num(a.peak_value, 1)} ${unit}` : "–";
}

function renderHistory() {
  const rows = state.history || [];
  if (!rows.length) {
    clear($("alarm-history"), h("p", { class: "empty", text: "Inga larm har registrerats." }));
    return;
  }
  clear(
    $("alarm-history"),
    h(
      "table",
      {},
      h("thead", {}, h("tr", {}, ["Larmades", "Nod", "Typ", "Högsta nivå", "Meddelande", "Värsta värde", "Status", "Kvitterat"].map((t) => h("th", { text: t })))),
      h(
        "tbody",
        {},
        rows.map((a) =>
          h(
            "tr",
            {},
            h("td", { text: fmt.dateTime(a.raised_at) }),
            h("td", {}, a.node_id, a.simulated ? [" ", simBadge()] : null),
            h("td", { text: METRIC_LABEL[a.metric] || a.metric }),
            h(
              "td",
              {},
              pill(SEVERITY_PILL[a.peak_severity], a.peak_severity_label),
              a.active && a.severity !== a.peak_severity
                ? h("div", { class: "muted small", text: `nu ${a.severity_label.toLowerCase()}` })
                : null,
            ),
            h("td", { text: a.message }),
            h("td", { class: "num", text: peakText(a) }),
            h("td", { text: a.active ? "Aktivt" : `Återställt ${fmt.dateTime(a.cleared_at)}` }),
            h("td", { text: a.acked_at ? `${a.acked_by}, ${fmt.dateTime(a.acked_at)}` : "–" }),
          ),
        ),
      ),
    ),
  );
}

// Sensorer

function renderSensors() {
  const nodes = [...state.nodes.values()].sort((a, b) => a.node_id.localeCompare(b.node_id));
  const container = $("sensor-table");
  if (!nodes.length) {
    clear(container, h("p", { class: "empty", text: "Inga noder registrerade." }));
    return;
  }
  const t = now();
  const head = ["Nod", "Status", "Senaste kontakt", "Signal", "Firmware", "Upptid", "Tappade meddelanden", "Omstarter", "Källa", ""];
  clear(
    container,
    h(
      "table",
      {},
      h("thead", {}, h("tr", {}, head.map((label, i) => h("th", { class: i >= 3 && i <= 7 && i !== 4 ? "num" : null, text: label })))),
      h(
        "tbody",
        {},
        nodes.map((n) =>
          h(
            "tr",
            {},
            h("td", { text: n.node_id }),
            h("td", {}, pill(STATE_PILL[n.state], n.state_label), !n.sensor_ok ? [" ", pill("pill-warning", "Sensorfel")] : null),
            h("td", { text: n.last_seen ? `${fmt.dateTime(n.last_seen)} (${ago(n.last_seen, t)})` : "aldrig" }),
            h("td", { class: "num", text: n.rssi_dbm != null ? `${n.rssi_dbm} dBm` : "–" }),
            h("td", { text: n.fw || "–" }),
            h("td", { class: "num", text: duration(n.uptime_s) }),
            h("td", { class: "num", text: String(n.seq_gaps) }),
            h("td", { class: "num", text: String(n.restarts) }),
            h("td", {}, n.simulated ? simBadge() : "Hårdvara"),
            h("td", {}, can("admin") && n.state !== "online" ? removeButton(n.node_id) : null),
          ),
        ),
      ),
    ),
  );
}

// Borttagning kräver två klick i stället för en blockerande dialog.
// Läget sparas utanför knappen eftersom tabellen ritas om när data kommer.
let armedRemoval = { id: null, until: 0 };

function removeButton(nodeId) {
  const armed = armedRemoval.id === nodeId && Date.now() < armedRemoval.until;
  const button = h("button", {
    class: "btn btn-small btn-danger",
    type: "button",
    text: armed ? "Bekräfta borttagning" : "Ta bort",
  });
  button.addEventListener("click", async () => {
    if (!(armedRemoval.id === nodeId && Date.now() < armedRemoval.until)) {
      armedRemoval = { id: nodeId, until: Date.now() + 5000 };
      button.textContent = "Bekräfta borttagning";
      return;
    }
    armedRemoval = { id: null, until: 0 };
    try {
      await api.removeNode(nodeId);
      toast(`Noden ${nodeId} togs bort`);
    } catch (err) {
      handleError(err);
    }
  });
  return button;
}

// Grafer

function renderNodeFilter() {
  const select = $("node-filter");
  const ids = [...state.nodes.keys()].sort();
  const current = select.value;
  clear(select, h("option", { value: "", text: "Alla noder" }), ids.map((id) => h("option", { value: id, text: id })));
  select.value = ids.includes(current) ? current : "";
}

function thresholdLines(metric) {
  const t = state.thresholds && state.thresholds[metric];
  if (!t) return [];
  return [
    { value: t.high_warn, kind: "warning", side: "high" },
    { value: t.high_crit, kind: "critical", side: "high" },
    { value: t.low_warn, kind: "warning", side: "low" },
    { value: t.low_crit, kind: "critical", side: "low" },
  ];
}

async function loadCharts() {
  state.lastChartLoad = Date.now();
  try {
    state.chartData = await api.readings(state.range, state.nodeFilter || null);
    renderCharts();
  } catch (err) {
    handleError(err);
  }
}

function renderCharts() {
  const data = state.chartData;
  if (!data) return;
  const ids = Object.keys(data.series).sort();
  const simulated = (id) => (state.nodes.get(id) ? state.nodes.get(id).simulated : id.startsWith("sim-"));
  const build = (column) =>
    ids.map((id) => ({
      id,
      label: id,
      color: resolvedColor(id),
      dashed: simulated(id),
      points: data.series[id].map((p) => [p[0], p[column], p[column + 1]]),
    }));
  const base = { from: data.from, to: data.to, bucket: data.bucket_s };
  charts.temp.setData({ ...base, series: build(1), thresholds: thresholdLines("temp_c") });
  charts.rh.setData({ ...base, series: build(3), thresholds: thresholdLines("rh_pct") });

  // Förklaring visas när det finns minst två serier.
  clear(
    $("chart-legend"),
    ids.length >= 2
      ? ids.map((id) =>
          h(
            "span",
            { class: "legend-item" },
            h("i", { class: `swatch${simulated(id) ? " swatch-dashed" : ""}`, vars: { "--swatch": colorFor(id) } }),
            id,
            simulated(id) ? h("span", { class: "muted small", text: "(simulerad)" }) : null,
          ),
        )
      : null,
  );
  renderChartTable(ids, data);
}

function renderChartTable(ids, data) {
  const rows = [];
  for (const id of ids) for (const p of data.series[id]) rows.push([p[0], id, p[1], p[2], p[3], p[4]]);
  rows.sort((a, b) => b[0] - a[0] || a[1].localeCompare(b[1]));
  if (!rows.length) {
    clear($("chart-table"), h("p", { class: "empty", text: "Ingen data för vald period." }));
    return;
  }
  const head = ["Tid", "Nod", "Temp medel", "Temp max", "Fukt medel", "Fukt max"];
  clear(
    $("chart-table"),
    h("p", { class: "muted small", text: `Intervall ${data.bucket_s} s. Senaste först, högst 500 rader.` }),
    h(
      "table",
      {},
      h("thead", {}, h("tr", {}, head.map((t, i) => h("th", { class: i >= 2 ? "num" : null, text: t })))),
      h(
        "tbody",
        {},
        rows.slice(0, 500).map((r) =>
          h(
            "tr",
            {},
            h("td", { text: fmt.dateTime(r[0]) }),
            h("td", { text: r[1] }),
            h("td", { class: "num", text: `${num(r[2], 1)} °C` }),
            h("td", { class: "num", text: `${num(r[3], 1)} °C` }),
            h("td", { class: "num", text: `${num(r[4], 1)} %` }),
            h("td", { class: "num", text: `${num(r[5], 1)} %` }),
          ),
        ),
      ),
    ),
  );
}

function initCharts() {
  charts.temp = new LineChart($("chart-temp"), { unit: "°C", decimals: 1, label: "Temperatur över tid per nod" });
  charts.rh = new LineChart($("chart-rh"), { unit: "%", decimals: 1, label: "Luftfuktighet över tid per nod" });
  const buttons = [...$("range-buttons").querySelectorAll("button")];
  const mark = () => buttons.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.range === state.range)));
  buttons.forEach((b) =>
    b.addEventListener("click", () => {
      state.range = b.dataset.range;
      localStorage.setItem("ssrms-range", state.range);
      updateCsvLink();
      mark();
      loadCharts();
    }),
  );
  mark();
  updateCsvLink();
  $("node-filter").addEventListener("change", (e) => {
    state.nodeFilter = e.target.value;
    updateCsvLink();
    loadCharts();
  });
}

// Inställningar

function setThresholds(thresholds) {
  state.thresholds = thresholds;
  if (!state.thresholdsDirty) renderThresholdForm();
  if (state.chartData) renderCharts();
}

function renderThresholdForm() {
  const form = $("threshold-form");
  const t = state.thresholds;
  if (!t) return;
  const editable = can("admin");
  const fieldset = (metric, title, unit) =>
    h(
      "fieldset",
      {},
      h("legend", { text: `${title} (${unit})` }),
      h(
        "div",
        { class: "fields-5" },
        THRESHOLD_FIELDS.map(([key, label]) =>
          h(
            "label",
            { class: "field" },
            h("span", { text: label }),
            h("input", {
              type: "number",
              step: "0.1",
              inputmode: "decimal",
              name: `${metric}.${key}`,
              value: String(t[metric][key]),
              disabled: !editable,
              required: true,
            }),
          ),
        ),
      ),
    );
  clear(
    form,
    h(
      "p",
      { class: "muted small" },
      "Ordningen måste vara kritisk låg < varning låg < varning hög < kritisk hög. ",
      "Hysteresen är hur långt tillbaka ett värde måste gå innan larmet återställs. ",
      `En nod räknas som Okänd efter ${state.nodeTimeout} s utan data.`,
    ),
    h("div", { class: "threshold-grid" }, fieldset("temp_c", "Temperatur", "°C"), fieldset("rh_pct", "Luftfuktighet", "%")),
    h("p", { id: "threshold-error", class: "form-error", role: "alert", hidden: true }),
    editable
      ? h(
          "div",
          { class: "form-actions" },
          h("button", { class: "btn btn-primary", type: "submit", text: "Spara och skicka till noderna" }),
          h("button", { class: "btn", type: "button", text: "Återställ formuläret", onclick: resetThresholdForm }),
        )
      : h("p", { class: "muted small", text: "Endast administratörer kan ändra larmgränserna." }),
  );
}

function resetThresholdForm() {
  state.thresholdsDirty = false;
  renderThresholdForm();
}

async function onSaveThresholds(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const data = { temp_c: {}, rh_pct: {} };
  for (const input of form.querySelectorAll("input")) {
    const [metric, key] = input.name.split(".");
    data[metric][key] = input.value === "" ? null : Number(input.value.replace(",", "."));
  }
  const error = $("threshold-error");
  try {
    const saved = await api.saveThresholds(data);
    state.thresholdsDirty = false;
    setThresholds(saved);
    toast("Gränserna sparade och skickade till noderna");
    if (can("admin")) loadAudit();
  } catch (err) {
    if (handleError(err)) return;
    error.hidden = false;
    error.textContent = err.message;
  }
}

async function loadAudit() {
  if (!can("admin")) return;
  try {
    const rows = await api.audit();
    clear(
      $("audit-log"),
      rows.length
        ? h(
            "table",
            {},
            h("thead", {}, h("tr", {}, ["Tid", "Användare", "Händelse", "Detaljer"].map((t) => h("th", { text: t })))),
            h(
              "tbody",
              {},
              rows.map((r) =>
                h("tr", {}, h("td", { text: fmt.dateTime(r.ts) }), h("td", { text: r.username || "system" }), h("td", { text: r.action }), h("td", { text: r.detail || "" })),
              ),
            ),
          )
        : h("p", { class: "empty", text: "Inga händelser." }),
    );
  } catch (err) {
    handleError(err);
  }
}

// Realtid

function connectSocket() {
  const protocol = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${protocol}://${location.host}/api/ws`);
  state.ws = ws;
  ws.addEventListener("open", async () => {
    state.wsOpen = true;
    state.wsDelay = 1000;
    try {
      await loadOverview();
      loadCharts();
    } catch (err) {
      handleError(err);
    }
  });
  ws.addEventListener("message", (e) => onEvent(JSON.parse(e.data)));
  ws.addEventListener("close", () => {
    state.wsOpen = false;
    renderConnection();
    if (state.ws !== ws || !state.user) return;
    // Exponentiell väntan 1, 2, 4 ... 30 s mellan försöken.
    setTimeout(async () => {
      try {
        await api.me();
        connectSocket();
      } catch (err) {
        if (!handleError(err)) setTimeout(connectSocket, state.wsDelay);
      }
    }, state.wsDelay);
    state.wsDelay = Math.min(state.wsDelay * 2, 30000);
  });
}

function onEvent(event) {
  switch (event.type) {
    case "reading":
    case "node": {
      const isNew = !state.nodes.has(event.node.node_id);
      state.nodes.set(event.node.node_id, event.node);
      colorFor(event.node.node_id);
      renderNodes();
      renderSensors();
      if (isNew) {
        renderNodeFilter();
        renderSimBanner();
      }
      if (event.type === "reading" && Date.now() - state.lastChartLoad > REFRESH_MS[state.range]) loadCharts();
      break;
    }
    case "node_removed":
      state.nodes.delete(event.node_id);
      renderNodes();
      renderSensors();
      renderNodeFilter();
      renderSimBanner();
      break;
    case "alarm":
      upsertAlarm(event.alarm);
      if (event.change === "raised" && event.alarm.severity === "critical") toast(`KRITISKT: ${event.alarm.node_id} ${event.alarm.message}`);
      break;
    case "room":
      state.room = event.room;
      renderRoom();
      break;
    case "thresholds":
      setThresholds(event.thresholds);
      break;
    case "mqtt":
      state.mqttConnected = event.connected;
      renderConnection();
      break;
    default:
      break;
  }
}

// Flikar

function showTab(tab) {
  state.tab = tab;
  for (const button of document.querySelectorAll(".tab")) {
    if (button.dataset.tab === tab) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  }
  for (const panel of document.querySelectorAll(".tab-panel")) panel.hidden = panel.id !== `tab-${tab}`;
  if (tab === "alarms") loadHistory();
  if (tab === "settings") loadAudit();
  if (tab === "overview") Object.values(charts).forEach((c) => c.draw());
}

// Start

async function startApp() {
  $("login-view").hidden = true;
  $("app-view").hidden = false;
  $("user-label").textContent = `${state.user.username} · ${state.user.role_label}`;
  $("audit-card").hidden = !can("admin");
  showTab("overview");
  await loadOverview();
  loadCharts();
  connectSocket();
}

function init() {
  initTheme();
  initCharts();
  $("login-form").addEventListener("submit", onLogin);
  $("logout").addEventListener("click", logout);
  $("threshold-form").addEventListener("submit", onSaveThresholds);
  $("threshold-form").addEventListener("input", () => (state.thresholdsDirty = true));
  for (const button of document.querySelectorAll(".tab")) button.addEventListener("click", () => showTab(button.dataset.tab));

  // Relativa tider ("för 12 s sedan") och grafens tidsfönster hålls aktuella.
  setInterval(() => {
    if (!state.user) return;
    renderNodes();
    renderActiveAlarms();
    if (state.tab === "sensors") renderSensors();
    if (Date.now() - state.lastChartLoad > REFRESH_MS[state.range]) loadCharts();
  }, 5000);

  api
    .me()
    .then((user) => {
      state.user = user;
      return startApp();
    })
    .catch((err) => {
      if (err instanceof ApiError && err.status === 401) showLogin();
      else showLogin("Kunde inte nå servern");
    });
}

init();
