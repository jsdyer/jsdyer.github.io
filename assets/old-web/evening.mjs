import {choose,routeChoice} from './choices.mjs'
import {FIRST,LAST,advance,clock,duration,era,eveningLink,fold,formatTime,lineOptions,localities,rateLabel,rooms,session,startTransfer,startingTown,trackBytes,yearOf} from './evening-model.mjs'

const $=id=>document.getElementById(id)
const make=(tag,cls,...children)=>{
  const e=document.createElement(tag)
  if(cls)e.className=cls
  for(const child of children)if(child!=null&&child!==false)e.append(child)
  return e
}
const div=(cls,...x)=>make('div',cls,...x)
const p=(...x)=>make('p','',...x)
const small=(...x)=>make('p','ev-note',...x)
const heading=(...x)=>make('h3','',...x)
const strong=(...x)=>make('strong','',...x)
const a=(href,title)=>{
  const link=make('a','',title)
  link.href=href
  if(!href.startsWith('#')){link.target='_blank';link.rel='noopener noreferrer'}
  return link
}
const cite=(url,source)=>a(url,source+' ↗')
const button=(txt,fn,cls='')=>{
  const b=make('button',cls,txt)
  b.type='button';b.onclick=fn
  return b
}
const controls=(...x)=>div('ev-controls',...x)
const primary=(txt,fn)=>button(txt,fn,'ev-primary')
const box=(...x)=>div('ev-box',...x)
const money=n=>'$'+Number(n).toFixed(2)
const count=n=>n.toLocaleString('en-CA')
const source=(name)=>new URL('./data/'+name+'.json',import.meta.url)
const cache=new Map()
async function get(name){
  if(!cache.has(name))cache.set(name,fetch(source(name),{credentials:'omit',referrerPolicy:'no-referrer'})
    .then(r=>{if(!r.ok)throw Error('Missing '+name);return r.json()})
    .catch(e=>{cache.delete(name);throw e}))
  return cache.get(name)
}
export async function edition(y){
  const supplement=y===2015?'evening-folders':y>=2016&&y<=2025?'evening-coverage':y===2026?'evening-broadband':''
  const [fido,isps,stops,stats,stories,country,extra]=await Promise.all([
    'evening-fido','evening-providers','evening-stops','canada-stats','canada-stories','canada',supplement
  ].map(n=>n?get(n):null))
  return {fido,isps,stops,stats,stories,country,extra}
}
let s,data,towns,token=0,tickId,dialId,tones,player,lastTick,pace=15
function stop(){
  clearInterval(tickId);clearTimeout(dialId)
  if(tones){tones.close().catch(()=>{});tones=null}
  player?.pause()
  if(s?.bulletin)URL.revokeObjectURL(s.bulletin)
}
function record(label){s.log.push([clock(s.seconds),label])}
function pass(seconds){
  const before=s.transfer?.left
  advance(s,seconds)
  if(before&&s.transfer.left===0){
    $('evAnnounce').textContent='Transfer complete. '+s.transfer.name
    if(s.call==='pending'){s.call=null;$('evCall').replaceChildren()}
    if(s.step===4||s.step===5)display()
  }
  update()
}
function update(){
  $('evClock').textContent=clock(s.seconds)
  $('evOnline').textContent=s.finished?'Signed off':s.online?'Connected':s.joined?'Line free':'Offline'
  $('evOnline').classList.toggle('connected',s.online)
  $('evLine').textContent=rateLabel(s.kbps)
  for(const b of $('evTabs').children){
    const i=+b.dataset.step
    b.disabled=(!s.online&&i>0&&i<5)||(!s.joined&&i===5)||s.finished
    b.setAttribute('aria-pressed',String(i===s.step))
    b.classList.toggle('ev-done',s.done.has(i))
  }
  const file=s.transfer
  $('evTask').hidden=!file||s.finished
  if(file){
    $('evTaskTitle').textContent=!file.left?'Transfer complete':file.paused?'Transfer paused':'Receiving '+file.name
    $('evProgress').value=(file.total-file.left)/file.total
    $('evRemain').textContent=!file.left?count(file.size)+' bytes':formatTime(file.left)+' left'
    $('evFinish').disabled=file.paused||!s.online
    $('evFinish').hidden=!file.left
  }
}
function frame(){
  const now=performance.now(),dt=(now-lastTick)/1000
  lastTick=now
  if(!s||!s.online||s.finished||document.hidden)return
  pass(Math.min(dt,2)*pace)
}
function showStep(i){
  if(s.finished||dialId||(!s.online&&i!==0&&i!==5))return
  s.step=i;display(true)
}
function connect(){
  if(dialId||s.online)return
  // Filtering can select a single result without firing the city menu.
  // Wait until the visitor actually connects to that result.
  if(!s.joined&&fold($('evFind').value))choose('evening',s.y,s.town.id)
  const modem=s.kbps<=56
  const status=$('evDialStatus')
  const btn=$('evConnect')
  btn.disabled=$('evRate').disabled=true
  for(const b of $('evTabs').children)b.disabled=true
  status.textContent=modem?'Dialling…':'Opening connection…'
  const delay=modem?2700:650
  if(modem&&$('evSound').checked){
    try{
      const audio=tones=new AudioContext()
      audio.resume().catch(()=>{})
      const beep=(at,len,hz,last=hz,shape='sine')=>{
        const t=audio.currentTime+at, o=audio.createOscillator(), v=audio.createGain()
        o.type=shape;o.frequency.setValueAtTime(hz,t);o.frequency.exponentialRampToValueAtTime(last,t+len)
        v.gain.setValueAtTime(0,t);v.gain.linearRampToValueAtTime(.045,t+.007)
        v.gain.linearRampToValueAtTime(.035,t+len-.007);v.gain.linearRampToValueAtTime(0,t+len)
        o.connect(v).connect(audio.destination);o.start(t);o.stop(t+len)
      }
      for(const h of [350,440])beep(0,.24,h)
      for(let i=0;i<7;i++){
        beep(.32+i*.115,.09,[697,770,852][i%3]);beep(.32+i*.115,.09,[1209,1477,1336,1336][i%4])
      }
      beep(1.14,.43,2100);beep(1.6,.34,850,1870,'triangle')
      for(let j=0;j<22;j++)beep(1.97+.03*j,.029,500+(293*j)%1477,1560,'sawtooth')
    }catch{status.textContent='Connecting without sound…'}
  }
  dialId=setTimeout(()=>{
    dialId=null
    if(tones){tones.close().catch(()=>{});tones=null}
    if(s.finished)return
    advance(s,modem?36:3)
    s.online=s.joined=true;s.joins++;s.done.add(0)
    if(s.transfer?.left)s.transfer.paused=false
    record((modem?'Dialled in':'Connected')+' at '+rateLabel(s.kbps))
    lastTick=performance.now()
    if(!tickId)tickId=setInterval(frame,300)
    showStep(s.joins===1?1:4)
  },delay)
}
function trace(){
  const {town:t,y}=s
  const cards=[]
  for(const provider of t.providers)
    cards.push(box(strong(provider.provider),p(provider.note),cite(provider.url,provider.source)))
  if(t.fido){
    const [n,rate,board]=t.fido, k=data.fido.dates.findIndex(d=>d.startsWith(String(y)))
    cards.push(box(strong('FidoNet · '+data.fido.dates[k]),
      p(n+' public '+(n===1?'listing':'listings')+' in this sample.'+(board?' One was '+board+'.':'')+
        (rate?' The most common listed modem capability among usable records was '+rateLabel(rate/1000)+'.':'')),
      small('Bulletin boards could be dialled directly. Directory entries do not establish local internet service or the speed you would get.'),
      controls(cite('https://nodelist.fidonet.cc/nodelists','FidoNet archive'),
        t.atlas&&a('/bbsatlas/#a='+t.atlas+'&b=world&from='+Math.max(1986,y-1)+'&to='+Math.max(1987,y),'BBS Atlas →'))))
  }
  if(t.folder){
    const [path,links,hosts]=t.folder
    cards.push(box(strong('Directory Days · '+data.extra.date),
      p('DMOZ filed '+count(links)+' links on '+count(hosts)+' distinct hostnames in this locality folder. A website could be hosted elsewhere.'),
      a('/webhistory/directorydays/#place='+encodeURIComponent(path),'Open the directory →')))
  }
  if(t.coverage.length){
    const areaName={large:'Large urban centre',medium:'Medium centre',small:'Small centre',rural:'Rural'}
    const group=box(strong('50/10 Mbps with unlimited data'),
      p('Estimated share of dwellings with access, by part of the census subdivision. Your street could differ.'))
    for(const {area,code,pct} of t.coverage){
      group.append(p(a('/telecompulse/?province='+t.region+'&area='+code+'-'+area,
        areaName[area.split('-')[0]]+(area.endsWith('-reserve')?' · reserve area':'')+' · '+code),
        ' — '+pct+'%'))
    }
    group.append(cite(data.extra.source,'CRTC · coverage table 9 (ZIP)'));cards.push(group)
  }
  for(const q of t.quotes)cards.push(box(strong('50/10 Mbps · '+q.market+' survey'),
    p(q.n+' local '+(q.n===1?'quote':'quotes')+' from '+money(q.low)+(q.high!==q.low?' to '+money(q.high):'')+' per month.'),
    cite(data.extra.prices,'CRTC · price survey (ZIP)')))
  if(t.cell){
    const {lat,lon,distance,band}=t.cell
    cards.push(box(strong('50/10 Mbps · '+data.extra.date),
      p('The closest mapped grid centre was '+distance+' km from this community point. The reported household coverage band in that cell was '+band+'. An address can differ.'),
      controls(a('/broadbandatlas/#'+new URLSearchParams({region:t.region,q:t.label.slice(0,-4),radius:15,lat,lon,report:1}),'Explore the map →'),
        cite(data.extra.source,'ISED · broadband data'))))
  }
  if(t.stops.length){
    const v=t.stops[0]
    cards.push(box(strong(v.title),p(v.headline+(/[.?!]$/.test(v.headline)?' ':'. ')+v.body),cite(v.url,v.source)))
  }
  return cards
}
function line(){
  const {town:t,y,kbps}=s,modem=kbps<=56
  const documented=t.providers.find(v=>v.speed===kbps)
  const info=trace()
  const choice=make('select');choice.id='evRate';choice.disabled=s.joined||!!dialId
  for(const k of lineOptions(t,y))choice.add(new Option(rateLabel(k)+(k<=56?' · modem':' · broadband'),k))
  choice.value=String(kbps)
  choice.onchange=()=>{s.kbps=+choice.value;setLink();display();$('evRate').focus({preventScroll:true})}
  const sound=make('input');sound.type='checkbox';sound.id='evSound';sound.checked=s.sound||false
  sound.onchange=()=>{s.sound=sound.checked}
  const status=small(s.online?'Connected':s.joined?'Call finished. The line is free again.':'Simulation only. No number is dialled.')
  status.id='evDialStatus'
  const go=primary(s.online?'Open messages →':s.joined?'Reconnect':modem?'Dial in':'Connect',()=>s.online?showStep(1):connect())
  go.id='evConnect';go.disabled=!!dialId
  const unavailable=t.cell?.band==='0%'||t.coverage.length>0&&t.coverage.every(row=>row.pct===0)
  const top=div('ev-connect',
    div('ev-label',(y<1990?'Local bulletin board':y<1994?'Early networks':'Evening access')+' / '+y),
    heading(t.label),
    small(documented?'Recorded by '+documented.provider+' for this year.':t.fido?.[1]===kbps*1000?
      'Try the modal modem rate from the local directory. Actual calls varied.':
      'You choose the simulated speed. Local records below describe what was documented.'),
    unavailable&&small('The local record shows zero coverage at 50/10 Mbps. Faster lines here are hypothetical.'),
    make('label','',s.joined?'Your line':'Line speed',choice),
    modem&&!s.online&&make('label','ev-sound',sound,'Play the modem sounds'),controls(go,status))
  return div('ev-column',top,...info)
}
function localMessage(){
  const t=s.town
  if(t.providers.length)return t.providers[0].note
  if(t.fido)return t.fido[0]+' local FidoNet '+(t.fido[0]===1?'entry appears':'entries appear')+' in this year’s directory.'+(t.fido[2]?' Look for '+t.fido[2]+'.':'')
  if(t.quotes.length)return 'The survey found a 50/10 Mbps plan here at '+money(t.quotes[0].low)+' a month. Want to compare notes?'
  if(t.folder)return 'The local web directory has '+t.folder[1]+' links across '+t.folder[2]+' hostnames. How many would you recognize?'
  if(t.cell)return 'The nearby coverage map puts household access to 50/10 Mbps in the '+t.cell.band+' band. That’s for the grid cell, so your street could differ.'
  if(t.coverage.length)return 'The local coverage report has '+t.coverage.length+' area '+(t.coverage.length===1?'entry':'entries')+'. Try the Line tab to check them.'
  return t.stops[0].body
}
function inbox(){
  const {y}=s
  const home=data.stats.find(r=>r.key==='activity-email'&&r.values[y]!=null)
  const mail=[
    ['Robin',s.kbps<=56?'Are you tying up the line?':'You’re online!',
      s.kbps<=56?'I’ll call later. If you start a long transfer, leave a little time for the rest of us.':'I sent you a few things for tonight. Have a look when you get a chance.',
      ['I’ll leave time for a call.','Meet me in chat.']],
    ['Local desk','News from '+s.town.label,localMessage(),['Thanks for the tip.','I’ll check the local records.']],
    ['Lee',y<1996?'New files on the board':'A track to try',
      y<1996?'I put a little reading material in Files. You can save a copy before you log off.':
      'Try Aurora Loop in Music. You can leave it transferring while you browse. Let me know how long it takes on your line.',
      ['I’ll try it.',y<1996?'I’ll read it tonight.':'Let’s talk after I listen.']]
  ]
  const view=div('ev-column',heading((y<1990?'Local messages':'Inbox')+' · '+(3-s.reads.size)+' unread'),
    small('Recreated messages. All replies stay in this session.'))
  mail.forEach(([from,title,body,replies],i)=>{
    const b=button((s.reads.has(i)?'✓  ':'●  ')+from+'   /   '+title,()=>{
      if(!s.reads.has(i)){s.reads.add(i);pass(120);record('Read '+from+'’s message');s.done.add(1)}
      s.message=i;display()
    },'ev-mail')
    b.setAttribute('aria-expanded',String(s.message===i));view.append(b)
    if(s.message===i){
      const article=box(strong(from+' · '+title),p(body))
      if(s.responses.has(i))article.append(small('Your local reply · '+s.responses.get(i)))
      else article.append(controls(...replies.map(answer=>button(answer,()=>{
        s.responses.set(i,answer);pass(120);record('Replied to '+from+' in the simulation');display()
      }))))
      if(i===1)article.append(button('See local sources',()=>showStep(0)))
      if(i===2)article.append(button('Open '+rooms(y)[4],()=>showStep(4)))
      view.append(article)
    }
  })
  if(home)view.append(small('In '+y+', '+home.values[y]+'% of Canadian households used email from home in a typical month. ',cite(home.url,home.source)))
  view.append(controls(primary(y<1990?'Read the board →':y<1993?'Explore the network →':'Browse the web →',()=>showStep(2)),
    button('Start a transfer',()=>showStep(4))))
  return view
}
function stops(){
  const {town,y}=s
  const featured=town.stops.concat(data.stops.filter(v=>v.year===y&&!town.stops.includes(v)))
  const entries=data.stories.concat(data.country.music).filter(v=>v.year===y).map(r=>({
    title:r.title,headline:r.title,body:r.body,source:r.source,url:r.url
  }))
  return featured.concat(entries)
}
function browse(){
  const all=stops(),v=all[s.board]
  const y=s.y
  const pick=make('select');pick.id='evDest'
  all.forEach((r,i)=>pick.add(new Option((s.opened.has(i)?'✓ ':'')+(i+1)+' · '+r.title,i)))
  pick.value=s.board
  const go=n=>{s.board=n;display()}
  pick.onchange=()=>go(+pick.value)
  const dates=data.country.browsers[y], browser=dates&&Object.values(dates)[0]
  const title=y<1990?'Bulletin menu':y<1993?'Network directory':browser?browser[0]+' · reconstructed reader':'Canadian web desk'
  const visit=box(div('ev-label',v.city||'Canada · '+y),heading(v.headline),p(v.body))
  if(s.opened.has(s.board))visit.append(div('ev-answer',v.reveal||'Clipping filed. You can reopen its source below.'),cite(v.url,v.source))
  else visit.append(primary(v.action||'Save this clipping',()=>{
    s.opened.add(s.board);s.done.add(2);pass(240);record('Visited '+v.title);display()
  }))
  const more=controls(button('← Previous',()=>go((s.board+all.length-1)%all.length)),
    button('Next stop →',()=>go((s.board+1)%all.length)),button('Meet in chat',()=>showStep(3)))
  const view=div('ev-column',strong(title),make('label','',all.length+' dated stops',pick),visit,more,
    small('Recreated from dated accounts. Some stops describe events elsewhere in Canada. The source links open outside the simulation.'))
  if(browser)view.append(a('/webhistory/browserwars/#left='+browser[2]+'&right=ie-8&feature=border-radius&prefix=1','Try '+browser[0]+' in Browser Wars →'))
  return view
}
function chat(){
  const title=s.y<1990?'Local operator':s.y<2006?'#canada · evening room':'Group chat · Canada'
  const log=div('ev-chat',p('Lee > Good evening, '+s.town.label+'!'))
  for(const [q,r] of s.chat)log.append(p('You > '+q),p('Lee > '+r))
  const stat=data.country.itu[0]?.values[s.y],pkg=data.country.packages[s.y]
  const choices=[
    ['What’s going on locally?',localMessage()],
    ['How big is the network?',stat!=null?'About '+stat.toLocaleString('en-CA',{maximumFractionDigits:2})+'% of people in Canada used the internet this year, by the ITU estimate.':
     s.town.fido?'The local FidoNet snapshot lists '+s.town.fido[0]+' entries. The number of callers is a different question.':'There’s no national internet-use figure in this edition for '+s.y+'.'],
    ['What should I grab?',pkg?'Try '+pkg.title+'. The archived package is '+count(pkg.size)+' bytes.':s.y<1996?'Grab the bulletin in Files. You can read it offline.':'Try Aurora Loop. On this line the model puts it at '+formatTime(duration(trackBytes,s.kbps))+'.']
  ]
  const options=controls()
  for(const [q,r] of choices)if(!s.chat.some(pair=>pair[0]===q))
    options.append(button(q,()=>{s.chat.push([q,r]);pass(180);s.done.add(3);record('Chatted with Lee');display()}))
  return div('ev-column',heading(title),small('Scripted conversation · no other person is connected.'),log,options,
    controls(primary('Open '+rooms(s.y)[4]+' →',()=>showStep(4)),button('Back to messages',()=>showStep(1))))
}
function files(){
  const list=[]
  if(s.y>=1996)list.push({name:'Aurora Loop.mp3',size:trackBytes,type:'song',
    note:'An original 2 min 08 s synth track made for this simulation. The 128 kbps MP3 is playable when the timer finishes.'})
  const pkg=data.country.packages[s.y]
  if(pkg)list.push({name:pkg.file,size:pkg.size,type:'archive',pkg,
    note:pkg.title+' · Tucows record dated '+pkg.date+'. Time the archived bytes. The software itself stays in the archive.'})
  if(!s.bulletin){
    const content=[s.town.label+' / '+s.y,'Compiled for An Evening Online · CoolCode.ca',localMessage(),
      ...stops().map(v=>[v.headline,v.body,v.reveal,v.source,v.url].filter(Boolean).join('\r\n'))].join('\r\n\r\n')
    const blob=new Blob([content],{type:'text/plain;charset=utf-8'})
    s.bulletin=URL.createObjectURL(blob);s.bulletinSize=blob.size
  }
  list.push({name:'CANADA'+String(s.y).slice(-2)+'.TXT',size:s.bulletinSize,type:'bulletin',
    note:'A new text digest of the local record, Canadian stories and sources for '+s.y+'.'})
  return list
}
function transfers(){
  const current=s.transfer
  const view=div('ev-column',heading(s.y<1996?'File area':'Transfer queue'),
    small('Start a transfer and keep exploring. Only one file uses the line at a time. The model uses 90% of the selected rate.'))
  const items=files()
  for(const entry of items){
    const {name,size,note,type,pkg}=entry
    const card=box(strong(name),p(note),
      small(count(size)+' bytes · '+formatTime(duration(size,s.kbps))+' at '+rateLabel(s.kbps)))
    if(s.saved.has(name)){
      card.append(strong('Received ✓'))
      if(type==='song'){
        if(!player){
          player=make('audio');player.controls=true;player.preload='none'
          player.src=new URL('./aurora-loop.mp3',import.meta.url).href
          player.setAttribute('aria-label','Play Aurora Loop')
        }
        const save=a(player.src,'Save original MP3 ↓');save.download='Aurora Loop.mp3'
        card.append(player,save)
      }
      if(type==='bulletin'){
        const save=a(s.bulletin,'Save bulletin ↓');save.download=name;card.append(save)
      }
    }else if(current?.left&&current.name===name){
      card.append(controls(button(current.paused?'Resume':'Pause',()=>{current.paused=!current.paused;display()}),
        button('Cancel transfer',()=>{s.transfer=null;if(s.call==='pending')s.call=null;display()}),button('Browse while waiting',()=>showStep(2))))
    }else{
      const b=primary('Start transfer',()=>{
        startTransfer(s,entry)
        if(!s.call&&s.kbps<=56&&s.transfer.total>30)s.call='pending'
        display()
      })
      b.disabled=!!current?.left;card.append(b)
    }
    if(pkg)card.append(a('/sharewareshelf/#'+new URLSearchParams({item:pkg.item,edition:pkg.edition,file:pkg.file,...([14.4,28.8,33.6,53.2,56,128,1500].includes(s.kbps)?{speed:s.kbps}:{}),eff:90}),'Inspect the file with Shareware Shelf’s own speed presets →'))
    view.append(card)
  }
  view.append(controls(button('Check messages',()=>showStep(1)),button('Review the evening →',()=>showStep(5))))
  return view
}
function phone(){
  return div('ev-phone',strong('Someone needs the phone'),
    p('Give up the line for ten minutes? Your transfer can resume after a new call.'),
    controls(button('Keep downloading',()=>{if(!s.transfer?.left||s.finished)return;s.call='busy';record('Kept the phone line busy');display()}),
      button('Let them call',()=>{
        if(!s.transfer?.left||s.finished)return
        s.call='shared';s.online=false;s.transfer.paused=true;record('Freed the line for a call')
        advance(s,600);showStep(0)
      })))
}
function receipt(){
  const active=s.transfer?.left>0
  const log=make('ol','ev-log')
  for(const [time,what] of s.log)log.append(make('li','',strong(time),make('span','',what)))
  const r=div('ev-column',heading(s.finished?'Good night, '+s.town.label:'Your evening so far'),
    p('7:00 pm – '+clock(s.seconds)+' · '+s.y+' · '+rateLabel(s.kbps)),
    div('ev-summary',div('',strong(formatTime(s.connected)),' online'),div('',strong(count(s.bytes)),' bytes received'),
      div('',strong(String(s.reads.size)),' messages read'),div('',strong(String(s.opened.size)),' stops explored')),
    log,small('The clock includes simulated reading, chat and connection time. Transfers run in the background.'))
  if(!s.finished){
    if(active)r.append(small('Signing off now cancels the unfinished transfer.'))
    r.append(controls(primary(active?'Cancel transfer & sign off':'Sign off',()=>{
      s.online=false;s.finished=true;s.done.add(5);record('Signed off')
      if(s.transfer?.left)s.transfer=null
      player?.pause();clearInterval(tickId);clearTimeout(dialId);display(true)
    }),button('Keep exploring',()=>showStep(s.online?1:0))))
  }else{
    r.append(controls(primary('Replay this evening',()=>reset()),
      button('Try another year',()=>{$('evYear').focus();$('evening').scrollIntoView()}),
      button('Save evening log',()=>{
        const blob=new Blob([[s.town.label+' · '+s.y+' · simulated evening',rateLabel(s.kbps),...s.log.map(v=>v.join('  ')),count(s.bytes)+' bytes received','CoolCode.ca / '+location.href].join('\n')],{type:'text/plain'})
        const url=URL.createObjectURL(blob),file=a(url,'Save')
        file.download='coolcode-evening-'+s.y+'.txt';file.click();setTimeout(()=>URL.revokeObjectURL(url),2000)
      })))
  }
  return r
}
function display(focus=false){
  const screen=$('evContent')
  const view=[line,inbox,browse,chat,transfers,receipt][s.step]()
  screen.replaceChildren(view)
  $('evWindowTitle').textContent=rooms(s.y)[s.step]+'  /  '+s.town.label
  $('evCall').replaceChildren(...(s.call==='pending'&&s.transfer?.left>0&&!s.finished?[phone()]:[]))
  $('evSetup').hidden=s.joined&&!s.finished
  $('evChange').hidden=!$('evSetup').hidden
  $('evPace').disabled=s.finished
  update()
  if(focus){
    $('evWindowTitle').focus({preventScroll:true})
    const top=$('evConsole').getBoundingClientRect().top
    if(top<0||top>innerHeight*.48)$('evConsole').scrollIntoView({block:'start'})
  }
}
function setLink(){
  const hash=eveningLink(s.y,s.town.id,s.kbps)
  history.replaceState(null,'',hash)
  const place=s.town.atlas?'&place='+s.town.atlas:''
  $('evCanada').href='#canada='+s.y+place
  $('evCanada').textContent='Canada in '+s.y+' →'
  $('evCopy').textContent='Copy setup link'
}
function reset(t=s.town,k=s.kbps){
  if(!t)return
  stop();tickId=dialId=player=null
  s=session(+$('evYear').value,t,k)
  $('evTabs').replaceChildren(...rooms(s.y).map((title,i)=>{
    const b=button(title,()=>showStep(i))
    b.dataset.step=i;return b
  }))
  $('evAnnounce').textContent=''
  $('evConfirm').hidden=true
  $('evConsole').dataset.era=era(s.y)
  $('evConsole').dataset.region=['NL','PE','NS','NB'].includes(t.region)?'east':
    ['NT','YT','NU'].includes(t.region)?'north':['AB','MB','SK'].includes(t.region)?'prairie':'west'
  $('evDate').textContent=t.label+'  /  '+s.y
  setLink()
  display()
}
function filterTowns(preferred){
  const code=$('evRegion').value,search=fold($('evFind').value),select=$('evCity')
  const results=towns.filter(t=>(!code||t.region===code)&&fold(t.label).includes(search))
  const first=results.find(v=>v.id===preferred)||results[0]
  const subset=results.slice(0,200)
  if(first&&!subset.includes(first))subset.unshift(first)
  select.replaceChildren(...subset.map(t=>new Option(t.label,t.id)))
  $('evCount').textContent=count(towns.length)+(towns.length===1?' place':' places')+' in '+$('evYear').value+
    (results.length===towns.length&&results.length===subset.length?'':' · '+

    (results.length>subset.length?'Showing '+subset.length+' of '+count(results.length)+'. Type to narrow the list.':count(results.length)+' match'+(results.length===1?'':'es')))
  select.disabled=!first
  if(first)select.value=first.id
  $('evConsole').hidden=$('evJump').hidden=$('evTools').hidden=!first
  if(first&&(!s||first.id!==s.town.id||s.y!==+$('evYear').value)){
    reset(first,lineOptions(first,+$('evYear').value)[0])
  }
}
function startYear(y,city){
  const key=eveningLink(y,city)
  if(location.hash===key)syncEvening(key.slice(1))
  else location.hash=key
}
export function syncEvening(hash){
  if(hash&&!/^(evening|canada|q|year|c|order)=/.test(hash)&&hash!=='browse')return false
  const active=hash.startsWith('evening='),version=++token
  stop();s=null;tickId=dialId=player=null
  $('evening').hidden=!active
  if(!active)return false
  const args=new URLSearchParams(hash),y=yearOf(args.get('evening'))
  const wanted=args.get('city')
  const loading=$('evLoading')
  $('evConsole').hidden=$('evSetup').hidden=$('evChange').hidden=$('evConfirm').hidden=true
  $('evTools').hidden=true
  loading.hidden=false
  loading.textContent='Opening the local records…'
  $('evTitle').focus({preventScroll:true})
  $('evening').scrollIntoView()
  function fail(message){
    loading.replaceChildren(message,' ',button('Open 1999',()=>startYear(1999)),button('Try again',()=>syncEvening(hash)))
  }
  if(!y){fail('Choose a recorded year between '+FIRST+' and '+LAST+'.');return true}
  edition(y).then(d=>{
    if(version!==token)return
    data=d;towns=localities(data,y)
    if(!towns.length)throw Error('Empty year')
    const t=startingTown(towns,y,wanted)
    $('evYear').value=y
    $('evFind').value=''
    $('evRegion').replaceChildren(new Option('All regions',''),...Array.from(new Set(towns.map(t=>t.region))).sort().map(r=>new Option(r,r)))
    const rates=lineOptions(t,y),k=+args.get('line')
    reset(t,rates.includes(k)?k:rates[0])
    filterTowns(t.id)
    const match=!wanted||wanted===t.id||'city'+fold(wanted)===t.id
    routeChoice('evening',y,wanted&&match?t.id:null)
    $('evHint').textContent=match?'': 'No matching record for that place in '+y+'. Showing '+t.label+' instead.'
    loading.hidden=true
    $('evTools').hidden=false
    $('evening').scrollIntoView()
  }).catch(e=>{if(version===token)fail('The local records could not be loaded.')})
  return true
}
export function initialiseEvening(){
  for(let y=FIRST;y<=LAST;y++)$('evYear').add(new Option(y,y))
  $('evYear').onchange=()=>startYear(+$('evYear').value,s?.town.id)
  $('evCity').onchange=()=>{
    const t=towns.find(t=>t.id===$('evCity').value)
    $('evHint').textContent=''
    if(t){
      reset(t,lineOptions(t,s.y)[0])
      choose('evening',s.y,t.id)
    }
  }
  $('evFind').oninput=$('evRegion').onchange=()=>{
    $('evHint').textContent=''
    filterTowns(s?.town.id)
  }
  $('evJump').onclick=()=>{$('evConsole').scrollIntoView();$('evRate')?.focus({preventScroll:true})}
  $('evChange').onclick=()=>{$('evConfirm').hidden=false;$('evRestart').focus()}
  $('evRestart').onclick=()=>{reset();$('evYear').focus()}
  $('evCancel').onclick=()=>{$('evConfirm').hidden=true;$('evChange').focus()}
  $('evPace').onchange=()=>{pace=+$('evPace').value;lastTick=performance.now()}
  $('evFinish').onclick=()=>{if(s.transfer?.left&&s.online&&!s.transfer.paused){pass(s.transfer.left);showStep(4)}}
  $('evShowFile').onclick=()=>showStep(s.online?4:0)
  $('evCopy').onclick=async()=>{
    const url=new URL(eveningLink(s.y,s.town.id,s.kbps),location.href)
    try{await navigator.clipboard.writeText(url.href);$('evCopy').textContent='Setup copied!'}
    catch{window.prompt('Copy this setup link',url.href)}
  }
  document.addEventListener('visibilitychange',()=>{lastTick=performance.now()})
}
