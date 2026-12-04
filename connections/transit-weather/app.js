(() => {
  const root = document.querySelector('#explorer');
  const $ = id => document.getElementById(id);
  const presets = {
    halifax: [['8202251','Halifax Stanfield airport'],['8202240','Halifax Dockyard'],['8205092','Shearwater RCS']],
    translink: [['1104570','Langley Regional'],['1102912','Fort Langley Telegraph Trail'],['1100031','Abbotsford airport']]
  };
  const fields = {TOTAL_PRECIPITATION:['Precipitation','mm'],TOTAL_RAIN:['Rain','mm'],TOTAL_SNOW:['Snowfall','cm']};
  const params = new URLSearchParams(location.search);
  const cache = new Map();
  let catalog, version = 0;
  const get = async url => {
    const response = await fetch(url,{credentials:'omit',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(20000)});
    if (!response.ok) throw Error();
    return response.json();
  };
  const choose = (id,value) => {
    if ([...$(id).options].some(o=>o.value===value)) $(id).value=value;
  };
  function stations(preferred) {
    const list = presets[$('bus-stop').value.split(':')[0]] || [];
    $('wx-id').value = /^[A-Z0-9]{7}$/.test(preferred||'') ? preferred : list[0]?.[0] || '';
    $('wx-list').replaceChildren(...list.map(([id,name])=>new Option(name,id)));
    $('wx-presets').replaceChildren(...list.map(([id,name])=>{
      const b=document.createElement('button');
      b.type='button'; b.textContent=name;
      b.onclick=()=>{ $('wx-id').value=id; show(); };
      return b;
    }));
  }
  function reading(p,field) {
    const flag=p?.[field+'_FLAG'];
    if (flag==='T') return 'Trace';
    if ((flag && flag!=='E') || !Number.isFinite(p?.[field]) || p[field]<0) return null;
    return p[field];
  }
  function rate(late,n) {
    return n ? (late*100/n).toFixed(1)+'%' : '—';
  }
  async function show() {
    const id=++version;
    showComparison('');
    $('wx-result').replaceChildren();
    const station=$('wx-id').value.trim().toUpperCase();
    if (!/^[A-Z0-9]{7}$/.test(station)) {
      $('wx-status').textContent='Enter a seven-character Canadian climate station ID.';
      return;
    }
    const entity=$('bus-stop').value, agency=entity.split(':')[0];
    const days=[...catalog.agencies[agency].stops[entity].days].sort((a,b)=>b.day.localeCompare(a.day));
    const through=days[0].day;
    const cutoff=new Date(Date.parse(through)-89*86400000).toISOString().slice(0,10);
    const selected=days.filter(d=>d.day>=cutoff), from=selected.at(-1).day;
    const field=$('wx-metric').value, [label,unit]=fields[field];
    const query=new URLSearchParams({stop:entity,station,metric:field});
    history.replaceState(null,'','?'+query+location.hash);
    const archive='/weatherarchive/?'+new URLSearchParams({a:station,b:'',from,through,metric:field});
    const api='https://api.weather.gc.ca/collections/climate-daily/items?'+new URLSearchParams({f:'json',CLIMATE_IDENTIFIER:station,datetime:from+'/'+through,limit:500,sortby:'LOCAL_DATE'});
    $('wx-status').textContent='Looking up daily station totals…';
    const byDay=new Map();
    let message;
    try {
      const data=cache.get(api)||await get(api);
      if (!Array.isArray(data.features)) throw Error();
      cache.set(api,data);
      for (const {properties:p} of data.features) {
        if (p.CLIMATE_IDENTIFIER===station) byDay.set(p.LOCAL_DATE.slice(0,10),p);
      }
      message=byDay.size ? byDay.values().next().value.STATION_NAME+' ('+station+')' : 'No station records for these dates. Try another station.';
    } catch { message='Weather records could not load. The bus counts remain available. Retry with Compare dates or open Weather Archive.'; }
    if (id!==version) return;
    $('wx-status').textContent=message+' · '+from+' to '+through+' · up to 90 calendar days ending on the latest saved stop date.';
    const groups=['Measured '+label.toLowerCase(),'Zero '+label.toLowerCase(),'Trace','Unknown'].map(name=>({name,n:0,late:0,days:0}));
    const limit=Math.max(60,...selected.map(d=>Math.abs(d.summary?.median || 0)));
    const bars=[];
    const rows=selected.map(d=>{
      const p=byDay.get(d.day), value=reading(p,field), s=d.summary;
      const g=groups[value===null?3:value==='Trace'?2:value>0?0:1];
      if (s?.compared) { g.n+=s.compared; g.late+=s.late; g.days++; }
      const link='/transitreceipt/?'+new URLSearchParams({agency,entity,day:d.day,...d.comparison})+'#explorer';
      const delta=Number.isFinite(s?.median) ? (s.median>0?'+':'')+(s.median/60).toFixed(2) : '—';
      if (s?.compared && Number.isFinite(s.median)) {
        const width=50*Math.abs(s.median)/limit;
        const side=s.median<0?'right':'left';
        const colour=s.median<0?'#17696b':'#a44219';
        const timing=s.median===0?'on time':delta+' min '+(s.median<0?'early':'late');
        bars.push(`<div class="timing"><a href="${link}">${d.day}</a>
          <span class="axis" aria-hidden="true"><i style="${side}:50%;width:${width}%;background:${colour}"></i></span>
          <span>${timing} · ${value??'unknown'}${typeof value==='number'?' '+unit:''}</span></div>`);
      }
      return `<tr><th scope="row"><a href="${link}">${d.day}</a></th><td>${value??'—'}${value!==null&&p?.[field+'_FLAG']==='E'?' (est.)':''}</td><td>${s?.compared??'—'} / ${s?.visits??'—'}</td><td>${s?.compared?s.early+' / '+s.equal+' / '+s.late:'—'}</td><td>${delta}</td></tr>`;
    });
    const [wet,dry]=groups;
    const total=groups.reduce((n,g)=>n+g.n,0);
    const describe=g=>g.name+' · '+(g.n?rate(g.late,g.n)+' late ('+g.late+'/'+g.n+' visits on '+g.days+' date'+(g.days===1?'':'s')+')':'no comparable visits');
    showComparison(!total?'Arrival timing is unknown for this stop and period.':
      wet.n && dry.n ? describe(wet)+' / '+describe(dry) : 'There is no two-way weather comparison for this selection.',
      !total?'No visits have both a timetable and a matching sighting. Predictions alone cannot tell us when a bus arrived. Try a Halifax stop.':
      (wet.n && dry.n?'Compare the number of visits and days before drawing conclusions. ':describe(wet)+'. '+describe(dry)+'. ')+
      'Late means a sighting after the scheduled time, even by seconds. '+(groups[2].n+groups[3].n)+' visits with trace or unknown weather stay separate.');
    $('wx-result').innerHTML=`<p><a href="${archive}">Open these dates in Weather Archive</a> · <a href="${api}">Station records (JSON)</a></p>
      <h3>Share of matched visits running late</h3>
      <div class="grid">${groups.filter((g,i)=>i<2||g.n).map(g=>`<div class="panel"><strong>${g.name}${g.n?' · '+rate(g.late,g.n):''}</strong>
        ${g.n?`<progress style="width:100%" aria-label="${g.name}, share late" max="${g.n}" value="${g.late}"></progress><div>${g.late} of ${g.n} late across ${g.days} date${g.days===1?'':'s'}</div>`:'<div>No matched visits</div>'}</div>`).join('')}</div>
      <p>${groups.slice(0,2).every(g=>g.n)?'Check the sample sizes before comparing percentages.':'There are too few matched records to compare measured and zero days here. Try a different stop, station or measure.'} Trace and unknown readings stay separate. A zero applies only to the selected measure.</p>
      ${bars.length?`<h3>How many minutes early or late?</h3>
      <p>Each bar shows the median difference for one day at this stop. Early is left of zero and late is right. Both sides span ${(limit/60).toFixed(2)} minutes. The last reading is daily ${label.toLowerCase()}. Dates without a median appear only in the table.</p>
      <div class="panel">${bars.join('')}</div>`:''}
      <details ${total?'open':''}><summary>All sampled dates and links to Transit Receipt</summary>
      <p>Negative minutes mean early and positive minutes mean late. A dash means the value is unavailable. Estimated weather totals are included and marked.</p>
      <div style="overflow:auto" tabindex="0" role="region" aria-label="Daily bus and weather records"><table><thead><tr><th>Local date</th><th>${label} (${unit})</th><th>Matched / predicted visits</th><th>Early / exact / late</th><th>Median minutes</th></tr></thead><tbody>${rows.join('')}</tbody></table></div></details>`;
  }
  async function init() {
    root.textContent='Loading sampled bus stops…';
    catalog=await get('/transitreceipt/data/browse.json');
    root.innerHTML=`<form id="wx-form"><div class="grid"><label>Bus stop <select id="bus-stop"></select></label>
      <label>Climate station ID <input id="wx-id" list="wx-list" maxlength="7" required><datalist id="wx-list"></datalist></label>
      <label>Daily measure <select id="wx-metric"></select></label></div>
      <p>Choose a station below or enter a climate ID from <a href="/weatherarchive/">Weather Archive</a>.</p>
      <div id="wx-presets" style="display:flex;gap:.5rem;flex-wrap:wrap"></div><p><button>Compare dates</button></p></form>
      <p id="wx-status" role="status"></p><div id="wx-result"></div>`;
    const stops=Object.values(catalog.agencies).flatMap(a=>Object.entries(a.stops).filter(([,s])=>s.days.length).map(([id,s])=>({
      id,name:a.name+' · '+s.name,count:s.days.reduce((n,d)=>n+(d.summary?.compared||0),0)
    }))).sort((a,b)=>b.count-a.count);
    $('bus-stop').replaceChildren(...stops.map(s=>new Option(s.name,s.id)));
    $('wx-metric').replaceChildren(...Object.entries(fields).map(([id,[label]])=>new Option(label,id)));
    choose('bus-stop',params.get('stop')); choose('wx-metric',params.get('metric')); stations(params.get('station'));
    $('bus-stop').onchange=()=>{stations();show();};
    $('wx-metric').onchange=show;
    $('wx-id').oninput=()=>{version++;showComparison('');$('wx-result').replaceChildren();$('wx-status').textContent='Select Compare dates to use this station.';};
    $('wx-form').onsubmit=e=>{e.preventDefault();show();};
    await show();
  }
  init().catch(()=>{root.textContent='The stop archive is unavailable. Open Transit Receipt above or reload to try again.';});
})();
