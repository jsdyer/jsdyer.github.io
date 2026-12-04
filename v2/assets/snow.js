(() => {
  const el = id => document.getElementById('sn-' + id);
  const months = JSON.parse(el('data').textContent);
  const place = el('place'), slider = el('day');
  const format = (day,short=false) => new Date(day + 'T12:00:00Z').toLocaleDateString('en-CA',
    {timeZone:'UTC',year:'numeric',month:'long',day:short ? undefined : 'numeric'});
  const measured = ([value,flag]) => Number.isFinite(value) && (!flag || flag === 'E');
  let month,peak;
  for (const [i,m] of months.entries()) place.add(new Option(m.city + ' · ' + format(m.month+'-01',true),i));
  function draw() {
    const day = Number(slider.value), reading = month.days[day-1], [depth,flag] = reading;
    const valid = measured(reading), trace = flag === 'T';
    const date = format(month.month+'-'+String(day).padStart(2,'0'));
    const value = valid ? depth+' cm'+(flag==='E'?' (estimated)':'') : trace ? 'Trace' : 'No reading';
    const feature = depth>=110 ? [110,'letter slot'] : [95,'doorknob'];
    const gap = depth-feature[0];
    const detail = !valid ? (trace ? 'A trace was reported. There is no measurable depth to draw.' : 'The station has no usable depth for this date.') :
      'The snow surface would be '+(gap===0 ? 'level with' : Math.abs(gap)+' cm '+(gap>0?'above':'below'))+' the '+feature[1]+'.';
    el('date').textContent=date;
    el('value').textContent=value;
    el('detail').textContent=detail;
    slider.setAttribute('aria-valuetext',date+', '+value);
    el('alt').textContent=month.city+', '+date+', '+value+'. '+detail;
    for (const id of ['cover','pointer']) {
      el(id).style.display=valid && (depth>0 || id==='pointer') ? '' : 'none';
      el(id).setAttribute('transform','translate(0 '+(345-depth)+')');
    }
    Array.from(el('bars').children).forEach((bar,i)=>bar.classList.toggle('active',i===day-1));
  }
  function choose() {
    month=months[Number(place.value)];
    const depths=month.days.map(row=>measured(row)?row[0]:-1);
    const high=Math.max(...depths);
    peak=depths.indexOf(high)+1;
    slider.max=month.days.length;
    slider.value=peak;
    el('bars').replaceChildren(...depths.map(n=>{
      const bar=document.createElement('span');
      bar.style.height=(n>0 ? n/Math.max(high,1)*100 : 0)+'%';
      return bar;
    }));
    el('source').textContent=month.name+' · Climate ID '+month.station;
    el('record').href=month.url;
    draw();
  }
  place.onchange=choose;
  slider.oninput=draw;
  el('peak').onclick=()=>{slider.value=peak;draw();};
  el('start').onclick=()=>{slider.value=1;draw();};
  choose();
  el('static').hidden=true;
  el('interactive').hidden=false;
})();
