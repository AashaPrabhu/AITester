// Ticket and model text is only ever set with textContent, never as HTML.
const $ = (id) => document.getElementById(id);
const FIELDS = ["JIRA_BASE_URL", "JIRA_EMAIL", "JIRA_API_TOKEN", "GROQ_API_KEY", "GROQ_MODEL"];
const SECRETS = ["JIRA_API_TOKEN", "GROQ_API_KEY"];

async function api(path, body) {
  const options = body && {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
  let res;
  try {
    res = await fetch(path, options);
  } catch {
    throw new Error("The server is not running. Start it with: python run.py");
  }
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Request failed");
  return data;
}

function say(element, text, kind = "") {
  element.textContent = text;
  element.className = kind;
}

function show(view) {
  for (const name of ["plan", "settings"]) {
    $(`view-${name}`).hidden = name !== view;
    $(`tab-${name}`).setAttribute("aria-selected", String(name === view));
  }
}

function fill(settings) {
  for (const name of FIELDS) {
    if (SECRETS.includes(name)) {
      $(name).value = "";
      $(name).placeholder = settings[name] ? "Saved. Leave blank to keep it" : "Not set";
    } else {
      $(name).value = settings[name];
    }
  }
}

const form = () => Object.fromEntries(FIELDS.map((name) => [name, $(name).value]));

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function list(parent, title, items) {
  parent.append(el("h3", title));
  const ul = el("ul");
  for (const item of items.length ? items : ["None stated"]) ul.append(el("li", item));
  parent.append(ul);
}

function table(parent, title, headers, rows) {
  parent.append(el("h3", title));
  if (!rows.length) return parent.append(el("p", "None"));
  const t = el("table");
  const head = t.createTHead().insertRow();
  for (const h of headers) head.append(el("th", h));
  const body = t.createTBody();
  for (const row of rows) {
    const tr = body.insertRow();
    for (const cell of row) tr.append(el("td", cell));
  }
  const wrap = el("div", undefined, "scroll");
  wrap.append(t);
  parent.append(wrap);
}

function download(name, text) {
  const link = el("a");
  link.href = URL.createObjectURL(new Blob([text], { type: "text/markdown" }));
  link.download = name;
  link.click();
  URL.revokeObjectURL(link.href);
}

function renderPlan(prompt, data) {
  const out = $("result");
  const p = data.plan;
  out.replaceChildren();
  out.append(el("p", prompt, "asked"));
  out.append(el("h2", `${data.key}: ${p.title}`));
  out.append(el("p", "DRAFT, pending human review.", "note"));
  for (const warning of data.warnings) out.append(el("p", warning, "note"));

  const row = el("div", undefined, "row");
  const save = el("button", "Download Markdown");
  save.onclick = () => download(`${data.key}_Test_Plan.md`, data.markdown);
  row.append(save, el("span", `Also saved to ${data.file}`));
  out.append(row);

  out.append(el("h3", "Objective"), el("p", p.objective));
  list(out, "In scope", p.in_scope);
  list(out, "Out of scope", p.out_of_scope);
  table(out, "Acceptance criteria", ["ID", "Criterion"], p.acceptance_criteria.map((a) => [a.id, a.text]));
  table(out, "Gaps and questions for the author", ["ID", "Area", "Severity", "Finding", "Question"],
    p.gaps.map((g) => [g.id, g.area, g.severity, g.finding, g.question]));
  table(out, "Test scenarios", ["ID", "Priority", "Type", "Scenario", "Maps to"],
    p.scenarios.map((s) => [s.id, s.priority, s.type, s.scenario, s.maps_to.join(", ")]));
  list(out, "Test data", p.test_data);
  list(out, "Environment", p.environments);
  table(out, "Risks", ["Risk", "Mitigation"], p.risks.map((r) => [r.risk, r.mitigation]));
  list(out, "Assumptions", p.assumptions);
  list(out, "Entry criteria", p.entry_criteria);
  list(out, "Exit criteria", p.exit_criteria);
}

$("tab-plan").onclick = () => show("plan");
$("tab-settings").onclick = () => show("settings");

$("ask").onsubmit = async (event) => {
  event.preventDefault();
  const prompt = $("prompt").value.trim();
  $("send").disabled = true;
  $("result").replaceChildren();
  say($("status"), "Reading Jira and writing the plan. This can take a minute or two...");
  try {
    renderPlan(prompt, await api("/api/generate", { prompt }));
    say($("status"), "Done", "ok");
  } catch (err) {
    say($("status"), err.message, "bad");
  } finally {
    $("send").disabled = false;
  }
};

$("settings").onsubmit = async (event) => {
  event.preventDefault();
  try {
    fill(await api("/api/settings", form()));
    say($("saved"), "Saved", "ok");
  } catch (err) {
    say($("saved"), err.message, "bad");
  }
};

for (const button of document.querySelectorAll("[data-test]")) {
  button.onclick = async () => {
    const target = $(`result-${button.dataset.test}`);
    button.disabled = true;
    say(target, "Testing...");
    try {
      say(target, (await api(`/api/test/${button.dataset.test}`, form())).message, "ok");
    } catch (err) {
      say(target, err.message, "bad");
    } finally {
      button.disabled = false;
    }
  };
}

api("/api/settings")
  .then((settings) => {
    fill(settings);
    if (!settings.JIRA_API_TOKEN || !settings.GROQ_API_KEY) {
      show("settings");
      say($("saved"), "Add your Jira and Groq details to start.");
    }
  })
  .catch((err) => say($("status"), err.message, "bad"));
