(() => {
  const panel = document.getElementById('dd-wrecks');
  const el = id => panel.querySelector('#wr-' + id);
  const data = JSON.parse(panel.querySelector('#wreck-data').textContent);
  const day = panel.querySelector('#wreck-day'), vessel = el('vessel');
  const format = new Intl.DateTimeFormat('en-CA', {dateStyle:'long', timeZone:'UTC'});
  const names = {'Vessel Type':'Vessel', 'Type of event':'Outcome', 'Cause of Event':'Cause', Cargo:'Cargo', 'Voyage from':'From', 'Voyage To':'Bound for'};
  let rows, groups;
  function svg(name, attrs) {
    const node = document.createElementNS('http://www.w3.org/2000/svg',name);
    for (const [key,value] of Object.entries(attrs)) node.setAttribute(key,value);
    return node;
  }
  for (const d of data.land) el('land').append(svg('path',{d}));
  const dates = Object.keys(data.days);
  for (const key of [...dates].sort()) {
    day.add(new Option(format.format(new Date(key+'T12:00:00Z'))+' · '+data.days[key].length+' reports',key));
  }
  day.value = dates[0];

  function show(index) {
    vessel.selectedIndex = index;
    const row = rows[index];
    const mapped = Array.isArray(row.xy);
    el('pin').setAttribute('visibility',mapped ? 'visible' : 'hidden');
    if (mapped) el('pin').setAttribute('transform','translate('+row.xy.join(' ')+')');
    el('number').textContent = 'Register entry '+(index+1)+' of '+rows.length+' · '+format.format(new Date(day.value+'T12:00:00Z'));
    el('name').textContent = row.name;
    el('event').textContent = (row.event || 'Event unspecified')+' · '+(row.place || 'Location unspecified');
    el('position').textContent = mapped ? '' : row.xy === 'outside' ? 'The recorded position lies outside this chart.' : 'No matching position for this record.';
    const fields = el('fields');
    fields.replaceChildren();
    for (const [key,value] of Object.entries(row.details)) {
      const dt = document.createElement('dt'), dd = document.createElement('dd');
      dt.textContent = names[key] || key;
      dd.textContent = value;
      fields.append(dt,dd);
    }
    el('record').href = 'https://coolcode.ca/shipwrecks/#wreck='+row.id;
  }

  function changeDay() {
    rows = data.days[day.value];
    vessel.replaceChildren();
    el('marks').replaceChildren();
    groups = [];
    let mapped = 0, outside = 0;
    rows.forEach((row,i) => {
      vessel.add(new Option(row.name+(Array.isArray(row.xy) ? '' : ' · off chart'),row.id));
      if (row.xy === 'outside') outside++;
      if (!Array.isArray(row.xy)) return;
      mapped++;
      const [x,y] = row.xy;
      const nearby = groups.find(g => Math.hypot(g.x-x,g.y-y) < 29);
      if (nearby) nearby.indices.push(i);
      else groups.push({x,y,indices:[i]});
    });
    for (const {x,y,indices} of groups) {
      const marker = svg('g',{transform:'translate('+x+' '+y+')'});
      const title = svg('title',{});
      title.textContent = indices.map(i=>rows[i].name).join(', ');
      marker.append(title,svg('circle',{r:indices.length>1 ? 12 : 7,fill:indices.length>1 ? '#a43d21' : '#ffbd59',stroke:'#102e38','stroke-width':2}));
      if (indices.length>1) {
        const number = svg('text',{y:5});
        number.textContent = indices.length;
        marker.append(number);
      }
      marker.append(svg('circle',{r:14,fill:'transparent',stroke:'none',opacity:0}));
      marker.onclick = () => show(indices[(indices.indexOf(vessel.selectedIndex)+1)%indices.length]);
      el('marks').append(marker);
    }
    el('coverage').textContent = mapped+' of '+rows.length+' reports mapped · '+(rows.length-mapped-outside)+' without a matched position · '+outside+' beyond the chart';
    show(0);
  }
  day.onchange = changeDay;
  vessel.onchange = () => show(vessel.selectedIndex);
  el('prev').onclick = () => show((vessel.selectedIndex+rows.length-1)%rows.length);
  el('next').onclick = () => show((vessel.selectedIndex+1)%rows.length);
  el('edition').textContent = 'Saved selection of '+dates.length+' dates. The province updated the register on '+data.updated+'. Shipwreck Explorer checked it on '+data.checked+'.';
  changeDay();
  el('static').hidden = true;
  el('live').hidden = false;
})();
