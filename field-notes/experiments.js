// Each story uses its own frozen, unquoted extracts from the download section.
const panel = document.getElementById('experiment');
export const $ = id => document.getElementById(id);
export const numbers = n => n.toLocaleString('en-CA');
export async function rows(file,columns) {
  const response=await fetch(file+'.csv');
  if(!response.ok)throw Error(file);
  const [header,...lines]=(await response.text()).trimEnd().split(/\r?\n/);
  const fields=header.split(',');
  const keys=columns.split(' ');
  if(!keys.every(k=>fields.includes(k))||!lines.length)throw Error(header);
  return lines.map(line=>{
    const values=line.split(',');
    if(line.includes('"')||values.length!==fields.length)throw Error(file);
    return Object.fromEntries(keys.map(k=>[k,values[fields.indexOf(k)]]));
  });
}
export async function mount(draw) {
  const body=panel.querySelector('.lab-body');
  try {
    await draw(body);
    document.querySelector('.lab-jump').hidden=false;
  } catch {
    body.textContent='The records could not load. Check the source table below or reload to try again.';
  }
  panel.hidden=false;
  if(location.hash==='#experiment')panel.scrollIntoView({block:'start'});
}

// The slider is always the source of truth, including manual steps during a replay.
export function replay(range,button,draw,interval) {
  let timer,started=false;
  const stop=()=>{
    clearInterval(timer);
    timer=null;
    button.textContent=+range.value>=+range.max?'Replay':started?'Resume':'Play';
  };
  const seek=i=>{range.value=i;stop();draw();};
  button.onclick=()=>{
    if(timer){stop();return;}
    if(range.value===range.max)range.value=range.min;
    draw();
    started=true;
    button.textContent='Pause';
    timer=setInterval(()=>{
      range.value=+range.value+1;
      draw();
      if(range.value===range.max)stop();
    },interval);
  };
  range.oninput=()=>seek(range.value);
  document.addEventListener('visibilitychange',()=>{if(document.hidden)stop();});
  window.addEventListener('pagehide',stop);
  return seek;
}
