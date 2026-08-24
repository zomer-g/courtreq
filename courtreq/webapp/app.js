"use strict";

const $ = (id) => document.getElementById(id);
const api = async (path, options) => {
  const response = await fetch(path, options);
  const body = response.status === 204 ? null : await response.json();
  if (!response.ok) throw new Error((body && body.detail) || response.statusText);
  return body;
};
const jsonPost = (path, data, method) => api(path, {
  method: method || "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(data),
});

const state = {
  cases: [], lawyers: [], forms: {}, options: {},
  caseId: null, type: "postpone_hearing", request: {}, mode: "form",
  family: "filing",          // filing | power_of_attorney | fee_agreement
  agreementForms: {}, agreementOptions: {}, signerId: null,
  // one draft per family, so switching between them does not lose typed data
  drafts: {
    power_of_attorney: { scope: "full", confirm_signature: true },
    fee_agreement: { vat: "plus", currency: "₪", payments: [] },
  },
  editing: null,          // case id being edited in the dialog, null = new
  draftCase: null,        // the case block inside the dialog
  draftLawyerId: null,
  editingLawyer: null,
  // which sections the user has open — the form re-renders on every edit, and
  // without this a section would snap shut mid-typing
  openSections: null,
};

// ---------------------------------------------------------------- helpers

function el(tag, props, children) {
  const node = document.createElement(tag);
  Object.assign(node, props || {});
  (children || []).forEach((child) => node.append(child));
  return node;
}

function activeData() {
  return state.family === "filing" ? state.request : state.drafts[state.family];
}

function getPath(object, path) {
  return path.split(".").reduce((acc, key) => (acc == null ? acc : acc[key]), object);
}

function setPath(object, path, value) {
  const keys = path.split(".");
  const last = keys.pop();
  let cursor = object;
  keys.forEach((key) => {
    if (typeof cursor[key] !== "object" || cursor[key] === null) cursor[key] = {};
    cursor = cursor[key];
  });
  const empty = value === "" || value === null || value === undefined ||
                (Array.isArray(value) && value.length === 0);
  if (empty) delete cursor[last]; else cursor[last] = value;
}

// the spec uses d.m.yyyy; <input type=date> speaks yyyy-mm-dd
function toInputDate(value) {
  if (!value) return "";
  const m = /^(\d{1,2})[.\/](\d{1,2})[.\/](\d{4})$/.exec(value.trim());
  if (!m) return "";
  return `${m[3]}-${m[2].padStart(2, "0")}-${m[1].padStart(2, "0")}`;
}
function fromInputDate(value) {
  if (!value) return "";
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  return m ? `${Number(m[3])}.${Number(m[2])}.${m[1]}` : value;
}

function message(kind, text, target) {
  (target || $("messages")).append(el("div", { className: "msg " + kind, textContent: text }));
}

// ------------------------------------------------------------ form render

function chipGroup(control, current, onPick) {
  const wrap = el("div", { className: "chips" });
  const options = control.options || [];
  const known = options.some((o) => o.value === current);

  options.forEach((option) => {
    const chip = el("button", {
      type: "button",
      className: "chip" + (current === option.value ? " on" : ""),
      textContent: option.label,
    });
    chip.addEventListener("click", () => {
      onPick(current === option.value && control.clearable ? "" : option.value);
    });
    wrap.append(chip);
  });

  if (control.other) {
    const other = el("input", {
      type: "text", value: known ? "" : (current || ""),
      placeholder: "אחר…",
    });
    other.style.maxWidth = "150px";
    other.addEventListener("change", () => onPick(other.value.trim()));
    wrap.append(other);
  }
  return wrap;
}

function labelled(control, node) {
  const field = el("div", { className: "field" });
  if (control.label) field.append(el("label", { textContent: control.label }));
  field.append(node);
  if (control.hint) field.append(el("div", { className: "hint", textContent: control.hint }));
  return field;
}

function renderControl(control) {
  const data = activeData();
  const value = control.path ? getPath(data, control.path) : undefined;
  const update = (next) => { setPath(data, control.path, next); scheduleCompose(); };

  switch (control.kind) {
    case "chips":
      return labelled(control, chipGroup(control, value || "", (picked) => {
        update(picked);
        renderForm();
      }));

    case "flags": {
      const wrap = el("div", { className: "chips" });
      (control.options || []).forEach((option) => {
        const on = !!getPath(data, option.value);
        const chip = el("button", {
          type: "button", className: "chip" + (on ? " on" : ""), textContent: option.label,
        });
        chip.addEventListener("click", () => {
          setPath(data, option.value, !on ? true : "");
          renderForm();
          scheduleCompose();
        });
        wrap.append(chip);
      });
      return labelled(control, wrap);
    }

    case "date": {
      const input = el("input", { type: "date", value: toInputDate(value) });
      input.addEventListener("change", () => update(fromInputDate(input.value)));
      return labelled(control, input);
    }

    case "time": {
      const input = el("input", { type: "time", value: value || "" });
      input.addEventListener("change", () => update(input.value));
      return labelled(control, input);
    }

    case "text": {
      const input = el("input", { type: "text", value: value || "",
                                  placeholder: control.placeholder || "" });
      input.addEventListener("input", () => update(input.value));
      return labelled(control, input);
    }

    case "textarea": {
      const area = el("textarea", { value: value || "", rows: control.rows || 3,
                                    placeholder: control.placeholder || "" });
      area.addEventListener("input", () => update(area.value));
      return labelled(control, area);
    }

    case "date_list":
      return labelled(control, dateList(control, value || []));

    case "fact_list":
      return labelled(control, factList(control, value || []));

    case "clash_list":
      return labelled(control, clashList(control, value || []));

    case "text_list":
      return labelled(control, textList(control, value || []));

    case "payment_list":
      return labelled(control, paymentList(control, value || []));

    case "client_list":
      return labelled(control, clientList(control, value || []));

    default:
      return el("div");
  }
}

function listShell(rows, addLabel, onAdd) {
  const wrap = el("div", { className: "rowlist" });
  rows.forEach((row) => wrap.append(row));
  const add = el("button", { type: "button", className: "ghost small", textContent: addLabel });
  add.addEventListener("click", onAdd);
  wrap.append(add);
  return wrap;
}

function dropButton(onClick) {
  const button = el("button", { type: "button", className: "drop", textContent: "✕",
                                title: "הסר" });
  button.addEventListener("click", onClick);
  return button;
}

function dateList(control, entries) {
  const commit = (next) => { setPath(activeData(), control.path, next); renderForm(); scheduleCompose(); };
  const rows = entries.map((entry, index) => {
    const date = el("input", { type: "date", value: toInputDate(entry.date) });
    date.addEventListener("change", () => {
      entries[index] = { ...entry, date: fromInputDate(date.value) }; commit(entries);
    });
    const time = el("input", { type: "time", className: "time",
                               value: entry.from_time || entry.at_time || "" });
    time.addEventListener("change", () => {
      const next = { ...entry, date: entry.date };
      delete next.from_time; delete next.at_time;
      if (time.value) next.from_time = time.value;
      entries[index] = next; commit(entries);
    });
    return el("div", { className: "entry" }, [
      date, time,
      el("span", { className: "hint", textContent: "החל משעה" }),
      dropButton(() => { entries.splice(index, 1); commit(entries); }),
    ]);
  });
  return listShell(rows, "+ מועד", () => commit(entries.concat([{ date: "" }])));
}

function factList(control, entries) {
  const commit = (next) => { setPath(activeData(), control.path, next); renderForm(); scheduleCompose(); };
  const rows = entries.map((entry, index) => {
    if (entry && entry.ref === "hearing") {
      return el("div", { className: "entry" }, [
        el("div", { className: "chip on grow", textContent: "משפט קביעת הדיון (אוטומטי)" }),
        dropButton(() => { entries.splice(index, 1); commit(entries); }),
      ]);
    }
    const date = el("input", { type: "date", value: toInputDate(entry.date) });
    date.addEventListener("change", () => {
      entries[index] = { ...entry, date: fromInputDate(date.value) }; commit(entries);
    });
    const text = el("input", { type: "text", className: "grow", value: entry.text || "",
                               placeholder: "הוגש כתב האישום בתיק שבנדון" });
    text.addEventListener("input", () => { entries[index] = { ...entry, text: text.value }; });
    text.addEventListener("change", () => commit(entries));
    return el("div", { className: "entry" }, [
      date, text, dropButton(() => { entries.splice(index, 1); commit(entries); }),
    ]);
  });

  const wrap = listShell(rows, "+ עובדה", () => commit(entries.concat([{ text: "" }])));
  const hearing = el("button", { type: "button", className: "ghost small",
                                 textContent: "+ משפט קביעת הדיון" });
  hearing.addEventListener("click", () => commit(entries.concat([{ ref: "hearing" }])));
  wrap.append(hearing);
  return wrap;
}

function clashList(control, entries) {
  const commit = (next) => { setPath(activeData(), control.path, next); renderForm(); scheduleCompose(); };
  const rows = entries.map((entry, index) => {
    const bind = (key, placeholder, cls) => {
      const input = el("input", { type: "text", className: cls || "grow",
                                  value: entry[key] || "", placeholder });
      input.addEventListener("input", () => { entries[index] = { ...entry, [key]: input.value }; });
      input.addEventListener("change", () => commit(entries));
      return input;
    };
    return el("div", { className: "entry" }, [
      bind("court", "בית המשפט המחוזי מרכז"),
      bind("docket", 'ת"פ 90909-09-21'),
      bind("kind", "הוכחות"),
      dropButton(() => { entries.splice(index, 1); commit(entries); }),
    ]);
  });
  return listShell(rows, "+ דיון מקביל", () => commit(entries.concat([{}])));
}

function textList(control, entries) {
  const commit = (next) => { setPath(activeData(), control.path, next); renderForm(); scheduleCompose(); };
  const rows = entries.map((entry, index) => {
    const area = el("textarea", { rows: 2, className: "grow", value: entry || "" });
    area.addEventListener("input", () => { entries[index] = area.value; });
    area.addEventListener("change", () => commit(entries));
    return el("div", { className: "entry" }, [
      area, dropButton(() => { entries.splice(index, 1); commit(entries); }),
    ]);
  });
  return listShell(rows, "+ פסקה", () => commit(entries.concat([""])));
}

function clientList(control, entries) {
  const commit = (next) => { setPath(activeData(), control.path, next); renderForm(); scheduleCompose(); };
  // always show at least one row, so an empty form still offers name + id
  const rows = (entries.length ? entries : [{ name: "", id: "" }]);
  if (!entries.length) setPath(activeData(), control.path, rows);

  const built = rows.map((entry, index) => {
    const name = el("input", { type: "text", className: "grow",
                               value: entry.name || "", placeholder: "שם המיוצג" });
    name.addEventListener("input", () => { rows[index].name = name.value; });
    name.addEventListener("change", () => commit(rows));
    const id = el("input", { type: "text", value: entry.id || "", placeholder: 'ת"ז' });
    id.style.width = "130px"; id.style.flex = "none";
    id.addEventListener("input", () => { rows[index].id = id.value; });
    id.addEventListener("change", () => commit(rows));
    const controls = [name, id];
    if (rows.length > 1) {
      controls.push(dropButton(() => { rows.splice(index, 1); commit(rows); }));
    }
    return el("div", { className: "entry" }, controls);
  });
  return listShell(built, "+ מיוצג", () => commit(rows.concat([{ name: "", id: "" }])));
}


function paymentList(control, entries) {
  const commit = (next) => { setPath(activeData(), control.path, next); renderForm(); scheduleCompose(); };
  const timings = control.timings || [];

  const rows = entries.map((entry, index) => {
    const amount = el("input", { type: "number", value: entry.amount ?? "",
                                 placeholder: "סכום" });
    amount.style.width = "110px"; amount.style.flex = "none";
    amount.addEventListener("input", () => { entries[index].amount = amount.value; });
    amount.addEventListener("change", () => commit(entries));

    const when = el("input", { type: "text", className: "grow",
                               value: entry.when || "", placeholder: "מתי ישולם" });
    // setAttribute, not a property: input.list is read-only and assigning to it
    // throws under strict mode, which would abort the whole form render
    when.setAttribute("list", "payment-timings");
    when.addEventListener("input", () => { entries[index].when = when.value; });
    when.addEventListener("change", () => commit(entries));

    const count = el("input", { type: "number", value: entry.installments ?? "",
                                placeholder: "תשלומים", title: "מספר תשלומים" });
    count.style.width = "96px"; count.style.flex = "none";
    count.addEventListener("input", () => { entries[index].installments = count.value; });
    count.addEventListener("change", () => commit(entries));

    const first = el("input", { type: "date", value: toInputDate(entry.first_date),
                                title: "מועד התשלום הראשון" });
    first.addEventListener("change", () => {
      entries[index].first_date = fromInputDate(first.value); commit(entries);
    });

    return el("div", { className: "entry" }, [
      amount, when, count, first,
      dropButton(() => { entries.splice(index, 1); commit(entries); }),
    ]);
  });

  const wrap = listShell(rows, "+ תשלום",
    () => commit(entries.concat([{ when: timings[0] || "" }])));

  if (!document.getElementById("payment-timings")) {
    const list = el("datalist", { id: "payment-timings" });
    timings.forEach((t) => list.append(el("option", { value: t })));
    document.body.append(list);
  }
  wrap.append(el("div", { className: "hint",
    textContent: "סכום · מתי · (מספר תשלומים · מועד ראשון, לפריסה)" }));
  return wrap;
}


function visible(control) {
  if (!control.visible_when) return true;
  return Object.entries(control.visible_when)
    .every(([path, expected]) => getPath(activeData(), path) === expected);
}

function currentDefinition() {
  return state.family === "filing"
    ? state.forms[state.type]
    : state.agreementForms[state.family];
}

function renderForm() {
  const host = $("form-view");
  host.textContent = "";
  const definition = currentDefinition();
  if (!definition) return;

  if (state.openSections === null) {
    state.openSections = new Set(
      definition.sections.filter((section) => !section.collapsed).map((s) => s.title));
  }

  definition.sections.forEach((section) => {
    const controls = section.controls.filter(visible);
    if (!controls.length) return;
    const details = el("details", {
      className: "section", open: state.openSections.has(section.title),
    });
    details.append(el("summary", {
      textContent: (section.icon === "calendar" ? "📅  " : "") + section.title,
    }));
    details.addEventListener("toggle", () => {
      if (details.open) state.openSections.add(section.title);
      else state.openSections.delete(section.title);
    });
    const body = el("div", { className: "body" });
    controls.forEach((control) => {
      try {
        body.append(renderControl(control));
      } catch (error) {
        body.append(el("div", { className: "msg error",
          textContent: "שדה " + (control.path || control.kind) + " נכשל: " + error.message }));
      }
    });
    details.append(body);
    host.append(details);
  });
}

function renderSigner() {
  const host = $("signer-chips");
  host.textContent = "";
  if (!state.signerId && state.lawyers.length) state.signerId = state.lawyers[0].id;
  state.lawyers.forEach((lawyer) => {
    const chip = el("button", {
      type: "button",
      className: "chip" + (lawyer.id === state.signerId ? " on" : ""),
      textContent: lawyer.name + (lawyer.gender === "f" ? " (נ)" : " (ז)"),
    });
    chip.addEventListener("click", () => {
      state.signerId = lawyer.id; renderSigner(); scheduleCompose();
    });
    host.append(chip);
  });
  const add = el("button", { type: "button", className: "chip", textContent: "+ עורך דין" });
  add.addEventListener("click", openLawyers);
  host.append(add);
}

// Single source of truth for what is visible. Every flag is derived from
// (family, mode) here and nowhere else, so the two can never desync — that was
// the bug where switching to an agreement and back left filtering fields on.
function refreshView() {
  const isFiling = state.family === "filing";
  // free-text mode only exists for filings; agreements are always the form
  const textMode = isFiling && state.mode === "text";

  $("type-bar").hidden = !isFiling || textMode;
  $("signer").hidden = isFiling;
  document.querySelector("#mode").hidden = !isFiling;
  $("form-view").hidden = textMode;
  $("text-view").hidden = !textMode;

  document.querySelectorAll("#mode button").forEach((b) =>
    b.classList.toggle("on", b.dataset.mode === state.mode));
}

function setFamily(family) {
  state.family = family;
  state.openSections = null;
  state.mode = "form";          // a family switch always lands on the form
  document.querySelectorAll("#family button").forEach((button) => {
    const active = button.dataset.family === family;
    button.classList.toggle("is-active", active);
    if (active) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  });

  renderSigner();
  renderForm();
  refreshView();
  scheduleCompose();
}

function renderTypeBar() {
  const bar = $("type-bar");
  bar.textContent = "";
  Object.values(state.forms).forEach((entry) => {
    const chip = el("button", {
      type: "button",
      className: "chip" + (state.type === entry.name ? " on" : ""),
      textContent: entry.label,
    });
    chip.addEventListener("click", () => {
      state.type = entry.name;
      state.openSections = null;
      renderTypeBar();
      renderForm();
      scheduleCompose();
    });
    bar.append(chip);
  });
}

// ------------------------------------------------------------- case rail

function renderCases() {
  const list = $("case-list");
  const query = ($("case-search").value || "").trim();
  list.textContent = "";
  const matches = state.cases.filter((entry) => !query || entry.label.includes(query));
  $("case-empty").hidden = state.cases.length > 0;

  matches.forEach((entry) => {
    const court = ((entry.case || {}).court || {}).name || "";
    const item = el("li", { className: entry.id === state.caseId ? "on" : "" }, [
      el("div", { className: "who", textContent: (entry.case.client || {}).name || entry.label }),
      el("div", { className: "meta", textContent: [court, dockedOf(entry)].filter(Boolean).join(" · ") }),
    ]);
    item.addEventListener("click", () => selectCase(entry.id));
    list.append(item);
  });
}

function dockedOf(entry) {
  const docket = (entry.case || {}).docket || {};
  return [docket.type, docket.number].filter(Boolean).join(" ");
}

function selectCase(caseId) {
  state.caseId = caseId;
  const entry = state.cases.find((item) => item.id === caseId);
  $("case-title").textContent = entry ? entry.label : "לא נבחר תיק";
  $("case-edit").hidden = !entry;

  // picking a case fills the client into an agreement being drafted, and
  // points the signer at whoever that case is signed by
  if (entry && state.family !== "filing") {
    const draft = state.drafts[state.family];
    const client = (entry.case || {}).client || {};
    const filled = (draft.clients || []).some((c) => (c.name || "").trim());
    if (!filled && client.name) {
      draft.clients = [{ name: client.name, id: client.id_number || "" }];
    }
    if (entry.lawyer_id) state.signerId = entry.lawyer_id;
    renderSigner();
    renderForm();
  }

  renderCases();
  scheduleCompose();
}

// -------------------------------------------------------------- compose

let composeTimer = null;
// switching family or type fires a second compose before the first returns;
// without a sequence the slower reply overwrites the newer one
let composeSeq = 0;

function scheduleCompose() {
  clearTimeout(composeTimer);
  composeTimer = setTimeout(compose, 300);
}

function renderPreview(document_) {
  const host = $("preview");
  host.textContent = "";
  if (!document_) {
    host.append(el("span", { className: "empty",
      textContent: "בחר תיק ומלא את הפרטים כדי לראות תצוגה מקדימה." }));
    return;
  }
  const add = (cls, text) => host.append(el("span", { className: cls, textContent: text }));
  add("doc-title", document_.title);
  add("doc-open", document_.opening);
  document_.items.forEach((item, i) => add("doc-item", (i + 1) + ". " + item));
  add("doc-item", (document_.items.length + 1) + ". " + document_.closing);
  add("doc-sig", document_.signature_name + "\n" + document_.signature_role);
}

function renderAgreementPreview(document_) {
  const host = $("preview");
  host.textContent = "";
  if (!document_) {
    host.append(el("span", { className: "empty",
      textContent: "מלא את הפרטים כדי לראות תצוגה מקדימה." }));
    return;
  }
  let number = 0;
  document_.lines.forEach((line) => {
    if (line.kind === "title") {
      host.append(el("span", { className: "doc-title", textContent: line.text }));
    } else if (line.kind === "spacer") {
      host.append(el("span", { className: "doc-item", textContent: "" }));
    } else if (line.kind === "numbered") {
      number += 1;
      host.append(el("span", { className: "doc-item",
        textContent: number + ". " + line.text }));
    } else if (line.kind === "sub") {
      host.append(el("span", { className: "doc-item",
        textContent: "     - " + line.text }));
    } else if (line.kind === "bold" || line.kind === "rich") {
      host.append(el("span", { className: "doc-open", textContent: line.text }));
    } else {
      host.append(el("span", { className: "doc-item", textContent: line.text }));
    }
  });
  if (document_.signature_row) {
    host.append(el("span", { className: "doc-sig",
      textContent: document_.signature_row.join("        ") }));
  }
}

let lastResult = null;

async function compose() {
  const seq = ++composeSeq;
  $("messages").textContent = "";

  let endpoint = "/app/compose";
  let payload;

  if (state.family !== "filing") {
    endpoint = "/app/agreement/compose";
    payload = {
      type: state.family,
      lawyer_id: state.signerId,
      case_id: state.caseId,
      data: state.drafts[state.family],
    };
  } else if (state.mode === "text") {
    payload = { text: $("source").value };
    if (!$("source").value.trim()) {
      lastResult = null; renderPreview(null); setButtons(false);
      $("status").textContent = "";
      return;
    }
  } else {
    payload = { case_id: state.caseId, request: { ...state.request, type: state.type } };
  }

  let result;
  try {
    result = await jsonPost(endpoint, payload);
  } catch (error) {
    if (seq === composeSeq) message("error", "השרת אינו מגיב: " + error.message);
    return;
  }

  if (seq !== composeSeq) return;   // a newer compose has already answered

  (result.problems || []).forEach((p) => message("warn", p));
  (result.errors || []).forEach((p) => message("error", p));
  (result.warnings || []).forEach((p) => message("warn", p));

  lastResult = result.document ? result : null;
  if (state.family === "filing") renderPreview(result.document);
  else renderAgreementPreview(result.document);
  $("status").textContent = result.filename || "";
  setButtons(!!result.document);
}


function setButtons(enabled) {
  $("word").disabled = !enabled;
  $("pdf").disabled = !enabled;
  $("gdoc").disabled = !enabled || $("gdoc").dataset.blocked === "1";
  $("json").disabled = !enabled;
  $("copy-text").disabled = !enabled;
}

// --------------------------------------------------------------- export

function exportPayload() {
  return state.family === "filing"
    ? { path: "/app/docx", body: lastResult.spec }
    : { path: "/app/agreement/docx",
        body: { type: state.family, lawyer_id: state.signerId,
                case_id: state.caseId, data: state.drafts[state.family] } };
}

async function downloadFile(kind) {
  // kind: "docx" (default routes) or "pdf" (the /pdf routes)
  const base = state.family === "filing" ? "/app" : "/app/agreement";
  const path = base + (kind === "pdf" ? "/pdf" : "/docx");
  const body = state.family === "filing"
    ? lastResult.spec
    : { type: state.family, lawyer_id: state.signerId,
        case_id: state.caseId, data: state.drafts[state.family] };

  const button = kind === "pdf" ? $("pdf") : $("word");
  const original = button.textContent;
  button.disabled = true; button.textContent = "מכין…";
  try {
    const response = await fetch(path, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!response.ok) {
      let detail = "הייצוא נכשל.";
      try { detail = (await response.json()).detail || detail; } catch (e) {}
      message("error", detail);
      return;
    }
    const blob = await response.blob();
    const name = decodeURIComponent(
      (response.headers.get("content-disposition") || "").split("''")[1] || "מסמך");
    const url = URL.createObjectURL(blob);
    const link = el("a", { href: url, download: name });
    document.body.append(link); link.click(); link.remove();
    URL.revokeObjectURL(url);
    message("ok", "נשמר: " + name);
    if (state.caseId) loadCases();
  } catch (error) {
    message("error", "הייצוא נכשל: " + error.message);
  } finally {
    button.textContent = original; button.disabled = false;
  }
}

async function downloadWord() { return downloadFile("docx"); }
async function downloadPdf() { return downloadFile("pdf"); }

async function createGoogleDoc() {
  const button = $("gdoc");
  const original = button.textContent;
  button.disabled = true; button.textContent = "יוצר…";
  try {
    const target = exportPayload();
    const result = await jsonPost(
      state.family === "filing" ? "/app/gdoc" : "/app/agreement/gdoc", target.body);
    message("ok", "נוצר: " + result.name);
    window.open(result.url, "_blank", "noopener");
  } catch (error) {
    message("error", error.message);
  } finally {
    button.textContent = original; button.disabled = false;
  }
}

// ---------------------------------------------------------- case dialog

function lawyerChips(hostId, selectedId, onPick) {
  const host = $(hostId);
  host.textContent = "";
  state.lawyers.forEach((lawyer) => {
    const chip = el("button", {
      type: "button",
      className: "chip" + (lawyer.id === selectedId ? " on" : ""),
      textContent: lawyer.name + (lawyer.gender === "f" ? " (נ)" : " (ז)"),
    });
    chip.addEventListener("click", () => onPick(lawyer.id));
    host.append(chip);
  });
  const add = el("button", { type: "button", className: "chip", textContent: "+ עורך דין" });
  add.addEventListener("click", () => openLawyers());
  host.append(add);
}

function optionChips(hostId, options, current, onPick) {
  const host = $(hostId);
  host.textContent = "";
  options.forEach((option) => {
    const chip = el("button", {
      type: "button",
      className: "chip" + (option.value === current ? " on" : ""),
      textContent: option.label,
    });
    chip.addEventListener("click", () => onPick(option.value));
    host.append(chip);
  });
}

function renderCoParties() {
  const host = $("f-coparties");
  host.textContent = "";
  const parties = state.draftCase.co_parties || [];
  parties.forEach((party, index) => {
    const label = el("input", { type: "text", value: party.label || "", placeholder: "נאשמת 2" });
    const counsel = el("input", { type: "text", value: party.counsel || "", placeholder: 'ב"כ' });
    label.addEventListener("input", () => { parties[index].label = label.value; });
    counsel.addEventListener("input", () => { parties[index].counsel = counsel.value; });
    host.append(el("div", { className: "entry" }, [
      label, counsel,
      dropButton(() => { parties.splice(index, 1); renderCoParties(); }),
    ]));
  });
  host.className = "rowlist";
}

function fillCaseDialog() {
  const c = state.draftCase;
  const set = (id, value) => { $(id).value = value || ""; };
  set("f-court", (c.court || {}).name);
  set("f-city", (c.court || {}).city_line);
  set("f-judge", (c.court || {}).judge);
  set("f-dtype", (c.docket || {}).type);
  set("f-dnum", (c.docket || {}).number);
  set("f-dindex", (c.client || {}).defendant_index);
  set("f-client", (c.client || {}).name);
  set("f-cid", (c.client || {}).id_number);
  set("f-opp-label", (c.opponent || {}).label || "המשיבה");
  set("f-opp-name", (c.opponent || {}).name || "מדינת ישראל");
  set("f-opp-counsel", (c.opponent || {}).counsel);

  optionChips("f-gender", state.options.gender, (c.client || {}).gender || "m",
    (value) => { c.client = { ...(c.client || {}), gender: value }; fillCaseDialog(); });
  optionChips("f-role", state.options.role, (c.client || {}).role || "applicant",
    (value) => { c.client = { ...(c.client || {}), role: value }; fillCaseDialog(); });
  lawyerChips("f-lawyer", state.draftLawyerId,
    (id) => { state.draftLawyerId = id; fillCaseDialog(); });
  renderCoParties();
}

function readCaseDialog() {
  const value = (id) => $(id).value.trim();
  const parties = (state.draftCase.co_parties || []).filter((p) => (p.label || "").trim());
  return {
    court: {
      name: value("f-court"), city_line: value("f-city"), judge: value("f-judge") || null,
    },
    docket: { type: value("f-dtype"), number: value("f-dnum") },
    client: {
      name: value("f-client"),
      gender: (state.draftCase.client || {}).gender || "m",
      role: (state.draftCase.client || {}).role || "applicant",
      id_number: value("f-cid") || null,
      defendant_index: value("f-dindex") || null,
    },
    counsel: {},   // filled from the chosen lawyer at compose time
    opponent: {
      label: value("f-opp-label") || "המשיבה",
      name: value("f-opp-name") || "מדינת ישראל",
      counsel: value("f-opp-counsel") || null,
    },
    co_parties: parties,
  };
}

function openCaseDialog(caseId) {
  const entry = caseId ? state.cases.find((item) => item.id === caseId) : null;
  state.editing = caseId || null;
  state.draftCase = entry ? JSON.parse(JSON.stringify(entry.case)) : {
    court: {}, docket: {}, client: { gender: "m", role: "applicant" },
    opponent: { label: "המשיבה", name: "מדינת ישראל" }, co_parties: [],
  };
  state.draftLawyerId = entry ? entry.lawyer_id : (state.lawyers[0] || {}).id;
  $("case-dialog-title").textContent = entry ? "עריכת תיק" : "תיק חדש";
  $("case-delete").hidden = !entry;
  $("case-dialog-msg").hidden = true;
  $("import-box").hidden = true;
  $("import-notes").textContent = "";
  $("import-path").value = "";
  $("import-text").value = "";
  fillCaseDialog();
  $("case-dialog").showModal();
}

async function importCase(body) {
  const notes = $("import-notes");
  notes.textContent = "";
  try {
    const result = await jsonPost("/app/cases/import", body);
    state.draftCase = { ...state.draftCase, ...result.case };
    state.draftCase.co_parties = state.draftCase.co_parties || [];
    fillCaseDialog();
    message("ok", "הפרטים נשלפו.", notes);
    (result.notes || []).forEach((note) => message("warn", note, notes));
  } catch (error) {
    message("error", error.message, notes);
  }
}

async function saveCase() {
  const block = readCaseDialog();
  const problems = [];
  if (!block.court.name) problems.push("שם בית המשפט חסר");
  if (!block.docket.number) problems.push("מספר התיק חסר");
  if (!block.client.name) problems.push("שם הלקוח חסר");
  if (!state.draftLawyerId) problems.push("לא נבחר עורך דין חותם");
  if (problems.length) {
    const box = $("case-dialog-msg");
    box.textContent = problems.join(" · ");
    box.hidden = false;
    return;
  }
  const payload = { case: block, lawyer_id: state.draftLawyerId };
  const saved = state.editing
    ? await jsonPost("/app/cases/" + state.editing, payload, "PUT")
    : await jsonPost("/app/cases", payload);
  $("case-dialog").close();
  await loadCases();
  selectCase(saved.id);
}

// -------------------------------------------------------- lawyer dialog

function renderLawyers() {
  const list = $("lawyer-list");
  list.textContent = "";
  state.lawyers.forEach((lawyer) => {
    const edit = el("button", { type: "button", className: "ghost small", textContent: "ערוך" });
    edit.addEventListener("click", () => fillLawyerForm(lawyer));
    const remove = el("button", { type: "button", className: "ghost small danger",
                                  textContent: "מחק" });
    remove.addEventListener("click", async () => {
      await api("/app/lawyers/" + lawyer.id, { method: "DELETE" });
      await loadLawyers(); renderLawyers();
    });
    list.append(el("li", {}, [
      el("span", { className: "who", textContent: lawyer.name }),
      el("span", { className: "meta",
        textContent: [lawyer.gender === "f" ? "נקבה" : "זכר",
                      lawyer.license && "מ.ר. " + lawyer.license].filter(Boolean).join(" · ") }),
      edit, remove,
    ]));
  });
}

function fillLawyerForm(lawyer) {
  state.editingLawyer = lawyer ? lawyer.id : null;
  $("lawyer-form-title").textContent = lawyer ? "עריכת " + lawyer.name : "עורך דין חדש";
  ["name", "license", "phone", "fax", "email", "address"].forEach((key) => {
    $("l-" + key).value = (lawyer && lawyer[key]) || "";
  });
  optionChips("l-gender", state.options.gender.slice(0, 2),
    (lawyer && lawyer.gender) || "m",
    (value) => { state.draftLawyerGender = value; fillLawyerForm({ ...(lawyer || {}),
      ...readLawyerForm(), gender: value, id: state.editingLawyer }); });
  state.draftLawyerGender = (lawyer && lawyer.gender) || "m";
  $("lawyer-dialog-msg").hidden = true;
}

function readLawyerForm() {
  const out = {};
  ["name", "license", "phone", "fax", "email", "address"].forEach((key) => {
    out[key] = $("l-" + key).value.trim();
  });
  out.gender = state.draftLawyerGender || "m";
  return out;
}

async function saveLawyer() {
  const payload = readLawyerForm();
  if (!payload.name) {
    const box = $("lawyer-dialog-msg");
    box.textContent = "שם עורך הדין חסר"; box.hidden = false;
    return;
  }
  if (state.editingLawyer) {
    await jsonPost("/app/lawyers/" + state.editingLawyer, payload, "PUT");
  } else {
    await jsonPost("/app/lawyers", payload);
  }
  await loadLawyers();
  renderLawyers();
  fillLawyerForm(null);
}

function openLawyers() {
  renderLawyers();
  fillLawyerForm(null);
  $("lawyer-dialog").showModal();
}

// ----------------------------------------------------------------- boot

async function loadCases() {
  state.cases = await api("/app/cases");
  renderCases();
}

async function loadLawyers() {
  state.lawyers = await api("/app/lawyers");
}

async function boot() {
  const [forms, agreementForms, meta] = await Promise.all([
    api("/app/forms"), api("/app/agreement/forms"), api("/app/meta"),
  ]);
  state.options = forms.options;
  forms.types.forEach((entry) => { state.forms[entry.name] = entry; });
  state.agreementOptions = agreementForms.options;
  agreementForms.types.forEach((entry) => { state.agreementForms[entry.name] = entry; });
  await loadLawyers();
  await loadCases();

  renderTypeBar();
  renderForm();

  const google = meta.google;
  if (!google.libraries || !google.configured) {
    $("gdoc").dataset.blocked = "1";
    $("gdoc").disabled = true;
    $("gdoc-note").hidden = false;
    $("gdoc-note").innerHTML = google.libraries
      ? 'Google Docs לא מחובר. שים את קובץ ההרשאות ב-<code>' + google.credentials_path +
        '</code> והפעל מחדש. הוראות: <code>docs/app.md</code>'
      : 'Google Docs לא מחובר. התקן: <code>pip install google-auth-oauthlib ' +
        'google-api-python-client</code>';
  } else if (!google.connected) {
    $("gdoc-note").hidden = false;
    $("gdoc-note").textContent =
      "בלחיצה הראשונה ייפתח דפדפן לאישור. אחר כך זה נשמר.";
  }

  document.querySelectorAll("#family button").forEach((button) => {
    button.addEventListener("click", () => setFamily(button.dataset.family));
  });

  $("case-new").addEventListener("click", () => openCaseDialog(null));
  $("case-edit").addEventListener("click", () => openCaseDialog(state.caseId));
  $("case-search").addEventListener("input", renderCases);
  $("case-save").addEventListener("click", saveCase);
  $("case-delete").addEventListener("click", async () => {
    await api("/app/cases/" + state.editing, { method: "DELETE" });
    $("case-dialog").close();
    state.caseId = null;
    $("case-title").textContent = "לא נבחר תיק";
    $("case-edit").hidden = true;
    await loadCases();
    scheduleCompose();
  });

  $("import-toggle").addEventListener("click", () => {
    $("import-box").hidden = !$("import-box").hidden;
  });
  $("import-path-go").addEventListener("click",
    () => importCase({ path: $("import-path").value.trim() }));
  $("import-text-go").addEventListener("click",
    () => importCase({ text: $("import-text").value }));

  $("manage-lawyers").addEventListener("click", openLawyers);
  $("lawyer-save").addEventListener("click", saveLawyer);
  $("lawyer-reset").addEventListener("click", () => fillLawyerForm(null));

  document.querySelectorAll("#mode button").forEach((button) => {
    button.addEventListener("click", () => {
      if (state.family !== "filing") return;   // mode applies to filings only
      state.mode = button.dataset.mode;
      refreshView();
      scheduleCompose();
    });
  });

  $("source").addEventListener("input", scheduleCompose);
  $("word").addEventListener("click", downloadWord);
  $("pdf").addEventListener("click", downloadPdf);
  $("gdoc").addEventListener("click", createGoogleDoc);
  $("json").addEventListener("click", async () => {
    await navigator.clipboard.writeText(
      JSON.stringify(lastResult.spec || lastResult.data, null, 2));
    message("ok", "ה-JSON הועתק.");
  });
  $("copy-text").addEventListener("click", async () => {
    await navigator.clipboard.writeText(lastResult.text || "");
    message("ok", "הטקסט הועתק.");
  });

  if (state.cases.length) selectCase(state.cases[0].id);
  setFamily("filing");
  setButtons(false);
  compose();
}

boot();
