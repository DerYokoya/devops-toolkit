"use strict";

// Example records use the same fields as tests/python/fixtures/app-sample.log.
const sample = [
  ["09:00:01", "INFO", "/api/users", 120, "ok"],
  ["09:00:05", "INFO", "/api/users", 80, "ok"],
  ["09:01:10", "INFO", "/api/orders", 300, "ok"],
  ["09:02:00", "ERROR", "/api/orders", 900, "database timeout"],
  ["09:02:30", "INFO", "/api/login", 45, "ok"],
  ["09:03:15", "ERROR", "/api/orders", 1100, "database timeout"],
  ["09:04:00", "WARNING", "/api/users", 400, "slow response"],
  ["09:05:00", "ERROR", "/api/login", 30, "invalid credentials"],
  ["09:06:00", "ERROR", "/api/users", 50, "null pointer"],
  ["09:07:00", "ERROR", "", null, "disk almost full"],
  ["09:08:00", "INFO", "/api/orders", 500, "ok"],
  ["08:00:00", "INFO", "/api/login", 55, "ok"],
].map(([time, level, endpoint, duration_ms, message], index) => ({
  time: `2026-11-${index === 11 ? "11" : "10"}T${time}Z`,
  level, endpoint, duration_ms, message,
}));

function parseLogs(text) {
  const rows = [];
  let skipped = 0;
  for (const line of text.split(/\r?\n/)) {
    if (!line.trim()) continue;
    try {
      const row = JSON.parse(line);
      if (!row || Array.isArray(row) || typeof row.level !== "string") {
        skipped++;
      } else {
        rows.push(row);
      }
    } catch {
      skipped++;
    }
  }
  return { rows, skipped };
}

// Handles quoted fields, embedded newlines, escaped quotes and CRLF exports.
function parseCsv(text) {
  const lines = [];
  let row = [], field = "", quoted = false, closed = false;
  text = text.replace(/^\uFEFF/, "");
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (quoted) {
      if (ch === '"' && text[i + 1] === '"') { field += '"'; i++; }
      else if (ch === '"') { quoted = false; closed = true; }
      else field += ch;
    } else if (ch === "," || ch === "\n" || ch === "\r") {
      row.push(field); field = ""; closed = false;
      if (ch !== ",") {
        lines.push(row); row = [];
        if (ch === "\r" && text[i + 1] === "\n") i++;
      }
    } else if (ch === '"' && field === "" && !closed) {
      quoted = true;
    } else {
      if (closed || ch === '"') throw new Error("Invalid CSV quoting.");
      field += ch;
    }
  }
  if (quoted) throw new Error("CSV contains an unclosed quoted field.");
  if (field !== "" || row.length || closed) { row.push(field); lines.push(row); }
  if (!lines.length) throw new Error("CSV is empty.");
  const columns = lines.shift().map((name, i) => name.trim() || `Column ${i + 1}`);
  if (new Set(columns).size !== columns.length) throw new Error("CSV headers must be unique.");
  const rows = lines.filter(values => values.some(value => value !== "")).map(values => {
    if (values.length > columns.length) throw new Error("CSV row has more fields than its header.");
    return Object.fromEntries(columns.map((name, i) => [name, values[i] ?? ""]));
  });
  return { rows, columns };
}

function summarizeLogs(rows) {
  const errors = rows.filter(row => ["ERROR", "CRITICAL"].includes(row.level.toUpperCase()));
  const messages = new Map(), endpoints = new Map();
  let totalDuration = 0, durationCount = 0;
  for (const row of errors) {
    const message = String(row.message ?? "(no message)");
    messages.set(message, (messages.get(message) ?? 0) + 1);
  }
  for (const row of rows) {
    const ms = row.duration_ms;
    if (typeof ms !== "number" || !Number.isFinite(ms) || ms < 0) continue;
    totalDuration += ms; durationCount++;
    if (row.endpoint) {
      const key = String(row.endpoint);
      const value = endpoints.get(key) ?? { total: 0, count: 0 };
      value.total += ms; value.count++;
      endpoints.set(key, value);
    }
  }
  const latency = [...endpoints].map(([label, value]) => ({
    label, value: value.total / value.count,
  })).sort((a, b) => b.value - a.value || a.label.localeCompare(b.label));
  const frequent = [...messages].map(([label, value]) => ({ label, value }))
    .sort((a, b) => b.value - a.value || a.label.localeCompare(b.label));
  return {
    errorCount: errors.length,
    average: durationCount ? totalDuration / durationCount : null,
    latency, frequent,
  };
}

const byId = id => document.getElementById(id);
function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = String(text);
  return node;
}
function setText(id, value) { byId(id).textContent = value; }
function format(value) {
  if (value == null) return "";
  return typeof value === "object" ? JSON.stringify(value) : String(value);
}
function metrics(items) {
  byId("metrics").replaceChildren(...items.map(([label, value]) => {
    const card = element("article", "metric");
    card.append(element("div", "metric-label", label), element("div", "metric-value", value));
    return card;
  }));
}
function bars(items, unit) {
  const container = byId("chart");
  container.replaceChildren();
  if (!items.length) { container.append(element("p", "caption", "No data available.")); return; }
  const max = Math.max(...items.slice(0, 6).map(item => item.value), 1);
  for (const item of items.slice(0, 6)) {
    const entry = element("div");
    const label = element("div", "bar-label");
    label.append(element("span", "", item.label), element("span", "bar-value", `${item.value.toFixed(unit === "ms" ? 1 : 0)} ${unit}`));
    const track = element("div", "track"), fill = element("div", "fill");
    fill.style.width = `${100 * item.value / max}%`;
    track.append(fill); entry.append(label, track); container.append(entry);
  }
}
function rank(items) {
  const container = byId("rank");
  container.replaceChildren();
  if (!items.length) { container.append(element("p", "caption", "No data available.")); return; }
  for (const item of items.slice(0, 6)) {
    const row = element("div", "rank-row");
    row.append(element("span", "", item.label), element("span", "rank-count", item.value));
    container.append(row);
  }
}

let currentRows = [], columns = [], limit = 100;
function renderTable() {
  const query = byId("search").value.toLowerCase().trim();
  const filtered = query ? currentRows.filter(row => columns.some(key => format(row[key]).toLowerCase().includes(query))) : currentRows;
  const head = element("tr");
  for (const key of columns) {
    const cell = element("th", "", key); cell.scope = "col"; head.append(cell);
  }
  byId("head").replaceChildren(head);
  const fragment = document.createDocumentFragment();
  for (const row of filtered.slice(0, limit)) {
    const tr = element("tr");
    for (const key of columns) tr.append(element("td", "", format(row[key])));
    fragment.append(tr);
  }
  byId("body").replaceChildren(fragment);
  setText("count", `Showing ${Math.min(limit, filtered.length)} of ${filtered.length} matching records`);
  byId("more").hidden = filtered.length <= limit;
}
function display(rows, mode, name, skipped = 0, csvColumns = []) {
  currentRows = rows;
  columns = mode === "logs" ? ["time", "level", "endpoint", "duration_ms", "message"] : csvColumns;
  limit = 100; byId("search").value = "";
  setText("source", name);
  setText("detail", mode === "logs" ? "Application logs" : "CSV export");
  setText("notice", skipped ? `${skipped} unreadable log line(s) skipped.` : "");
  if (mode === "logs") {
    const summary = summarizeLogs(rows);
    metrics([
      ["Records", rows.length.toLocaleString()],
      ["Error rate", rows.length ? `${(100 * summary.errorCount / rows.length).toFixed(1)}%` : "0%"],
      ["Average duration", summary.average == null ? "—" : `${summary.average.toFixed(1)} ms`],
    ]);
    setText("chart-title", "Endpoint latency");
    setText("chart-caption", "Average duration by endpoint, slowest first.");
    setText("rank-title", "Frequent errors");
    setText("rank-caption", "Error and critical messages by occurrence.");
    bars(summary.latency, "ms"); rank(summary.frequent);
  } else {
    const key = columns[0], counts = new Map();
    for (const row of rows) {
      const value = format(row[key]) || "(empty)";
      counts.set(value, (counts.get(value) ?? 0) + 1);
    }
    const distribution = [...counts].map(([label, value]) => ({ label, value }))
      .sort((a, b) => b.value - a.value || a.label.localeCompare(b.label));
    metrics([["Records", rows.length.toLocaleString()], ["Columns", columns.length], ["Distinct first-column values", counts.size.toLocaleString()]]);
    setText("chart-title", "Column distribution");
    setText("chart-caption", `Most frequent values of ${key}.`);
    setText("rank-title", "Report columns");
    setText("rank-caption", "Non-empty values per column.");
    bars(distribution, "rows");
    rank(columns.map(label => ({ label, value: rows.filter(row => format(row[label]) !== "").length })));
  }
  renderTable();
}

byId("file").addEventListener("change", async event => {
  const file = event.target.files[0];
  if (!file) return;
  try {
    if (file.size > 10 * 1024 * 1024) throw new Error("Please choose a file under 10 MB.");
    const content = await file.text();
    if (file.name.toLowerCase().endsWith(".csv")) {
      const parsed = parseCsv(content);
      display(parsed.rows, "csv", file.name, 0, parsed.columns);
    } else {
      const parsed = parseLogs(content.replace(/^\uFEFF/, ""));
      if (!parsed.rows.length) throw new Error("No valid log records found. Each line needs a level field.");
      display(parsed.rows, "logs", file.name, parsed.skipped);
    }
  } catch (error) {
    setText("notice", error.message || "Could not read the report.");
  } finally {
    event.target.value = "";
  }
});
byId("sample").addEventListener("click", () => display(sample, "logs", "Example application logs"));
byId("search").addEventListener("input", () => { limit = 100; renderTable(); });
byId("more").addEventListener("click", () => { limit += 100; renderTable(); });
display(sample, "logs", "Example application logs");
