"use strict";

function atlasHops(measurement) {
  return measurement.hops.map(hop => {
    const result = median(hop.replies.map(reply => reply.rtt));
    return {
      number: hop.hop,
      location: [...new Set(hop.replies.map(reply => reply.from))].join(", ") || "No timed reply",
      country: "?",
      rtt: result,
      time: result === null ? "?" : String(Number(result.toFixed(3))),
      samples: hop.replies.map(reply => reply.from + " · " + reply.rtt + " ms")
    };
  });
}

const byId = (id) => document.getElementById(id);
const notes = byId("notes");
const error = byId("error");
const measuredButtons = [];

function parseNotes(input) {
  if (input.length > 16000) throw new Error("Use 16,000 characters or fewer.");
  const hops = [];
  for (const [index, raw] of input.split(/\r?\n/).entries()) {
    if (!raw.trim()) continue;
    const prefix = "Line " + (index + 1) + ": ";
    if (hops.length >= 128) throw new Error(prefix + "use at most 128 hops.");
    const fields = raw.trim().split(raw.includes("|") ? "|" : "\t").map(field => field.trim());
    if (fields.length !== 3) throw new Error(prefix + "supply location, country and RTT, separated by pipes or tabs.");
    const [location, countryCode, time] = fields;
    if (!location || location.length > 100) throw new Error(prefix + "enter a location note of 1 to 100 characters.");
    if (!/^(?:[a-z]{2}|\?)$/i.test(countryCode)) throw new Error(prefix + "use a two-letter country code or ?.");
    if (time !== "?" && !/^[<≤]?\d+(?:\.\d{1,3})?$/.test(time)) {
      throw new Error(prefix + "use a nonnegative RTT in milliseconds with up to three decimal places, or ?.");
    }
    const amount = time === "?" ? null : Number(time.replace(/^[<≤]/, ""));
    const rtt = /^[<≤]/.test(time) ? null : amount;
    if (amount !== null && amount > 60000) throw new Error(prefix + "RTT must be 60,000 ms or less.");
    hops.push({ location, country: countryCode.toUpperCase(), rtt, time });
  }
  if (!hops.length) throw new Error("Enter at least one hop before analyzing.");
  return hops;
}

function changesCountry(previous, current) {
  return previous && previous.country !== "?" && current.country !== "?" && previous.country !== current.country;
}

function describeRoute(hops, gapCount, changes) {
  const countries = new Set(hops.map(hop => hop.country).filter(country => country !== "?"));
  const canadaEnds = hops[0].country === "CA" && hops[hops.length - 1].country === "CA";
  const foreignCodes = [...countries].filter(country => country !== "CA");
  let description;
  if (!countries.size) {
    return "Every location is unlabelled. The country sequence is unknown.";
  } else if (canadaEnds && foreignCodes.length) {
    description = "The notes start and end in Canada. A " + foreignCodes.join(", ") + " label in between suggests a cross-border detour.";
  } else if (countries.size === 1) {
    description = "Every known country label is " + [...countries][0] + ".";
  } else {
    description = "The notes contain " + countries.size + " distinct country labels.";
  }
  if (gapCount) return description + " Missing labels leave part of the route unresolved. Changes are counted only between adjacent labelled hops.";
  if (!changes) return description + " Unseen hops and inaccurate labels can still affect the physical route.";
  return description + " Changes are inferred from adjacent labels. Physical locations require independent verification.";
}

const target = "193.0.14.129";

function explain(hops, destination) {
  const last = hops.at(-1);
  const silent = hops.find(hop => hop.time === "?");
  const later = silent && hops.find(hop => hop.number > silent.number && hop.time !== "?");
  let text;
  if (destination) {
    text = "K-root answered at hop " + last.number + ". The median round trip was " + last.time + " ms.";
  } else if (last.time === "?") {
    text = "Hop " + last.number + " has no recorded time. This trace alone cannot confirm whether the destination was reachable.";
  } else {
    text = "The last listed hop (" + last.number + ") replied in " + last.time + " ms (median). Check its address against your target before treating that as the destination time.";
  }
  if (later) text += " Hop " + silent.number + " gave no timed reply, but hop " + later.number + " answered. A silent hop alone does not show a broken connection.";
  return text;
}

let kept, currentReading;
function item(tag,text) {
  const node=document.createElement(tag);
  node.textContent=text;
  return node;
}
function compare() {
  const box=byId("comparison");
  byId("forget").hidden=!kept;
  byId("pin").textContent=kept ? "Replace first reading" : "Keep this reading";
  box.replaceChildren();
  if (!kept) return;
  box.append(item("p","First reading · "+kept.title));
  if (kept===currentReading) {
    box.append(item("p","Ready. Choose another recording or read a new trace to compare."));
    return;
  }
  const result=compareTraces(kept.hops,currentReading.hops);
  const first=result.rows.find(r=>r.changed);
  const common=result.rows.filter(r=>r.changed!==null).length;
  const describe=h=>h ? h.location+" · "+(h.time==="?"?"no time":h.time+" ms") : "Unlisted";
  const a=kept.hops.at(-1), b=currentReading.hops.at(-1);
  box.append(item("p","Last listed replies · "+describe(a)+" → "+describe(b)));
  const delta=result.delta;
  const timing=delta==null ? "Compare exact times only when the final label agrees in both readings." :
    delta===0 ? "The last medians match." : "The median at the final hop in the second reading is "+Number(Math.abs(delta).toFixed(3))+" ms "+(delta>0?"higher.":"lower.");
  box.append(item("p",timing+" Check that the targets and starting points match. Even the same address can answer from different sites."));
  box.append(item("p",common+" hop positions have labels and timed replies in both readings. "+
    (first ? "The first different label is at hop "+first.n+"." : "No differing labels at comparable positions.")+
    " A new name, an extra hop or a different responding interface can change the comparison."));
  const details=document.createElement("details");
  details.append(item("summary","Compare each numbered hop"));
  for (const row of result.rows) {
    const line=item("p","");
    line.append(item("strong","Hop "+row.n+" · "+(row.changed===null?"Incomplete":row.changed?"Different labels":"Matching labels")),
      item("span","First · "+describe(row.left)),item("span","Now · "+describe(row.right)));
    details.append(line);
  }
  box.append(details);
}
byId("pin").onclick=()=>{kept=currentReading;compare();};
byId("forget").onclick=()=>{kept=null;compare();byId("pin").focus();};
const distanceForm=byId("distance-form");
function estimate() {
  const output=byId("distance-result");
  if (!distanceForm.checkValidity()) {
    output.textContent="Enter a valid distance and time.";
    return;
  }
  const {minimum,reach,fits}=fibreEstimate(distanceForm.elements.km.valueAsNumber,distanceForm.elements.ms.valueAsNumber);
  const fmt=n=>n.toLocaleString('en-CA',{maximumSignificantDigits:7});
  output.replaceChildren(item("strong",fits ? "The distance fits this simple timing limit." : "Too far for this fibre round trip."),
    item("p","The assumed distance needs at least "+fmt(minimum)+" ms. The entered time allows at most about "+fmt(reach)+" km one way in this model."));
}
distanceForm.oninput=estimate;
distanceForm.onsubmit=e=>e.preventDefault();
distanceForm.onreset=()=>requestAnimationFrame(estimate);
byId("use-last").onclick=()=>{
  distanceForm.elements.ms.value=currentReading.hops.at(-1).rtt;
  estimate();
  distanceForm.elements.km.focus();
};
estimate();

function render(title, source, hops, destination = false, annotated = false) {
  currentReading={title,hops};
  byId("timing-clue").textContent=timingClue(hops);
  byId("use-last").disabled=!Number.isFinite(hops.at(-1).rtt);
  compare();
  const gapCount = hops.filter(hop => hop.country === "?").length;
  const changes = hops.filter((hop, i) => changesCountry(hops[i - 1], hop)).length;
  const sequence = hops.filter((hop, i) => !i || hop.country !== hops[i - 1].country).map(hop => hop.country);
  const largest = Math.max(...hops.map(hop => hop.rtt ?? 0));
  const last = hops[hops.length - 1];
  byId("source-label").textContent = source;
  byId("route-title").textContent = title;
  byId("country-reading").textContent = describeRoute(hops, gapCount, changes);
  byId("reading").textContent = annotated ? byId("country-reading").textContent : explain(hops, destination);
  byId("personal-comparison").hidden = true;
  byId("target-note").hidden = !destination;
  byId("hop-table").classList.toggle("unlabelled", gapCount === hops.length);
  byId("listed").textContent = hops.length;
  byId("silent").textContent = hops.filter(h => h.time === "?").length;
  byId("last-label").textContent = destination ? "K-root round trip" : "Last listed hop";
  byId("path").hidden = !annotated;
  byId("path").textContent = "Country sequence · " + sequence.join(" → ");
  const adjacentKnown = hops.some((hop,i)=>i>0 && hop.country!=='?' && hops[i-1].country!=='?');
  byId("changes").textContent = adjacentKnown ? changes : 'Unknown';
  byId("gaps").textContent = gapCount;
  byId("final-rtt").textContent = last.time === "?" ? "Unknown" : last.time + " ms";
  const rows = document.createDocumentFragment();
  for (const [i, hop] of hops.entries()) {
    const row = document.createElement("tr");
    if (changesCountry(hops[i - 1], hop)) row.className = "crossing";
    const index = document.createElement("th");
    index.scope = "row";
    index.textContent = String(hop.number ?? i + 1).padStart(2, "0");
    row.append(index);
    for (const value of [hop.location, hop.country, hop.time === "?" ? "—" : hop.time]) {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    }
    if (hop.samples) {
      const details = document.createElement("details");
      const summary = document.createElement("summary");
      const count = hop.samples.length;
      summary.textContent = count + (count === 1 ? " timed reply" : " timed replies");
      const values = document.createElement("p");
      const parts = [...hop.samples];
      if (hop.timeouts) parts.push(hop.timeouts + (hop.timeouts === 1 ? " timeout" : " timeouts"));
      values.textContent = parts.join(" / ") || "No timed replies were recorded at this hop.";
      details.append(summary, values);
      row.cells[1].append(details);
    }
    const timing = row.lastElementChild;
    timing.className = "timing";
    if (hop.rtt === null) {
      timing.setAttribute("aria-label", hop.time === "?" ? "Unknown round-trip time" : "Round-trip time in ms: " + hop.time);
    } else {
      const bar = document.createElement("span");
      bar.className = "bar";
      bar.setAttribute("aria-hidden", "true");
      bar.style.width = (largest ? hop.rtt / largest * 100 : 0) + "%";
      timing.append(bar);
    }
    rows.append(row);
  }
  byId("hops").replaceChildren(rows);
}

function focusReading() {
  const title = byId("route-title");
  title.focus({preventScroll:true});
  title.closest(".summary-card").scrollIntoView({block:"nearest"});
}

function selectMeasurement(index) {
  const measurement=measuredRoutes[index];
  const hops=atlasHops(measurement);
  measuredButtons.forEach((button,i)=>button.setAttribute('aria-pressed',String(i===index)));
  error.textContent='';
  notes.removeAttribute('aria-invalid');
  notes.value=hops.map(hop=>[hop.location,hop.country,hop.time].join(' | ')).join('\n');
  render(measurement.city+' → K-root','Recorded example · RIPE Atlas probe '+measurement.probe,hops,measurement.destination===target && hops.at(-1).location===target);
  byId('path').hidden=false;
  byId('path').textContent=new Date(measurement.timestamp*1000).toISOString().slice(0,19).replace('T',' ')+' UTC · Destination '+measurement.destination;
  const source=byId('source');source.href=measurement.source;source.hidden=false;
  byId('changes').textContent='Unknown';
  byId('notice').textContent='Loaded the recorded '+measurement.city+' measurement.';
}
const cityTimes = measuredRoutes.map(m => {
  const end = m.hops.at(-1);
  return median(end.replies.filter(r => r.from === m.destination).map(r => r.rtt));
});
const maxCityTime = Math.max(...cityTimes);
for (const [i,measurement] of measuredRoutes.entries()) {
  const button=document.createElement('button');
  button.type='button';button.textContent=measurement.city;
  const sub=document.createElement('small');sub.textContent=cityTimes[i]===null ? 'No destination time' : Number(cityTimes[i].toFixed(3))+' ms';
  const bar=document.createElement('span');
  bar.className='city-time';
  bar.setAttribute('aria-hidden','true');
  bar.style.width=(maxCityTime ? cityTimes[i]/maxCityTime*100 : 0)+'%';
  button.append(sub,bar);
  button.addEventListener("click", () => {
    selectMeasurement(i);
    const url = new URL(window.location.href);
    url.searchParams.set("probe", String(measurement.probe));
    url.hash = "";
    history.replaceState(null, "", url);
    if (matchMedia("(max-width:720px)").matches) focusReading();
  });
  byId('samples').append(button);measuredButtons.push(button);
}

byId("note-form").addEventListener("submit", event => {
  event.preventDefault();
  let hops;
  try {
    hops = parseNotes(notes.value);
  } catch (reason) {
    notes.setAttribute("aria-invalid", "true");
    error.textContent = reason.message;
    notes.focus();
    return;
  }
  error.textContent = "";
  notes.removeAttribute("aria-invalid");
  clearRecordedSelection();
  render("Your annotated route", "Local notes", hops, false, true);
  byId("notice").textContent = "Analyzed " + hops.length + (hops.length === 1 ? " hop." : " hops.");
  focusReading();
});

function clearRecordedSelection() {
  byId("source").hidden = true;
  for (const button of measuredButtons) button.setAttribute("aria-pressed", "false");
  const url = new URL(window.location.href);
  if (url.searchParams.has("probe")) {
    url.searchParams.delete("probe");
    history.replaceState(null, "", url);
  }
}

const terminal = byId("terminal-text");
terminal.addEventListener("input", event => {
  terminal.removeAttribute("aria-invalid");
  byId("terminal-error").textContent = "";
  // Only an explicit paste of a complete, readable trace can skip submit.
  if (event.inputType !== "insertFromPaste" || !terminal.value.trim()) return;
  let hops;
  try { hops = parseTerminalTrace(terminal.value); }
  catch { return; } // Keep partial text editable.
  showTrace(hops, false);
});

byId("terminal-form").addEventListener("submit", event => {
  event.preventDefault();
  const input = byId("terminal-text");
  let hops;
  try {
    hops = parseTerminalTrace(input.value);
  } catch (reason) {
    input.setAttribute("aria-invalid", "true");
    byId("terminal-error").textContent = reason.message;
    input.focus();
    return;
  }
  input.removeAttribute("aria-invalid");
  byId("terminal-error").textContent = "";
  showTrace(hops, false);
});

function showTrace(hops, example) {
  clearRecordedSelection();
  const last = hops.at(-1);
  const destination = last.time !== "?" && last.location === target;
  render(example ? "Worked example" : "Your terminal traceroute",
    example ? "Illustrative Windows output · invented timings" : "Local terminal output", hops, destination);
  if (example) byId("reading").textContent = "In this illustration, hop 2 timed out. Hop 3 still replied in 11, 12 and 15 ms. Its median is 12 ms. Your paste box is unchanged.";
  else if (destination && last.rtt !== null) {
    const comparisons = measuredRoutes.map((route, i) => [route.city, cityTimes[i]])
      .filter(([, time]) => time !== null);
    comparisons.push(["Your trace", last.rtt]);
    comparisons.sort((a,b) => a[1] - b[1]);
    const max = comparisons.at(-1)[1];
    byId("comparison-times").replaceChildren(...comparisons.map(([name,time]) => {
      const row = document.createElement("li");
      const label = document.createElement("span");
      label.textContent = name;
      const bar = document.createElement("i");
      bar.setAttribute("aria-hidden", "true");
      bar.style.width = (max ? time / max * 100 : 0) + "%";
      if (name === "Your trace") row.className = "own-time";
      row.append(label, bar, Number(time.toFixed(3)) + " ms");
      return row;
    }));
    byId("personal-comparison").hidden = false;
    const times = cityTimes.filter(t => t !== null);
    if (times.length) byId("reading").textContent += " For context, the recorded city examples ranged from " +
      Number(Math.min(...times).toFixed(3)) + " to " + Number(Math.max(...times).toFixed(3)) +
      " ms. The date, network, test method and answering site can all differ.";
  }
  const canAnnotate = hops.at(-1).number <= 128 && hops.every(hop =>
    hop.location.length <= 100 && !/[|\t]/.test(hop.location) &&
    (hop.time === "?" || Number(hop.time.replace(/^[<≤]/, "")) <= 60000)
  );
  notes.value = "";
  if (canAnnotate) {
    const rows = Array.from({length: hops.at(-1).number}, () => "Unlisted hop | ? | ?");
    for (const hop of hops) rows[hop.number - 1] = [hop.location, "?", hop.time].join(" | ");
    const text = rows.join("\n");
    if (text.length <= notes.maxLength) notes.value = text;
  }
  error.textContent = "";
  notes.removeAttribute("aria-invalid");
  byId("notice").textContent = example ? "Showing illustrative timings." : "Read " + hops.length + " hops from the pasted trace.";
  focusReading();
}

byId("try-trace").onclick = () => showTrace(parseTerminalTrace(byId("example-trace").textContent), true);
for (const command of document.querySelectorAll(".command")) {
  if (!navigator.clipboard?.writeText) continue;
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = "Copy command";
  button.setAttribute("aria-label", "Copy command for " + command.querySelector("strong").textContent);
  button.onclick = async () => {
    const code = command.querySelector("code");
    try {
      await navigator.clipboard.writeText(code.textContent);
      button.textContent = "Copied";
      byId("notice").textContent = "Command copied.";
    } catch {
      const range = document.createRange();
      range.selectNodeContents(code);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      button.textContent = "Copy selected text manually";
    }
  };
  command.append(button);
}

// Old command links also work when opened directly or selected again.
function revealCommand() {
  byId("commands").open = true;
}
if (location.hash === "#terminal") revealCommand();
for (const link of document.querySelectorAll('a[href="#terminal"]')) {
  link.addEventListener("click", revealCommand);
}
window.addEventListener("hashchange", () => {
  if (location.hash === "#terminal") revealCommand();
});
const requestedProbe = new URLSearchParams(window.location.search).get("probe");
const initialRoute = measuredRoutes.findIndex(route => String(route.probe) === requestedProbe);
if (initialRoute >= 0) byId("notebook").classList.add("record-first");
selectMeasurement(initialRoute < 0 ? 0 : initialRoute);
