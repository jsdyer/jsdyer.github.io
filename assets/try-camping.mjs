const $ = name => document.getElementById('cmp-' + name);
const {groups, start} = JSON.parse($('data').textContent);
const kits = {all:'Tents and RVs', Tent:'Tents', RV:'RVs'};
const holiday = day => day.slice(5,7) === '08' ? 'Natal Day' : 'Labour Day';
const label = day => holiday(day) + ' ' + day.slice(0,4);
const days = n => n === 1 ? '1 day' : n + ' days';
const dateFormat = new Intl.DateTimeFormat('en-CA',{month:'short',day:'numeric',timeZone:'UTC'});
const before = (date, n) => dateFormat.format(Date.parse(date) - 86400000*n);
const choices = [...document.querySelectorAll('[data-park]')];
const sample = arr => arr[Math.floor(Math.random() * arr.length)];
const maxRounds = 5;
const keys = Object.keys(groups);
let pair, locked, score=[];
const node = (tag,text) => Object.assign(document.createElement(tag),{textContent:text});

function progress() {
  const correct = score.filter(Boolean).length;
  $('stamps').replaceChildren(...Array.from({length:maxRounds},(_,i)=>{
    const s = node('b', i>=score.length ? i+1 : score[i]?'✓':'×');
    s.setAttribute('aria-hidden','true');
    if (i<score.length) s.className=score[i]?'cmp-hit':'cmp-miss';
    else if (i===score.length && !locked) s.className='cmp-now';
    return s;
  }));
  $('score').textContent = correct+' of '+score.length+' correct';
  if(!score.length) $('score').textContent = 'Five rounds';
  return correct;
}

function show(next,focus=true){
  pair=next;
  const [key, ...names]=pair;
  const [date,kit]=key.split('/');
  locked=false;
  $('game').hidden=false;
  $('result').hidden=true;
  $('tie').hidden=false;
  $('custom').open=false;
  progress();
  $('title').textContent='Round '+(score.length+1)+' · '+label(date);
  $('when').textContent=kits[kit]+' arriving '+before(date,3)+' or '+before(date,2)+'. Which park had the longer gap between booking and arrival? Compare the medians.';
  choices.forEach((btn,i)=>{
    btn.disabled=false;
    btn.removeAttribute('data-result');
    btn.replaceChildren(node('strong',names[i]),node('span',groups[key][names[i]][0]+' bookings'));
  });
  fillPicker();
  const link = new URL(location.href);
  link.hash=new URLSearchParams({week:key,a:names[0],b:names[1]});
  $('link').href=link.href;
  if(focus) {
    history.replaceState(null,'',link);
    $('title').focus({preventScroll:true});
    $('title').scrollIntoView({block:'nearest'});
  }
}

function answer(pick){
  if(locked)return;
  locked=true;
  const [key,...names]=pair;
  const [date,equipment]=key.split('/');
  const medians=names.map(p=>groups[key][p][1]);
  const delta=medians[0]-medians[1];
  const winner=delta===0?2:delta>0?0:1;
  const hit=winner===pick;
  score.push(hit);
  const correct=progress();
  const last=score.length===maxRounds;
  choices.forEach((btn,i)=>{
    btn.disabled=true;
    btn.dataset.result=winner===2 || winner===i ? 'win':'other';
  });
  $('tie').hidden=true;
  $('verdict').textContent=(hit?'Right! ':'')+(winner===2?'A tie at '+days(medians[0])+'.':names[winner]+' by '+days(Math.abs(delta))+'.');
  $('insight').textContent=winner===2 ? 'The middle booking was just as far ahead at both parks.' :
    'For a Friday arrival, those lead times would mean booking on '+before(date,medians[0]+3)+' at '+names[0]+' and '+before(date,medians[1]+3)+' at '+names[1]+'.';
  $('bars').replaceChildren();
  names.forEach((p,i)=>{
    const link=node('a',p+' · '+days(medians[i])+' ahead');
    link.href='/campcalendar/weekends/?'+new URLSearchParams({park:p,name:holiday(date),year:date.slice(0,4),equipment});
    const mark=node('span','');
    mark.style.setProperty('--lead',(100*medians[i]/Math.max(1,...medians))+'%');
    $('bars').append(link,mark);
  });
  $('next').textContent= last ? correct+' / '+maxRounds+' · Play again' : 'Next pair →';
  $('result').hidden=false;
  $('verdict').focus({preventScroll:true});
  $('result').scrollIntoView({block:'nearest'});
}

function options(id, values, title, value) {
  $(id).replaceChildren(...values.map(v=>new Option(title(v),v)));
  if (values.includes(value)) $(id).value=value;
}
function fillPicker(change='') {
  const [key,a,b]=pair;
  const [date,kit]=key.split('/');
  if(!change) options('date',[...new Set(keys.map(k=>k.split('/')[0]))].reverse(),label,date);
  if(!change || change==='date') options('kit',Object.keys(kits).filter(k=>groups[$('date').value+'/'+k]),k=>kits[k],change?$('kit').value:kit);
  const parks=Object.keys(groups[$('date').value+'/'+$('kit').value]);
  if(change!=='a') options('a',parks,x=>x,change?$('a').value:a);
  options('b',parks.filter(p=>p!==$('a').value),x=>x,change?$('b').value:b);
}
for(const id of ['date','kit','a']) $(id).onchange=()=>fillPicker(id);
$('set').onclick=()=>{
  score=[];
  show([$('date').value+'/'+$('kit').value,$('a').value,$('b').value]);
};
$('next').onclick=()=>{
  if(score.length===maxRounds) score=[];
  const key=sample(keys.filter(k=>k!==pair[0]));
  const list=Object.keys(groups[key]);
  const a=sample(list);
  show([key,a,sample(list.filter(b=>b!==a))]);
};
choices.forEach((btn,i)=>btn.onclick=()=>answer(i));
$('tie').onclick=()=>answer(2);
function load() {
  const params=new URLSearchParams(location.hash.slice(1));
  const [k,a,b]=['week','a','b'].map(name=>params.get(name));
  const valid=Object.hasOwn(groups,k) && a!==b && [a,b].every(p=>Object.hasOwn(groups[k],p));
  score=[];
  show(valid?[k,a,b]:start,false);
}
addEventListener('hashchange',()=>{if(location.hash.startsWith('#week='))load()});
load();
