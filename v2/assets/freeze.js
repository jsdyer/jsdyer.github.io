(() => {
  const el=id=>document.getElementById('fz-'+id);
  const places=JSON.parse(el('data').textContent), place=el('place'), year=el('year'), limit=el('limit'), day=el('day');
  const fmt=new Intl.DateTimeFormat('en-CA',{timeZone:'UTC',month:'long',day:'numeric',year:'numeric'});
  const date=i=>new Date(Date.UTC(+year.value,6,i+1));
  const degrees=n=>n.toFixed(1).replace('-','−')+' °C';
  const chart=el('chart');
  let readings, hit, cells;
  function svg(tag,attrs,text='') {
    const node=document.createElementNS('http://www.w3.org/2000/svg',tag);
    for (const [k,v] of Object.entries(attrs)) node.setAttribute(k,v);
    node.textContent=text;
    chart.append(node);
    return node;
  }
  function selectYear() {
    const old=year.value;
    year.replaceChildren();
    for (const y of Object.keys(places[place.value].years).reverse()) year.add(new Option(y,y));
    if (old in places[place.value].years) year.value=old;
    calendar();
  }
  function calendar() {
    const record=places[place.value].years[year.value];
    readings=record.readings;
    hit=readings.findIndex(r=>r && r[0]<=+limit.value);
    day.max=readings.length-1;
    day.value=hit<0?day.max:hit;
    el('hit').disabled=hit<0;
    el('source').href=record.url;
    const missing=readings.slice(0,hit<0?readings.length:hit).filter(r=>!r).length;
    const scope=hit<0?' in this period':' before that reading';
    el('note').textContent=record.station+' · Station '+place.value+'. '+
      (missing?missing+(missing===1?' missing day':' missing days')+scope+'. A missing reading could hide a freeze.':'All days have readings'+scope+'.');
    el('result').textContent=hit<0?'No recorded match from July through December.':
      'First recorded low at or below '+limit.value.replace('-','−')+' °C'+' since July 1 was '+fmt.format(date(hit))+'.';
    chart.replaceChildren();
    cells=readings.map((r,i)=>{
      const d=date(i),x=44+(d.getUTCDate()-1)*10.2,y=4+(d.getUTCMonth()-6)*23;
      if (d.getUTCDate()===1) svg('text',{x:0,y:y+14},['Jul','Aug','Sep','Oct','Nov','Dec'][d.getUTCMonth()-6]);
      const square=svg('rect',{x,y,width:8.8,height:17,rx:1,fill:!r?'#d6d5c9':r[0]<=+limit.value?'#206689':'#e59445'});
      const title=document.createElementNS(chart.namespaceURI,'title');
      title.textContent=fmt.format(d)+' · '+(r?degrees(r[0]):'Unavailable');
      square.append(title);
      square.onclick=()=>{day.value=i;draw();};
      return square;
    });
    draw();
  }
  function draw() {
    const i=+day.value,r=readings[i],cold=r && r[0]<=+limit.value;
    const reading=r?degrees(r[0])+' low'+(r[1]==='E'?' (estimate)':''):'No reading';
    const label=fmt.format(date(i));
    el('date').textContent=label;
    el('temp').textContent=reading;
    day.setAttribute('aria-valuetext',label+' · '+reading);
    el('play').style.setProperty('--leaf',!r?'#b4b5ae':cold?'#77afc4':'#d9762f');
    el('ice').style.display=cold?'':'none';
    for (const [index,cell] of cells.entries()) cell.setAttribute('stroke',index===i?'#162a30':'none');
    cells[i].setAttribute('stroke-width',2.8);
    el('prev').disabled=i===0;
    el('next').disabled=i===readings.length-1;
  }
  for (const [code,p] of Object.entries(places).sort((a,b)=>a[1].city.localeCompare(b[1].city))) place.add(new Option(p.city,code));
  place.value='8202251';
  place.onchange=selectYear;
  year.onchange=limit.onchange=calendar;
  day.oninput=draw;
  el('prev').onclick=()=>{day.stepDown();draw();};
  el('next').onclick=()=>{day.stepUp();draw();};
  el('hit').onclick=()=>{day.value=hit;draw();};
  selectYear();
  el('play').hidden=false;
  el('static').hidden=true;
})();
