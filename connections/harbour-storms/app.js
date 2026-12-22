(() => {
  const root=document.querySelector('#explorer');
  const $=id=>document.getElementById(id);
  const utc=ms=>new Date(ms).toISOString().replace('.000Z','Z');
  const stamp=ms=>utc(ms).slice(0,16).replace('T',' ');
  const metres=v=>v===null?'—':(v>0?'+':'')+v.toFixed(3);
  const local=new Intl.DateTimeFormat('en-CA',{timeZone:'America/Halifax',month:'short',day:'numeric',hour:'2-digit',minute:'2-digit',hourCycle:'h23'});
  function hourly(event) {
    const gauge=event.stations.find(s=>s.code==='00491');
    const rows=[];
    for(let t=Date.parse(event.start),i=0;t<Date.parse(event.end);t+=3600000,i+=4) {
      const samples=gauge.differences.slice(i,i+4);
      const available=samples.filter(Number.isFinite);
      const peak=available.length?Math.max(...available):null;
      rows.push({t,peak,instant:peak===null?null:t+samples.indexOf(peak)*900000,n:available.length});
    }
    return rows;
  }
  function parse(text,rows) {
    const known=new Set(rows.map(r=>utc(r.t))), counts=new Map();
    for(const [index,raw] of text.trim().split(/\r?\n/).entries()) {
      const line=raw.trim();
      if(!line || /^hour_utc[,\t]crossings$/i.test(line)) continue;
      const cells=line.split(/[,\t]/).map(s=>s.trim());
      const [hour,n]=cells;
      if(cells.length!==2 || !known.has(hour) || counts.has(hour) || (n!=='' && (!/^\d+$/.test(n)||!Number.isSafeInteger(Number(n)))))
        throw Error('Check row '+(index+1)+'. Use one UTC hour from the template per row and a whole count or blank.');
      counts.set(hour,n===''?null:Number(n));
    }
    return counts;
  }
  async function init() {
    root.textContent='Loading Halifax gauge readings…';
    const response=await fetch('/stormtracks/data/harbours.json',{signal:AbortSignal.timeout(15000)});
    if(!response.ok) throw Error();
    const data=await response.json();
    root.innerHTML=`<label>Storm <select id="storm-choice"></select></label>
      <p id="gauge-summary"></p><p><a id="peak-link">Replay the peak in Storm Tracks</a> · <a href="https://tides.gc.ca/en/stations/00491">Bedford Institute gauge</a> · <a href="/harbournow/?harbour=halifax">Recent Halifax vessel observations</a></p>
      <section class="storm-dial" aria-labelledby="storm-title">
        <h3 id="storm-title">One storm, hour by hour</h3>
        <p>Tap the chart or move the slider. Each bar shows the largest measured difference from predicted tide in one hour. Stripes mark missing hours.</p>
        <svg viewBox="0 0 600 242" id="storm-track" role="img" aria-label="Hourly differences from predicted tide, in metres"></svg>
        <label for="storm-hour">Explore the hours in Halifax time</label>
        <input id="storm-hour" type="range" min="0" value="0">
        <output id="storm-focus" for="storm-hour"></output>
        <div class="storm-actions"><button type="button" id="storm-prev">−1 hour</button><button type="button" id="storm-next">+1 hour</button><button type="button" id="storm-best">Peak</button></div>
        <a id="storm-sample">Replay this reading in Storm Tracks →</a>
      </section>
      <details class="panel"><summary>Add historical vessel counts from your own records</summary>
      <p><button id="blank-counts">Fill in the hourly template</button></p>
      <p>Enter total entries plus exits for each UTC hour after the comma. Leave gaps blank. Enter 0 only when you know there were no crossings. You can also paste two columns from a spreadsheet. Changing storms clears this input.</p>
      <label for="counts">UTC hour and crossings</label><textarea id="counts" rows="7" style="display:block;width:100%;max-width:100%;font:inherit" spellcheck="false"></textarea>
      <p><button id="apply-counts">Compare with water levels</button> <button id="clear-counts">Clear counts</button></p>
      <p>Counts stay in this tab and are excluded from the page link.</p><p role="status" id="count-message"></p></details>
      <h3>Hourly readings at Bedford Institute</h3><p id="coverage"></p>
      <p>Blue bars extend right for water above predicted tide. Orange bars extend left for water below. Follow a reading to inspect its exact time. Each row begins at the hour shown.</p>
      <div style="overflow:auto" tabindex="0" role="region" aria-label="Hourly water and vessel records"><table><thead><tr><th>Halifax time</th><th>UTC</th><th>Hourly peak (m)</th><th>Readings</th><th id="crossing-heading">Crossings supplied</th></tr></thead><tbody id="storm-rows"></tbody></table></div>`;
    const select=$('storm-choice');
    for(const [id,e] of Object.entries(data.storms)) if(e.stations.some(s=>s.code==='00491')) select.add(new Option(e.label+' · '+e.start.slice(0,4),id));
    const requested=new URLSearchParams(location.search).get('storm');
    if([...select.options].some(o=>o.value===requested)) select.value=requested;
    let rows,counts;
    const link=t=>'/stormtracks/#'+new URLSearchParams({storm:select.value,gauge:utc(t)});
    const slider=$('storm-hour'),chart=$('storm-track');
    function inspect(index){
      slider.value=index;
      const row=rows[+slider.value],count=counts.get(utc(row.t));
      const time=local.format(row.t);
      const sample=row.n?metres(row.peak)+' m at '+local.format(row.instant):'no reading';
      $('storm-focus').textContent=time+' hour · '+sample+' · '+row.n+'/4 samples'+
        (Number.isFinite(count)?' · '+count+' crossings supplied':'');
      slider.setAttribute('aria-valuetext',time+', '+sample);
      $('storm-prev').disabled=+slider.value===0;
      $('storm-next').disabled=+slider.value===rows.length-1;
      $('storm-sample').hidden=!row.n;
      if(row.n)$('storm-sample').href=link(row.instant);
      $('storm-cursor').setAttribute('x',78+Number(slider.value)*506/rows.length);
    }
    function draw(best,max){
      const width=506/rows.length;
      const bars=rows.map((row,i)=>{
        const x=78+i*width;
        if(!row.n)return '<rect x="'+x+'" y="22" width="'+width+'" height="180" fill="url(#storm-missing)"/>';
        const h=Math.max(1,Math.abs(row.peak)*90/max);
        return '<rect x="'+x+'" y="'+(row.peak>=0?112-h:112)+'" width="'+Math.max(.5,width-1)+'" height="'+h+'" fill="'+(row.peak>=0?'#83dfed':'#ffb16f')+'"/>';
      });
      chart.innerHTML='<defs><pattern id="storm-missing" width="8" height="8" patternUnits="userSpaceOnUse"><path d="M0 8L8 0" stroke="#b7d7ea"/></pattern></defs>'+
        '<path d="M78 22H584M78 112H584M78 202H584" stroke="#63889a"/>'+bars.join('')+
        '<rect id="storm-cursor" x="78" y="17" width="'+width+'" height="190" fill="#ffda6424" stroke="#ffda64" stroke-width="3"/>'+
        '<g font-size="20" fill="#fff"><text x="1" y="30">+'+max.toFixed(3)+'</text><text x="3" y="118">0 m</text><text x="1" y="206">−'+max.toFixed(3)+'</text>'+
        '<text x="78" y="235">'+local.format(rows[0].t)+'</text><text text-anchor="end" x="584" y="235">'+local.format(rows.at(-1).t)+'</text></g>';
      $('storm-best').disabled=!best;
      $('storm-best').onclick=()=>inspect(rows.indexOf(best));
      inspect(+slider.value);
    }
    slider.oninput=()=>inspect(+slider.value);
    $('storm-prev').onclick=()=>inspect(+slider.value-1);
    $('storm-next').onclick=()=>inspect(+slider.value+1);
    chart.onclick=e=>{
      const x=new DOMPoint(e.clientX,e.clientY).matrixTransform(chart.getScreenCTM().inverse()).x;
      if(x>=78&&x<=584)inspect(Math.floor((x-78)*rows.length/506));
    };
    function render() {
      const supplied=[...counts.values()].filter(Number.isFinite);
      const max=Math.max(0.001,...rows.map(r=>Math.abs(r.peak)));
      const best=rows.filter(r=>r.n).sort((a,b)=>b.peak-a.peak)[0];
      draw(best,max);
      showComparison(best ? select.selectedOptions[0].text+' · peak difference from predicted tide '+metres(best.peak)+' m' : 'No gauge readings for this storm.',
        supplied.length ? supplied.length+' of '+rows.length+' hours have crossing counts you supplied. Missing hours are unknown.' :
        'The chart shows water levels. Historical vessel traffic is unknown. Add hourly crossing counts below to compare the two.');
      $('crossing-heading').hidden=!supplied.length;
      $('coverage').textContent=supplied.length+' of '+rows.length+' hours have visitor-supplied crossing counts. A dash means unknown. Harbour Now’s recent vessel observations cannot fill historical gaps.';
      $('storm-rows').innerHTML=rows.map(r=>{
        const v=r.peak, count=counts.get(utc(r.t)), width=Math.abs(v)*50/max;
        const bar=`<span aria-hidden="true" style="display:block;position:relative;min-width:7rem;height:.65rem;background:linear-gradient(90deg,transparent 49.6%,#708090 49.6% 50.4%,transparent 50.4%)"><span style="position:absolute;left:${v<0?50-width:50}%;width:${width}%;height:100%;background:${v<0?'#bd6226':'#2788bc'}"></span></span>`;
        return `<tr><th scope="row">${local.format(r.t)}</th><td>${stamp(r.t)}</td><td>${v===null?'—':'<a href="'+link(r.instant)+'">'+metres(v)+'</a>'+bar}</td><td>${r.n} / 4</td><td ${supplied.length?'':'hidden'}>${count??'Unknown'}${count==null?'':'<progress style="width:100%" aria-label="Crossings" value="'+count+'" max="'+Math.max(1,...supplied)+'"></progress>'}</td></tr>`;
      }).join('');
    }
    function clear() {
      counts=new Map(); $('counts').value=''; $('count-message').textContent=''; render();
    }
    function change() {
      const event=data.storms[select.value];
      history.replaceState(null,'','?'+new URLSearchParams({storm:select.value})+location.hash);
      rows=hourly(event);
      const best=rows.filter(r=>r.n).sort((a,b)=>b.peak-a.peak)[0];
      slider.max=rows.length-1;
      slider.value=best?rows.indexOf(best):0;
      $('gauge-summary').textContent=(best?'The largest measured difference was '+metres(best.peak)+' m at '+local.format(best.instant)+' Halifax time ('+stamp(best.instant)+' UTC). ':'No readings available. ')+'Gauge data retrieved '+data.retrieved+'.';
      $('peak-link').href=best?link(best.instant):'/stormtracks/#storm='+encodeURIComponent(select.value);
      clear();
    }
    select.onchange=change;
    $('blank-counts').onclick=()=>{
      if($('counts').value.trim()) { $('count-message').textContent='Clear counts first to replace the current input.'; return; }
      $('counts').value=['hour_utc,crossings',...rows.map(r=>utc(r.t)+',')].join('\n');
      $('counts').focus();
    };
    $('apply-counts').onclick=()=>{
      try {
        counts=parse($('counts').value,rows); render();
        $('count-message').textContent=$('coverage').textContent;
      } catch(error) { $('count-message').textContent=error.message; }
    };
    $('counts').oninput=()=>{counts=new Map();render();$('count-message').textContent='Apply the edited counts to update the table.';};
    $('clear-counts').onclick=clear;
    change();
  }
  init().catch(()=>{root.textContent='The gauge archive could not load. Try Storm Tracks above or reload the page.';});
})();
