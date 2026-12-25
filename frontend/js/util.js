// Hjälpfunktioner: säker DOM-byggnad, formatering och API-anrop.

// Bygger element utan innerHTML. All text sätts som textContent, så
// data från servern kan aldrig tolkas som HTML (skydd mot XSS).
export function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(props || {})) {
    if (value == null || value === false) continue;
    if (key === "class") el.className = value;
    else if (key === "text") el.textContent = value;
    else if (key === "dataset") Object.assign(el.dataset, value);
    else if (key === "vars") for (const [k, v] of Object.entries(value)) el.style.setProperty(k, v);
    else if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else el.setAttribute(key, value === true ? "" : value);
  }
  for (const child of children.flat()) {
    if (child == null || child === false) continue;
    el.append(child instanceof Node ? child : String(child));
  }
  return el;
}

export function clear(el, ...children) {
  el.replaceChildren(...children.flat().filter((c) => c != null && c !== false));
}

const numberFormats = new Map();
export function num(value, decimals = 1) {
  if (value == null || Number.isNaN(value)) return "–";
  if (!numberFormats.has(decimals)) {
    numberFormats.set(
      decimals,
      new Intl.NumberFormat("sv-SE", { minimumFractionDigits: decimals, maximumFractionDigits: decimals }),
    );
  }
  return numberFormats.get(decimals).format(value);
}

const timeFmt = new Intl.DateTimeFormat("sv-SE", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
const shortTimeFmt = new Intl.DateTimeFormat("sv-SE", { hour: "2-digit", minute: "2-digit" });
const dateTimeFmt = new Intl.DateTimeFormat("sv-SE", {
  day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", second: "2-digit",
});
const dayFmt = new Intl.DateTimeFormat("sv-SE", { weekday: "short", day: "numeric", month: "numeric" });

export const fmt = {
  time: (t) => (t ? timeFmt.format(new Date(t * 1000)) : "–"),
  shortTime: (t) => shortTimeFmt.format(new Date(t * 1000)),
  dateTime: (t) => (t ? dateTimeFmt.format(new Date(t * 1000)) : "–"),
  day: (t) => dayFmt.format(new Date(t * 1000)),
};

export function ago(t, now) {
  if (!t) return "aldrig";
  const s = Math.max(0, Math.round(now - t));
  if (s < 60) return `för ${s} s sedan`;
  if (s < 3600) return `för ${Math.round(s / 60)} min sedan`;
  if (s < 86400) return `för ${Math.round(s / 3600)} h sedan`;
  return `för ${Math.round(s / 86400)} d sedan`;
}

export function duration(seconds) {
  if (seconds == null) return "–";
  const d = Math.floor(seconds / 86400);
  const hrs = Math.floor((seconds % 86400) / 3600);
  const min = Math.floor((seconds % 3600) / 60);
  if (d) return `${d} d ${hrs} h`;
  if (hrs) return `${hrs} h ${min} min`;
  return `${min} min`;
}

export class ApiError extends Error {
  constructor(status, detail) {
    super(detail);
    this.status = status;
  }
}

async function request(method, path, body) {
  const options = { method, headers: {}, credentials: "same-origin" };
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  const response = await fetch(path, options);
  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }
  if (!response.ok) {
    let detail = data && data.detail ? data.detail : response.statusText;
    if (Array.isArray(detail)) detail = detail.map((d) => d.msg).join(", ");
    throw new ApiError(response.status, detail);
  }
  return data;
}

const q = encodeURIComponent;
export const api = {
  me: () => request("GET", "/api/auth/me"),
  login: (username, password) => request("POST", "/api/auth/login", { username, password }),
  logout: () => request("POST", "/api/auth/logout"),
  overview: () => request("GET", "/api/overview"),
  readings: (range, nodeId) => request("GET", `/api/readings?range=${q(range)}${nodeId ? `&node_id=${q(nodeId)}` : ""}`),
  alarms: (limit = 200) => request("GET", `/api/alarms?state=all&limit=${limit}`),
  ack: (id) => request("POST", `/api/alarms/${q(id)}/ack`),
  saveThresholds: (data) => request("PUT", "/api/thresholds", data),
  audit: () => request("GET", "/api/audit?limit=30"),
  removeNode: (id) => request("DELETE", `/api/nodes/${q(id)}`),
};
