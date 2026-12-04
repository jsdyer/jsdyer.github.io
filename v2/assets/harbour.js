(() => {
  const el = id=>document.getElementById('hc-'+id);
  const ports = JSON.parse(el('data').textContent);
  const port = el('port'), day = el('day'), slider = el('time');
  const pad = n=>String(n).padStart(2,'0');
  const clock = t=>t===null?'unknown':pad(Math.floor(t/60))+':'+pad(t%60);
  const complete = ([,start,end])=>start!==null && end!==null;
  const present = (row,t)=>complete(row) && row[1]<=t && t<row[2];
  const count = n=>n+' scheduled '+(n===1?'ship':'ships');
  const calendar = new Intl.DateTimeFormat('en-CA',{weekday:'short',month:'short',day:'numeric',year:'numeric',timeZone:'UTC'});
  function analyse(rows) {
    const changes = [...new Set(rows.filter(complete).flatMap(r=>r.slice(1)))].sort((a,b)=>a-b);
    let peak = 0, time = 720;
    for (const t of changes) {
      const n = rows.filter(row=>present(row,t)).length;
      if (n>peak) {peak=n; time=t;}
    }
    return {rows,changes,peak,time};
  }
  // Numbered hulls correspond to the rows below. Each keeps its own lane.
  function ship(index) {
    const hull = document.createElement('div');
    hull.innerHTML = '<svg viewBox="0 0 180 100"><path d="M17 76h152l-19 19H34z" fill="#aa4632"/><path d="M10 62h166l-12 20H22Z" fill="#152537"/><path d="M24 62V39h12V25h88l12 12h13v25Z" fill="#fff5df"/><path d="M67 25l-5-15h24l6 15" fill="#d9733c"/><path d="M62 10h24" stroke="#233243" stroke-width="6"/><path d="M110 25V3m-6 8h12" stroke="#24354b" stroke-width="2"/><path d="M43 33h81M32 45h110m-110 9h110" stroke="#21445b" stroke-width="4" stroke-dasharray="6 3"/><path d="M38 66h13m7 0h13m7 0h13" stroke="#ed9b4e" stroke-width="5"/><circle cx="129" cy="68" r="14" fill="#fff2bc" stroke="#152537" stroke-width="2"/><text x="129" y="75" font-size="20" font-weight="bold" text-anchor="middle" fill="#152537">'+(index+1)+'</text><path d="M10 96h146" stroke="#b9ece7" stroke-width="3"/></svg>';
    return hull;
  }
  let days, busiest;
  function draw() {
    const {rows,changes} = days[day.value], t = Number(slider.value);
    const active = rows.map(r=>present(r,t));
    const n = active.filter(Boolean).length;
    el('clock').textContent = clock(t);
    slider.setAttribute('aria-valuetext',clock(t)+' local, '+count(n)+' with complete times');
    el('count').textContent = !rows.some(complete)?'No complete times':(n===1?'1 ship':n+' ships')+' scheduled in port'+(rows.some(row=>!complete(row))?' · partial':'');
    el('play').dataset.sky = t<360 || t>=1260?'night':t<480 || t>=1080?'dusk':'day';
    rows.forEach((row,i)=>{
      el('ships').children[i].style.visibility = active[i]?'visible':'hidden';
      const item = el('board').children[i];
      item.classList.toggle('here',active[i]);
      item.lastChild.textContent = !complete(row)?'Time missing · excluded':active[i]?'Scheduled in port':t<row[1]?'Due later':'Departure passed';
    });
    const before = changes.filter(x=>x<t).pop(), after = changes.find(x=>x>t && x<=1439);
    for (const [id,value] of [['prev',before],['next',after]]) {
      el(id).disabled = value===undefined;
      el(id).onclick = ()=>{slider.value=value;draw();};
    }
  }
  function chooseDay() {
    const {rows,peak,time} = days[day.value];
    const missing = rows.filter(row=>!complete(row)).length;
    el('summary').textContent = (peak?'Peak of '+count(peak)+' at '+clock(time)+' local time.':'No complete times this day.')+
      (missing?' '+missing+' '+(missing===1?'entry has':'entries have')+' a missing time and cannot be drawn.':'');
    el('peak').disabled = !peak;
    el('peak').onclick = ()=>{slider.value=time;draw();};
    el('ships').replaceChildren(...rows.map((_,i)=>ship(i)));
    el('board').replaceChildren(...rows.map(([name,start,end],i)=>{
      const li = document.createElement('li'), title = document.createElement('b');
      title.textContent = (i+1)+' · '+name;
      li.append(title,'Arrival '+clock(start)+' · Departure '+clock(end),document.createElement('span'));
      return li;
    }));
    el('record').href = 'https://coolcode.ca/portwindow/?'+new URLSearchParams({port:port.value,date:day.value})+'#timeline';
    slider.value = time;
    draw();
  }
  function choosePort() {
    const p = ports[port.value];
    days = {};
    busiest = null;
    day.replaceChildren();
    for (const [date,rows] of Object.entries(p.days)) {
      days[date] = analyse(rows);
      if (!busiest || days[date].peak>days[busiest].peak) busiest=date;
      day.add(new Option(calendar.format(new Date(date+'T12:00:00Z')),date));
    }
    el('date').textContent = 'Saved schedule · '+p.name+' · checked '+p.checked_at.slice(0,10)+' UTC'+
      (p.edition?' · source edition '+p.edition:'')+(p.status==='retained'?' · Port Window kept this earlier copy after a failed check.':'.');
    el('source').href = p.url;
    el('source').textContent = p.name+' schedule source';
    day.value = busiest;
    chooseDay();
  }
  for (const [id,p] of Object.entries(ports)) port.add(new Option(p.name+' · '+p.season,id));
  port.onchange = choosePort;
  day.onchange = chooseDay;
  slider.oninput = draw;
  el('busiest').onclick = ()=>{day.value=busiest;chooseDay();};
  choosePort();
  el('static').hidden = true;
  el('play').hidden = false;
})();
