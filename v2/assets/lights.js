(() => {
  const panel = document.getElementById('dd-lights');
  const field = name => panel.querySelector('#lh-' + name);
  const data = JSON.parse(field('data').textContent);
  const slider = field('time'), play = field('play');
  const side = [field('left'), field('right')];
  const ns = 'http://www.w3.org/2000/svg';
  const seconds = value => Number(value.toFixed(2)).toString();
  let clock = Number(slider.value), frame = null, anchor;
  function timing(light) {
    const svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('viewBox', '0 0 30 1');
    svg.setAttribute('preserveAspectRatio','none');
    svg.setAttribute('aria-hidden','true');
    for (let start = 0; start < 30; start += light.period) {
      let t = start;
      for (const [index,length] of light.durations.entries()) {
        if (t < 30 && index % 2 === 0) {
          const bar = document.createElementNS(ns, 'rect');
          for (const [key,value] of Object.entries({x:t,y:0,width:Math.min(length,30-t),height:1,fill:light.tint})) bar.setAttribute(key,value);
          svg.append(bar);
        }
        t += length;
      }
    }
    const cursor = document.createElementNS(ns, 'line');
    cursor.setAttribute('y1',0); cursor.setAttribute('y2',1); cursor.setAttribute('class','lh-cursor'); svg.append(cursor);
    return svg;
  }
  function chosen() { return side.map(select => data[select.value]); }
  function showTime() {
    const stamp = seconds(clock);
    slider.value = clock; slider.setAttribute('aria-valuetext',stamp+' seconds');
    field('seconds').value = stamp+' s';
    const descriptions = chosen().map((light,i) => {
      let phase = clock % light.period, lit = true;
      for (const length of light.durations) {
        if (phase < length - 1e-8) break;
        phase -= length; lit = !lit;
      }
      const id = i ? 'b' : 'a', state = lit ? 'Lit' : 'Dark';
      field('beacon-'+id).dataset.on = String(lit);
      field('status-'+id).textContent = light.colour+' · '+state;
      const cursor = field('timings').children[i].querySelector('line');
      cursor.setAttribute('x1',clock); cursor.setAttribute('x2',clock);
      return light.name+' is '+state.toLowerCase();
    });
    field('desc').textContent = 'At '+stamp+' seconds '+descriptions.join(' and ')+'.';
  }
  function stop() {
    if (frame !== null) cancelAnimationFrame(frame);
    frame = null; play.textContent = clock >= 30 ? 'Replay' : 'Play';
  }
  function selectLights() {
    stop();
    chosen().forEach((light,i) => {
      const id = i ? 'b' : 'a', row = field('timings').children[i];
      row.querySelector('span').textContent = light.period+' s cycle';
      row.querySelector('svg').replaceWith(timing(light));
      const beacon = field('beacon-'+id);
      beacon.style.color = light.tint;
      beacon.querySelector('.lh-halo').setAttribute('fill','url(#lh-glow-'+light.colour.toLowerCase()+')');
      const a = field('source-'+id);
      a.href = 'https://coolcode.ca/lightkeeper/records/'+side[i].value.replaceAll('.','-d-')+'/';
      a.textContent = light.name+' in Lightkeeper';
      const official = field('official-'+id);
      official.href = light.official;
      official.textContent = 'Coast Guard table · LL '+light.number;
      const phases = light.durations.map((duration,j)=>duration+' s '+(j%2===0?'lit':'dark')).join(', ');
      const method = light.rhythm==='Iso' ? ' (equal halves of the published isophase cycle)' : '';
      field('proof-'+id).textContent = light.name+' · LL '+light.number+' · '+phases+method+'. Section edition '+light.edition+'.';
    });
    showTime();
  }
  function tick(now) {
    clock = Math.min(30,Math.floor((now-anchor)/50)*.05);
    showTime();
    if (clock >= 30) stop();
    else frame = requestAnimationFrame(tick);
  }
  play.addEventListener('click',() => {
    if (frame !== null) return stop();
    if (clock >= 30) clock=0;
    anchor = performance.now()-clock*1000; play.textContent='Pause';
    frame = requestAnimationFrame(tick);
  });
  for (const select of side) {select.disabled=false; select.addEventListener('change',selectLights);}
  slider.disabled=false; play.disabled=false;
  slider.addEventListener('input',() => {clock=slider.valueAsNumber;stop();showTime();});
  document.getElementById('data-desk')?.addEventListener('exhibitchange',stop);
  document.addEventListener('visibilitychange',() => {if(document.hidden) stop();});
  selectLights();
})();
