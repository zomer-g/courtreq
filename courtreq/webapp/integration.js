"use strict";

const $ = (id) => document.getElementById(id);
const copies = {};

function note(text) {
  $("msg").textContent = text;
  setTimeout(() => { $("msg").textContent = ""; }, 2500);
}

function snippet(origin) {
  return [
    "# Python",
    "import requests",
    "",
    'BASE = "' + origin + '"',
    "",
    "text = open('request.txt', encoding='utf-8').read()",
    'r = requests.post(BASE + "/app/compose", json={"text": text}).json()',
    "",
    'if r["errors"]:',
    '    raise SystemExit("\\n".join(r["errors"]))',
    'for w in r["warnings"] + r["problems"]:',
    "    print('אזהרה:', w)",
    "",
    "# Word",
    'doc = requests.post(BASE + "/app/docx", json=r["spec"])',
    'open(r["filename"], "wb").write(doc.content)',
    "",
    "# Google Docs",
    'g = requests.post(BASE + "/app/gdoc", json=r["spec"]).json()',
    'print(g["url"])',
    "",
    "",
    "# curl — the same two steps",
    "curl -s -X POST " + origin + "/app/compose \\",
    '  -H "Content-Type: application/json" \\',
    "  -d \"{\\\"text\\\": \\\"...\\\"}\" > composed.json",
    "",
    "python -c \"import json;print(json.dumps(json.load(open('composed.json'))['spec']))\" \\",
    "  | curl -s -X POST " + origin + "/app/docx \\",
    '      -H "Content-Type: application/json" --data-binary @- -OJ',
  ].join("\n");
}

function flow(origin) {
  return [
    "מערכת ניהול התיקים",
    "        |",
    "        |  POST " + origin + "/app/compose",
    "        |  {\"text\": \"בית משפט: ...\", \"type\": null}",
    "        v",
    "  {spec, document, filename, problems, errors, warnings}",
    "        |",
    "        +--> POST /app/docx  {spec}  -->  קובץ .docx",
    "        |",
    "        +--> POST /app/gdoc  {spec}  -->  {url} של Google Docs",
  ].join("\n");
}

async function boot() {
  const origin = window.location.origin;
  $("origin").textContent = origin;

  const data = await (await fetch("/app/contract")).json();

  copies.template = data.text.template;
  copies.extra = data.text.extra;
  copies.endpoints = JSON.stringify(data.endpoints, null, 2);
  copies.snippet = snippet(origin);

  $("template").textContent = data.text.template;
  $("extra").textContent = data.text.extra;
  $("flow").textContent = flow(origin);
  $("snippet").textContent = copies.snippet;

  data.text.rules.forEach((rule) => {
    const li = document.createElement("li");
    li.textContent = rule;
    $("rules").appendChild(li);
  });

  Object.entries(data.vocabularies).forEach(([group, values]) => {
    const wrap = document.createElement("div");
    wrap.style.marginBottom = "10px";
    const label = document.createElement("div");
    label.style.cssText = "font-size:13px;font-weight:500;margin-bottom:4px";
    label.textContent = group;
    wrap.appendChild(label);
    Object.keys(values).forEach((word) => {
      const pill = document.createElement("span");
      pill.className = "pill";
      pill.textContent = word;
      wrap.appendChild(pill);
    });
    $("vocab").appendChild(wrap);
  });

  data.fields.forEach((field) => {
    const row = $("fields").insertRow();
    row.insertCell().textContent = field.keys.join("  /  ");
    row.insertCell().textContent = field.hint;
  });

  data.endpoints.forEach((endpoint) => {
    const row = $("endpoints").insertRow();
    row.insertCell().textContent = endpoint.method + " " + endpoint.path;
    row.insertCell().textContent = endpoint.body || "—";
    row.insertCell().textContent = endpoint.returns;
  });

  // the JSON shape, taken from a live compose so it can never be stale
  const composed = await (await fetch("/app/compose", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text: data.text.template }),
  })).json();
  copies.json = JSON.stringify(composed.spec, null, 2);
  $("json").textContent = copies.json;

  document.querySelectorAll("[data-copy]").forEach((button) => {
    button.addEventListener("click", async () => {
      await navigator.clipboard.writeText(copies[button.dataset.copy] || "");
      note("הועתק.");
    });
  });
}

boot();
