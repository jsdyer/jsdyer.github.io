(() => {
  const el=id=>document.getElementById('cr-'+id);
  const {areas,checked}=JSON.parse(el('data').textContent);
  const select=el('area'), slider=el('slider');
  for(const [id,{label}] of Object.entries(areas)) select.add(new Option(label,id));
  let region, name='Matthew', sex='M';
  const series=s=>s==='F'?'female':'male';
  const count=n=>n.toLocaleString('en-CA')+' registrations';
  const match=y=>region.years[y][sex].find(row=>row[0]===name);
  function track() {
    const year=Number(slider.value), row=match(year);
    const label=name+' · '+series(sex)+' series';
    const absent=region.years[year][sex].length ? 'No entry in the first five ranks' : 'No ranks available';
    el('detail').textContent=label+' · '+(row?'Rank '+row[2]+' with '+count(row[1]):absent)+' in '+year+'.';
    el('name').href='https://coolcode.ca/namewaves/?'+new URLSearchParams({name,area:select.value,sex});
    el('name').textContent='Look up '+name+' in Name Waves';
    let prev=null,next=null;
    el('track').replaceChildren(...Object.keys(region.years).map(key=>{
      const y=Number(key), marker=document.createElement('i');
      if(match(y)) {
        marker.classList.add('seen');
        if(y<year) prev=y;
        if(y>year && next===null) next=y;
      }
      if(y===year) marker.classList.add('here');
      return marker;
    }));
    for(const [id,y] of [['prev',prev],['next',next]]) {
      el(id).disabled=y===null;
      el(id).onclick=()=>{slider.value=y;draw();};
    }
    for(const button of el('play').querySelectorAll('.cr-desks button')) {
      button.setAttribute('aria-pressed',String(button.dataset.sex===sex && button.dataset.name===name));
    }
  }
  function draw() {
    const y=slider.value;
    el('year').value=y;
    el('heading').textContent=region.label+' births · '+y;
    el('tip').textContent='Born in '+y+'? This is your year. Each desk shows a baby name, its rank and its registration count across '+region.label+'. The classroom is imaginary and has no grade.';
    for(const s of ['F','M']) {
      const rows=region.years[y][s];
      el(s).replaceChildren(...rows.map(([text,n,rank])=>{
        const button=document.createElement('button'), tag=document.createElement('b'), tally=document.createElement('small');
        button.type='button';button.dataset.name=text;button.dataset.sex=s;
        tag.textContent=text;
        if(text.length>=9) tag.className='long';
        tally.textContent='#'+rank+' · '+n.toLocaleString('en-CA');
        button.setAttribute('aria-label',text+', '+series(s)+' series, rank '+rank+', '+count(n));
        button.append(tag,tally);
        button.onclick=()=>{name=text;sex=s;track();};
        return button;
      }));
      if(!rows.length) {
        const p=document.createElement('p');
        p.textContent=select.value==='nova-scotia' && y==='1960' && s==='M' ?
          'Two counts for Peter disagree. Name Waves leaves this year’s male rankings blank.' :
          'No published ranks available for this series and year.';
        el(s).append(p);
      }
    }
    track();
  }
  function choose() {
    region=areas[select.value];
    const year=Number(slider.value);
    slider.min=region.start;slider.max=region.end;
    slider.value=Math.max(region.start,Math.min(region.end,year));
    el('from').textContent=region.start;
    el('to').textContent=region.end;
    el('note').textContent=region.note;
    el('source').href=region.url;el('source').textContent=region.source;
    el('also').hidden=!region.also;
    if(region.also) el('also').href=region.also;
    el('licence').href=region.licence;
    draw();
  }
  select.onchange=choose;
  slider.oninput=draw;
  el('first').onclick=()=>{slider.value=region.start;draw();};
  el('last').onclick=()=>{slider.value=region.end;draw();};
  el('date').textContent='Name Waves checked these sources on '+checked+'. Some years have fewer than five published names.';
  choose();
  el('static').hidden=true;
  el('play').hidden=false;
})();
