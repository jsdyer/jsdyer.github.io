(() => {
  const panel = document.getElementById('dd-lakes');
  const field = id => panel.querySelector('#lv-'+id);
  const base = document.currentScript.src;
  const station = field('station'), dates = [field('first'),field('second')], metric = field('metric');
  const slider = field('depth'), chart = field('water');
  const favourites = ['BAN_SD','KEA_SD','BAY_SD','LOV_SD','SUS_SD','QUA_SD','GOV_SD','FIRCH_SD','RAG_SD','LONG_SD','BIGC_SD','PAP_SD','SAN_SD'];
  const formatDate = new Intl.DateTimeFormat('en-CA',{year:'numeric',month:'short',day:'numeric',timeZone:'UTC'});
  const palette = {oxygen:[[200,135,69],[198,184,146],[132,210,196],[162,232,234]],
                   temperature:[[142,220,221],[142,183,188],[209,182,132],[248,166,110]]};
  let stations, loadState='idle', chosen, profiles, depths, maxDepth;
  function hue(value) {
    const p = palette[metric.value], t = Math.max(0,Math.min(3,value/(metric.value==='oxygen'?15:25)*3));
    const j = Math.min(2,Math.floor(t));
    return 'rgb('+p[j].map((v,k)=>Math.round(v+(p[j+1][k]-v)*(t-j))).join(',')+')';
  }
  function svg(tag, attrs) {
    const n = document.createElementNS('http://www.w3.org/2000/svg',tag);
    for (const [key,val] of Object.entries(attrs)) n.setAttribute(key,val);
    return n;
  }
  function y(depth){return 19+depth/maxDepth*138;}
  function read(rows) {
    if (!rows.length) return 'No sample at this depth';
    return rows.map(([,oxygen,temperature])=>{
      const o = oxygen===null ? 'O₂ unreported' : oxygen+' mg/L';
      const t = temperature===null ? '°C unreported' : temperature+' °C';
      return o+' · '+t;
    }).join(' / ');
  }
  function selectDepth() {
    const d = depths[slider.valueAsNumber];
    field('depth-text').value=d+' m'; slider.setAttribute('aria-valuetext',d+' metres below the surface');
    field('probe').setAttribute('transform','translate(0 '+y(d)+')');
    const readings = profiles.map(rows=>read(rows.filter(r=>r[0]===d)));
    readings.forEach((text,i)=>field('reading-'+(i?'b':'a')).textContent=text);
    field('desc').textContent = d+' metres. '+dates.map((date,i)=>date.selectedOptions[0].textContent+', '+readings[i]).join('. ')+'.';
    const params = new URLSearchParams({station:station.value,first:dates[0].value,second:dates[1].value,metric:metric.value,depth:d});
    field('record').href='https://coolcode.ca/lakeprofiles/?'+params;
    const visitDays = [...new Set(dates.map(select=>select.value))];
    field('proof-key').textContent=station.value+' · '+visitDays.join(' and ')+' · '+d+' m below the surface.';
    const ranges = visitDays.map(day=>{
      const end = new Date(day+'T00:00:00Z');
      end.setUTCDate(end.getUTCDate()+1);
      return "(MON_DATE >= DATE '"+day+"' AND MON_DATE < DATE '"+end.toISOString().slice(0,10)+"')";
    });
    const official = new URL(field('official').href);
    official.searchParams.set('where',"MONLOCID='"+station.value+"' AND SAMPTYPE='D' AND DEPTH="+(-d)+' AND ('+ranges.join(' OR ')+')');
    field('official').href=official.href;
  }
  function redraw(preferredDepth) {
    profiles = dates.map(s=>chosen.visits[s.value]);
    depths = [...new Set(profiles.flat().map(r=>r[0]))].sort((a,b)=>a-b);
    maxDepth = Math.max(1,depths.at(-1));
    slider.max = depths.length-1;
    slider.value=depths.reduce((best,d,i)=>Math.abs(d-preferredDepth)<Math.abs(depths[best]-preferredDepth)?i:best,0);
    field('scale').replaceChildren();
    for (let i=0;i<=4;i++) {
      const d=maxDepth*i/4, tick=svg('text',{x:33,y:y(d)+3});
      tick.textContent=Number(d.toFixed(2))+' m'; field('scale').append(tick);
    }
    field('bands').replaceChildren();
    const col=metric.value==='oxygen'?1:2;
    profiles.forEach((rows,s)=>{
      for (const d of depths) {
        const values=rows.filter(r=>r[0]===d && r[col]!==null);
        values.forEach((r,i)=>{
          const width=111/values.length;
          field('bands').append(svg('rect',{x:49+s*170+i*width,y:y(d)-1.35,width:Math.max(.5,width-.4),height:2.7,fill:hue(r[col])}));
        });
      }
    });
    field('legend').dataset.metric=metric.value;
    field('legend').textContent=metric.value==='oxygen'?'Oxygen · 0–15 mg/L':'Temperature · 0–25 °C';
    field('title').textContent='Two measured water profiles at '+chosen.name;
    selectDepth();
  }
  function setStation() {
    chosen=stations[station.value]; const visits=Object.keys(chosen.visits).sort();
    const month=(v,m)=>Number(v.slice(5,7))<=m;
    const years=[...new Set(visits.map(v=>v.slice(0,4)))].reverse();
    const year=station.value==='BAN_SD' && visits.includes('2023-04-18') && visits.includes('2023-08-14')?'2023':
      years.find(yr=>visits.some(v=>v.startsWith(yr)&&month(v,6))&&visits.some(v=>v.startsWith(yr)&&!month(v,6)));
    const paired=year?visits.filter(v=>v.startsWith(year)):visits;
    dates.forEach((select,i)=>{
      select.replaceChildren(...visits.map(v=>new Option(formatDate.format(new Date(v+'T12:00:00Z')),v)));
      select.value=i===0?paired[0]:paired.at(-1);
    });
    field('meta').textContent=chosen.name+' · '+station.value+' · '+visits.length+' visits, '+visits[0].slice(0,4)+'–'+visits.at(-1).slice(0,4);
    redraw(station.value==='BAY_SD'?2:10);
  }
  function group(label,codes){
    const g=document.createElement('optgroup');g.label=label;
    for(const code of codes)g.append(new Option(stations[code].name,code));
    return g;
  }
  async function start() {
    if(loadState!=='idle' || panel.hidden) return;
    loadState='loading';
    try{
      const response=await fetch(new URL(field('snapshot').dataset.file,base));
      if(!response.ok)throw Error();
      stations=(await response.json()).stations;
      const local=favourites.filter(c=>stations[c]),other=Object.keys(stations).filter(c=>!local.includes(c));
      station.replaceChildren(group('Banook and western Halifax area',local),group('Other HRM stations',other));
      const requested=new URLSearchParams(location.search).get('lake');
      station.value=Object.hasOwn(stations,requested)?requested:'BAN_SD';
      if (lakeTab && requested===station.value && !panel.hidden) lakeTab.href=location.href;
      setStation();
      for (const control of [station,metric,slider,...dates]) control.disabled=false;
      loadState='ready';
    }catch{
      loadState='idle';
      field('meta').textContent='The saved Banook comparison is shown. Open Lake Profiles for the station directory.';
    }
  }
  const lakeTab = document.getElementById('dd-tab-lakes');
  function rememberStation() {
    setStation();
    if (!lakeTab || panel.hidden) return;
    const address = new URL(location.href);
    // A station selected on the configurable landing page needs a permanent
    // lake link even after the owner chooses a different opening visual.
    address.pathname = lakeTab.pathname;
    address.searchParams.set('lake',station.value);
    history.replaceState(history.state,'',address);
    lakeTab.href=address.href;
  }
  station.addEventListener('change',rememberStation);
  window.addEventListener('popstate',()=>{
    if (!lakeTab || panel.hidden || loadState!=='ready') return;
    const code = new URLSearchParams(location.search).get('lake') || 'BAN_SD';
    if (Object.hasOwn(stations,code) && station.value!==code) {
      station.value=code;
      setStation();
    }
  });
  [...dates,metric].forEach(s=>s.addEventListener('change',()=>redraw(depths[slider.valueAsNumber])));
  slider.addEventListener('input',selectDepth);
  function probeAt(event){
    const point=new DOMPoint(event.clientX,event.clientY).matrixTransform(chart.getScreenCTM().inverse());
    const target=Math.min(maxDepth,Math.max(0,(point.y-19)*maxDepth/138));
    slider.value=depths.reduce((best,d,i)=>Math.abs(d-target)<Math.abs(depths[best]-target)?i:best,0);selectDepth();
  }
  chart.addEventListener('pointerdown',e=>{if(loadState==='ready' && e.button===0 && e.isPrimary){chart.setPointerCapture(e.pointerId);probeAt(e);}});
  chart.addEventListener('pointermove',e=>{if(chart.hasPointerCapture(e.pointerId))probeAt(e);});
  new MutationObserver(start).observe(panel,{attributes:true,attributeFilter:['hidden']});
  start();
})();
