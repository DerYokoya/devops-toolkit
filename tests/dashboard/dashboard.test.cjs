const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

// A small DOM stand-in lets the report logic run with Node's built-in test runner.
function dashboard() {
  class Node {
    constructor() { this.children = []; this.style = {}; this.value = ""; this.events = {}; }
    append(...nodes) { this.children.push(...nodes); }
    replaceChildren(...nodes) { this.children = nodes; }
    addEventListener(name, handler) { this.events[name] = handler; }
  }
  const nodes = new Map();
  const document = {
    getElementById(id) {
      if (!nodes.has(id)) nodes.set(id, new Node());
      return nodes.get(id);
    },
    createElement: () => new Node(),
    createDocumentFragment: () => new Node(),
  };
  const context = vm.createContext({ document });
  const script = fs.readFileSync(path.join(__dirname, "../../dashboard/dashboard.js"), "utf8");
  vm.runInContext(script, context);
  return { context, nodes, document };
}

test("sample renders log metrics and searchable records", () => {
  const { nodes } = dashboard();
  assert.equal(nodes.get("metrics").children.length, 3);
  assert.equal(nodes.get("count").textContent, "Showing 12 of 12 matching records");
  nodes.get("search").value = "database timeout";
  nodes.get("search").events.input();
  assert.equal(nodes.get("count").textContent, "Showing 2 of 2 matching records");
  nodes.get("sample").events.click();
  assert.equal(nodes.get("count").textContent, "Showing 12 of 12 matching records");
});

test("log parsing skips malformed records and calculates averages", () => {
  const { context } = dashboard();
  const parsed = context.parseLogs('{"level":"ERROR","endpoint":"/a","duration_ms":20}\ninvalid\n{"level":"INFO","endpoint":"/a","duration_ms":40}\n{}');
  assert.equal(parsed.rows.length, 2);
  assert.equal(parsed.skipped, 2);
  const summary = context.summarizeLogs(parsed.rows);
  assert.equal(summary.errorCount, 1);
  assert.equal(summary.average, 30);
  assert.equal(summary.latency[0].value, 30);
});

test("CSV handles quoted commas, newlines and escaped quotes", () => {
  const { context } = dashboard();
  const parsed = context.parseCsv('\uFEFFid,name\r\n1,"a, b"\r\n2,"line\n""two"""\r\n');
  assert.equal(parsed.rows.length, 2);
  assert.equal(parsed.rows[0].name, "a, b");
  assert.equal(parsed.rows[1].name, 'line\n"two"');
  assert.throws(() => context.parseCsv('a,b\n1,"unfinished'), /unclosed/);
  assert.throws(() => context.parseCsv("a,a\n1,2"), /unique/);
});

test("CSV import updates the view and failed imports preserve it", async () => {
  const { nodes } = dashboard();
  const input = nodes.get("file");
  await input.events.change({ target: { files: [{
    name: "report.csv", size: 20, text: async () => "id,name\n1,Ada\n2,Lin",
  }] } });
  assert.equal(nodes.get("source").textContent, "report.csv");
  assert.equal(nodes.get("count").textContent, "Showing 2 of 2 matching records");
  await input.events.change({ target: { files: [{ name: "large.csv", size: 11 * 1024 * 1024 }] } });
  assert.match(nodes.get("notice").textContent, /10 MB/);
  assert.equal(nodes.get("source").textContent, "report.csv");
});
