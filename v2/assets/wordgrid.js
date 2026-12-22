(() => {
  const root = document.getElementById('dd-wordgrid');
  const $ = selector => root.querySelector(selector);
  const names=['Halifax','Burnaby','Edmonton','Glenlea','Kingston','Montréal','Winnipeg'];
  const pick=a=>a[Math.floor(Math.random()*a.length)];
  const board=$('#wg-board'),tip=$('#wg-tip'),hint=$('#wg-hint');
  let cells, targets, start;
  function focus(i){
    cells.forEach((b,k)=>b.tabIndex=k===i?0:-1);cells[i].focus({preventScroll:true});
  }
  function clear(){
    if(start!=null)cells[start].setAttribute('aria-pressed','false');
    start=null;
  }
  function select(i){
    if(start==null){
      start=i;cells[i].setAttribute('aria-pressed','true');
      tip.textContent='Starting at '+cells[i].getAttribute('aria-label')+'. Choose the other end.';
      return;
    }
    const j=start;clear();
    if(i===j){tip.textContent='Selection cleared.';return;}
    const dx=i%8-j%8, dy=Math.floor(i/8)-Math.floor(j/8);
    const ids=Array.from({length:1+Math.max(Math.abs(dx),Math.abs(dy))},(_,k)=>j+k*(Math.sign(dx)+8*Math.sign(dy)));
    const word=ids.map(k=>cells[k]?.textContent).join('');
    const t=ids.at(-1)===i&&targets.find(t=>[word,[...word].reverse().join('')].includes(t.word));
    if(!t){tip.textContent='Try a straight line across, down or diagonally.';return;}
    ids.forEach(k=>cells[k].classList.add('wg-found'));
    t.el.className='wg-done';t.el.setAttribute('aria-label',t.name+' found');t.found=true;
    const left=targets.filter(t=>!t.found).length;
    tip.textContent=t.name+'! '+(left?left+' left.':'You found all three.');
    hint.disabled=!left;
  }
  function deal(){
    const letters=Array(64),pool=[...names];
    const diagonal=Math.random()<.3;
    const across=Math.random()<.5;
    if(diagonal)pool.splice(0,pool.length,...names.filter(n=>n.length===7));
    const rows=Array.from({length:8},(_,i)=>i);
    $('#wg-targets').replaceChildren();
    targets=Array.from({length:3},()=>{
      const name=pick(pool);pool.splice(pool.indexOf(name),1);
      const word=name.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toUpperCase();
      // Parallel lines cannot obstruct one another. The three long
      // diagonals have room for the three seven-letter names.
      const n=word.length;
      const line=diagonal?[0,1,8][pool.length]:pick(rows);
      if(!diagonal)rows.splice(rows.indexOf(line),1);
      const offset=Math.floor(Math.random()*(9-n));
      const pos=Array.from(word,(_,i)=>diagonal?line+9*i:across?line*8+offset+i:(i+offset)*8+line);
      if(Math.random()<.5)pos.reverse();
      pos.forEach((v,i)=>letters[v]=word[i]);
      const el=document.createElement('li');el.textContent=name;$('#wg-targets').append(el);
      return {word,name,pos,el};
    });
    board.replaceChildren();
    cells=Array.from({length:64},(_,i)=>{
      const b=document.createElement('button');b.type='button';b.textContent=letters[i]||pick('ABCDEFGHIJKLMNOPQRSTUVWXYZ');
      b.tabIndex=i?-1:0;
      b.setAttribute('aria-label',b.textContent+' row '+(1+Math.floor(i/8))+', column '+(1+i%8));b.setAttribute('aria-pressed','false');
      b.onclick=()=>{focus(i);select(i);};
      b.onkeydown=e=>{
        if(e.key==='Escape'){clear();tip.textContent='Selection cleared.';return;}
        const step={ArrowUp:-8,ArrowDown:8,ArrowRight:1,ArrowLeft:-1}[e.key];
        if(step){e.preventDefault();focus((i+step+64)%64);}
      };
      board.append(b);return b;
    });
    start=null;hint.disabled=false;tip.textContent='Choose the first and last letter of a name.';
  }
  hint.onclick=()=>{
    const t=targets.find(t=>!t.found);clear();select(t.pos[0]);focus(t.pos[0]);
    tip.textContent='Start '+t.name+' at '+cells[t.pos[0]].getAttribute('aria-label')+'.';
  };
  $('#wg-new').onclick=deal;deal();
})();
