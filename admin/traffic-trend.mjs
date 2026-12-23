const number = new Intl.NumberFormat("en-CA");
const viewsText = count => count === null ? "No coverage" :
  number.format(count) + (count === 1 ? " view" : " views");

// The trend combines site and tool loads. Ignore missing coverage, and never
// include a partially covered first bin in a run of complete quiet intervals.
export function trendSummary(rows, slotMinutes) {
  let peak = -1, quietMinutes = 0;
  for (const [i, row] of rows.entries()) {
    if (row.views > 0 && (peak < 0 || row.views >= rows[peak].views)) peak = i;
    if (slotMinutes) quietMinutes = row.views === 0 && !row.label.endsWith("(partial)")
      ? quietMinutes + slotMinutes : 0;
  }
  return {peak, quietMinutes};
}

function node(tag, text = "", className = "") {
  const element = document.createElement(tag);
  element.className = className;
  element.textContent = text;
  return element;
}

export function renderTrafficTrend(target, rows, {rolling, minutes, through, tool, onSelect}) {
  if (rows.length < 2 || !rows.some(r => r.views !== null)) return;
  const {peak, quietMinutes} = trendSummary(rows, rolling ? minutes : 0);
  const max = peak < 0 ? 1 : rows[peak].views;
  const frequency = minutes===1 ? "By minute" : rolling ? minutes === 60 ? "Hourly" : "Every " + minutes + " min" : "Daily";
  const figure = node("figure", "", "traffic-trend");
  const caption = node("figcaption");
  caption.append(node("strong", tool || "Site and tool views"), node("span", frequency + " · UTC"));
  const plot = node("div", "", "trend-plot");
  plot.style.setProperty("--interval", 100 / rows.length + "%");
  plot.style.setProperty("--missing", 100 * rows.findIndex(row => row.views !== null) / rows.length + "%");
  if (rows.length > 90) plot.classList.add("dense");
  const bars = rows.map(({views}) => {
    const bar = node("span");
    bar.setAttribute("aria-hidden", "true");
    if (views) bar.style.setProperty("--height", 100 * views / max + "%");
    plot.append(bar);
    return bar;
  });
  const slider = node("input");
  Object.assign(slider, {type:"range", min:"0", max:String(rows.length - 1), step:"1"});
  slider.setAttribute("aria-label", tool ? "Explore "+tool+" by minute" : "Explore site and tool views by interval");
  plot.append(slider);
  const readout = node("div", "", "trend-readout");
  const selected = node("span");
  const stamp = i => rows[i].label + (!rolling && i === rows.length - 1 ? " (so far)" : "");
  let active;
  function select(i) {
    active?.classList.remove("selected");
    onSelect?.(i);
    active = bars[i];
    active.classList.add("selected");
    slider.value = String(i);
    const count = viewsText(rows[i].views);
    slider.setAttribute("aria-valuetext", stamp(i) + " UTC, " + count);
    selected.replaceChildren(node("b", count), node("span", stamp(i)));
  }
  slider.addEventListener("input", () => select(slider.valueAsNumber));
  readout.append(selected);
  const controls = node("div", "", "trend-buttons");
  if (rows.length > 30) {
    // Individual bars can be narrower than a finger on a long series.
    selected.setAttribute("aria-live", "polite");
    for (const offset of [-1, 1]) {
      const step = node("button", offset < 0 ? "←" : "→", "trend-step");
      step.setAttribute("aria-label", offset < 0 ? "Previous traffic interval" : "Next traffic interval");
      step.type = "button";
      step.addEventListener("click", () => select(Math.max(0, Math.min(rows.length - 1, slider.valueAsNumber + offset))));
      controls.append(step);
    }
  }
  if (peak >= 0) {
    const jump = node("button", "Peak · " + viewsText(max));
    jump.type = "button";
    jump.setAttribute("aria-label", "Peak · " + viewsText(max) + " · Show " + stamp(peak) + " UTC");
    jump.addEventListener("click", () => { select(peak); slider.focus(); });
    controls.append(jump);
  }
  if (controls.childElementCount) readout.append(controls);
  const axis = node("div", "", "trend-axis");
  const sameDay = through.slice(0, 10) === rows[0].label.slice(0, 10);
  const label = value => rolling ? value.slice(sameDay ? 11 : 5, 16).replace("T", " ") : value.slice(0, 10);
  axis.append(node("span", label(rows[0].label)), node("span", label(through)));
  select(tool && peak>=0 ? peak : rows.length - 1);
  figure.append(caption, plot, axis, readout);
  const notes = [];
  if (quietMinutes) {
    const duration = quietMinutes % 60 ? quietMinutes + " min" : quietMinutes / 60 + " h";
    notes.push("No views recorded in the final " + duration + " of this report.");
  }
  if (rows.some(row => row.views === null)) notes.push("Stripes mark time before counting began.");
  if (!rolling) notes.push("The current UTC day is still in progress.");
  if (notes.length) figure.append(node("small", notes.join(" ")));
  target.append(figure);
}
