const PYODIDE = "https://cdn.jsdelivr.net/npm/pyodide@314.0.3/";
const byId = (id) => document.getElementById(id);

// Make an element. Text goes in as plain text, never as HTML.
function make(tag, className = "", text = "") {
  const element = document.createElement(tag);
  if (className) element.className = className;
  element.textContent = text ?? "";
  return element;
}

function showView(name) {
  for (const view of document.querySelectorAll(".view")) view.hidden = view.id !== name;
  for (const button of document.querySelectorAll("nav button")) {
    button.classList.toggle("on", button.dataset.view === name);
  }
}

function showNumbers(id, numbers) {
  byId(id).replaceChildren(...Object.entries(numbers).map(([label, value]) => {
    const box = make("div");
    box.append(make("span", "", label), make("b", "", value));
    return box;
  }));
}

function showList(id, rows) {
  byId(id).replaceChildren(...rows.map(([label, value]) => {
    const item = make("li");
    item.append(make("span", "", label), make("b", "", value));
    return item;
  }));
}

function showTable(id, columns, rows) {
  const table = make("table");
  const header = table.createTHead().insertRow();
  for (const name of columns) header.append(make("th", "", name));
  const body = table.createTBody();
  for (const row of rows) {
    const line = body.insertRow();
    for (const value of row) {
      if (value instanceof Node) line.insertCell().append(value);
      else line.insertCell().textContent = value ?? "";
    }
  }
  byId(id).replaceChildren(rows.length > 0 ? table : make("p", "mute body", "Nothing to show."));
  return [...body.rows];
}

// Let a table row be opened with a click or the Enter key.
function onPick(row, action) {
  row.className = "pick";
  row.tabIndex = 0;
  row.onclick = action;
  row.onkeydown = (event) => { if (event.key === "Enter") action(); };
}

// Python errors are long. The last line has the useful message.
function shortError(error) {
  return String(error.message || error).trim().split("\n").pop();
}

async function getFile(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error("Could not load " + path);
  return new Uint8Array(await response.arrayBuffer());
}

for (const button of document.querySelectorAll("nav button")) {
  button.onclick = () => showView(button.dataset.view);
}

const PYPDF = "https://files.pythonhosted.org/packages/3f/4b/77e8ad4ac42c9d93600f40541a50e9feb3a61d2bbee2d76f659346072051/pypdf-6.21.4-py3-none-any.whl";
const SAMPLES = ["invoice_001.pdf", "invoice_002.pdf", "invoice_incomplete.pdf"];
let python;
let accepted = [], rejected = [];

// Python helpers for this page. The extraction itself comes from extract.py.
const SETUP = `
import json, shutil, sys
from pathlib import Path
sys.path.insert(0, "/demo")
import extract

INPUT = Path("/demo/input")

def clear_input():
    shutil.rmtree(INPUT, ignore_errors=True)
    INPUT.mkdir()

def run_extract():
    accepted, rejected = extract.run(INPUT)
    extract.write_csv("/demo/invoices.csv", extract.RECORD_FIELDS, accepted)
    extract.write_csv("/demo/rejected.csv", ("source", "reason"), rejected)
    return json.dumps({"accepted": accepted, "rejected": rejected})
`;

function statusTag(text, bad) {
  return make("span", bad ? "tag" : "badge", text);
}

function showInvoices() {
  const search = byId("search").value.trim().toLowerCase();
  const found = accepted.filter((row) => (row.invoice_id + " " + row.vendor).toLowerCase().includes(search));
  byId("invoice-count").textContent = found.length + " of " + accepted.length + " invoices";
  closeInvoice();
  const lines = showTable("invoice-table", ["Vendor", "Date", "Currency", "Total"], found.map((row) => {
    const cell = make("div", "name");
    const text = make("div");
    text.append(make("b", "", row.vendor), make("small", "", row.invoice_id));
    cell.append(make("span", "initials", row.vendor.slice(0, 2).toUpperCase()), text);
    return [cell, row.date, row.currency, row.total];
  }));
  lines.forEach((line, i) => onPick(line, () => openInvoice(found[i], line)));
}

function openInvoice(invoice, line) {
  closeInvoice();
  line.classList.add("on");
  const close = make("button", "btn", "Close");
  close.onclick = closeInvoice;
  const list = make("ul", "list");
  for (const [field, value] of Object.entries(invoice)) {
    const item = make("li");
    item.append(make("span", "mute", field), make("b", "", value));
    list.append(item);
  }
  byId("detail").replaceChildren(close, make("h2", "", invoice.vendor), make("p", "mute", "Fields found in the PDF"), list);
  byId("detail").hidden = false;
  byId("split").classList.add("open");
}

function closeInvoice() {
  byId("detail").hidden = true;
  byId("split").classList.remove("open");
  for (const line of document.querySelectorAll("tr.on")) line.classList.remove("on");
}

function refresh() {
  const files = [
    ...accepted.map((row) => [row.source, statusTag("Accepted"), "All fields passed"]),
    ...rejected.map((row) => [row.source, statusTag("Rejected", true), row.reason]),
  ].sort((a, b) => a[0].localeCompare(b[0]));
  showNumbers("numbers", {
    "Files processed": files.length,
    "Accepted": accepted.length,
    "Rejected": rejected.length,
    "Vendors": new Set(accepted.map((row) => row.vendor)).size,
  });
  showTable("file-table", ["File", "Status", "Result"], files);
  showTable("rejected-table", ["File", "Reason"], rejected.map((row) => [row.source, row.reason]));
  byId("rejected-badge").textContent = rejected.length;
  showInvoices();
}

// files is a list of [name, bytes] pairs.
function runFiles(files) {
  byId("error").textContent = "";
  try {
    python.globals.get("clear_input")();
    for (const [name, bytes] of files) python.FS.writeFile("/demo/input/" + name, bytes);
    ({ accepted, rejected } = JSON.parse(python.globals.get("run_extract")()));
    refresh();
    byId("save-accepted").disabled = byId("save-rejected").disabled = false;
  } catch (error) {
    byId("error").textContent = shortError(error);
  }
}

async function runSamples() {
  try {
    const files = [];
    for (const name of SAMPLES) files.push([name, await getFile("samples/" + name)]);
    runFiles(files);
  } catch (error) {
    byId("error").textContent = shortError(error);
  }
}

async function runChosen() {
  const files = [];
  for (const file of byId("files").files) {
    files.push([file.name, new Uint8Array(await file.arrayBuffer())]);
  }
  byId("files").value = "";
  if (files.length > 0) runFiles(files);
}

function download(name) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([python.FS.readFile("/demo/" + name)], { type: "text/csv" }));
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

try {
  const { loadPyodide } = await import(PYODIDE + "pyodide.mjs");
  python = await loadPyodide({ indexURL: PYODIDE });
  await python.loadPackage(PYPDF);
  python.FS.mkdirTree("/demo");
  python.FS.writeFile("/demo/extract.py", await getFile("extract.py"));
  python.runPython(SETUP);

  byId("samples").onclick = runSamples;
  byId("files").onchange = runChosen;
  byId("search").oninput = showInvoices;
  byId("save-accepted").onclick = () => download("invoices.csv");
  byId("save-rejected").onclick = () => download("rejected.csv");
  byId("samples").disabled = byId("files").disabled = false;
  await runSamples();
  byId("status").textContent = "Demo with fictional invoices. Independent portfolio project by Matthew Salud.";
} catch (error) {
  byId("status").textContent = "The demo could not load: " + shortError(error) + ". Refresh the page to try again.";
}
