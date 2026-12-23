// Read only the aggregate counts already present on the signed-in dashboard.
const count = value => value.toLocaleString("en-CA",{maximumFractionDigits:1});
const pct = fraction => fraction.toLocaleString("en-CA",{style:"percent", maximumFractionDigits:1});
const total = values => values.reduce((a,b)=>a+b,0);
const valid = n => Number.isSafeInteger(n) && n >= 0;
function node(tag, text, cls) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (cls) el.className = cls;
  return el;
}

// Bin minutes against the same origin as the Worker, even for a report
// starting at e.g. :53. Never attribute unexplained differences to the site.
export function breakdownBySlot(rows, active, metrics, width) {
  const start = Date.parse(metrics.from)/60000;
  const end = Date.parse(metrics.through)/60000;
  const first = Math.max(start,Date.parse(metrics.available_from)/60000);
  if (![start,first,end,width].every(valid) || !width || end<=first ||
      end-start!==rows.length*width || end-start>2880) return null;
  const slots = rows.map(r=>({views:r.views,tools:[],site:r.views}));
  for (const tool of active) {
    if (!tool.minutes) return null;
    const bins = new Map();
    let sum = 0;
    for (const [key,value] of Object.entries(tool.minutes)) {
      const minute = Number(key);
      if (!valid(minute) || minute<first || minute>=end || !valid(value)) return null;
      if (!value) continue;
      const index = Math.floor((minute-start)/width);
      sum += value;
      bins.set(index, (bins.get(index)||0) + value);
    }
    if (sum !== tool.views) return null;
    for (const [i,views] of bins) {
      if (slots[i].site===null || slots[i].site<views) return null;
      slots[i].site -= views;
      slots[i].tools.push({title:tool.title,views});
    }
  }
  const site = metrics.tools.find(r=>r.tool==="site")?.views ?? 0;
  if (total(slots.map(s=>s.site))!==site) return null;
  for (const slot of slots) slot.tools.sort((a,b)=>b.views-a.views || a.title.localeCompare(b.title));
  return slots;
}

function describe(values) {
  if (!values.length) return null;
  const sorted = [...values].sort((a,b)=>a-b);
  const n = values.length;
  return {n,mean:total(values)/n,median:(sorted[Math.floor((n-1)/2)]+sorted[Math.floor(n/2)])/2};
}

export function dailyPatterns(rows) {
  // The last date is always today in the daily endpoint. Ignore dates before
  // coverage and include recorded zero days. Compare adjacent completed dates.
  const days = rows.slice(0,-1).filter(r=>valid(r.views) && /^\d{4}-\d{2}-\d{2}$/.test(r.label));
  if (days.length<2) return null;
  const weekdays = Array.from({length:7},()=>[]);
  for (const day of days) weekdays[(new Date(day.label).getUTCDay()+6)%7].push(day.views);
  const span = Math.min(7, Math.floor(days.length/2));
  const prev = days.slice(-2*span,-span), recent = days.slice(-span);
  const summarize = items => ({from:items[0].label,to:items.at(-1).label,views:total(items.map(r=>r.views))});
  return {stats:describe(days.map(r=>r.views)),weekdays:weekdays.map(describe),span,
    prev:summarize(prev),recent:summarize(recent)};
}

function bar(title,portion,label,cls="") {
  const line = node("div",undefined,"pattern-row "+cls);
  const track = node("div",undefined,"pattern-track");
  track.style.setProperty("--width",portion*100+"%");
  track.setAttribute("aria-hidden","true");
  line.append(node("span",title),track,node("b",label));
  return line;
}

export function dailyPanel(target,rows) {
  const summary = dailyPatterns(rows);
  if (!summary) return;
  const {span,prev,recent,stats,weekdays} = summary;
  const delta = recent.views - prev.views;
  const change = (delta>0 ? "+" : "") + count(delta) +
    (prev.views ? " (" + (delta>0 ? "+" : "") + pct(delta/prev.views) + ")" : "");
  const range = d => d.from===d.to ? d.from : d.from+" to "+d.to;
  const section = node("details",undefined,"traffic-patterns");
  const heading = span===1 ? "Yesterday vs. day before" : "Last "+span+" completed days vs. previous "+span;
  section.append(node("summary","Daily patterns · "+heading+" · "+change),
    node("p","Site and tool views by UTC date. Excludes today and dates outside coverage. Changes in counting coverage can affect the comparison."));
  const high = Math.max(1,prev.views,recent.views);
  section.append(bar(range(prev),prev.views/high,count(prev.views),"prior"),
    bar(range(recent),recent.views/high,count(recent.views)),
    node("p",count(stats.n)+" finished days · "+count(stats.mean)+" views per day on average · median "+count(stats.median)));
  const selector = node("select");
  selector.append(new Option("Mean","mean"),new Option("Median","median"));
  const label = node("label","Views by weekday ");
  label.append(selector);
  const chart = node("div");
  const names = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"];
  function show() {
    const key = selector.value;
    const peak = Math.max(1,...weekdays.map(d=>d?.[key] || 0));
    chart.replaceChildren(...weekdays.map((day,i)=>bar(names[i]+" · "+(day?.n||0)+(day?.n===1 ? " date" : " dates"),
      (day?.[key]||0)/peak,day ? count(day[key]) : "—")));
  }
  selector.addEventListener("change",show);
  show();
  section.append(label,chart,node("small","Bars compare the same weekdays across the selected report. A dash means no completed date was available for that weekday."));
  target.append(section);
}

export function intervalPanel(target,rows,report,metrics,width) {
  const slots = breakdownBySlot(rows,report.active,metrics,width);
  if (!slots) return;
  const panel = node("details",undefined,"traffic-patterns interval-tools");
  const heading = node("summary");
  const contents = node("div");
  panel.append(heading,contents);
  target.append(panel);
  const clock = timeZone => new Intl.DateTimeFormat("en-CA",{month:"short",day:"numeric",hour:"numeric",
    minute:"2-digit",timeZoneName:"short",timeZone});
  const clocks = [clock("America/Halifax"),clock("America/Vancouver")];
  let index;
  function draw() {
    if (!panel.open) return;
    const {tools,views,site} = slots[index];
    const time = Date.parse(metrics.from)+index*width*60000;
    contents.replaceChildren(node("small","Interval starts "+rows[index].label+" UTC · "+clocks.map(c=>c.format(time)).join(" · ")));
    if (!views) {
      contents.append(node("p",views===null ? "This interval predates coverage." : "No views recorded in this interval."));
      return;
    }
    function item(title,value,cls) {
      contents.append(bar(title,value/views,count(value)+" · "+pct(value/views),cls));
    }
    for (const row of tools.slice(0,5)) item(row.title,row.views);
    if (tools.length>5) item("Other tools ("+(tools.length-5)+")",total(tools.slice(5).map(r=>r.views)),"prior");
    if (site) item("Homepage and information pages",site,"site");
    contents.append(node("small","Shares use all "+count(views)+" views in this interval. Move along the graph or choose Peak to see what drove a spike."));
  }
  panel.addEventListener("toggle",draw);
  return i=>{
    index=i;
    const {tools,views} = slots[i];
    const highlight = tools.length ? " · "+tools[0].title+" leads the tools" : "";
    heading.textContent = "Inside this interval · "+(views===null ? "No coverage" :
      count(tools.length)+" active "+(tools.length===1?"tool":"tools")+highlight);
    draw();
  };
}
