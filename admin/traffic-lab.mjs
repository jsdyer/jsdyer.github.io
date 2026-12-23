// Work entirely from the owner report. All counts refer to the selected period.
const number = n => n.toLocaleString("en-CA");
const percent = p => p>0 && p<0.0005 ? "<0.1%" : p<1 && p>0.9995 ? ">99.9%" :
  p.toLocaleString("en-CA",{style:"percent",maximumFractionDigits:1});
const units = (n,word) => number(n)+" "+word+(n===1?"":"s");

// toolTraffic.active is already ranked by views, then title. Slice it without
// mutating the table order. The curve always starts at zero and ends at 100%.
export function concentration(active, omit=0, goal=80) {
  if (!active.length || !Number.isInteger(omit) || omit<0 || omit>=active.length ||
      !Number.isInteger(goal) || goal<1 || goal>100) return null;
  const ranked=active.slice(omit);
  const sums=[0];
  for (const row of ranked) sums.push(sums.at(-1)+row.views);
  const total=sums.at(-1);
  if (!total) return null;
  const cutoff=sums.findIndex(v=>v*100>=goal*total);
  return {ranked,total,cutoff,head:sums[cutoff],shares:sums.map(v=>v/total)};
}

// Never pool estimates across tools. Each point uses only the views that
// contributed to THAT tool’s estimate, even while a window is filling up.
export function reachPoints(active, fullOnly=false) {
  return active.filter(r=>Number.isSafeInteger(r.estimate) && r.estimate>0 &&
    Number.isSafeInteger(r.measured) && r.measured>=r.estimate && r.measured<=r.views &&
    (!fullOnly || r.measured===r.views))
    .sort((a,b)=>b.measured-a.measured || b.estimate-a.estimate || a.title.localeCompare(b.title));
}

function make(tag, text, cls) {
  const n=document.createElement(tag);
  if (text!==undefined) n.textContent=text;
  if (cls) n.className=cls;
  return n;
}
function status() {
  const n=make("div",undefined,"tl-reading");
  n.setAttribute("role","status");
  return n;
}
function position(n,x,y) {
  n.style.left=100*x+"%";
  n.style.bottom=100*y+"%";
  return n;
}
function plot(yTitle,xTitle) {
  const figure=make("figure");
  const graph=make("div",undefined,"tl-plot");
  graph.setAttribute("aria-hidden","true");
  figure.append(make("figcaption",yTitle),graph,make("small",xTitle));
  return {figure,graph};
}
function axes(graph,xticks,yticks) {
  graph.replaceChildren();
  for (const [v,label] of xticks)
    graph.append(position(make("span",label,"tl-x"),v,0));
  for (const [v,label] of yticks)
    graph.append(position(make("span",label,"tl-y"),0,v),position(make("i","","tl-gridline"),0,v));
}
function drawCurve(graph, result) {
  const {ranked,shares,cutoff}=result;
  const width=ranked.length;
  const ticks=Array.from({length:Math.min(4,width)+1},(_,i)=>Math.round(i*width/Math.min(4,width)));
  axes(graph,ticks.map(i=>[i/width,number(i)]),[0,.25,.5,.75,1].map(p=>[p,percent(p)]));
  const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
  svg.setAttribute("viewBox","0 0 500 200");
  svg.setAttribute("preserveAspectRatio","none");
  function polyline(points,cls) {
    const line=document.createElementNS(svg.namespaceURI,"polyline");
    line.setAttribute("points",points.join(" "));
    line.setAttribute("class",cls);
    line.setAttribute("vector-effect","non-scaling-stroke");
    svg.append(line);
  }
  const points=shares.map((v,i)=>500*i/width+","+(1-v)*200);
  polyline([...points,"500,200"],"tl-fill");
  polyline(["0,200","500,0"],"tl-even");
  polyline(points,"tl-curve");
  const x=cutoff/width, y=shares[cutoff];
  polyline(["0,"+200*(1-y),points[cutoff],500*x+",200"],"tl-guide");
  graph.append(svg,position(make("i","","tl-marker"),x,y));
}
function slider(label,min,max,initial) {
  const field=make("label",label+" ");
  const value=make("b");
  const input=make("input");
  Object.assign(input,{type:"range",min,max,step:1,value:initial});
  input.setAttribute("aria-label",label);
  input.disabled=min===max;
  field.append(value,input);
  return {field,input,value};
}
function distribution(report) {
  const panel=make("div",undefined,"tl-pane");
  const {figure,graph}=plot("Cumulative share of tool views","Tools ranked from most to least viewed");
  const reading=status(), note=make("small");
  const goal=slider("Target share",1,100,80);
  const omit=slider("Exclude top tools",0,report.active.length-1,0);
  const controls=make("div",undefined,"tl-controls");
  controls.append(goal.field,omit.field);
  function update() {
    const skipped=omit.input.valueAsNumber, target=goal.input.valueAsNumber;
    const result=concentration(report.active,skipped,target);
    const {ranked,total,cutoff,head}=result;
    goal.value.textContent=target+"%";
    goal.input.setAttribute("aria-valuetext",target+" percent");
    omit.value.textContent=number(skipped);
    drawCurve(graph,result);
    const tail=ranked.length-cutoff;
    reading.replaceChildren(make("strong",target+"% threshold · "+number(cutoff)+" of "+units(ranked.length,"tool")),
      make("span",units(head,"view")+" ("+percent(head/total)+") through "+ranked[cutoff-1].title+"."+
        (tail ? " The other "+units(tail,"tool")+" received "+units(total-head,"view")+"." : "")));
    note.textContent=(skipped ? "Excluding "+units(skipped,"leader")+" leaves "+units(total,"view")+
      " ("+percent(total/report.total)+" of all tool views). " : "")+
      "The dashed diagonal shows an even split. These controls affect this curve only.";
  }
  panel.append(make("h4","How concentrated are views?"),figure,controls,reading,note);
  for (const control of [goal,omit]) control.input.addEventListener("input",update);
  update();
  return panel;
}

function scatter(report) {
  const panel=make("div",undefined,"tl-pane");
  const {figure,graph}=plot("Covered pageviews","Estimated unique IPs");
  const chooser=make("select");
  const choose=make("label","Inspect a tool ");
  choose.append(chooser);
  const filter=make("label");
  const onlyFull=make("input");
  onlyFull.type="checkbox";
  filter.append(onlyFull," Full coverage only");
  const reading=status(), note=make("small");
  const cursor=make("i","","tl-marker");
  let rows=[], positions=[];
  function select(index) {
    const row=rows[index];
    chooser.value=row.id;
    graph.append(position(cursor,...positions[index]));
    const ratio=(row.measured/row.estimate).toLocaleString("en-CA",{maximumFractionDigits:2});
    reading.replaceChildren(make("strong",row.title+" · "+ratio+(ratio==="1"?" view":" views")+" per IP"),
      make("span",number(row.measured)+" of "+units(row.views,"view")+" covered · ≈"+units(row.estimate,"unique IP")));
  }
  function update() {
    const id=chooser.value;
    rows=reachPoints(report.active,onlyFull.checked);
    figure.hidden=choose.hidden=!rows.length;
    chooser.replaceChildren();
    if (!rows.length) {
      reading.textContent=onlyFull.checked ? "No tool has complete IP coverage yet." : "No usable IP estimates in this period.";
      note.textContent="Missing estimates are excluded. Try a shorter period.";
      return;
    }
    // Equal log scales keep both single views and bursts legible. The dashed
    // diagonal means one covered view per estimated address.
    const power=Math.max(1,Math.ceil(Math.log10(rows[0].measured)));
    const axis=v=>Math.log10(v)/power;
    const ticks=[];
    for (let i=0;i<=power;i++) {
      if (i===power || i%Math.ceil(power/4)===0) ticks.push([i/power,(10**i).toLocaleString("en-CA",{notation:"compact"})]);
    }
    axes(graph,ticks,ticks);
    const diagonal=document.createElementNS("http://www.w3.org/2000/svg","svg");
    diagonal.setAttribute("class","tl-diagonal");
    const line=document.createElementNS(diagonal.namespaceURI,"line");
    line.setAttribute("x2","100%");
    line.setAttribute("y1","100%");
    diagonal.append(line);
    graph.append(diagonal);
    positions=rows.map(r=>{
      const pos=[axis(r.estimate),axis(r.measured)];
      graph.append(position(make("i","","tl-point"+(r.measured===r.views?"":" tl-partial")),...pos));
      chooser.add(new Option(r.title,r.id));
      return pos;
    });
    note.textContent=number(rows.length)+" of "+units(report.active.length,"tool")+" shown. "+
      "Tap a dot to inspect it, or tap again for overlaps. Hollow dots have partial coverage. "+
      "Both axes use log scales. The dashed line marks one view per IP. An IP can be shared or change.";
    select(Math.max(0,rows.findIndex(r=>r.id===id)));
  }
  graph.classList.add("tl-scatter");
  graph.addEventListener("click",event=>{
    const box=graph.getBoundingClientRect();
    const distances=positions.map(([x,y])=>Math.hypot(box.left+x*box.width-event.clientX,box.bottom-y*box.height-event.clientY));
    const shortest=Math.min(...distances);
    if (shortest>20) return;
    const hits=distances.flatMap((d,i)=>d===shortest?[i]:[]);
    select(hits[(hits.indexOf(chooser.selectedIndex)+1)%hits.length]);
  });
  chooser.addEventListener("change",()=>select(chooser.selectedIndex));
  onlyFull.addEventListener("change",update);
  panel.append(make("h4","Reach and repeat loads"),figure,choose,filter,reading,note);
  update();
  return panel;
}

export function renderTrafficLab(target,report,metrics) {
  const base=concentration(report.active);
  if (!base) return;
  const fold=make("details",undefined,"traffic-lab");
  const summary=make("summary","Traffic concentration");
  summary.append(make("small","The top "+units(base.cutoff,"tool")+(base.cutoff===1?" draws ":" draw ")+
    percent(base.head/base.total)+" of tool views"));
  fold.append(summary);
  fold.addEventListener("toggle",()=>{
    if (!fold.open || fold.childElementCount>1) return;
    const grid=make("div",undefined,"tl-grid");
    grid.append(distribution(report));
    if (report.recent && (metrics.hours || metrics.days===1)) grid.append(scatter(report));
    fold.append(grid);
  });
  target.append(fold);
}
