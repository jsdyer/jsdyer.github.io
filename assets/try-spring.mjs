// Four synthetic pitches. No audio context is created until the visitor presses Play.
const $ = id => document.getElementById('sp-' + id);
const calendars = JSON.parse($('calendars').textContent);
const signs = [...$('board').querySelectorAll('[data-sign]')];
const pitches = {ice:261.63, frog:329.63, bloom:392, leaf:523.25};
const ink = {ice:'#a8ebee', frog:'#ffe08d', bloom:'#ffbfa9', leaf:'#c9eb90'};
const label = kind => signs.find(button => button.dataset.sign === kind).querySelector('span').textContent;
const species = name => name.split(', ').reverse().join(' ');
const nameOf = kind => kind === 'ice' ? 'Ice off' : species(events[kind].name) + ' · ' + label(kind);
const format = new Intl.DateTimeFormat('en-CA', {month:'short',day:'numeric',timeZone:'UTC'});
const day = value => format.format(Date.UTC(2000,0,value)).replace('.', '');
const date = value => value % 1 ? day(Math.floor(value)) + ' / ' + day(Math.ceil(value)) : day(value);
const delay = (kind, seq) => revealed ? (events[kind].day - events[seq[0]].day) / 14 : seq.indexOf(kind) * .45;
const keys = Object.keys(calendars);
let events, picks, revealed, audio, playing;
const rounds = keys.flatMap(key => Array.from({length:calendars[key].count}, (_,i) => key + '-' + (i+1)));
const roundID = () => $('place').value + '-' + $('round').value;

function chart(seq) {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('viewBox', '0 0 400 158');
  function mark(tag, values, parent = svg) {
    const node = document.createElementNS(ns, tag);
    for (const [key,value] of Object.entries(values)) node.setAttribute(key, value);
    parent.append(node);
    return node;
  }
  for (const y of [22,56,90,124]) mark('path',{d:'M14 '+y+'h372',stroke:'#8ea9aa'});
  if (!revealed) {
    for (let i = seq.length; i < 4; i++) {
      const cx = 28+i*344/3;
      mark('circle',{cx,cy:73,r:18,fill:'#163e4d',stroke:'#96bbbc','stroke-dasharray':'5 3'});
      mark('text',{x:cx,y:79,'text-anchor':'middle',fill:'#d6efef','font-size':18}).textContent=i+1;
    }
  }
  const duration = seq.length && delay(seq.at(-1), seq);
  for (const [i, kind] of seq.entries()) {
    const x = revealed ? (duration ? 28 + 344*delay(kind,seq)/duration : 200) : 28+i*344/3;
    const y = 124 - 34*Object.keys(pitches).indexOf(kind);
    const g = mark('g', {'data-voice':kind});
    mark('circle',{cx:x,cy:y,r:16,fill:'#163e4d',stroke:ink[kind],'stroke-width':2},g);
    mark('use',{href:'/assets/cab-spring.svg#sp-'+kind,transform:'translate('+(x-13)+' '+(y-13)+') scale(.40625)'},g);
  }
  if (revealed) {
    for (const [kind, edge] of [[seq[0],'start'], [seq.at(-1),'end']]) {
      if (!duration && edge==='end') continue;
      mark('text',{x:duration ? (edge==='start' ? 12:388) : 200,y:157,'text-anchor':duration ? edge:'middle',
        fill:'#f5f9f4','font-size':16}).textContent=date(events[kind].day);
    }
  }
  $('notes').replaceChildren(svg);
}

function stop() {
  if (playing) {
    for (const t of playing.timers) clearTimeout(t);
    for (const voice of playing.voices) {
      voice.stop();
      voice.disconnect();
    }
    playing = null;
  }
  for (const el of $('board').querySelectorAll('.sp-lit')) el.classList.remove('sp-lit');
  $('play').textContent = revealed ? 'Play dates' : 'Play my tune';
}

async function play() {
  if (playing) { stop(); return; }
  const run = playing = {timers:[], voices:[]};
  $('play').textContent = 'Stop';
  const seq = order();
  let sound = $('sound').checked;
  $('audio').textContent = '';
  if (sound) {
    try {
      audio ??= new (window.AudioContext || window.webkitAudioContext)();
      await audio.resume();
    } catch {
      sound = false;
      $('audio').textContent = 'Sound is unavailable. Follow the highlighted notes instead.';
    }
  }
  if (playing !== run) return;
  const start = sound ? audio.currentTime + .05 : 0;
  for (const kind of seq) {
    const offset = delay(kind, seq);
    if (sound) {
      const voice = audio.createOscillator(), gain = audio.createGain(), t = start + offset;
      voice.frequency.value = pitches[kind];
      gain.gain.setValueAtTime(0,t);
      gain.gain.linearRampToValueAtTime(.14,t+.015);
      gain.gain.exponentialRampToValueAtTime(.0001,t+.53);
      voice.connect(gain).connect(audio.destination);
      voice.start(t);
      voice.stop(t+.55);
      run.voices.push(voice);
    }
    const targets = $('board').querySelectorAll('[data-voice="'+kind+'"],[data-sign="'+kind+'"]');
    for (const [after,on] of [[0,true],[430,false]]) {
      run.timers.push(setTimeout(()=>targets.forEach(el=>el.classList.toggle('sp-lit',on)),offset*1000+after+50));
    }
  }
  run.timers.push(setTimeout(stop, delay(seq.at(-1),seq)*1000+650));
}

function order() {
  return revealed ? [...picks].sort((a,b)=>events[a].day-events[b].day) : picks;
}

function draw() {
  stop();
  const seq = order();
  const complete = picks.length===4;
  $('head').textContent = revealed ? 'Recorded dates' : 'Your tune';
  $('hint').textContent = revealed ? 'The numbers show your picks. See the recorded order below.' :
    'Guess the order of the median dates. Tap each sign from earliest to latest. Tap again to undo.';
  $('status').textContent = revealed ?
    (events[seq[3]].day-events[seq[0]].day)+' days from the first median to the last.' :
    seq.length ? seq.map(k=>label(k)).join(' → ') : 'Your first pick sets the opening note.';
  for (const button of signs) {
    const kind = button.dataset.sign, index = picks.indexOf(kind);
    button.querySelector('strong').textContent = kind==='ice' ? 'Water bodies' : species(events[kind].name);
    button.querySelector('b').textContent = index < 0 ? '' : index + 1;
    button.setAttribute('aria-pressed', String(index >= 0));
    button.disabled = revealed;
  }
  $('check').hidden = revealed;
  $('check').disabled = !complete;
  $('play').disabled = !seq.length;
  $('reset').disabled = !seq.length;
  $('reset').textContent = revealed ? 'Try again' : 'Clear';
  $('result').hidden = !revealed;
  $('audio').textContent = '';
  chart(seq);
}

function reveal() {
  if (picks.length!==4) return;
  revealed = true;
  draw();
  const actual = order();
  const score = actual.filter((k,i)=>events[k].day===events[picks[i]].day).length;
  const tied = new Set(actual.map(k=>events[k].day)).size < 4;
  $('score').textContent = (score===4 ? 'All four in order!' : score+' of 4 in the right spot.') +
    (tied ? ' Tied dates count in either order.' : '');
  const rows = actual.map((kind,i)=>{
    const {day, n} = events[kind];
    const li = document.createElement('li');
    li.dataset.voice = kind;
    const when = document.createElement('a');
    const [a,year] = $('place').value.split('-');
    when.href = '/springclock/#'+new URLSearchParams({kind, name:events[kind].name, a, b:'solo', year});
    when.setAttribute('aria-label',date(day)+' · check '+nameOf(kind)+' in Spring Clock');
    when.textContent = date(day);
    const name = document.createElement('span');
    name.textContent = nameOf(kind);
    const count = document.createElement('small');
    count.textContent = n + ' site-days';
    const pick = document.createElement('b');
    pick.textContent = (day === events[picks[i]].day ? '✓ ' : '') + 'Your pick '+(picks.indexOf(kind)+1);
    li.append(when, name, count, pick);
    return li;
  });
  $('ledger').replaceChildren(...rows);
  $('score').focus({preventScroll:true});
  $('result').scrollIntoView({block:'nearest'});
}

function load(id) {
  const cut = id.lastIndexOf('-');
  const key = id.slice(0,cut), index = Number(id.slice(cut+1));
  const entry = calendars[key];
  $('place').value = key;
  $('round').replaceChildren(...Array.from({length:entry.count}, (_,i)=>new Option((i+1)+' of '+entry.count,String(i+1))));
  $('round').value = index;
  let slot = index-1;
  events = {};
  for (const [kind,choices] of Object.entries(entry.groups)) {
    events[kind] = choices[slot%choices.length];
    slot = Math.floor(slot/choices.length);
  }
  $('record').href = '/springclock/#view=calendar&place='+key.split('-')[0]+'&year='+entry.year;
  $('copied').textContent = '';
  picks = [];
  revealed = false;
  draw();
}
function select(id) {
  history.replaceState(null,'','#'+id);
  load(id);
}
for (const button of signs) button.addEventListener('click',()=>{
  const kind = button.dataset.sign;
  picks = picks.includes(kind) ? picks.filter(k=>k!==kind) : [...picks,kind];
  draw();
});
$('place').onchange = ()=>select($('place').value+'-1');
$('round').onchange = ()=>select(roundID());
$('next').onclick = ()=>{
  const others = rounds.filter(r=>r!==roundID());
  select(others[Math.floor(Math.random()*others.length)]);
};
$('check').onclick = reveal;
$('reset').onclick = ()=>{
  load(roundID());
  signs[0].focus();
};
$('url').onclick = async ()=>{
  const url = new URL(location.href);
  url.hash = roundID();
  try {
    await navigator.clipboard.writeText(url.href);
    $('copied').textContent = 'Copied. This round opens without your picks.';
  } catch {
    $('copied').textContent = url.href;
  }
};
$('sound').onchange = stop;
$('play').onclick = play;
function openRound() {
  const id = location.hash.slice(1);
  load(rounds.includes(id) ? id : 'NS-2004-1');
}
window.addEventListener('hashchange',openRound);
window.addEventListener('pagehide',stop);
openRound();
$('board').hidden = false;
