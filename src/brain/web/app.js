"use strict";

const API = "/api/v1";
const state = { observations: [], summary: null, busy: false, trendDays: 30 };
const byId = (id) => document.getElementById(id);

function textNode(tag, className, value) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.textContent = value == null ? "" : String(value);
  return node;
}

async function request(path, options) {
  const response = await fetch(API + path, {
    headers: { "Accept": "application/json", ...(options && options.headers ? options.headers : {}) },
    ...options
  });
  let payload;
  try { payload = await response.json(); }
  catch (_) { throw new Error("The server returned an unreadable response."); }
  if (!response.ok) {
    const message = payload && payload.error && payload.error.message;
    throw new Error(message || "The request could not be completed.");
  }
  return payload;
}

function notify(message, isError) {
  const region = byId("toast-region");
  const toast = textNode("div", "toast" + (isError ? " error" : ""), message);
  region.appendChild(toast);
  window.setTimeout(() => toast.remove(), 4200);
}

function categoryLabel(value) {
  const labels = {
    infrastructure: "Infrastructure", environment: "Environment", mobility: "Mobility",
    logistics: "Logistics", public_safety: "Public safety", other: "Other"
  };
  return labels[value] || value;
}

function statusLabel(value) {
  return value === "review" ? "In review" : value.charAt(0).toUpperCase() + value.slice(1);
}

function formatDate(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat(undefined, { day: "2-digit", month: "short", year: "numeric" }).format(date);
}

function setMetric(id, value) {
  byId(id).textContent = String(value);
}

function renderSummary(summary) {
  state.summary = summary;
  const distribution = summary.risk_distribution || {};
  setMetric("metric-active", summary.active);
  setMetric("metric-priority", (distribution.high || 0) + (distribution.critical || 0));
  setMetric("metric-review", summary.in_review);
  const average = byId("metric-average");
  average.textContent = String(summary.average_risk);
  const suffix = document.createElement("small");
  suffix.textContent = "/100";
  average.appendChild(suffix);
  byId("last-refreshed").textContent = new Intl.DateTimeFormat(undefined, {
    hour: "2-digit", minute: "2-digit", second: "2-digit"
  }).format(new Date());

  renderBands(distribution);
  renderCategories(summary.categories || []);
}

function renderBands(distribution) {
  const root = byId("risk-distribution");
  root.replaceChildren();
  const bands = [
    ["critical", "Critical"], ["high", "High"], ["moderate", "Moderate"], ["low", "Low"]
  ];
  const max = Math.max(1, ...bands.map((entry) => Number(distribution[entry[0]] || 0)));
  bands.forEach(([key, label]) => {
    const row = textNode("div", "band-row", "");
    row.appendChild(textNode("span", "band-label", label));
    const track = textNode("div", "meter-track", "");
    const fill = textNode("div", "meter-fill band-" + key, "");
    fill.setAttribute("role", "meter");
    fill.setAttribute("aria-label", label + " observations");
    fill.setAttribute("aria-valuemin", "0");
    fill.setAttribute("aria-valuemax", String(max));
    fill.setAttribute("aria-valuenow", String(distribution[key] || 0));
    fill.style.width = ((Number(distribution[key] || 0) / max) * 100) + "%";
    track.appendChild(fill);
    row.appendChild(track);
    row.appendChild(textNode("strong", "band-count", distribution[key] || 0));
    root.appendChild(row);
  });
}

function renderCategories(categories) {
  const root = byId("category-distribution");
  root.replaceChildren();
  if (!categories.length) {
    root.appendChild(textNode("p", "loading-line", "No active observations yet."));
    return;
  }
  const max = Math.max(1, ...categories.map((entry) => entry.count));
  categories.slice(0, 6).forEach((entry) => {
    const row = textNode("div", "category-row", "");
    row.appendChild(textNode("span", "category-name", categoryLabel(entry.name)));
    row.appendChild(textNode("strong", "category-count", entry.count));
    const track = textNode("div", "category-track", "");
    const fill = textNode("span", "category-fill", "");
    fill.style.width = ((entry.count / max) * 100) + "%";
    track.appendChild(fill);
    row.appendChild(track);
    root.appendChild(row);
  });
}

function renderObservations(items) {
  state.observations = items;
  const root = byId("observation-rows");
  root.replaceChildren();
  const query = byId("search-input").value.trim().toLowerCase();
  const status = byId("status-filter").value;
  const category = byId("category-filter").value;
  const visible = items.filter((item) => {
    const haystack = [item.sector, item.description, item.source_label].join(" ").toLowerCase();
    return (!query || haystack.includes(query))
      && (!status || item.status === status)
      && (!category || item.category === category);
  });
  byId("record-count").textContent = visible.length + " shown";
  byId("table-summary").textContent = visible.length + " matching records · " + items.length + " recently loaded";

  if (!visible.length) {
    const row = document.createElement("tr");
    const cell = textNode("td", "table-placeholder", items.length ? "No observations match these filters." : "No observations have been recorded.");
    cell.colSpan = 6;
    row.appendChild(cell);
    root.appendChild(row);
    return;
  }

  visible.forEach((item) => {
    const row = document.createElement("tr");
    const observation = textNode("td", "", "");
    const title = textNode("div", "observation-title", "");
    title.appendChild(textNode("strong", "", item.sector));
    title.appendChild(textNode("small", "", item.description || "No operational note provided."));
    if (item.origin === "synthetic") title.appendChild(textNode("span", "origin-label", "Synthetic demo record"));
    observation.appendChild(title);
    row.appendChild(observation);

    const categoryCell = textNode("td", "", "");
    categoryCell.appendChild(textNode("span", "category-chip", categoryLabel(item.category)));
    row.appendChild(categoryCell);
    row.appendChild(textNode("td", "", formatDate(item.occurred_at)));

    const scoreCell = textNode("td", "score-cell", "");
    scoreCell.appendChild(textNode("strong", "", item.risk.score + " / 100"));
    scoreCell.appendChild(textNode("small", "", item.risk.band + " priority"));
    row.appendChild(scoreCell);

    const statusCell = textNode("td", "", "");
    statusCell.appendChild(textNode("span", "status-chip status-" + item.status, statusLabel(item.status)));
    row.appendChild(statusCell);

    const actionCell = textNode("td", "", "");
    if (item.status !== "closed") {
      const action = textNode("button", "row-action", item.status === "open" ? "Review →" : "Close");
      action.type = "button";
      action.dataset.action = item.status === "open" ? "review" : "close";
      action.dataset.id = String(item.id);
      action.setAttribute("aria-label", (item.status === "open" ? "Move to review: " : "Close: ") + item.sector);
      actionCell.appendChild(action);
    } else {
      actionCell.appendChild(textNode("span", "origin-label", "Complete"));
    }
    row.appendChild(actionCell);
    root.appendChild(row);
  });
}

function svgElement(name, attributes) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", name);
  Object.entries(attributes || {}).forEach(([key, value]) => node.setAttribute(key, String(value)));
  return node;
}

function renderTrends(data) {
  const svg = byId("trend-chart");
  svg.replaceChildren();
  const points = data.points || [];
  const width = 760, height = 220, left = 38, right = 738, top = 18, bottom = 172;
  const maximum = Math.max(1, ...points.map((item) => Number(item.total || 0)));
  [0, 0.5, 1].forEach((fraction) => {
    const y = bottom - fraction * (bottom - top);
    svg.appendChild(svgElement("line", { x1: left, y1: y, x2: right, y2: y, class: "chart-gridline" }));
    const label = svgElement("text", { x: 25, y: y + 4, "text-anchor": "end", class: "chart-axis-label" });
    label.textContent = String(Math.round(maximum * fraction));
    svg.appendChild(label);
  });
  const coordinates = points.map((item, index) => {
    const x = points.length <= 1 ? (left + right) / 2 : left + (index / (points.length - 1)) * (right - left);
    const y = bottom - (Number(item.total || 0) / maximum) * (bottom - top);
    return { x, y, item };
  });
  const path = coordinates.map((point, index) => (index ? "L" : "M") + point.x.toFixed(1) + " " + point.y.toFixed(1)).join(" ");
  if (coordinates.length) {
    const area = path + " L " + right + " " + bottom + " L " + left + " " + bottom + " Z";
    svg.appendChild(svgElement("path", { d: area, class: "chart-area" }));
    svg.appendChild(svgElement("path", { d: path, class: "chart-line" }));
  } else {
    const empty = svgElement("text", { x: width / 2, y: 110, "text-anchor": "middle", class: "chart-empty" });
    empty.textContent = "No observations in this period";
    svg.appendChild(empty);
  }
  if (coordinates.length) {
    [0, Math.floor((coordinates.length - 1) / 2), coordinates.length - 1].forEach((index) => {
      const point = coordinates[index];
      const circle = svgElement("circle", { cx: point.x, cy: point.y, r: 4, class: "chart-point" });
      const title = svgElement("title");
      title.textContent = point.item.date + ": " + point.item.total + " observations";
      circle.appendChild(title);
      svg.appendChild(circle);
    });
    const first = coordinates[0].item.date;
    const last = coordinates[coordinates.length - 1].item.date;
    const leftLabel = svgElement("text", { x: left, y: 202, class: "chart-axis-label" });
    leftLabel.textContent = first.slice(5);
    const rightLabel = svgElement("text", { x: right, y: 202, "text-anchor": "end", class: "chart-axis-label" });
    rightLabel.textContent = last.slice(5);
    svg.appendChild(leftLabel);
    svg.appendChild(rightLabel);
  }
  byId("trend-caption").textContent =
    data.observations + " observations · " + data.active_observations +
    " currently active · " + data.from + " to " + data.to;
  document.querySelectorAll(".range-button").forEach((button) => {
    const selected = Number(button.dataset.days) === state.trendDays;
    button.classList.toggle("selected", selected);
    button.setAttribute("aria-pressed", selected ? "true" : "false");
  });
}

function renderQuality(report) {
  const root = byId("quality-metrics");
  root.replaceChildren();
  const flags = report.flags || {};
  const metrics = [
    ["stale_active", "Stale active records", "Review age and current relevance"],
    ["low_confidence", "Low confidence", "Below 0.50 analyst confidence"],
    ["missing_source_label", "Missing source label", "Provenance category not supplied"],
    ["duplicate_candidate_groups", "Possible duplicate groups", "Same sector, category and UTC day"]
  ];
  metrics.forEach(([key, label, detail]) => {
    const row = textNode("div", "quality-row", "");
    const copy = textNode("div", "quality-copy", "");
    copy.appendChild(textNode("strong", "", label));
    copy.appendChild(textNode("small", "", detail));
    row.appendChild(copy);
    const count = Number(flags[key] || 0);
    const value = textNode("span", "quality-count" + (count ? " has-flags" : ""), count);
    value.setAttribute("aria-label", count + " " + label.toLowerCase());
    row.appendChild(value);
    root.appendChild(row);
  });
  byId("quality-scope").textContent = report.checked_active + " ACTIVE CHECKED";
  byId("quality-disclaimer").textContent = report.disclaimer;
}

function renderAudit(events) {
  const root = byId("audit-events");
  root.replaceChildren();
  if (!events.length) {
    root.appendChild(textNode("p", "loading-line", "No review activity has been recorded yet."));
    return;
  }
  events.slice(0, 8).forEach((event) => {
    const row = textNode("div", "audit-event", "");
    const mark = textNode("span", "audit-mark " + (event.event_type === "status_changed" ? "audit-status" : "audit-created"),
      event.event_type === "status_changed" ? "↻" : "＋");
    mark.setAttribute("aria-hidden", "true");
    row.appendChild(mark);
    const copy = textNode("div", "audit-copy", "");
    const description = event.event_type === "status_changed"
      ? statusLabel(event.previous_status) + " → " + statusLabel(event.new_status)
      : event.event_type === "seeded" ? "Synthetic demo record added" : "Observation registered";
    copy.appendChild(textNode("strong", "", description));
    copy.appendChild(textNode("small", "", event.sector + " · " + categoryLabel(event.category) + " · record #" + event.observation_id));
    row.appendChild(copy);
    const time = textNode("time", "audit-time", formatDate(event.event_at));
    time.dateTime = event.event_at;
    row.appendChild(time);
    root.appendChild(row);
  });
}

async function refreshTrendRange(days) {
  state.trendDays = days;
  try {
    const result = await request("/analytics/trends?days=" + days);
    renderTrends(result);
  } catch (error) {
    notify(error.message, true);
  }
}

async function checkServiceHealth() {
  const indicator = byId("service-health");
  const label = byId("service-health-label");
  if (!indicator || !label) return;

  indicator.classList.remove("health-ready", "health-degraded");
  indicator.classList.add("health-checking");
  label.textContent = "CHECKING DATABASE";
  try {
    const health = await request("/health");
    const ready = health.status === "ok" && health.database === "ok";
    indicator.classList.toggle("health-ready", ready);
    indicator.classList.toggle("health-degraded", !ready);
    indicator.classList.remove("health-checking");
    label.textContent = ready ? "DATABASE READY" : "SERVICE DEGRADED";
    indicator.setAttribute("aria-label", ready
      ? "BRAIN service and database are ready"
      : "BRAIN service or database is degraded");
  } catch (_) {
    indicator.classList.remove("health-checking", "health-ready");
    indicator.classList.add("health-degraded");
    label.textContent = "SERVICE UNAVAILABLE";
    indicator.setAttribute("aria-label", "BRAIN service is unavailable");
  }
}

async function loadDashboard() {
  if (state.busy) return;
  state.busy = true;
  byId("refresh-button").disabled = true;
  try {
    const results = await Promise.all([
      request("/summary"),
      request("/observations?limit=100"),
      request("/analytics/trends?days=" + state.trendDays),
      request("/analytics/quality"),
      request("/audit?limit=25")
    ]);
    renderSummary(results[0]);
    renderObservations(results[1].items || []);
    renderTrends(results[2]);
    renderQuality(results[3]);
    renderAudit(results[4].items || []);
  } catch (error) {
    notify(error.message, true);
  } finally {
    state.busy = false;
    byId("refresh-button").disabled = false;
  }
}

async function updateStatus(id, status) {
  try {
    await request("/observations/" + encodeURIComponent(id) + "/status", {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status })
    });
    notify(status === "review" ? "Observation moved to review." : "Observation closed.");
    await loadDashboard();
  } catch (error) {
    notify(error.message, true);
  }
}

function localDateTimeValue() {
  const now = new Date();
  const local = new Date(now.getTime() - now.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 16);
}

function openDialog() {
  const dialog = byId("observation-dialog");
  byId("observation-form").reset();
  byId("observation-form").elements.occurred_at.value = localDateTimeValue();
  byId("confidence-output").textContent = "70%";
  if (typeof dialog.showModal === "function") dialog.showModal();
  else dialog.setAttribute("open", "");
}

function closeDialog() {
  const dialog = byId("observation-dialog");
  if (typeof dialog.close === "function") dialog.close();
  else dialog.removeAttribute("open");
}

async function submitObservation(event) {
  event.preventDefault();
  const form = byId("observation-form");
  if (!form.reportValidity()) return;
  const values = new FormData(form);
  const payload = {
    sector: String(values.get("sector") || "").trim(),
    category: values.get("category"),
    occurred_at: new Date(String(values.get("occurred_at"))).toISOString(),
    severity: Number(values.get("severity")),
    exposure: Number(values.get("exposure")),
    confidence: Number(values.get("confidence")) / 100,
    source_label: String(values.get("source_label") || "").trim(),
    description: String(values.get("description") || "").trim()
  };
  const save = byId("save-observation-button");
  save.disabled = true;
  save.textContent = "Saving…";
  try {
    await request("/observations", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    closeDialog();
    notify("Observation saved to the local register.");
    await loadDashboard();
  } catch (error) {
    notify(error.message, true);
  } finally {
    save.disabled = false;
    save.textContent = "Save observation";
  }
}

function bindEvents() {
  byId("refresh-button").addEventListener("click", loadDashboard);
  byId("trend-range-buttons").addEventListener("click", (event) => {
    const button = event.target.closest("button[data-days]");
    if (!button) return;
    refreshTrendRange(Number(button.dataset.days));
  });
  byId("open-dialog-button").addEventListener("click", openDialog);
  byId("register-add-button").addEventListener("click", openDialog);
  byId("close-dialog-button").addEventListener("click", closeDialog);
  byId("cancel-dialog-button").addEventListener("click", closeDialog);
  byId("observation-form").addEventListener("submit", submitObservation);
  byId("confidence-input").addEventListener("input", (event) => {
    byId("confidence-output").textContent = event.target.value + "%";
  });
  ["search-input", "status-filter", "category-filter"].forEach((id) => {
    byId(id).addEventListener(id === "search-input" ? "input" : "change", () => {
      renderObservations(state.observations);
    });
  });
  byId("observation-rows").addEventListener("click", (event) => {
    const button = event.target.closest("button[data-action]");
    if (!button) return;
    updateStatus(button.dataset.id, button.dataset.action === "review" ? "review" : "closed");
  });
  byId("observation-dialog").addEventListener("click", (event) => {
    if (event.target === byId("observation-dialog")) closeDialog();
  });
  document.querySelectorAll(".nav-item").forEach((item) => {
    item.addEventListener("click", () => {
      document.querySelectorAll(".nav-item").forEach((link) => {
        link.classList.remove("active");
        link.removeAttribute("aria-current");
      });
      item.classList.add("active");
      item.setAttribute("aria-current", "page");
    });
  });
}

document.addEventListener("DOMContentLoaded", () => {
  bindEvents();
  checkServiceHealth();
  window.setInterval(checkServiceHealth, 30000);
  loadDashboard();
});
