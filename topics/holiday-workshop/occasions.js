// Smaller occasions have the same deep links and in-tab state as the other activities.
(() => {
  const activities = window.HolidayActivities;
  const choose = items => items[Math.floor(Math.random()*items.length)];
  const shuffled = items => {
    const copy = [...items];
    for (let i=copy.length-1; i>0; i--) {
      const j = Math.floor(Math.random()*(i+1));
      [copy[i],copy[j]] = [copy[j],copy[i]];
    }
    return copy;
  };
  const answer = '<p class="answer" role="status"></p>';
  const print = '<button type="button" data-print>Print</button>';
  const button = (label,key,cls='') => '<button type="button" class="'+cls+'" data-'+key+'>'+label+'</button>';
  const dots = text => [...text].map(Number);
  // Uncontracted English alphabet. Dots 1–3 run down the left, 4–6 down the right.
  const alphabet = ['1','12','14','145','15','124','1245','125','24','245','13','123','134',
    '1345','135','1234','12345','1235','234','2345','136','1236','2456','1346','13456','1356'];
  const letters='abcdefghijklmnopqrstuvwxyz';

  activities.braille = panel => {
    panel.innerHTML='<div class="two"><div class="controls"><label>Choose a lowercase letter<select name="letter">'+
      [...letters].map(l=>'<option>'+l+'</option>').join('')+'</select></label>'+
      '<p>Dots 1, 2 and 3 run down the left. Dots 4, 5 and 6 run down the right.</p>'+
      '<div class="buttons">'+button('Try from memory','try','primary')+button('Show answer','show')+'</div>'+
      '<p class="hint">An introduction to single letters. English braille also uses contractions and other signs. See the <a href="https://www.cnib.ca/en/sight-loss-info/living-blindness/braille">CNIB braille guide</a>.</p></div>'+
      '<div class="paper"><div class="six-dots" role="group" aria-label="Braille cell">'+
      [1,2,3,4,5,6].map(n=>'<button type="button" aria-label="Dot '+n+'">'+n+'</button>').join('')+'</div>'+answer+'</div></div>';
    const sel=panel.querySelector('select'), cell=[...panel.querySelectorAll('.six-dots button')];
    const result=panel.querySelector('.answer');
    const pattern=()=>alphabet[sel.selectedIndex];
    function draw(code,preview=false){
      cell.forEach((b,i)=>b.setAttribute('aria-pressed',String(dots(code).includes(i+1))));
      const match=letters[alphabet.indexOf(code)];
      result.textContent=code===pattern()?(preview?'':'Correct · ')+sel.value+' uses '+(code.length===1?'dot ':'dots ')+dots(code).join(', '):
        (match?'That makes '+match+'. ':code?'Dots '+dots(code).join(', ')+'. ':'')+'Try making '+sel.value+'.';
    }
    cell.forEach((b,i)=>b.onclick=()=>draw(cell.map((item,j)=>
      (item.getAttribute('aria-pressed')==='true') !== (j===i) ? j+1 : '').join('')));
    sel.onchange=panel.querySelector('[data-show]').onclick=()=>draw(pattern(),true);
    panel.querySelector('[data-try]').onclick=()=>{
      sel.selectedIndex=(sel.selectedIndex+1+Math.floor(Math.random()*25))%26;
      draw('');
    };
    draw(pattern(),true);
  };

  // Store all solvable boards and a shortest solution. Only 512 switch sets exist.
  activities.logic = panel => {
    panel.innerHTML='<div class="two"><div class="controls"><p>Tap a window to switch it and the windows directly above, below, left and right. Diagonals stay put.</p>'+
      answer+'<div class="buttons">'+button('Hint','hint')+button('Start over','reset')+button('New puzzle','new','primary')+'</div></div>'+
      '<div class="windows-nine" role="group" aria-label="Nine windows"></div></div>';
    const board=panel.querySelector('.windows-nine'), msg=panel.querySelector('.answer');
    const all=511, moves=new Map(), flips=[];
    let start,state,count;
    for(let i=0;i<9;i++){
      const r=Math.floor(i/3),c=i%3;
      const b=document.createElement('button');
      b.type='button';
      b.setAttribute('aria-label','Row '+(r+1)+', column '+(c+1));
      b.onclick=()=>{state^=flips[i];count++;draw();};
      board.append(b);
      flips.push([i,i-3,i+3,c>0?i-1:-1,c<2?i+1:-1].filter(k=>k>=0&&k<9).reduce((mask,k)=>mask|(1<<k),0));
    }
    for(let mask=0;mask<=all;mask++){
      const keys=flips.map((v,i)=>i).filter(i=>mask&(1<<i));
      const layout=keys.reduce((s,i)=>s^flips[i],all);
      if(!moves.has(layout)||moves.get(layout).length>keys.length)moves.set(layout,keys);
    }
    function draw(){
      [...board.children].forEach((b,i)=>{
        b.setAttribute('aria-pressed',String(!!(state&(1<<i))));
        b.disabled=state===all;
      });
      panel.querySelector('[data-hint]').disabled=state===all;
      msg.textContent=state===all?'All nine lit in '+count+' moves!':
        count+(count===1?' move':' moves')+' · '+moves.get(state).length+' more at minimum.';
    }
    function reset(){state=start;count=0;draw();}
    function deal(){start=choose([...moves.keys()].filter(k=>k!==start&&[3,4,5].includes(moves.get(k).length)));reset();}
    panel.querySelector('[data-hint]').onclick=()=>{
      const b=board.children[moves.get(state)[0]];
      msg.textContent='Try '+b.getAttribute('aria-label').toLowerCase()+'.';
      b.focus();
    };
    panel.querySelector('[data-reset]').onclick=reset;
    panel.querySelector('[data-new]').onclick=deal;
    deal();
  };

  activities.literacy = panel => {
    const parts=[['A name','Sam'],['An animal','moose'],['A place','Halifax'],['A sound','Honk'],['Something to eat','blueberry pie']];
    panel.innerHTML='<div class="two"><div class="controls">'+parts.map(([title,sample],i)=>
      '<label>'+title+'<input name="word'+i+'" placeholder="'+sample+'" maxlength="38"></label>').join('')+
      '<div class="buttons">'+button('Read the story','read','primary')+button('Another ending','ending')+print+'</div></div>'+
      '<article class="paper tale"><h3>The last ferry</h3><p></p><p></p><p></p></article></div>';
    const lines=panel.querySelectorAll('article p'), controls=[...panel.querySelectorAll('input')];
    let ending=0;
    function draw(){
      const [name,animal,place,sound,snack]=controls.map((el,i)=>el.value.trim()||parts[i][1]);
      lines[0].textContent='The last ferry was leaving '+place+' when '+name+' heard a knock from the picnic basket. “'+sound+'! '+sound+'!”';
      lines[1].textContent='Out popped a tiny '+animal+' in a captain’s hat. “One ticket, please. I can pay in '+snack+'.”';
      lines[2].textContent=[
        '“One problem,” whispered '+name+'. “Who’s steering?” The '+animal+' pointed to the basket. A hundred little voices answered, “'+sound+'!”',
        'The ferry turned around. All the seagulls in '+place+' had heard the words “'+snack+'” and were waiting at the dock.',
        '“You’re hired,” said '+name+'. And that is how the '+animal+' became the first ferry captain to sleep in a picnic basket.'
      ][ending];
    }
    const tale=panel.querySelector('.tale');
    tale.tabIndex=-1;
    const read=()=>{draw();tale.focus();};
    panel.querySelector('[data-read]').onclick=read;
    panel.querySelector('[data-ending]').onclick=()=>{ending=(ending+1)%3;read();};
    panel.oninput=draw;
    draw();
  };

  function scene(panel,picture,fields,help=''){
    panel.innerHTML='<div class="two demo"><div class="controls">'+fields+answer+'</div>'+
      '<div class="illustration"><svg viewBox="0 0 500 300" role="img">'+picture+'</svg></div></div>'+help;
    return s=>panel.querySelector(s);
  }
  function slider(label,key,min,max,value){
    return '<div><label for="occasion-'+key+'">'+label+' <span class="setting"></span></label>'+
      '<input id="occasion-'+key+'" name="'+key+'" type="range" min="'+min+'" max="'+max+'" value="'+value+'"></div>';
  }
  function read($,key,units){
    const el=$('[name="'+key+'"]'), value=el.valueAsNumber;
    el.previousElementSibling.querySelector('span').textContent=value+units;
    el.setAttribute('aria-valuetext',value+units);
    return value;
  }
  activities.groundhog = panel => {
    const $=scene(panel,
      '<rect width="500" height="300" fill="#86c2d9"/><circle class="sun" r="27" fill="#ffeb97"/>'+
      '<path fill="#bad9e7" d="M0 151L58 107 146 143 250 84 373 159 453 118 500 145V300H0Z"/>'+
      '<path fill="#fff" d="M0 192Q125 149 260 177T500 170V300H0Z"/>'+
      '<ellipse cx="165" cy="217" rx="47" ry="11" fill="#573c43"/><ellipse class="shadow" cy="216" ry="10" fill="#48699c" opacity=".7"/>'+
      '<path class="ray" stroke="#ffdf6a" stroke-dasharray="6 5" stroke-width="3" fill="none"/>'+
      '<g fill="#7d4930"><ellipse cx="165" cy="192" rx="27" ry="31"/><circle cx="165" cy="170" r="26"/><circle cx="145" cy="153" r="9"/><circle cx="185" cy="153" r="9"/></g>'+
      '<ellipse cx="165" cy="182" rx="18" ry="14" fill="#e7bb80"/><path d="M161 184h8v8h-8z" fill="#fff"/><g fill="#231e1b"><circle cx="154" cy="165" r="3"/><circle cx="176" cy="165" r="3"/><ellipse cx="165" cy="176" rx="7" ry="5"/></g>'+
      '<g class="flag"><path d="M0 220V155" stroke="#594c49" stroke-width="4"/><path fill="#ba3534" d="M0 155h38l-11 11 11 11H0Z"/></g>',
      slider('Sun above the horizon','angle',15,75,50)+button('Move the flag','move'),
      '<p class="fine">We model a 30 cm groundhog on level snow. A low sun casts a long shadow. This is a geometry challenge, independent of any weather forecast.</p>');
    let target=75;
    function draw(){
      const angle=read($,'angle','°')*Math.PI/180, width=72/Math.tan(angle);
      $('.shadow').setAttribute('cx',165+width/2);
      $('.shadow').setAttribute('rx',width/2);
      const x=165-132*Math.cos(angle),y=144-132*Math.sin(angle);
      $('.sun').setAttribute('cx',x);$('.sun').setAttribute('cy',y);
      $('.ray').setAttribute('d','M'+x+' '+y+'L'+(165+width)+' 216');
      $('.flag').setAttribute('transform','translate('+(165+target*2.4)+' 0)');
      const len=Math.round(width/2.4);
      $('svg').setAttribute('aria-label','The flag is '+target+' cm from the groundhog.');
      $('.answer').textContent=len+' cm of shadow · '+(Math.abs(len-target)<=2?'On target!':'Aim for '+target+' cm.');
    }
    $('[data-move]').onclick=()=>{target=choose([15,25,35,50,65,75,90].filter(t=>t!==target));draw();};
    panel.oninput=draw;draw();
  };

  // Inline vector faces and picture clues also work on devices without an emoji font.
  function icon(name,art){
    return '<svg viewBox="0 0 100 100" role="img" aria-label="'+name+'">'+art+'</svg>';
  }
  const circle=(x,y,r,fill)=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+fill+'"/>';
  const path=(d,fill)=>'<path d="'+d+'" fill="'+fill+'"/>';
  const animals=[
    ['Bear','#915733',circle(23,26,15,'#713d2a')+circle(77,26,15,'#713d2a'),circle(50,66,17,'#ffd893')],
    ['Fox','#c94823',path('M15 47L6 6 50 27 94 6 85 47Z','#c94823'),path('M15 51L50 70 85 51 50 93Z','#fff2db')],
    ['Owl','#91603a',path('M13 9L50 26 87 9 84 55H16Z','#633720'),circle(33,47,16,'#ffeec0')+circle(67,47,16,'#ffeec0')+path('M41 58H59L50 75Z','#ffb94b')],
    ['Raccoon','#828f96',path('M13 45V9L50 29 87 9V45Z','#606974'),path('M15 38Q50 47 85 38L80 66 50 56 20 66Z','#26384b')+circle(50,69,13,'white')],
    ['Beaver','#b26d35',circle(21,37,10,'#7b3e26')+circle(79,37,10,'#7b3e26'),path('M39 62H61V89H39Z','white')+path('M49 64H51V89H49Z','#6c3414')],
    ['Hare','#9ea8b2',path('M25 37Q8 -20 43 10L48 36H52L58 10Q93 -20 75 37Z','#9ea8b2'),circle(39,68,12,'#fff')+circle(61,68,12,'#fff')]
  ].map(([name,col,ears,mask])=>icon(name,ears+circle(50,51,36,col)+mask+
    [33,67].map(x=>circle(x,47,7,'#172d38')+circle(x+2,45,2,'white')).join('')+
    (name==='Owl'?'':path('M42 59Q50 55 58 59L50 67Z','#351c22'))));

  activities.wildlife = panel => {
    panel.innerHTML='<div class="wild-cards"></div>'+answer+'<div class="buttons">'+button('Deal again','deal')+'</div>';
    const board=panel.querySelector('.wild-cards'), msg=panel.querySelector('.answer');
    let timer;
    function deal(){
      clearTimeout(timer);
      board.replaceChildren();
      let first,second,pairs=0,turns=0;
      const score=()=>{msg.textContent=pairs+' of 6 pairs · '+turns+(turns===1?' turn':' turns')+(pairs===6?' · Forest complete!':'');};
      const hide=b=>{b.textContent=b.dataset.number;b.classList.remove('turned');};
      function clear(){
        clearTimeout(timer);
        hide(first);hide(second);first=second=null;
      }
      shuffled([...animals,...animals]).forEach((face,i)=>{
        const b=document.createElement('button');
        b.type='button';b.dataset.number=i+1;hide(b);
        b.onclick=()=>{
          if(second)clear();
          if(first===b)return;
          b.innerHTML=face;b.classList.add('turned');
          if(!first){first=b;return;}
          turns++;
          if(first.innerHTML===b.innerHTML){
            pairs++;first.disabled=b.disabled=true;first=null;
          }else{second=b;timer=setTimeout(clear,1200);}
          score();
        };
        board.append(b);
      });
      score();
    }
    panel.querySelector('[data-deal]').onclick=deal;deal();
  };

  activities.fools = panel => {
    const rings=(x,r,gap)=>Array.from({length:6},(_,i)=>circle(x+gap*Math.cos(i*Math.PI/3),150+gap*Math.sin(i*Math.PI/3),r,'#57729e')).join('');
    const $=scene(panel,'<g class="rings">'+rings(126,38,80)+rings(368,13,52)+'</g>'+
      circle(126,150,30,'#c44217')+'<circle class="guess" cx="368" cy="150" fill="#c44217"/>',
      slider('Right disc','size',19,40,25)+button('Reveal sizes','reveal','primary')+button('Try again','reset'));
    let reveal=false;
    function draw(){
      const r=$('[name=size]').valueAsNumber;
      $('.guess').setAttribute('r',r);
      $('.rings').style.display=reveal?'none':'';
      $('svg').setAttribute('aria-label','Two orange discs, '+(reveal?'without surrounding circles.':'one surrounded by large circles and one by small circles.'));
      $('.answer').textContent=reveal?(r===30?'Exact match!':'Your right disc is '+Math.round(Math.abs(r-30)*100/30)+'% '+(r>30?'wider.':'narrower.')):'Trust your eyes, then reveal the sizes.';
      $('[data-reveal]').textContent=reveal?'Bring back the circles':'Reveal sizes';
    }
    $('[data-reveal]').onclick=()=>{reveal=!reveal;draw();};
    $('[data-reset]').onclick=()=>{reveal=false;$('[name=size]').value=choose([21,24,27,33,37]);draw();};
    panel.oninput=draw;draw();
  };

  activities.oceans = panel => {
    const $=scene(panel,'<rect width="500" height="300" fill="#96d3e7"/><rect y="71" width="500" height="229" fill="#15476a"/>'+
      '<path fill="#fcf1cc" d="M172 52H321L303 76H193Z"/><path fill="#bf4536" d="M215 52V25H273L303 52Z"/>'+
      '<g class="bottom"><path d="M0 -14L60 -34 123 -12 250 0 345 -16 425 -7 500 -30V260H0Z" fill="#428784"/></g>'+
      '<path stroke="#aed8ec" stroke-width="3" class="beam" fill="none" stroke-dasharray="8 6"/>'+
      '<circle class="pulse" fill="#ffe288" r="9" cx="226" cy="76"/>',
      slider('Echo time','delay',10,250,80)+button('Send a pulse','ping','primary'),
      '<p class="fine">We assume <a href="https://oceanservice.noaa.gov/facts/sound.html">1,500 metres per second in seawater</a>. Depth is half the round-trip distance. The pulse plays at one tenth speed. This is an illustration, unsuitable for navigation.</p>');
    let frame;
    function draw(play){
      cancelAnimationFrame(frame);
      const ms=read($,'delay',' ms'), depth=ms*.75, y=76+depth;
      $('.bottom').setAttribute('transform','translate(0 '+y+')');
      $('.beam').setAttribute('d','M226 76L250 '+y+' 274 76');
      const msg=(depth*2)+' m round trip · '+depth+' m deep';
      $('.answer').textContent=msg;
      $('svg').setAttribute('aria-label','Sounding below a boat. '+msg);
      function position(t){
        $('.pulse').setAttribute('cx',226+t*48);
        $('.pulse').setAttribute('cy',76+depth*(1-Math.abs(1-2*t)));
      }
      position(play?1:0);
      if(!play||matchMedia('(prefers-reduced-motion: reduce)').matches)return;
      const start=performance.now();
      function tick(now){
        const t=Math.min(1,Math.max(0,(now-start)/(ms*10)));
        position(t);
        if(t<1&&panel.isConnected)frame=requestAnimationFrame(tick);
      }
      frame=requestAnimationFrame(tick);
    }
    panel.oninput=()=>draw(false);$('[data-ping]').onclick=()=>draw(true);draw(false);
  };

  const star=path('M50 5L64 33 97 38 73 61 79 94 50 79 21 94 27 61 3 38 36 33Z','#eeae29');
  const clues=[
    ['Star',star,'Fish',path('M8 50Q38 3 75 42L96 20V80L75 58Q38 97 8 50Z','#237c92')+circle(28,46,5,'white'),'Starfish'],
    ['Sun',circle(50,50,40,'#eda724'),'Flower',Array.from({length:6},(_,i)=>circle(50+27*Math.cos(i*Math.PI/3),50+27*Math.sin(i*Math.PI/3),19,'#ba3b6b')).join('')+circle(50,50,20,'#f7cc51'),'Sunflower'],
    ['Snow', '<path d="M50 5V95M11 27L89 73M11 73L89 27M36 15L50 29 64 15M36 85L50 71 64 85" fill="none" stroke="#287dab" stroke-width="7"/>',
      'Ball',circle(50,50,41,'#d9513f')+path('M9 50Q50 35 91 50Q50 65 9 50Z','#fff'),'Snowball'],
    ['Butter',path('M4 64L32 28H94L70 64Z','#ffde70')+path('M4 64H70L94 28V49L70 85H4Z','#cd8a27'),
      'Fly',path('M49 50C-25 -12 8 95 49 50C125 -12 92 95 49 50','#80bec7')+circle(50,60,16,'#344c46')+circle(50,35,12,'#28333a'),'Butterfly'],
    ['Rain',circle(35,34,25,'#447594')+circle(63,38,23,'#447594')+path('M23 65H34L24 90H13ZM48 65H59L49 90H38ZM73 65H84L74 90H63Z','#309ecc'),
      'Bow',path('M45 50L9 16V84ZM55 50L91 16V84Z','#b33957')+circle(50,50,14,'#eb7755'),'Rainbow'],
    ['Book',path('M7 10H46L54 20 62 10H94V84H62L54 94 46 84H7Z','#297c65')+path('M50 17H57V90H50Z','white'),
      'Worm','<path d="M14 78Q7 43 41 63T77 23" stroke="#ae4369" stroke-width="17" stroke-linecap="round" fill="none"/>'+circle(78,23,12,'#be4f72')+circle(83,20,3,'white'),'Bookworm']
  ];
  activities.emoji = panel => {
    panel.innerHTML='<div class="rebus"></div><div class="buttons choices"></div>'+answer+button('Next clue','more','primary');
    const box=panel.querySelector('.rebus'),options=panel.querySelector('.choices'),more=panel.querySelector('[data-more]'),msg=panel.querySelector('.answer');
    let queue=[],solved;
    function round(){
      if(!queue.length){queue=shuffled(clues);solved=0;}
      const [a,aa,b,bb,word]=queue.pop();
      box.innerHTML=icon(a,aa)+' + '+icon(b,bb);
      options.replaceChildren();
      more.hidden=true;msg.textContent='Clue '+(solved+1)+' of '+clues.length;
      const alternatives=shuffled(clues.map(c=>c[4]).filter(w=>w!==word)).slice(0,3);
      for(const name of shuffled([word,...alternatives])){
        const btn=document.createElement('button');btn.type='button';btn.textContent=name;
        btn.onclick=()=>{
          if(name!==word){btn.disabled=true;msg.textContent='Try both pictures together.';return;}
          solved++;
          for(const opt of options.children)opt.disabled=opt!==btn;
          btn.onclick=null;btn.className='primary';
          msg.textContent=word+'! '+solved+' of '+clues.length+' solved.';
          more.textContent=queue.length?'Next clue':'Play again';more.hidden=false;
        };
        options.append(btn);
      }
    }
    more.onclick=round;round();
  };

  activities.photo = panel => {
    const $=scene(panel,
      '<rect width="500" height="300" fill="#ffcda0"/><circle cx="111" cy="91" r="39" fill="#fff5bb"/>'+
      '<path class="peaks" fill="#51627c" d="M-500 217L-190 161 -80 196 36 120 84 161 174 105 260 166 369 95 450 164 530 90 680 173 1000 210V250H-500Z"/>'+
      '<path fill="#377a8c" d="M0 197H500V300H0Z"/><path fill="#1a4146" d="M75 255L174 227 310 205 411 245Z"/>'+
      '<path fill="#fff6db" d="M234 104H266L281 225H219Z"/><path fill="#b93d37" d="M228 147H272L276 178H224ZM222 82L250 59 278 82Z"/>'+
      '<path fill="#253b4a" d="M225 101H275V109H225ZM232 82H268V101H232ZM242 203H258V225H242Z"/><rect x="238" y="86" width="24" height="13" fill="#ffe39a"/>'+
      '<path stroke="#b7dcd9" stroke-width="3" d="M0 239h78M90 275h86M343 256h70M399 221h42"/>',
      slider('Camera to lighthouse','distance',15,120,30)+
      '<label><input type="checkbox" name="zoom" checked> Keep the tower framed</label>'+button('Return to the start','reset'),
      '<p class="fine">A simplified pinhole camera. The mountains are 180 m behind the lighthouse. At 30 m we start with a 50 mm lens. Moving changes perspective. Zooming from one spot crops the whole scene equally.</p>');
    const tower=$('svg');
    // Group the near objects so their scale is independent of the background.
    const near=document.createElementNS(tower.namespaceURI,'g');
    [...tower.children].slice(4).forEach(e=>near.append(e));tower.append(near);
    function draw(){
      const d=read($,'distance',' m'), z=$('[name=zoom]').checked?d/30:1;
      const scale=k=>'translate(250 197) scale('+k+') translate(-250 -197)';
      $('.peaks').setAttribute('transform',scale(z*210/(180+d)));
      near.setAttribute('transform',scale(z*30/d));
      const text=Math.round(z*50)+' mm lens · mountains look '+(7*d/(180+d)).toFixed(2)+'× their starting size relative to the tower.';
      $('.answer').textContent=text;
      tower.setAttribute('aria-label','Lighthouse in front of a mountain range. '+text);
    }
    $('[data-reset]').onclick=()=>{$('[name=distance]').value=30;$('[name=zoom]').checked=true;draw();};
    panel.oninput=draw;draw();
  };

  activities.pirate = panel => {
    panel.innerHTML='<div class="two"><div class="controls"><h3>Captain’s orders</h3><p class="orders"></p>'+
      '<p class="hint">North is up. Count each square as one pace. Begin at C3, then tap the square where you finish.</p>'+answer+
      '<div class="buttons">'+button('Show route','route')+button('New map','map','primary')+'</div></div>'+
      '<div class="island" role="group" aria-label="Treasure map"></div></div>';
    const board=panel.querySelector('.island'),msg=panel.querySelector('.answer'),hint=panel.querySelector('[data-route]');
    function deal(){
      const route=[12], orders=[];
      for(let j=0;j<4;j++){
        const here=route[route.length-1], axis=j%2?5:1;
        const from=Math.floor(here/axis)%5;
        const to=choose([0,1,2,3,4].filter(v=>v!==from&&(j!==3||here+(v-from)*axis!==12)));
        const dir=j%2?(to>from?'south':'north'):(to>from?'east':'west');
        const n=Math.abs(to-from);
        orders.push(n+(n===1?' pace ':' paces ')+dir);
        for(let s=1;s<=n;s++)route.push(here+Math.sign(to-from)*axis*s);
      }
      const end=route[route.length-1];
      panel.querySelector('.orders').textContent=orders.join(' → ');
      board.replaceChildren();msg.textContent='Where is the treasure?';hint.disabled=false;
      for(let i=0;i<25;i++){
        const b=document.createElement('button'),name='ABCDE'[i%5]+(Math.floor(i/5)+1);
        b.type='button';b.textContent=name;
        if(i===12){
          b.className='ship';
          b.innerHTML=icon('Ship at C3',path('M9 68H94L75 90H25ZM48 9H54V68H48Z','#673e23')+path('M57 17L88 60H57ZM44 23L15 60H44Z','#fff6d5'));
        }
        b.onclick=()=>{
          b.disabled=true;
          if(i===end){
            msg.textContent='Treasure at '+name+'!';hint.disabled=true;b.textContent='X';b.classList.add('found');
            [...board.children].forEach(el=>el.disabled=true);
          }else msg.textContent='No treasure at '+name+'. Try again.';
        };
        board.append(b);
      }
      hint.onclick=()=>{
        route.forEach(index=>board.children[index].classList.add('trail-step'));
        msg.textContent='The last square is '+board.children[end].getAttribute('aria-label')+'.';
        hint.disabled=true;
      };
      [...board.children].forEach((el,i)=>{if(i!==12)el.setAttribute('aria-label',el.textContent);});
    }
    panel.querySelector('[data-map]').onclick=deal;deal();
  };

  activities.television = panel => {
    const $=scene(panel,
      '<rect x="10" y="8" width="480" height="284" rx="24" fill="#75482f"/>'+
      '<rect x="24" y="21" width="370" height="258" rx="33" fill="#29232b"/>'+
      '<rect x="38" y="35" width="342" height="230" rx="24" fill="#090e1b"/>'+
      '<g style="isolation:isolate"><rect x="55" y="47" width="307" height="208" fill="black"/>'+
      ['#ff3333','#33ff33','#3333ff'].map(col=>
        '<g class="channel" style="mix-blend-mode:screen" fill="'+col+'"><circle cx="208" cy="150" r="84" fill="none" stroke="'+col+'" stroke-width="7"/>'+
        '<path d="M84 145H331V155H84ZM203 52H213V246H203Z"/>'+
        '<text x="208" y="126" font-family="monospace" text-anchor="middle" font-size="29" font-weight="bold">CC 01</text>'+
        Array.from({length:7},(_,i)=>'<rect x="'+(150+i*17)+'" y="173" width="12" height="28"/>').join('')+'</g>').join('')+'</g>'+
      [78,158].map(y=>circle(442,y,31,'#352d29')+circle(442,y,23,'#e1c79a')+path('M439 '+(y-22)+'h6v24h-6Z','#332c2c')).join('')+
      '<path stroke="#2f2425" stroke-width="5" d="M415 222h54m-54 12h54m-54 12h54"/>',
      slider('Red · horizontal','red',-24,24,-14)+slider('Blue · vertical','blue',-24,24,16)+button('Retune','retune'));
    function draw(){
      const x=read($,'red',''), y=read($,'blue','');
      const channels=panel.querySelectorAll('.channel');
      channels[0].setAttribute('transform','translate('+x+' 0)');
      channels[2].setAttribute('transform','translate(0 '+y+')');
      const msg=x||y?'Alignment '+Math.round(100*(1-(Math.abs(x)+Math.abs(y))/48))+'% · move both dials toward zero.':'Perfect alignment · a crisp white picture!';
      $('.answer').textContent=msg;$('svg').setAttribute('aria-label','Colour alignment test. '+msg);
    }
    $('[data-retune]').onclick=()=>{
      for(const key of ['red','blue'])$('[name='+key+']').value=choose([-20,-13,-8,7,14,19]);
      draw();
    };
    panel.oninput=draw;draw();
  };

  activities.cookie = panel => {
    const varieties=['Ginger snaps','Shortbread','Double chocolate'];
    const field=(title,name,n,min=0)=>'<label>'+title+'<input name="'+name+'" type="number" required step="1" min="'+min+'" max="999" value="'+n+'"></label>';
    panel.innerHTML='<div class="two"><div class="controls">'+field('Gift tins','tins',5,1)+
      varieties.map((v,i)=>field(v,'batch'+i,[24,20,36][i])).join('')+print+'</div>'+
      '<div class="paper">'+answer+'<div class="tin"></div><div class="output"></div></div></div>';
    const tin=panel.querySelector('.tin'), out=panel.querySelector('.output'), msg=panel.querySelector('.answer');
    function draw(){
      tin.replaceChildren();out.replaceChildren();
      if(panel.querySelector('input:invalid')){msg.textContent='Use whole numbers up to 999 and at least one tin.';return;}
      const [n,...counts]=[...panel.querySelectorAll('input')].map(el=>el.valueAsNumber);
      const each=counts.map(c=>Math.floor(c/n));
      const total=each.reduce((a,b)=>a+b,0);
      const left=counts.reduce((a,b)=>a+b,0)-total*n;
      msg.textContent=total+' per tin · '+left+' left over';
      each.forEach((c,i)=>{
        const line=document.createElement('p');
        line.textContent=varieties[i]+' · '+c+' per tin, '+(counts[i]-c*n)+' left';
        out.append(line);
        for(let j=0;j<Math.min(10,c);j++){
          const item=document.createElement('span');item.className='biscuit flavour'+i;tin.append(item);
        }
      });
      const note=document.createElement('p');
      note.className='hint';
      note.textContent='Every tin has the same mix. '+(each.some(c=>c>10)?'The picture shows up to ten of each kind.':'');
      out.append(note);
    }
    panel.oninput=draw;draw();
  };
})();
