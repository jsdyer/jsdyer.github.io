(() => {
 const root=document.querySelector('#cost-quiz');
 const cards=[...root.querySelectorAll('article')],score=root.querySelector('#score');
 const jump=document.createElement('div'),select=document.createElement('select'),label=document.createElement('label');
 jump.className='jump';
 label.textContent='Jump to a question';
 label.htmlFor=select.id='question-list';
 const filter=document.createElement('input'),find=document.createElement('label'),count=document.createElement('span');
 filter.type='search';
 filter.placeholder='Try Halifax, rent or internet';
 find.htmlFor=filter.id='question-search';
 find.textContent='Find a question';
 count.setAttribute('role','status');
 const search=document.createElement('div');
 search.className='jump';
 search.append(find,filter,count);
 const entries=new Map();
 const normalize=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
 const placeholder=new Option('Choose a topic','');
 for(const card of cards){
  card.tabIndex=-1;
  entries.set(card,normalize([card.id,card.querySelector('small').textContent,card.querySelector('h2').textContent,card.querySelector('details').textContent].join(' ')));
 }
 function apply(){
  const terms=normalize(filter.value).trim().split(/\s+/);
  let shown=0;
  select.replaceChildren(placeholder);
  cards.forEach(card=>{
   const match=terms.every(word=>entries.get(card).includes(word));
   card.hidden=!match;
   if(match){
    select.add(new Option(card.querySelector('small').textContent,card.id));
    shown++;
   }
  });
  select.value='';
  select.disabled=random.disabled=!shown;
  count.textContent=shown?shown+' of '+cards.length+' questions':'No matches. Try a shorter search.';
 }
 filter.oninput=apply;
 function reveal(){
  const card=document.getElementById(location.hash.slice(1));
  if(cards.includes(card)&&card.hidden){filter.value='';apply();card.scrollIntoView()}
 }
 window.addEventListener('hashchange',reveal);
 function visit(id){
  const card=document.getElementById(id);
  if(!cards.includes(card))return;
  if(location.hash!=='#'+id)history.pushState(null,'','#'+id);
  card.focus({preventScroll:true});
  card.scrollIntoView();
  select.value='';
 }
 select.onchange=()=>visit(select.value);
 const random=document.createElement('button');
 random.type='button';
 random.textContent='Surprise me';
 random.onclick=()=>{
  const visible=cards.filter(c=>!c.hidden);
  const remaining=visible.filter(c=>!c.dataset.done);
  const pool=remaining.length?remaining:visible;
  if(!pool.length)return;
  visit(pool[Math.floor(Math.random()*pool.length)].id);
 };
 jump.append(label,select,random);
 score.before(search,jump);
 apply();
 let answered=0,correct=0;
 for(const card of cards){
  const details=card.querySelector('details'), choices=document.createElement('div'),result=document.createElement('p');
  choices.className='choices';
  choices.setAttribute('role','group');
  choices.setAttribute('aria-label',card.querySelector('h2').textContent);
  result.setAttribute('role','status');
  const labels=card.dataset.options.split('|'),answer=Number(card.dataset.answer);
  for(const [i,label] of labels.entries()){
   const button=document.createElement('button');
   button.type='button';button.textContent=label;
   button.onclick=()=>{
    if(card.dataset.done)return;
    card.dataset.done='yes';
    answered++;correct+=Number(i===answer);
    for(const [j,b] of [...choices.children].entries()){
     b.setAttribute('aria-disabled','true');
     if(j===answer)b.classList.add('right');
    }
    result.textContent=(i===answer?'Correct. ':'You chose '+label+'. The answer is '+labels[answer]+'. ')+correct+' correct out of '+answered+' answered.';
    details.open=true;
    score.hidden=false;
    score.textContent=answered+' of '+cards.length+' answered · '+correct+' correct. Reload to play again.';
   };
   choices.append(button);
  }
  const next=document.createElement('button');
  next.type='button';
  next.textContent='Try another question';
  next.hidden=true;
  next.onclick=()=>{
   if(cards.filter(c=>!c.hidden).length===1){filter.value='';apply()}
   random.click();
  };
  choices.addEventListener('click',()=>{next.hidden=false});
  const permalink=document.createElement('a');
  permalink.href='#'+card.id;
  permalink.textContent='Link to this question';
  details.before(choices,result);
  details.after(next,permalink);
 }
 if(location.hash)document.getElementById(location.hash.slice(1))?.scrollIntoView();
})();
