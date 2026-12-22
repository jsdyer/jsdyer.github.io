"use strict";

const byId = id => document.getElementById(id);
const choose = byId("services");
const ram = byId("ram");
const preview = byId("preview");
const feedback = byId("feedback");
const rackUnits = Array.from(document.querySelectorAll(".rack-unit"));
const systemReserve = 1024;
let recipe = "";

function element(tag, text, className) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (className) node.className = className;
  return node;
}

function addChoice(service, group) {
  const label = document.createElement("label");
  const input = document.createElement("input");
  input.type = "checkbox";
  input.id = service.id;
  input.checked = Boolean(service.initial);
  input.setAttribute("aria-labelledby", service.id + "-title");
  const body = document.createElement("span");
  const title = element("strong", service.title);
  title.id = service.id + "-title";
  body.append(title, element("small", service.purpose));
  label.append(input, body, element("span", service.memory + " MiB", "size"));
  group.append(label);
}

function addSettings(service) {
  const line = element("div", "", "service-settings");
  line.id = service.id + "-settings";
  const heading = element("strong", service.title);
  const portLabel = element("label", "Host port");
  const port = document.createElement("input");
  port.type = "number";
  port.id = service.id + "-port";
  port.min = "1";
  port.max = "65535";
  port.step = "1";
  port.value = service.port;
  port.setAttribute("aria-label", service.title + " host port");
  portLabel.append(port);
  const storageLabel = element("label", "Store data in");
  const storage = document.createElement("select");
  storage.id = service.id + "-storage";
  storage.setAttribute("aria-label", service.title + " storage");
  storage.add(new Option("Docker volumes", "volume"));
  storage.add(new Option("Project folders", "folder"));
  storageLabel.append(storage);
  const helper = element("div", "", "port-help");
  helper.id = service.id + "-port-help";
  helper.setAttribute("aria-live", "polite");
  port.setAttribute("aria-describedby", helper.id);
  line.append(heading, portLabel, storageLabel, helper);
  byId("settings").append(line);
}

function memoryLabel(mib) {
  return mib >= 1024 && mib % 1024 === 0 ? (mib / 1024) + " GiB" : mib + " MiB";
}

const portEdits = new Map();
function showPortOptions(choices) {
  const suggestions = portSuggestions(choices);
  for (const {id, port} of choices) {
    const field = byId(id + "-port");
    const helper = byId(id + "-port-help");
    const clash = suggestions.get(id);
    const edit = portEdits.get(id);
    helper.replaceChildren();
    helper.hidden = !clash && !edit;
    field.setAttribute("aria-invalid", String(Boolean(clash) || !field.value || !field.validity.valid));
    if (helper.hidden) continue;
    const candidate = clash?.candidate ?? port;
    const message = clash
      ? byId(clash.other + "-title").textContent + " also uses " + port + ". Suggested address"
      : "Updated address";
    const action = element("button", clash ? "Use " + candidate : "Undo");
    action.type = "button";
    action.setAttribute("aria-label", action.textContent + " for " + byId(id + "-title").textContent);
    action.addEventListener("click", () => {
      if (clash) {
        portEdits.set(id, {previous: port});
        field.value = candidate;
      } else {
        field.value = edit.previous;
        portEdits.delete(id);
      }
      render();
      field.focus();
    });
    helper.append(element("span", message), element("code", "http://127.0.0.1:" + candidate),
      element("small", "Unused by other services in this plan. Check the host before starting."), action);
  }
}

function render() {
  const active = services.filter(service => {
    const checked = byId(service.id).checked;
    byId(service.id + "-settings").hidden = !checked;
    return checked;
  });
  for (const unit of rackUnits) {
    unit.classList.toggle("active", active.some(service => service.group === unit.dataset.group));
  }
  const capacity = Number(ram.value) * 1024;
  const used = active.reduce((sum, service) => sum + service.memory, 0);
  const bars = byId("breakdown");
  bars.replaceChildren();
  for (const service of [...active].sort((a,b) => b.memory - a.memory)) {
    const row = element("div", "", "memory-row");
    const track = element("span", "", "track");
    const fill = element("span");
    fill.style.width = (100 * service.memory / used) + "%";
    track.append(fill);
    row.append(element("span", service.title), track, element("strong", memoryLabel(service.memory)));
    bars.append(row);
  }
  drawBurst(active,capacity,used);
  const balance = capacity - used - systemReserve;
  const unit = 100 / capacity;
  byId("system-bar").style.width = (systemReserve * unit) + "%";
  byId("apps-bar").style.width = (Math.min(capacity - systemReserve, used) * unit) + "%";
  byId("apps-memory").textContent = memoryLabel(used);
  byId("balance-label").textContent = balance < 0 ? "Over budget" : "Available";
  byId("balance").textContent = memoryLabel(Math.abs(balance));
  byId("shortage").hidden = balance >= 0;
  const count = active.length + (active.length === 1 ? " service" : " services");
  byId("count").textContent = count;
  byId("summary").textContent = count + " selected. " + memoryLabel(Math.abs(balance)) +
    (balance < 0 ? " over budget." : " available.");
  byId("settings-empty").hidden = active.length > 0;
  const plan = { version: 1, ram: Number(ram.value), services: active.map(({ id }) => ({
    id, port: byId(id + "-port").valueAsNumber, storage: byId(id + "-storage").value,
  })) };
  showPortOptions(plan.services);
  let error = "";
  recipe = "";
  if (active.length) {
    try { recipe = exportRecipe(plan); }
    catch (problem) { error = problem.message; }
  }
  byId("config-error").hidden = !error;
  byId("config-error").textContent = error;
  const warning = byId("export-warning");
  warning.hidden = !error && !(recipe && balance < 0);
  warning.textContent = error || (warning.hidden ? "" : "This file exceeds your RAM estimate by " + memoryLabel(-balance) + ". Review the memory budget before starting it.");
  preview.textContent = recipe || (error ? "# Resolve the port or storage setting above." : "# Select a service to generate your recipe.");
  byId("share-row").hidden = !recipe;
  if (recipe) byId("share").href = location.pathname + "#plan=" + encodeURIComponent(JSON.stringify(plan));
  else byId("share").removeAttribute("href");
  byId("download").disabled = !recipe;
  byId("copy").disabled = !recipe;
  byId("instructions").hidden = !recipe;
  byId("empty-instructions").hidden = active.length > 0;
  const startup = byId("startup");
  startup.replaceChildren();
  for (const choice of recipe ? plan.services : []) {
    const service = services.find((s) => s.id === choice.id);
    const address = "http://127.0.0.1:" + choice.port;
    const line = document.createElement("li");
    line.append(element("strong", service.title), " · ", element("code", address),
      element("span", service.setup, "setup"));
    if (service.command) line.append(element("code", service.command, "command"));
    const locations = Object.keys(service.volumes).map((v) =>
      choice.storage === "folder" ? "./data/" + service.id + "/" + v : v);
    line.append(element("span", (choice.storage === "folder" ? "Folders: " : "Volume keys: ") +
      locations.join(", "), "setup"));
    if (service.media) line.append(element("span", "Read-only media folder · " + service.media.split(":")[0], "setup"));
    if (service.guide) {
      const guide = element("a", "Installation guide");
      guide.href = service.guide;
      line.append(guide);
    }
    startup.append(line);
  }
  feedback.textContent = "";
}

for (const group of ["Library", "Operations", "Personal"]) {
  const section = document.createElement("section");
  section.append(element("h3", group));
  choose.append(section);
  for (const service of services.filter(service => service.group === group)) {
    addChoice(service, section);
    addSettings(service);
  }
}
function restorePlan(plan) {
  portEdits.clear();
  for (const service of services) {
    const choice = plan.services.find((s) => s.id === service.id);
    byId(service.id).checked = Boolean(choice);
    byId(service.id + "-port").value = choice?.port ?? service.port;
    byId(service.id + "-storage").value = choice?.storage ?? "volume";
  }
  ram.value = plan.ram;
  render();
  byId("example-note").textContent = "";
}

byId("settings").addEventListener("input", event => {
  if (event.target.id.endsWith("-port")) portEdits.delete(event.target.id.slice(0, -5));
  render();
});
byId("open-recipe").addEventListener("click", () => byId("recipe-file").click());
byId("recipe-file").addEventListener("change", async (event) => {
  const file = event.target.files[0];
  if (!file) return;
  byId("import-note").textContent = "";
  byId("import-error").textContent = "";
  try {
    const { plan, legacy, differs } = readRecipe(await file.text(), Number(ram.value));
    restorePlan(plan);
    byId("import-note").textContent = differs ?
      "This file differs from what the planner generates. Only saved settings were restored. Keep your original file and compare it before replacing any manual edits." : legacy ? "Opened an earlier recipe. It uses the current host RAM setting." :
      "Opened the saved Rack Recipes settings.";
  } catch (error) {
    byId("import-error").textContent = error.message + " Your current plan is unchanged.";
  } finally {
    event.target.value = "";
  }
});
choose.addEventListener("change", () => {
  byId("example-note").textContent = "";
  render();
});
ram.addEventListener("change", render);
byId("download").addEventListener("click", () => {
  if (!recipe) return;
  const url = URL.createObjectURL(new Blob([recipe], { type: "application/yaml" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = "compose.yaml";
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  feedback.textContent = "Downloaded compose.yaml.";
});
byId("copy").addEventListener("click", async () => {
  if (!recipe) return;
  try {
    await navigator.clipboard.writeText(recipe);
    feedback.textContent = "Copied the Compose file.";
  } catch {
    const range = document.createRange();
    range.selectNodeContents(preview);
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    preview.parentElement.focus();
    feedback.textContent = "YAML selected. Use your browser’s Copy command.";
  }
});

function selectExample(example) {
  for (const service of services) byId(service.id).checked = example.ids.includes(service.id);
  render();
  byId("example-note").textContent = example.name + " · " +
    services.filter(s => example.ids.includes(s.id)).map(s => s.title).join(", ");
  const link = element("a", "Link to this starter with default settings");
  link.href = "?setup=" + example.id;
  byId("example-note").append(document.createElement("br"), link);
}
for (const example of examples) {
  const button = element("button", example.name);
  button.type = "button";
  button.addEventListener("click", () => selectExample(example));
  byId("examples").append(button);
}
const requested = new URLSearchParams(location.search).get("setup");
const example = examples.find(item => item.id === requested);
function openSharedPlan() {
  try {
    const plan = JSON.parse(decodeURIComponent(location.hash.slice(6)));
    materialize(plan);
    restorePlan(plan);
    byId("import-error").textContent = "";
    byId("example-note").textContent = "Opened a shared plan. Check the memory budget and host ports before using it.";
  } catch {
    byId("example-note").textContent = "Could not open this shared plan. Check the full link. The current settings are unchanged.";
  }
}
window.addEventListener("hashchange", () => {
  if (location.hash.startsWith("#plan=")) openSharedPlan();
});
if (location.hash.startsWith("#plan=")) {
  render();
  openSharedPlan();
} else if (example) selectExample(example);
else {
  render();
  if (requested) byId("example-note").textContent = "Unknown setup. Choose an example above.";
}
byId("bench").hidden = false;

// A local what-if calculation. This never rewrites the selected recipe or its ports.
function drawBurst(active,capacity,used){
  const select=byId("burst-service"), factor=byId("burst-pct");
  const list=active.map(s=>s.id).join(",");
  if(select.dataset.list!==list){
    const previous=select.value;
    select.replaceChildren(new Option("All selected services",""));
    active.forEach(s=>select.add(new Option(s.title,s.id)));
    if(active.some(s=>s.id===previous))select.value=previous;
    select.dataset.list=list;
  }
  const sample=active.find(s=>s.id===select.value);
  const base=sample?sample.memory:used;
  const extra=Math.ceil(base*Number(factor.value)/100);
  const required=systemReserve+used+extra;
  const free=capacity-required;
  const available=Array.from(ram.options,o=>Number(o.value)*1024);
  const fit=available.find(size=>size>=required);
  const pixels=byId("burst-meter");
  pixels.replaceChildren();
  for(let i=0;i<24;i++){
    const part=(i+.5)*capacity/24;
    const kind=part<systemReserve?"reserved":part<systemReserve+used?"normal":part<required?"spike":"";
    pixels.append(element("i","",kind));
  }
  byId("burst-pct-label").textContent="+"+factor.value+"%";
  byId("burst-answer").textContent=!active.length?"Select a service to try a spike.":
    (sample?sample.title:"Combined")+" · "+memoryLabel(extra)+" extra · "+memoryLabel(Math.abs(free))+(free<0?" over":" free");
  byId("burst-answer").classList.toggle("too-big",free<0);
  byId("burst-size").textContent=active.length?
    "Including the host, "+memoryLabel(required)+" needed. "+(fit?"Smallest listed host that fits this estimate · "+memoryLabel(fit)+".":"Larger than every listed host."):"";
  const edge=byId("burst-edge");
  edge.disabled=!base || capacity<systemReserve+used;
  const room=base?Math.floor((capacity-used-systemReserve)*100/base):0;
  edge.textContent=room>Number(factor.max)?"Try maximum spike":"Go to limit";
  edge.onclick=()=>{factor.value=Math.min(room,Number(factor.max));drawBurst(active,capacity,used);};
  byId("burst-normal").onclick=()=>{factor.value=0;drawBurst(active,capacity,used);};
  select.onchange=factor.oninput=()=>drawBurst(active,capacity,used);
}
