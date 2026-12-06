import {models} from './model.mjs';
const node=(tag,text)=>{const e=document.createElement(tag);e.textContent=text;return e;};
const sections=[...document.querySelectorAll('main section')];
for (const section of sections) {
  const form=section.querySelector('form'), output=section.querySelector('.exchange');
  const fields=[...form.querySelectorAll('input,select')];
  const result=node('h3',''), rows=node('ol',''), bars=node('div','');
  const controls=node('div',''), prev=node('button','← Previous'), next=node('button','Next →'), all=node('button','Show all');
  const status=node('span','');
  result.setAttribute('aria-live','polite');
  status.setAttribute('aria-live','polite');
  const start=node('button','Start at step 1');
  controls.append(start,prev,next,all,status);
  output.append(result,bars,rows,controls);
  let position=Infinity;
  function paint() {
    const entries=[...rows.children];
    entries.forEach((e,i)=>e.hidden=i>position);
    prev.disabled=position<=0;
    next.disabled=position>=entries.length-1;
    all.disabled=next.disabled;
    status.textContent=Math.min(position+1,entries.length)+' of '+entries.length+' steps visible';
  }
  start.onclick=()=>{position=0;paint();};
  prev.onclick=()=>{position=Math.min(position,rows.children.length-1)-1;paint();};
  next.onclick=()=>{position++;paint();};
  all.onclick=()=>{position=Infinity;paint();};
  function update() {
    const settings={};
    for (const f of fields) {
      settings[f.name]=f.type==='range'?f.valueAsNumber:f.value;
      if (f.type==='range') {
        const value=f.value+' '+f.dataset.unit;
        f.closest('label').querySelector('b').textContent=value;
        f.setAttribute('aria-valuetext',value);
      }
    }
    const data=models[section.id](settings);
    result.textContent=data.headline;
    bars.replaceChildren();
    if (data.bars) {
      const max=3*settings.rtt+settings.work;
      for (const [label,ms] of data.bars) {
        const line=node('div',label+' · '+ms+' ms'), bar=node('i','');
        bar.style.width=100*ms/max+'%';
        line.append(bar);bars.append(line);
      }
    }
    rows.replaceChildren(...data.rows.map(([at,who,what])=>{
      const li=node('li','');
      li.append(node('b',at),node('strong',who),node('p',what));return li;
    }));
    position=Infinity;paint();
  }
  form.oninput=update;
  form.onsubmit=e=>e.preventDefault();
  form.onreset=()=>requestAnimationFrame(update);
  form.querySelector('[data-preset]').onclick=e=>{
    for(const [key,value] of new URLSearchParams(e.currentTarget.dataset.preset)) form.elements[key].value=value;
    update();
  };
  update();form.hidden=output.hidden=false;
}
function choose(){
  const id=sections.some(s=>'#'+s.id===location.hash)?location.hash.slice(1):'dns';
  for(const s of sections)s.hidden=s.id!==id;
  for(const a of document.querySelectorAll('main nav a')) {
    if(a.hash==='#'+id)a.setAttribute('aria-current','true');else a.removeAttribute('aria-current');
  }
}
window.addEventListener('hashchange',choose);
choose();
