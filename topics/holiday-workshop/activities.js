(() => {
  const activities=window.HolidayActivities;
  const get=(panel,name)=>panel.querySelector('[name="'+name+'"]');
  const number=(panel,name)=>get(panel,name).valueAsNumber;
  const print='<button type="button" data-print>Print</button>';
  const format=(n,d=1)=>n.toLocaleString('en-CA',{maximumFractionDigits:d});
  const cash=cents=>'$'+(cents/100).toFixed(2);
  const pad=n=>String(n).padStart(2,'0');
  function shuffled(items){
    const result=[...items];
    for(let i=result.length-1;i>0;i--){
      const j=Math.floor(Math.random()*(i+1));
      [result[i],result[j]]=[result[j],result[i]];
    }
    return result;
  }
  function field(label,name,value,min,max,step=1) {
    return '<label>'+label+'<input type="number" required name="'+name+'" min="'+min+'" max="'+max+'" step="'+step+'" value="'+value+'"></label>';
  }
  function message(panel,text) {panel.querySelector('.answer').textContent=text;}
  function element(tag,text,cls='') {
    const node=document.createElement(tag); node.textContent=text;
    if(cls)node.className=cls;
    return node;
  }
  function form(panel,inputs,update,extra='') {
    panel.innerHTML='<div class="two"><div class="controls">'+inputs+'<div class="buttons">'+print+'</div></div>'+
      '<div class="paper"><p class="answer" role="status"></p><div class="output"></div></div></div>'+extra;
    const run=()=>{
      const out=panel.querySelector('.output');
      out.replaceChildren();
      const invalid=panel.querySelector('input:invalid');
      if(invalid){
        const label=invalid.closest('label').textContent;
        message(panel,label+' · '+invalid.validationMessage);
        return;
      }
      update(out,key=>number(panel,key));
    };
    panel.addEventListener('input',run);
    run();
  }
  function row(out,label,value) {
    const line=element('div','','line');
    line.append(element('span',label),element('strong',value));out.append(line);
  }
  function clock(total) {
    const t=((total%1440)+1440)%1440;
    return pad(Math.floor(t/60))+':'+pad(t%60)+(total<0?' · previous day':total>=1440?' · next day':'');
  }
  document.addEventListener('click',event=>{
    if(event.target.closest('[data-print]'))window.print();
  });

  activities['new-year']=(panel,e)=>{
    const year=new Date(e.at).getUTCFullYear();
    const cities=[['St. John’s','St_Johns'],['Halifax','Halifax'],['Toronto','Toronto'],['Winnipeg','Winnipeg'],['Edmonton','Edmonton'],['Vancouver','Vancouver']];
    panel.innerHTML='<div class="midnights"><div class="clock-list"></div><label for="midnight-replay">Replay New Year’s Eve <output for="midnight-replay"></output><input id="midnight-replay" type="range" name="replay" min="0" max="360" step="1" value="30"></label>'+
    '<div class="buttons"><button type="button" data-run>Live countdown</button><button type="button" data-start>Replay midnight</button></div></div><p class="fine">Each city uses its own local time. Move the slider to travel through the night of December 31, '+(year-1)+'.</p>';
    const slider=get(panel,'replay');
    const start=e.at+3*3600000;
    const clocks=cities.map(([city,zone])=>{
      const box=element('div','','zone');
      const time=element('b',''), label=element('small','');
      box.append(element('span',city),time,label);panel.querySelector('.clock-list').append(box);
      const fmt=new Intl.DateTimeFormat('en-GB',{timeZone:'America/'+zone,hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:'h23'});
      const noon=e.at+12*3600000;
      const [h,m]=fmt.format(noon).split(':').map(Number);
      return {box,time,label,fmt,at:noon-(60*h+m)*60000};
    });
    let live=false;
    function show(){
      const now=live?Date.now():start+slider.valueAsNumber*60000;
      panel.querySelector('output').textContent=live?'Live':clocks[0].fmt.format(now).slice(0,5)+' in St. John’s';
      for(const {box,time,label,fmt,at} of clocks){
        const left=Math.ceil((at-now)/1000);
        time.textContent=fmt.format(now);
        box.classList.toggle('arrived',left<=0);
        label.textContent=left<=0?'Hello, '+year+'!':(left>=86400?Math.floor(left/86400)+'d ':'')+
          pad(Math.floor(left/3600)%24)+'h '+pad(Math.floor(left/60)%60)+'m '+pad(left%60)+'s left';
      }
    }
    slider.oninput=()=>{live=false;show();};
    panel.querySelector('[data-run]').onclick=()=>{live=true;show();};
    panel.querySelector('[data-start]').onclick=()=>{live=false;slider.value=30;show();};
    setInterval(()=>{if(live&&panel.isConnected&&!document.hidden)show();},1000);
    show();
  };

  activities.valentine=panel=>{
    panel.innerHTML='<div class="two"><div class="controls"><label>Six recipients, one per line<textarea name="people" rows="6" maxlength="175" placeholder="Type names or leave blank"></textarea></label>'+
      '<label>A message for everyone<textarea name="message" maxlength="70" rows="2">You make my day brighter.</textarea></label><label>From<input name="sender" maxlength="32"></label>'+print+
      '<p class="hint">Cut along the borders. Names and messages stay on this page.</p></div><div class="valentines"></div></div>';
    function draw(){
      const out=panel.querySelector('.valentines'), names=get(panel,'people').value.split('\n');
      out.replaceChildren();
      for(let i=0;i<6;i++){
        const card=element('article','');
        card.append(element('i','♥'),element('strong',(names[i]||'').trim().slice(0,28)||'Happy Valentine’s Day'),
          element('span',get(panel,'message').value),element('small',get(panel,'sender').value));
        out.append(card);
      }
    }
    panel.oninput=draw;draw();
  };

  activities.february=panel=>{
    const pool=['A striped sock','A bird in flight','A funny shadow','A red door','A round window','Two matching mugs','A number 7','Someone laughing','A heart shape','A very old book','A bumpy texture','A reflection','Something tiny','A tall tree','Three shades of blue','A handwritten note','A leaf','A toy animal','Two things that rhyme','A homemade snack','A zigzag','Something knitted','An upside-down face','A pair of boots','Something that spins'];
    panel.innerHTML='<p>Find each item and tap its square. Take a photo if you like. Nothing needs to be uploaded.</p><div class="bingo"></div><p class="answer" role="status"></p><div class="buttons"><button type="button">Deal a new board</button>'+print+'</div>';
    const board=panel.querySelector('.bingo');
    const lines=[[0,5,10,15],[3,6,9,12]];
    for(let i=0;i<4;i++)lines.push([0,1,2,3].map(j=>4*i+j),[0,1,2,3].map(j=>4*j+i));
    function deal(){
      const found=new Set();
      board.replaceChildren();
      message(panel,'Find four in a row, column or diagonal.');
      shuffled(pool).slice(0,16).forEach((item,i)=>{
        const button=element('button',item);
        button.setAttribute('aria-pressed','false');
        button.onclick=()=>{
          if(found.has(i))found.delete(i);else found.add(i);
          button.setAttribute('aria-pressed',String(found.has(i)));
          const done=lines.filter(line=>line.every(k=>found.has(k))).length;
          message(panel,(done?'Bingo! '+done+(done===1?' line. ':' lines. '):'')+found.size+' of 16 found.');
        };
        board.append(button);
      });
    }
    panel.querySelector('.buttons button').onclick=deal;deal();
  };

  activities.clover=panel=>{
    panel.innerHTML='<div class="patch"></div><p class="answer" role="status"></p><div class="buttons"><button type="button" data-hint>Give me a hint</button><button type="button" data-deal>New patch</button></div>';
    const patch=panel.querySelector('.patch');
    function deal(){
      const target=Math.floor(Math.random()*30);
      patch.replaceChildren();message(panel,'Find the one with four leaves.');
      for(let i=0;i<30;i++){
        const button=document.createElement('button'), n=i===target?4:3;
        button.setAttribute('aria-label','Row '+(1+Math.floor(i/6))+', column '+(1+i%6)+', '+n+' leaves');
        button.innerHTML='<svg viewBox="-44 -44 88 88" aria-hidden="true" style="transform:rotate('+(Math.random()*60-30)+'deg)">'+
          '<path d="M0 0Q2 23 20 39" stroke="#459365" stroke-width="5" fill="none"/>'+
          Array.from({length:n},(_,k)=>'<path fill="'+['#186344','#287955','#308460'][i%3]+'" stroke="#e1efd8" stroke-width="1.5" transform="rotate('+k*360/n+')" d="M0 1C-34-21-13-42 0-28 13-42 34-21 0 1Z"/>').join('')+'</svg>';
        button.onclick=()=>{
          if(i===target){
            button.classList.add('lucky');
            message(panel,'You found it! Row '+(1+Math.floor(i/6))+', column '+(1+i%6)+'.');
            for(const b of patch.children)b.disabled=true;
          }else{button.disabled=true;message(panel,'Three leaves. Keep looking.');}
        };
        patch.append(button);
      }
      panel.querySelector('[data-hint]').onclick=()=>message(panel,'Look in row '+(1+Math.floor(target/6))+' from the top.');
    }
    panel.querySelector('[data-deal]').onclick=deal;deal();
  };

  activities.easter=panel=>{
    const places=[['bookshelf','Look where the stories stand in a row.'],['shoes','Find a pair that takes you outside.'],['pillow','Look where you lay your head at night.'],['coat','Check a pocket that keeps hands warm.'],['sofa','Look near a cushion on the comfiest seat.'],['towels','Find the stack that dries you off.'],['table','Find the place where everyone eats.'],['toy box','Look where your toys go to sleep.']];
    panel.innerHTML='<div class="two"><div class="controls"><label>Hiding places and clues, one per line<textarea name="places" rows="10" maxlength="900"></textarea></label>'+
      '<p class="hint">Separate each place from its clue with a vertical bar (|). Use 2 to 10 safe spots and put the eggs at the final stop.</p><div class="buttons"><button type="button">Shuffle</button>'+print+'</div><p class="answer" role="status"></p></div><div class="trail"></div></div>';
    const entry=get(panel,'places'),out=panel.querySelector('.trail');
    entry.value=places.slice(0,5).map(p=>p.join(' | ')).join('\n');
    function draw(){
      const pairs=entry.value.split('\n').filter(s=>s.trim()).map(s=>s.split('|').map(t=>t.trim()));
      out.replaceChildren();
      if(pairs.length<2 || pairs.length>10 || pairs.some(p=>p.length!==2 || !p[0] || !p[1]) ||
        new Set(pairs.map(p=>p[0].toLowerCase())).size !== pairs.length){
        message(panel,'Use 2 to 10 different places. Give each a clue after the | mark.');return;
      }
      const route=pairs.map(p=>p[0]);
      message(panel,'Hand out clue 1. Hide the rest in this order, then leave the eggs at the last spot. '+route.join(' → '));
      pairs.forEach((p,i)=>{
        const card=element('article','');
        card.append(element('small','Clue '+(i+1)+' of '+pairs.length),element('strong',p[1]));
        out.append(card);
      });
    }
    entry.oninput=draw;
    panel.querySelector('.buttons button').onclick=()=>{
      entry.value=shuffled(entry.value.split('\n').filter(s=>s.trim())).join('\n');draw();
    };
    draw();
  };

  activities.earth=panel=>form(panel,
    field('Round trip (km)','distance',6,.1,10000,.1)+field('Trips replaced each week','trips',3,1,50)+
    field('Weeks per year','weeks',40,1,52)+field('Fuel use (L/100 km)','fuel',8,0,100,.1),
    (out,n)=>{
      const trips=n('trips')*n('weeks'),km=n('distance')*trips;
      message(panel,format(km)+' km of driving replaced');
      row(out,'Trips on foot or by bike',trips);
      row(out,'Fuel saved',format(km*n('fuel')/100,2)+' L');
      row(out,'Distance per week',format(km/n('weeks'))+' km');
      out.append(element('p','This assumes each trip replaces a drive at the fuel rate you entered. It excludes trips you would already make.','hint'));
    });

  activities.victoria=(panel,e)=>{
    const cities=[['St. John’s',47.56],['Halifax',44.65],['Montréal',45.5],['Toronto',43.65],['Winnipeg',49.9],['Calgary',51.05],['Vancouver',49.28],['Whitehorse',60.72],['Iqaluit',63.75],['Yellowknife',62.45]];
    const options=cities.map(([name,lat])=>'<option value="'+lat+'">'+name+'</option>').join('')+'<option value="custom">Custom latitude</option>';
    panel.innerHTML='<div class="sunlight">'+['a','b'].map(id=>'<div><label>Location '+id.toUpperCase()+'<select name="'+id+'">'+options+'</select></label><div hidden>'+field('Latitude (° north)','lat'+id,50,0,89.9,.01)+'</div><div class="daybar"><i></i></div><strong></strong></div>').join('')+'</div><p class="answer" role="status"></p>'+
      '<p class="fine">Approximate daylight on Victoria Day using the <a href="https://gml.noaa.gov/grad/solcalc/solareqns.PDF">NOAA solar equations</a>, rounded city latitudes and a flat horizon. Gold shows daylight centred on solar noon. Clouds and local terrain can change what you see.</p>';
    get(panel,'a').value='44.65';get(panel,'b').value='60.72';
    const year=new Date(e.at).getUTCFullYear();
    const g=2*Math.PI*(e.at-Date.UTC(year,0,1))/(Date.UTC(year+1,0,1)-Date.UTC(year,0,1));
    const dec=.006918-.399912*Math.cos(g)+.070257*Math.sin(g)-.006758*Math.cos(2*g)+.000907*Math.sin(2*g)-.002697*Math.cos(3*g)+.00148*Math.sin(3*g);
    function draw(){
      const mins=['a','b'].map(id=>{
        const pick=get(panel,id),custom=get(panel,'lat'+id),box=pick.closest('label').parentNode;
        custom.closest('div').hidden=pick.value!=='custom';
        if(pick.value==='custom'&&!custom.validity.valid){
          box.querySelector('strong').textContent='Enter 0 to 89.9° N';box.querySelector('i').style.width='0';return null;
        }
        const lat=(pick.value==='custom'?custom.valueAsNumber:+pick.value)*Math.PI/180;
        const x=(Math.cos(90.833*Math.PI/180)-Math.sin(lat)*Math.sin(dec))/(Math.cos(lat)*Math.cos(dec));
        const m=Math.round(1440*Math.acos(Math.min(1,Math.max(-1,x)))/Math.PI);
        box.querySelector('strong').textContent=Math.floor(m/60)+' h '+m%60+' min';
        box.querySelector('i').style.width=(100*m/1440)+'%';
        return m;
      });
      const diff=Math.abs(mins[0]-mins[1]);
      message(panel,mins.includes(null)?'Check both latitudes.':diff===0?'Equal daylight to the nearest minute.':
        (mins[0]>mins[1]?'A':'B')+' gets '+Math.floor(diff/60)+' h '+diff%60+' min more daylight.');
    }
    panel.oninput=draw;draw();
  };

  activities['fathers-day']=panel=>{
    panel.innerHTML='<div class="two"><div class="controls"><label>Up to 10 words, separated by commas<textarea rows="4" name="words" maxlength="170">Records, Tea, Movies, Travel, Radio, Westerns, News</textarea></label><p class="hint">Use 2–12 letters per word. Spaces and accents are removed. Look across, down and diagonally, forwards or backwards.</p><div class="buttons"><button type="button" data-build>Make a puzzle</button><button type="button" data-solve>Show answers</button>'+print+'</div><p role="status" class="hint"></p></div><div class="puzzle"><h3>Dad’s word search</h3><div class="letters"></div><p></p></div></div>';
    const puzzle=panel.querySelector('.puzzle'),grid=panel.querySelector('.letters'),status=panel.querySelector('[role=status]');
    const solve=panel.querySelector('[data-solve]');
    function generate(){
      const raw=get(panel,'words').value.toUpperCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'');
      const list=[...new Set(raw.split(/[,\n]/).map(w=>w.replace(/\s/g,'')).filter(Boolean))];
      puzzle.classList.remove('solved');solve.textContent='Show answers';
      solve.disabled=puzzle.hidden=true;
      if(!list.length||list.length>10||list.some(w=>!/^[A-Z]{2,12}$/.test(w))){
        status.textContent='Use 1–10 words with 2–12 letters each, A to Z.';return;
      }
      const cells=Array(144).fill(''), used=new Set();
      const dirs=[[1,0],[0,1],[1,1],[1,-1],[-1,0],[0,-1],[-1,-1],[-1,1]];
      let fit=true;
      for(const word of list.sort((a,b)=>b.length-a.length)){
        const options=[];
        for(let y=0;y<12;y++)for(let x=0;x<12;x++)for(const [dx,dy] of dirs){
          const endX=x+dx*(word.length-1),endY=y+dy*(word.length-1);
          if(Math.min(endX,endY)<0||Math.max(endX,endY)>11)continue;
          const path=Array.from(word,(_,i)=>12*(y+i*dy)+x+i*dx);
          if(path.every((pos,i)=>!cells[pos]||cells[pos]===word[i])) options.push(path);
        }
        if(!options.length){fit=false;break;}
        options[Math.floor(Math.random()*options.length)].forEach((pos,i)=>{cells[pos]=word[i];used.add(pos);});
      }
      // Even a collection of ten incompatible twelve-letter words always fits.
      if(!fit){
        cells.fill('');used.clear();const rows=shuffled([...Array(12).keys()]);
        list.forEach((word,i)=>Array.from(word).forEach((c,j)=>{const pos=rows[i]*12+j;cells[pos]=c;used.add(pos);}));
      }
      grid.replaceChildren(...cells.map((v,i)=>element('span',v||String.fromCharCode(65+Math.floor(Math.random()*26)),used.has(i)?'key':'')));
      puzzle.querySelector('p').textContent=list.join(' · ');
      solve.disabled=puzzle.hidden=false;status.textContent='Find all '+list.length+' words.';
    }
    get(panel,'words').oninput=()=>{status.textContent='Select Make a puzzle to use the new words.';};
    panel.querySelector('[data-build]').onclick=generate;
    solve.onclick=()=>{solve.textContent=puzzle.classList.toggle('solved')?'Hide answers':'Show answers';};
    generate();
  };

  activities.august=panel=>form(panel,
    field('People','people',8,1,500)+field('Hot dogs per person','dogs',2,1,10)+field('Hot dogs per pack','pack',10,1,100)+
    field('Buns per bag','buns',8,1,100)+field('Drinks per person','drinks',2,0,10)+field('Drinks per case','case',12,1,100),
    (out,n)=>{
      const qty=n('people')*n('dogs');
      message(panel,qty+' hot dogs for '+n('people')+(n('people')===1?' person':' people'));
      for(const [label,need,size] of [['Hot dog packs',qty,n('pack')],['Bags of buns',qty,n('buns')],['Drink cases',n('people')*n('drinks'),n('case')]]){
        const buy=Math.ceil(need/size);
        row(out,label,buy+' · '+(buy*size-need)+' left over');
      }
      const gcd=(a,b)=>b?gcd(b,a%b):a;
      const multiple=n('pack')*n('buns')/gcd(n('pack'),n('buns'));
      out.append(element('p','Whole packs of hot dogs and buns match at '+multiple+' of each.','hint'));
    });

  activities.labour=(panel,e)=>form(panel,
    field('Hours per workday','hours',7.5,.5,24,.5)+field('Workdays per week','days',5,1,7)+
    field('Weeks worked','weeks',48,1,52)+field('Days commuting per week','commutes',3,0,7)+field('Round-trip commute (min)','minutes',50,0,1440),
    (out,n)=>{
      if(n('commutes')>n('days')||(n('commutes')&&n('minutes')+60*n('hours')>1440)){
        message(panel,'Keep commute days within your workweek and the combined daily time within 24 hours.');return;
      }
      const work=n('weeks')*n('days')*n('hours'),travel=n('minutes')/60*n('commutes')*n('weeks');
      const y=new Date(e.at).getUTCFullYear(),total=(Date.UTC(y+1,0,1)-Date.UTC(y,0,1))/3600000;
      message(panel,format(work+travel)+' hours at work or commuting in '+y);
      row(out,'Work',format(work)+' h');row(out,'Commute',format(travel)+' h');
      row(out,'Other time, including sleep',format(total-work-travel)+' h');
      if(n('commutes'))out.append(element('p','One fewer commute per week would give you back '+format(n('minutes')*n('weeks')/60)+' hours each year.'));
    });

  activities.thanksgiving=panel=>{
    const names=['Main dish','Roast vegetables','Rolls'];
    panel.innerHTML='<div class="two"><div class="controls"><label>Serve dinner at<input name="serve" type="time" value="18:00" required></label>'+
      names.map((name,i)=>'<div class="dish"><label>Dish '+(i+1)+'<input maxlength="32" name="dish'+i+'" value="'+name+'"></label>'+field('Oven minutes','time'+i,[140,35,10][i],0,720)+'</div>').join('')+
      field('Time between dishes (min)','gap',5,0,90)+print+'</div><div class="paper"><p role="status" class="answer"></p><div class="output"></div></div></div>'+
      '<p class="fine">Enter the order you want and set unused dishes to zero. Include any temperature changes in the gap. This timeline only reserves oven space. Use your own recipes for preparation, cooking and resting times.</p>';
    function update(){
      const out=panel.querySelector('.output');out.replaceChildren();
      const start=get(panel,'serve').value;
      if(panel.querySelector(':invalid')||!start){message(panel,'Check the serving time, durations and gaps.');return;}
      let t=number(panel,'serve')/60000;
      const slots=[];
      for(const i of [2,1,0]){
        const n=number(panel,'time'+i);
        if(!n)continue;
        if(slots.length)t-=number(panel,'gap');
        slots.unshift([get(panel,'dish'+i).value.trim()||'Dish '+(i+1),t-n,t]);t-=n;
      }
      if(!slots.length){message(panel,'Add at least one oven duration.');return;}
      if(t< -1440){message(panel,'Shorten the schedule to start no earlier than the previous day.');return;}
      message(panel,'First dish in at '+clock(t));
      for(const [name,a,b] of slots)row(out,name,clock(a)+' – '+clock(b));
      row(out,'Serve',start);
    }
    panel.oninput=update;update();
  };

  activities['boxing-day']=panel=>form(panel,
    field('Regular price ($)','price',120,.01,1000000,.01)+field('Store A · first discount (%)','first',30,0,100,.1)+
    field('Store A · extra discount (%)','extra',20,0,100,.1)+field('Store A · delivery ($)','shipA',8,0,10000,.01)+
    field('Store B · coupon ($)','coupon',50,0,1000000,.01)+field('Store B · delivery ($)','shipB',0,0,10000,.01),
    (out,n)=>{
      const cents=k=>Math.round(n(k)*100);
      const price=cents('price'),reduce=(p,k)=>Math.round(p*(1000-Math.round(n(k)*10))/1000);
      const first=reduce(price,'first'),sale=reduce(first,'extra');
      const a=sale+cents('shipA'),b=Math.max(0,price-cents('coupon'))+cents('shipB');
      message(panel,a===b?'The offers tie.':'Store '+(a<b?'A':'B')+' costs '+cash(Math.abs(a-b))+' less.');
      row(out,'A after the first cut',cash(first));row(out,'A after both cuts',cash(sale));
      row(out,'A delivered',cash(a));row(out,'B delivered',cash(b));
      out.append(element('p','The second discount applies to the reduced price. Together they take '+format((price-sale)*100/price,2)+'% off before delivery. Prices exclude taxes.','hint'));
    });

  activities.reconciliation=panel=>{
    panel.innerHTML='<div class="two"><div class="controls"><label>Choose a reading<select name="reading"><option>Education · Calls 6–12</option><option>Language and culture · Calls 13–17</option><option>Health · Calls 18–24</option></select></label>'+
      '<p>Open the <a target="_blank" rel="noopener noreferrer" href="https://nctr.ca/about/truth-and-reconciliation-commission-of-canada-calls-to-action/">Calls to Action at the National Centre for Truth and Reconciliation →</a>. Read the selected section in full.</p>'+
      '<label>One thing I learned<textarea rows="3" name="learned" maxlength="400"></textarea></label><label>My next step<textarea name="action" rows="3" maxlength="400"></textarea></label><label>Follow up on<input type="date" name="date"></label>'+print+
      '</div><div class="paper"><h3></h3><p class="prompt"></p><p class="learned"></p><p class="action"></p><p class="date"></p></div></div>'+
      '<p class="fine">Notes stay on this page until you reload or leave. <a href="https://www.canada.ca/en/canadian-heritage/campaigns/national-day-truth-reconciliation.html">Learn about September 30 and support resources</a>.</p>';
    const prompts=['Who is asked to act on education? Which priorities come from the communities involved?',
      'What commitments are requested to support Indigenous languages? Who should lead this work?',
      'Which changes to care are requested? How could you check whether they have happened?'];
    function render(){
      const pick=get(panel,'reading');
      panel.querySelector('h3').textContent=pick.value;
      panel.querySelector('.prompt').textContent=prompts[pick.selectedIndex];
      for(const name of ['learned','action','date']){
        const input=get(panel,name);
        panel.querySelector('.'+name).textContent=input.value?input.parentElement.firstChild.textContent+'\n'+input.value:'';
      }
    }
    panel.oninput=render;render();
  };
  activities.remembrance=panel=>{
    panel.innerHTML='<div class="two"><div class="controls"><p>Search the <a target="_blank" rel="noopener noreferrer" href="https://www.veterans.gc.ca/en/remembrance/memorials/canadian-virtual-war-memorial">Canadian Virtual War Memorial →</a> for a name or choose someone you knew.</p>'+
      '<label>Name<input name="person" maxlength="90"></label><label>A memory or dedication<textarea name="memory" rows="4" maxlength="500"></textarea></label>'+
      '<div class="buttons"><button type="button" data-start>Begin two minutes</button><button type="button" data-clear>Reset timer</button>'+print+'</div></div>'+
      '<div class="paper remembrance"><p>In remembrance</p><h3></h3><p class="memory"></p><b>2:00</b><p role="status"></p></div></div><p class="fine">The timer is silent. Your dedication stays on this page until you reload or leave.</p>';
    function render(){
      panel.querySelector('h3').textContent=get(panel,'person').value||'Lest we forget';
      panel.querySelector('.memory').textContent=get(panel,'memory').value;
    }
    let timer;
    const start=panel.querySelector('[data-start]'),status=panel.querySelector('[role=status]'),label=panel.querySelector('b');
    start.onclick=()=>{
      start.disabled=true;status.textContent='A moment of silence';
      const end=Date.now()+120000;
      const tick=()=>{
        const left=Math.max(0,Math.ceil((end-Date.now())/1000));
        label.textContent=Math.floor(left/60)+':'+pad(left%60);
        if(!left){clearInterval(timer);start.disabled=false;status.textContent='Two minutes have passed.';}
      };
      tick();timer=setInterval(tick,250);
    };
    panel.querySelector('[data-clear]').onclick=()=>{clearInterval(timer);label.textContent='2:00';start.disabled=false;status.textContent='';};
    panel.oninput=render;render();
  };
})();
